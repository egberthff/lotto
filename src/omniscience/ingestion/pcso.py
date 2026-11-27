"""Official PCSO results ingestion (website parser).

PCSO publishes results through an ASP.NET WebForms page
(``https://www.pcso.gov.ph/SearchLottoResult.aspx``), not a documented API.
The page renders a results table with the columns

    LOTTO GAME | COMBINATIONS | DRAW DATE | JACKPOT (PHP) | WINNERS

This module provides:

* ``parse_results_html`` - extracts the results table from a page (fetched live
  or saved from a browser), keeps only the configured game, and returns
  canonical raw records with the original source URL preserved.
* ``PCSOClient`` - performs the WebForms GET/POST search for a date range.
* Structure-change detection: if the expected form fields or the results table
  headers cannot be found, ``PCSOStructureError`` is raised with a diagnostic and
  the offending HTML is snapshotted - the parser never guesses.

Network note: the PCSO site sits behind a CDN that may refuse automated or
non-Philippine clients (HTTP 403). The client does not attempt to evade such
blocks; it reports the failure and the last verified dataset is preserved. Pages
saved manually from a browser can be imported with the same parser.
"""
from __future__ import annotations

import hashlib
import http.cookiejar
import logging
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .loaders import RAW_COLUMNS

log = logging.getLogger(__name__)

PCSO_SEARCH_URL = "https://www.pcso.gov.ph/SearchLottoResult.aspx"
DEFAULT_GAME_PATTERN = r"ultra\s*lotto\s*6\s*/\s*58"
REQUIRED_HEADERS = {
    "game": re.compile(r"lotto\s*game|game", re.I),
    "combination": re.compile(r"combination", re.I),
    "date": re.compile(r"draw\s*date|date", re.I),
}
OPTIONAL_HEADERS = {
    "jackpot": re.compile(r"jackpot|prize", re.I),
    "winners": re.compile(r"winner", re.I),
}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


class PCSOStructureError(RuntimeError):
    """The page no longer matches the structure the parser was built for."""


class PCSOAccessError(RuntimeError):
    """The PCSO site refused or failed the request."""


# ---------------------------------------------------------------------------
# Minimal, dependency-free HTML document model
# ---------------------------------------------------------------------------
@dataclass
class _Select:
    name: str
    options: list[tuple[str, str, bool]] = field(default_factory=list)  # (value, text, selected)


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self._table_stack: list[list[list[str]]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self.inputs: dict[str, dict[str, str]] = {}
        self.selects: list[_Select] = []
        self._select: _Select | None = None
        self._option: dict[str, Any] | None = None
        self.form_action: str | None = None
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "") for k, v in attrs}
        if tag == "table":
            self._table_stack.append([])
        elif tag == "tr" and self._table_stack:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")
        elif tag == "input" and a.get("name"):
            self.inputs[a["name"]] = a
        elif tag == "select" and a.get("name"):
            self._select = _Select(a["name"])
        elif tag == "option" and self._select is not None:
            self._option = {"value": a.get("value"), "selected": "selected" in a, "text": []}
        elif tag == "form" and self.form_action is None:
            self.form_action = a.get("action")
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None and self._table_stack:
            if self._row:
                self._table_stack[-1].append(self._row)
            self._row = None
        elif tag == "table" and self._table_stack:
            self.tables.append(self._table_stack.pop())
        elif tag == "option" and self._option is not None and self._select is not None:
            text = re.sub(r"\s+", " ", "".join(self._option["text"])).strip()
            value = self._option["value"] if self._option["value"] is not None else text
            self._select.options.append((value, text, self._option["selected"]))
            self._option = None
        elif tag == "select" and self._select is not None:
            if self._option is not None:  # unclosed <option>
                self.handle_endtag("option")
            self.selects.append(self._select)
            self._select = None
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)
        if self._option is not None:
            self._option["text"].append(data)
        if self._in_title:
            self.title += data


def parse_page(html: str) -> _PageParser:
    p = _PageParser()
    p.feed(html)
    p.close()
    return p


# ---------------------------------------------------------------------------
# Results-table extraction
# ---------------------------------------------------------------------------
def _map_headers(header: list[str]) -> dict[str, int] | None:
    mapping: dict[str, int] = {}
    for key, pat in REQUIRED_HEADERS.items():
        for j, h in enumerate(header):
            if j in mapping.values():
                continue
            if key == "date" and not re.search(r"date", h, re.I):
                continue
            if key == "game" and re.search(r"combination|date", h, re.I):
                continue
            if pat.search(h):
                mapping[key] = j
                break
    if set(mapping) != set(REQUIRED_HEADERS):
        return None
    for key, pat in OPTIONAL_HEADERS.items():
        for j, h in enumerate(header):
            if j not in mapping.values() and pat.search(h):
                mapping[key] = j
                break
    return mapping


