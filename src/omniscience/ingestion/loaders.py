"""File and database loaders.

Every loader returns a *raw record frame* with the canonical columns

    key, date, numbers (list[int]), bonus (list[int] | None), source, raw_index

Loaders never repair data: malformed values are passed through (as NaN /
unparseable entries) so the validation layer can report them.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

RAW_COLUMNS = ["key", "date", "numbers", "bonus", "source", "raw_index", "source_url", "jackpot", "winners", "game"]
_NUMBER_COL_RE = re.compile(r"^(n|num|number|ball|b)[ _-]?(\d+)$", re.IGNORECASE)


class IngestionError(RuntimeError):
    pass


def _parse_number_list(value: Any, delimiter: str | None) -> list[int] | None:
    """Parse '1 2 3', '1,2,3', '[1, 2, 3]' or a list into ints. None if missing."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    if isinstance(value, (list, tuple, np.ndarray)):
        items = list(value)
    else:
        s = str(value).strip().strip("[]()")
        if not s:
            return None
        if delimiter and delimiter.strip():
            items = s.split(delimiter)
        else:
            items = re.split(r"[\s,;|\-]+", s) if delimiter is None else s.split()
    out = []
    for it in items:
        it = str(it).strip()
        if it == "":
            continue
        try:
            f = float(it)
        except ValueError:
            return [None]  # marks an unparseable entry for the validator
        out.append(int(f) if f.is_integer() else None)
    return out


def _detect_number_columns(columns: list[str]) -> list[str]:
    found = []
    for c in columns:
        m = _NUMBER_COL_RE.match(str(c))
        if m and not str(c).lower().startswith("bonus"):
            found.append((int(m.group(2)), c))
    return [c for _, c in sorted(found)]


def frame_to_records(df: pd.DataFrame, spec: dict[str, Any], source: str) -> pd.DataFrame:
    """Map an arbitrary tabular frame to canonical raw records using a column spec."""
    if spec.get("game_column") and spec.get("game_filter") and spec["game_column"] in df.columns:
        pat = re.compile(spec["game_filter"], re.IGNORECASE)
        df = df[df[spec["game_column"]].astype(str).str.contains(pat)].reset_index(drop=True)
    date_col = spec.get("date_column")
    if date_col is None:
        cands = [c for c in df.columns if "date" in str(c).lower()]
        if not cands:
            raise IngestionError(f"{source}: no date column found; set 'date_column'")
        date_col = cands[0]
    if date_col not in df.columns:
        raise IngestionError(f"{source}: date column '{date_col}' not present")

    delim = spec.get("numbers_delimiter")
    if spec.get("numbers_column"):
        col = spec["numbers_column"]
        if col not in df.columns:
            raise IngestionError(f"{source}: numbers column '{col}' not present")
        numbers = [_parse_number_list(v, delim) for v in df[col]]
    else:
        cols = spec.get("number_columns") or _detect_number_columns(list(df.columns))
        if not cols:
            raise IngestionError(f"{source}: cannot locate number columns; set 'numbers_column' or 'number_columns'")
        numbers = []
        for _, row in df[cols].iterrows():
            vals = []
            for v in row.tolist():
                if v is None or (isinstance(v, float) and np.isnan(v)):
                    vals.append(None)
                else:
                    try:
                        f = float(v)
                        vals.append(int(f) if f.is_integer() else None)
                    except (TypeError, ValueError):
                        vals.append(None)
            numbers.append(vals)

    bonus: list[Any] = [None] * len(df)
    if spec.get("bonus_column") and spec["bonus_column"] in df.columns:
        bonus = [_parse_number_list(v, delim) for v in df[spec["bonus_column"]]]
    elif spec.get("bonus_columns"):
        bonus = [_parse_number_list(list(r), None) for r in df[spec["bonus_columns"]].itertuples(index=False)]

    dates = pd.to_datetime(df[date_col], format=spec.get("date_format"), errors="coerce", utc=False)
    if getattr(dates.dt, "tz", None) is not None:
        dates = dates.dt.tz_localize(None)
    dates = dates.dt.normalize() if spec.get("normalize_dates", True) else dates

    key_col = spec.get("draw_id_column")
    if key_col and key_col in df.columns:
        keys = df[key_col].astype(str).tolist()
    else:
        keys = [d.strftime("%Y-%m-%d") if not pd.isna(d) else f"row{i}" for i, d in enumerate(dates)]

    def _opt(col_key: str) -> list[Any]:
        col = spec.get(col_key)
        if col and col in df.columns:
            return [None if (v is None or (isinstance(v, float) and np.isnan(v))) else str(v) for v in df[col]]
        return [None] * len(df)

    src_url = _opt("source_url_column")
    if all(u is None for u in src_url) and spec.get("source_url"):
        src_url = [spec["source_url"]] * len(df)
    return pd.DataFrame({
        "key": keys,
        "date": dates.values,
        "numbers": numbers,
        "bonus": bonus,
        "source": source,
        "raw_index": np.arange(len(df)),
        "source_url": src_url,
        "jackpot": _opt("jackpot_column"),
        "winners": _opt("winners_column"),
        "game": _opt("game_column"),
    }, columns=RAW_COLUMNS)


def load_csv(path: Path, spec: dict[str, Any]) -> pd.DataFrame:
    spec.setdefault("source_url", path.resolve().as_uri())
    df = pd.read_csv(path, dtype=str, sep=spec.get("separator", ","), encoding=spec.get("encoding", "utf-8"))
    return frame_to_records(df, spec, source=spec.get("source", f"csv:{path.name}"))


def load_excel(path: Path, spec: dict[str, Any]) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=spec.get("sheet", 0), dtype=str)
    return frame_to_records(df, spec, source=spec.get("source", f"excel:{path.name}"))


def load_json(path: Path, spec: dict[str, Any]) -> pd.DataFrame:
    with open(path, "r", encoding=spec.get("encoding", "utf-8")) as fh:
        data = json.load(fh)
    return json_to_records(data, spec, source=spec.get("source", f"json:{path.name}"))


def json_to_records(data: Any, spec: dict[str, Any], source: str) -> pd.DataFrame:
    path = spec.get("records_path")
    if path:
        for part in str(path).split("."):
            data = data[part]
    if not isinstance(data, list):
        raise IngestionError(f"{source}: expected a list of records (use 'records_path')")
    df = pd.DataFrame(data)
    return frame_to_records(df, spec, source)


def load_sqlite(path: Path, spec: dict[str, Any]) -> pd.DataFrame:
    query = spec.get("query") or f"SELECT * FROM {spec.get('table', 'draws')}"
    with sqlite3.connect(str(path)) as conn:
        df = pd.read_sql_query(query, conn)
    df = df.astype(str).replace({"None": None, "nan": None})
    return frame_to_records(df, spec, source=spec.get("source", f"sqlite:{path.name}"))


_LOADERS = {"csv": load_csv, "excel": load_excel, "xlsx": load_excel, "xls": load_excel,
            "json": load_json, "sqlite": load_sqlite, "db": load_sqlite}


def load_file(path: str | Path, spec: dict[str, Any] | None = None) -> pd.DataFrame:
    spec = dict(spec or {})
    path = Path(path)
    if not path.exists():
        raise IngestionError(f"File not found: {path}")
    fmt = (spec.get("format") or path.suffix.lstrip(".")).lower()
    if fmt not in _LOADERS:
        raise IngestionError(f"Unsupported format '{fmt}' for {path}")
    return _LOADERS[fmt](path, spec)
