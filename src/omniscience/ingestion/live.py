"""Configurable live data synchronisation.

A live source is described entirely in configuration (URL, format, field
mapping, pagination). Fetched payloads are snapshotted verbatim to
``data/live`` before parsing so every observation can be traced back to the
exact bytes received. On any failure the last verified dataset is preserved
and the failure is reported; observations are never fabricated.
"""
from __future__ import annotations

import io
import json
import logging
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from .loaders import frame_to_records, json_to_records
from .store import DrawStore

log = logging.getLogger(__name__)


@dataclass
class SyncResult:
    ok: bool
    source: str
    message: str
    fetched: int = 0
    added: int = 0
    duplicates: int = 0
    conflicts: int = 0
    snapshot: str | None = None


def _http_get(url: str, timeout: float, headers: dict[str, str] | None = None) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "omniscience-data-client/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - URL comes from config
        return resp.read()


class LiveSource:
    def __init__(self, spec: dict[str, Any], timeout: float = 30.0, fetcher=None):
        if not spec.get("url"):
            raise ValueError("live source requires a 'url'")
        self.spec = spec
        self.name = spec.get("name", "live")
        self.timeout = timeout
        self._get = fetcher or _http_get

    def _field_spec(self) -> dict[str, Any]:
        s = self.spec
        return {
            "date_column": s.get("date_field"),
            "numbers_column": s.get("numbers_field"),
            "number_columns": s.get("number_fields"),
            "numbers_delimiter": s.get("numbers_delimiter"),
            "bonus_column": s.get("bonus_field"),
            "draw_id_column": s.get("draw_id_field"),
            "records_path": s.get("records_path"),
            "date_format": s.get("date_format"),
        }

    def fetch_raw(self) -> list[bytes]:
        """Fetch all pages; returns raw payloads."""
        url = self.spec["url"]
        pagination = self.spec.get("pagination")
        headers = self.spec.get("headers") or {}
        if pagination == "socrata":
            size = int(self.spec.get("page_size", 1000))
            pages, offset = [], 0
            while True:
                sep = "&" if "?" in url else "?"
                q = urllib.parse.urlencode({"$limit": size, "$offset": offset, "$order": ":id"})
                payload = self._get(f"{url}{sep}{q}", self.timeout, headers)
                rows = json.loads(payload)
                pages.append(payload)
                if len(rows) < size:
                    break
                offset += size
                if offset > 10_000_000:
                    raise RuntimeError("pagination runaway")
            return pages
        return [self._get(url, self.timeout, headers)]

    def parse(self, payloads: list[bytes]) -> pd.DataFrame:
        fmt = self.spec.get("format", "json").lower()
        src = f"live:{self.name}"
        frames = []
        for p in payloads:
            if fmt == "json":
                frames.append(json_to_records(json.loads(p), self._field_spec(), src))
            elif fmt == "csv":
                df = pd.read_csv(io.BytesIO(p), dtype=str)
                frames.append(frame_to_records(df, self._field_spec(), src))
            else:
                raise ValueError(f"unsupported live format {fmt}")
        out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        return out


def sync_live(source: LiveSource, store: DrawStore, snapshot_dir: str | Path) -> SyncResult:
    snapshot_dir = Path(snapshot_dir)
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    try:
        payloads = source.fetch_raw()
    except Exception as exc:  # network errors, HTTP errors, timeouts
        msg = f"live source '{source.name}' unavailable: {exc!r}; last verified dataset preserved"
        log.error(msg)
        store.audit("live_sync_failed", source=source.name, error=repr(exc))
        return SyncResult(False, source.name, msg)
    snap = snapshot_dir / f"{source.name}_{stamp}.json"
    content = json.dumps([p.decode("utf-8", errors="replace") for p in payloads]).encode("utf-8")
    snap.write_bytes(content)
    store.register_snapshot(source.spec.get("url"), snap, content, note=f"live:{source.name}")
    try:
        records = source.parse(payloads)
    except Exception as exc:
        msg = f"live payload from '{source.name}' could not be parsed: {exc!r}; dataset unchanged"
        log.error(msg)
        store.audit("live_parse_failed", source=source.name, error=repr(exc), snapshot=str(snap))
        return SyncResult(False, source.name, msg, snapshot=str(snap))
    summary = store.merge(records, origin=f"live:{source.name}")
    return SyncResult(True, source.name, "ok", fetched=len(records), added=summary["added"],
                      duplicates=summary["duplicates"], conflicts=summary["conflicts"], snapshot=str(snap))