def find_results_table(page: _PageParser) -> tuple[list[list[str]], dict[str, int]]:
    for table in page.tables:
        for hi, row in enumerate(table[:3]):
            m = _map_headers(row)
            if m:
                return table[hi + 1:], m
    raise PCSOStructureError(
        "results table not found: no table has headers matching LOTTO GAME / COMBINATIONS / DRAW DATE "
        f"(found {len(page.tables)} tables; page title={page.title.strip()!r})")


_COMBO_SPLIT = re.compile(r"[\s\-,/]+")


def _parse_combination(text: str) -> list[int | None]:
    out: list[int | None] = []
    for tok in _COMBO_SPLIT.split(text.strip()):
        if tok == "":
            continue
        out.append(int(tok) if tok.isdigit() else None)
    return out


def _parse_date(text: str) -> pd.Timestamp | None:
    text = text.strip()
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%B %d, %Y", "%b %d, %Y", "%d/%m/%Y"):
        try:
            return pd.Timestamp(datetime.strptime(text, fmt))
        except ValueError:
            continue
    ts = pd.to_datetime(text, errors="coerce")
    return None if pd.isna(ts) else pd.Timestamp(ts).normalize()


def parse_results_html(html: str, source_url: str, game_pattern: str = DEFAULT_GAME_PATTERN,
                       source: str = "pcso") -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse a PCSO results page. Returns (records, diagnostics)."""
    page = parse_page(html)
    rows, cols = find_results_table(page)
    game_re = re.compile(game_pattern, re.I)
    recs: list[dict[str, Any]] = []
    games_seen: dict[str, int] = {}
    malformed = 0
    width = max(cols.values()) + 1
    for row in rows:
        if len(row) < width:
            malformed += 1
            continue
        game = row[cols["game"]]
        games_seen[game] = games_seen.get(game, 0) + 1
        if not game_re.search(game):
            continue
        d = _parse_date(row[cols["date"]])
        nums = _parse_combination(row[cols["combination"]])
        recs.append({
            "key": d.strftime("%Y-%m-%d") if d is not None else f"unparsed:{row[cols['date']]}",
            "date": d if d is not None else pd.NaT,
            "numbers": nums,
            "bonus": None,
            "source": source,
            "raw_index": len(recs),
            "source_url": source_url,
            "jackpot": row[cols["jackpot"]] if "jackpot" in cols else None,
            "winners": row[cols["winners"]] if "winners" in cols else None,
            "game": game,
        })
    diag = {"rows_in_table": len(rows), "matched_rows": len(recs), "malformed_rows": malformed,
            "games_seen": games_seen, "column_map": cols}
    if rows and not recs and not any(game_re.search(g) for g in games_seen):
        diag["warning"] = f"no rows matched game pattern {game_pattern!r}"
    df = pd.DataFrame(recs, columns=RAW_COLUMNS)
    return df, diag


# ---------------------------------------------------------------------------
# Live client (ASP.NET WebForms search)
# ---------------------------------------------------------------------------
def _find_select(selects: list[_Select], pattern: str) -> _Select | None:
    pat = re.compile(pattern, re.I)
    for s in selects:
        if pat.search(s.name):
            return s
    return None


def _option_value(sel: _Select, wanted: str | int, by: str = "text") -> str | None:
    w = str(wanted).strip().lower()
    for value, text, _ in sel.options:
        if (text if by == "text" else value).strip().lower() == w:
            return value
    for value, text, _ in sel.options:
        if (text if by == "text" else value).strip().lower().lstrip("0") == w.lstrip("0"):
            return value
    return None


class PCSOClient:
    """Performs the PCSO date-range search through the WebForms postback."""

    FIELD_PATTERNS = {
        "start_month": r"start.*month", "start_day": r"start.*(day|date)", "start_year": r"start.*year",
        "end_month": r"end.*month", "end_day": r"end.*(day|date)", "end_year": r"end.*year",
        "game": r"(select)?game",
    }

    def __init__(self, url: str = PCSO_SEARCH_URL, timeout: float = 60.0,
                 game_pattern: str = DEFAULT_GAME_PATTERN, snapshot_dir: str | Path | None = None,
                 user_agent: str = "omniscience-data-client/1.0", opener=None):
        self.url = url
        self.timeout = timeout
        self.game_pattern = game_pattern
        self.snapshot_dir = Path(snapshot_dir) if snapshot_dir else None
        self.user_agent = user_agent
        self._opener = opener or urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.snapshots: list[tuple[str, Path, bytes]] = []

    def _request(self, data: dict[str, str] | None = None) -> str:
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        req = urllib.request.Request(self.url, data=body, headers={
            "User-Agent": self.user_agent, "Accept": "text/html,application/xhtml+xml"})
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                raw = resp.read()
                charset = resp.headers.get_content_charset() or "utf-8"
        except urllib.error.HTTPError as exc:
            raise PCSOAccessError(f"PCSO returned HTTP {exc.code} for {self.url}") from exc
        except Exception as exc:  # URLError, timeout, TLS
            raise PCSOAccessError(f"PCSO request failed: {exc!r}") from exc
        self._snapshot(raw, "post" if data else "get")
        return raw.decode(charset, errors="replace")

    def _snapshot(self, raw: bytes, tag: str) -> None:
        if not self.snapshot_dir:
            return
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        p = self.snapshot_dir / f"pcso_{tag}_{stamp}_{hashlib.sha256(raw).hexdigest()[:8]}.html"
        p.write_bytes(raw)
        self.snapshots.append((self.url, p, raw))

    def build_form(self, page: _PageParser, start: date, end: date) -> dict[str, str]:
        data = {name: a.get("value", "") for name, a in page.inputs.items()
                if a.get("type", "text").lower() == "hidden"}
        for req in ("__VIEWSTATE", "__EVENTVALIDATION"):
            if req not in data:
                raise PCSOStructureError(f"search form is missing hidden field {req}; page structure changed?")
        sels: dict[str, _Select] = {}
        for key, pat in self.FIELD_PATTERNS.items():
            s = _find_select(page.selects, pat)
            if s is None:
                raise PCSOStructureError(f"search form select for '{key}' (pattern {pat!r}) not found; "
                                         f"selects present: {[x.name for x in page.selects]}")
            sels[key] = s
        for prefix, d in (("start", start), ("end", end)):
            month = _option_value(sels[f"{prefix}_month"], MONTHS[d.month - 1]) or \
                _option_value(sels[f"{prefix}_month"], d.month, by="value")
            day = _option_value(sels[f"{prefix}_day"], d.day) or _option_value(sels[f"{prefix}_day"], d.day, by="value")
            year = _option_value(sels[f"{prefix}_year"], d.year) or _option_value(sels[f"{prefix}_year"], d.year, by="value")
            if None in (month, day, year):
                raise PCSOStructureError(f"cannot select {prefix} date {d} in the search form options")
            data[sels[f"{prefix}_month"].name] = month  # type: ignore[assignment]
            data[sels[f"{prefix}_day"].name] = day  # type: ignore[assignment]
            data[sels[f"{prefix}_year"].name] = year  # type: ignore[assignment]
        game_sel = sels["game"]
        game_re = re.compile(self.game_pattern, re.I)
        gv = next((v for v, t, _ in game_sel.options if game_re.search(t)), None)
        if gv is None:  # fall back to "all games" and filter rows afterwards
            gv = next((v for v, t, _ in game_sel.options if re.search(r"all", t, re.I)), game_sel.options[0][0])
        data[game_sel.name] = gv
        submit = next((n for n, a in page.inputs.items()
                       if a.get("type", "").lower() == "submit" and re.search(r"search", n + a.get("value", ""), re.I)),
                      None)
        if submit is None:
            raise PCSOStructureError("search submit button not found")
        data[submit] = page.inputs[submit].get("value", "Search")
        return data

    def search(self, start: date, end: date) -> tuple[pd.DataFrame, dict[str, Any]]:
        first = parse_page(self._request())
        form = self.build_form(first, start, end)
        html = self._request(form)
        source_url = f"{self.url}#start={start.isoformat()}&end={end.isoformat()}"
        return parse_results_html(html, source_url, self.game_pattern, source="pcso:official")


def chunked_ranges(start: date, end: date, years_per_chunk: int = 1) -> list[tuple[date, date]]:
    """Split a long archive request into smaller date windows (reduces page size / timeouts)."""
    from datetime import timedelta
    out = []
    cur = start
    while cur <= end:
        boundary = date(cur.year + years_per_chunk, 1, 1)   # chunks end on calendar-year boundaries
        stop = min(end, boundary - timedelta(days=1))
        out.append((cur, stop))
        cur = stop + timedelta(days=1)
    return out


def import_saved_html(path: str | Path, game_pattern: str = DEFAULT_GAME_PATTERN,
                      source_url: str | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse a PCSO results page saved from a browser."""
    path = Path(path)
    raw = path.read_bytes()
    html = raw.decode("utf-8", errors="replace")
    url = source_url or f"{PCSO_SEARCH_URL} (saved page {path.name}, sha256={hashlib.sha256(raw).hexdigest()[:12]})"
    return parse_results_html(html, url, game_pattern, source="pcso:saved_page")


def expected_draw_dates(start: date, end: date, weekdays: list[int]) -> np.ndarray:
    """Dates in [start, end] whose weekday (Mon=0) is a scheduled draw day."""
    rng = pd.date_range(start, end, freq="D")
    return rng[rng.day_of_week.isin(weekdays)].values
