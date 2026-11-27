"""Auditable SQLite draw store.

Guarantees
----------
* Every observation keeps its original source, source URL and ingestion time.
* Existing observations are never silently modified:
    - identical re-ingestion            -> skipped (counted as duplicate)
    - same key, different numbers       -> existing record kept, discrepancy opened
    - corrections                       -> only via ``apply_correction`` (old/new + reason logged)
* Records confirmed against an official source are stamped ``verified_at``.
* Every mutation is written to ``audit_log``.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

from .loaders import RAW_COLUMNS

SCHEMA = """
CREATE TABLE IF NOT EXISTS draws (
    key            TEXT PRIMARY KEY,
    game           TEXT,
    draw_date      TEXT,
    numbers        TEXT NOT NULL,      -- in the order reported by the source
    numbers_sorted TEXT NOT NULL,
    bonus          TEXT,
    jackpot        TEXT,
    winners        TEXT,
    source         TEXT NOT NULL,
    source_url     TEXT,
    ingested_at    TEXT NOT NULL,
    verified_at    TEXT,
    record_hash    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_draws_date ON draws(draw_date);
CREATE TABLE IF NOT EXISTS audit_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    event     TEXT NOT NULL,
    payload   TEXT
);
CREATE TABLE IF NOT EXISTS discrepancies (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    key              TEXT NOT NULL,
    detected_at      TEXT NOT NULL,
    stored_numbers   TEXT,
    incoming_numbers TEXT,
    incoming_source  TEXT,
    incoming_url     TEXT,
    status           TEXT NOT NULL DEFAULT 'open',
    resolution       TEXT
);
CREATE TABLE IF NOT EXISTS raw_snapshots (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    fetched_at TEXT NOT NULL,
    url        TEXT,
    sha256     TEXT NOT NULL,
    path       TEXT NOT NULL,
    note       TEXT
);
"""


def _join(v: Any) -> str:
    if v is None:
        return ""
    return " ".join("" if x is None else str(int(x)) for x in v)


def _split(s: Any) -> list[int] | None:
    if s is None or (isinstance(s, float) and pd.isna(s)) or str(s).strip() == "":
        return None
    out: list[int | None] = []
    for t in str(s).split():
        try:
            out.append(int(t))
        except ValueError:
            out.append(None)
    return out  # type: ignore[return-value]


def _sorted_join(v: Any) -> str:
    if not v or any(x is None for x in v):
        return _join(v)
    return _join(sorted(v))


def record_hash(key: str, date: Any, numbers: Any, bonus: Any) -> str:
    d = "" if date is None or pd.isna(date) else pd.Timestamp(date).strftime("%Y-%m-%d")
    blob = f"{key}|{d}|{_join(numbers)}|{_join(bonus)}".encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DrawStore:
    def __init__(self, db_path: str | Path, compare_sorted: bool = True):
        """compare_sorted: treat records as identical if they contain the same set of numbers
        (appropriate when draw order carries no meaning and sources differ in ordering)."""
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.compare_sorted = compare_sorted
        with self._conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.path))
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ------------------------------------------------------------------ audit
    def audit(self, event: str, conn: sqlite3.Connection | None = None, **payload: Any) -> None:
        row = (_now(), event, json.dumps(payload, default=str))
        if conn is not None:
            conn.execute("INSERT INTO audit_log(timestamp, event, payload) VALUES (?,?,?)", row)
        else:
            with self._conn() as c:
                c.execute("INSERT INTO audit_log(timestamp, event, payload) VALUES (?,?,?)", row)

    def audit_log(self, limit: int = 200) -> pd.DataFrame:
        with self._conn() as c:
            return pd.read_sql_query("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", c, params=(limit,))

    def register_snapshot(self, url: str | None, path: str | Path, content: bytes, note: str = "") -> None:
        with self._conn() as c:
            c.execute("INSERT INTO raw_snapshots(fetched_at, url, sha256, path, note) VALUES (?,?,?,?,?)",
                      (_now(), url, hashlib.sha256(content).hexdigest(), str(path), note))

    # ------------------------------------------------------------------ read
    def read_store(self) -> pd.DataFrame:
        with self._conn() as c:
            return pd.read_sql_query("SELECT * FROM draws ORDER BY draw_date, key", c)

    def count(self) -> int:
        with self._conn() as c:
            return int(c.execute("SELECT COUNT(*) FROM draws").fetchone()[0])

    def load_records(self) -> pd.DataFrame:
        df = self.read_store()
        if df.empty:
            return pd.DataFrame(columns=RAW_COLUMNS)
        return pd.DataFrame({
            "key": df["key"],
            "date": pd.to_datetime(df["draw_date"], errors="coerce").values,
            "numbers": [_split(s) for s in df["numbers"]],
            "bonus": [_split(s) for s in df["bonus"]],
            "source": df["source"],
            "raw_index": range(len(df)),
            "source_url": df["source_url"],
            "jackpot": df["jackpot"],
            "winners": df["winners"],
            "game": df["game"],
        }, columns=RAW_COLUMNS)

    def discrepancies(self, status: str | None = "open") -> pd.DataFrame:
        with self._conn() as c:
            if status:
                return pd.read_sql_query("SELECT * FROM discrepancies WHERE status=? ORDER BY id", c, params=(status,))
            return pd.read_sql_query("SELECT * FROM discrepancies ORDER BY id", c)

    def verify_integrity(self) -> dict[str, Any]:
        """Recompute hashes; mismatches indicate edits made outside the store API."""
        df = self.read_store()
        bad = [r.key for r in df.itertuples(index=False)
               if record_hash(r.key, r.draw_date or None, _split(r.numbers), _split(r.bonus)) != r.record_hash]
        return {"records": len(df), "hash_mismatches": bad, "ok": not bad}

    # ------------------------------------------------------------------ write
    def _same(self, stored_numbers: str, stored_bonus: str, numbers: Any, bonus: Any) -> bool:
        if self.compare_sorted:
            return _sorted_join(_split(stored_numbers)) == _sorted_join(numbers) and \
                (stored_bonus or "") == _join(bonus)
        return stored_numbers == _join(numbers) and (stored_bonus or "") == _join(bonus)

    def merge(self, records: pd.DataFrame, origin: str, official: bool = False) -> dict[str, int]:
        """Insert new records. Matching records from an official source are marked verified;
        conflicting ones open a discrepancy and leave the stored record untouched."""
        now = _now()
        added = dup = conflicts = verified = 0
        with self._conn() as c:
            existing = {r[0]: r for r in c.execute("SELECT key, numbers, bonus, verified_at FROM draws")}
            for r in records.itertuples(index=False):
                key = r.key
                rec_url = getattr(r, "source_url", None)
                if key in existing:
                    _, s_nums, s_bonus, s_ver = existing[key]
                    if self._same(s_nums, s_bonus, r.numbers, r.bonus):
                        dup += 1
                        if official and not s_ver:
                            c.execute("UPDATE draws SET verified_at=? WHERE key=?", (now, key))
                            verified += 1
                    else:
                        conflicts += 1
                        open_ = c.execute("SELECT 1 FROM discrepancies WHERE key=? AND incoming_numbers=? AND status='open'",
                                          (key, _join(r.numbers))).fetchone()
                        if not open_:
                            c.execute("INSERT INTO discrepancies(key, detected_at, stored_numbers, incoming_numbers,"
                                      " incoming_source, incoming_url) VALUES (?,?,?,?,?,?)",
                                      (key, now, s_nums, _join(r.numbers), r.source, rec_url))
                            self.audit("conflict", conn=c, key=key, origin=origin, stored=s_nums,
                                       incoming=_join(r.numbers), action="kept_existing_opened_discrepancy")
                    continue
                if r.numbers is None:
                    continue
                date_s = None if pd.isna(r.date) else pd.Timestamp(r.date).strftime("%Y-%m-%d")
                h = record_hash(key, r.date if not pd.isna(r.date) else None, r.numbers, r.bonus)
                c.execute("INSERT INTO draws(key, game, draw_date, numbers, numbers_sorted, bonus, jackpot, winners,"
                          " source, source_url, ingested_at, verified_at, record_hash) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (key, getattr(r, "game", None), date_s, _join(r.numbers), _sorted_join(r.numbers),
                           _join(r.bonus), getattr(r, "jackpot", None), getattr(r, "winners", None),
                           r.source, rec_url, now, now if official else None, h))
                existing[key] = (key, _join(r.numbers), _join(r.bonus), now if official else None)
                added += 1
            summary = {"incoming": len(records), "added": added, "duplicates": dup,
                       "conflicts": conflicts, "newly_verified": verified}
            self.audit("merge", conn=c, origin=origin, official=official, **summary)
        return summary

    def apply_correction(self, key: str, numbers: list[int], bonus: list[int] | None, reason: str,
                         author: str = "operator", source_url: str | None = None) -> None:
        """Explicit, audited correction of an existing observation."""
        with self._conn() as c:
            row = c.execute("SELECT numbers, bonus, draw_date, source FROM draws WHERE key=?", (key,)).fetchone()
            if row is None:
                raise KeyError(f"No record with key {key}")
            old_nums, old_bonus, date_s, src = row
            c.execute("UPDATE draws SET numbers=?, numbers_sorted=?, bonus=?, source=?, source_url=COALESCE(?, source_url),"
                      " record_hash=?, verified_at=? WHERE key=?",
                      (_join(numbers), _sorted_join(numbers), _join(bonus), f"{src}+correction", source_url,
                       record_hash(key, date_s, numbers, bonus), _now() if source_url else None, key))
            c.execute("UPDATE discrepancies SET status='resolved', resolution=? WHERE key=? AND status='open'",
                      (f"corrected: {reason}", key))
            self.audit("correction", conn=c, key=key, reason=reason, author=author, old_numbers=old_nums,
                       old_bonus=old_bonus, new_numbers=_join(numbers), new_bonus=_join(bonus), source_url=source_url)

    def resolve_discrepancy(self, disc_id: int, resolution: str) -> None:
        with self._conn() as c:
            c.execute("UPDATE discrepancies SET status='resolved', resolution=? WHERE id=?", (resolution, disc_id))
            self.audit("discrepancy_resolved", conn=c, id=disc_id, resolution=resolution)

    def export_csv(self, path: str | Path) -> None:
        self.read_store().to_csv(path, index=False)
