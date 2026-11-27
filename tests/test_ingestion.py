import json
import sqlite3

import numpy as np
import pandas as pd
import pytest

from omniscience.config import GameConfig
from omniscience.ingestion import DrawStore, LiveSource, load_file, sync_live
from omniscience.preprocessing.validation import validate_records

GAME = GameConfig(name="Ultra Lotto 6/58", min_number=1, max_number=58, numbers_per_draw=6)


def _csv(tmp_path, rows):
    p = tmp_path / "draws.csv"
    pd.DataFrame(rows).to_csv(p, index=False)
    return p


def test_csv_combination_column(tmp_path):
    p = _csv(tmp_path, [{"draw_date": "11/25/2025", "combination": "08-15-23-34-45-56"},
                        {"draw_date": "11/23/2025", "combination": "01-02-03-04-05-58"}])
    recs = load_file(p, {"date_column": "draw_date", "numbers_column": "combination", "numbers_delimiter": "-"})
    assert recs.loc[0, "numbers"] == [8, 15, 23, 34, 45, 56]
    assert recs.loc[0, "key"] == "2025-11-25"
    assert recs.loc[0, "source_url"].startswith("file:")


def test_csv_autodetect_number_columns(tmp_path):
    p = _csv(tmp_path, [{"date": "2025-01-05", "n1": 1, "n2": 2, "n3": 3, "n4": 4, "n5": 5, "n6": 6}])
    recs = load_file(p)
    assert recs.loc[0, "numbers"] == [1, 2, 3, 4, 5, 6]


def test_excel_json_sqlite_loaders(tmp_path):
    df = pd.DataFrame({"date": ["2025-01-05", "2025-01-07"], "n1": [1, 7], "n2": [2, 8], "n3": [3, 9],
                       "n4": [4, 10], "n5": [5, 11], "n6": [6, 12]})
    xl = tmp_path / "d.xlsx"
    df.to_excel(xl, index=False)
    assert load_file(xl).loc[1, "numbers"] == [7, 8, 9, 10, 11, 12]
    js = tmp_path / "d.json"
    js.write_text(json.dumps({"results": [{"date": "2025-01-05", "nums": "1 2 3 4 5 6"}]}))
    r = load_file(js, {"records_path": "results", "numbers_column": "nums"})
    assert r.loc[0, "numbers"] == [1, 2, 3, 4, 5, 6]
    db = tmp_path / "d.sqlite"
    with sqlite3.connect(db) as c:
        df.to_sql("draws", c, index=False)
    assert load_file(db).loc[0, "numbers"] == [1, 2, 3, 4, 5, 6]


def test_game_filter(tmp_path):
    p = _csv(tmp_path, [{"game": "Ultra Lotto 6/58", "date": "2025-01-05", "combo": "1-2-3-4-5-6"},
                        {"game": "Grand Lotto 6/55", "date": "2025-01-05", "combo": "1-2-3-4-5-7"}])
    r = load_file(p, {"game_column": "game", "game_filter": r"ultra\s*lotto\s*6/58", "numbers_column": "combo",
                      "numbers_delimiter": "-", "date_column": "date"})
    assert len(r) == 1 and r.loc[0, "numbers"] == [1, 2, 3, 4, 5, 6]


def test_validation_rejects_bad_rows(tmp_path):
    rows = [
        {"date": "2025-01-05", "c": "1-2-3-4-5-6"},          # ok
        {"date": "2025-01-07", "c": "1-2-3-4-5-59"},         # out of range
        {"date": "2025-01-09", "c": "1-2-3-4-5-5"},          # repeated
        {"date": "2025-01-12", "c": "1-2-3-4-5"},            # wrong count
        {"date": "not a date", "c": "1-2-3-4-5-6"},          # bad date
        {"date": "2025-01-14", "c": "1-2-x-4-5-6"},          # unparseable
        {"date": "2025-01-05", "c": "6-5-4-3-2-1"},          # exact duplicate (same set)
        {"date": "2025-01-16", "c": "10-20-30-40-50-58"},    # ok
    ]
    recs = load_file(_csv(tmp_path, rows), {"date_column": "date", "numbers_column": "c", "numbers_delimiter": "-"})
    hist, rep = validate_records(recs, GAME)
    c = rep.counts()
    assert hist.T == 2
    for code in ("out_of_range", "repeated_number", "wrong_count", "missing_date", "unparseable_number",
                 "duplicate_record"):
        assert c.get(code, 0) >= 1, code
    assert list(hist.numbers[0]) == [1, 2, 3, 4, 5, 6]


def test_store_never_overwrites_and_opens_discrepancy(tmp_path):
    store = DrawStore(tmp_path / "s.sqlite")
    r1 = pd.DataFrame([{"key": "2025-01-05", "date": pd.Timestamp("2025-01-05"), "numbers": [1, 2, 3, 4, 5, 6],
                        "bonus": None, "source": "file", "raw_index": 0, "source_url": "file:a", "jackpot": None,
                        "winners": None, "game": "Ultra Lotto 6/58"}])
    assert store.merge(r1, "a")["added"] == 1
    assert store.merge(r1, "a")["duplicates"] == 1
    # same set in different order is a duplicate, and an official duplicate marks it verified
    r_off = r1.copy()
    r_off.at[0, "numbers"] = [6, 5, 4, 3, 2, 1]
    r_off.at[0, "source"] = "pcso:official"
    s = store.merge(r_off, "pcso", official=True)
    assert s["duplicates"] == 1 and s["newly_verified"] == 1
    # conflicting record: stored record kept, discrepancy opened
    r2 = r1.copy()
    r2.at[0, "numbers"] = [1, 2, 3, 4, 5, 7]
    r2.at[0, "source"] = "pcso:official"
    assert store.merge(r2, "pcso", official=True)["conflicts"] == 1
    assert store.read_store().loc[0, "numbers"] == "1 2 3 4 5 6"
    d = store.discrepancies()
    assert len(d) == 1 and d.loc[0, "incoming_numbers"] == "1 2 3 4 5 7"
    # explicit correction is applied and audited; integrity stays OK
    store.apply_correction("2025-01-05", [1, 2, 3, 4, 5, 7], None, reason="official record", source_url="https://x")
    assert store.read_store().loc[0, "numbers"] == "1 2 3 4 5 7"
    assert len(store.discrepancies()) == 0
    assert store.verify_integrity()["ok"]
    events = set(store.audit_log()["event"])
    assert {"merge", "conflict", "correction"} <= events


def test_store_detects_external_tampering(tmp_path):
    store = DrawStore(tmp_path / "s.sqlite")
    r1 = pd.DataFrame([{"key": "2025-01-05", "date": pd.Timestamp("2025-01-05"), "numbers": [1, 2, 3, 4, 5, 6],
                        "bonus": None, "source": "f", "raw_index": 0, "source_url": None, "jackpot": None,
                        "winners": None, "game": None}])
    store.merge(r1, "a")
    with sqlite3.connect(store.path) as c:
        c.execute("UPDATE draws SET numbers='1 2 3 4 5 9'")
    assert not store.verify_integrity()["ok"]


def test_live_sync_failure_preserves_dataset(tmp_path):
    store = DrawStore(tmp_path / "s.sqlite")

    def failing(url, timeout, headers):
        raise OSError("network down")

    src = LiveSource({"url": "https://example.invalid/x.json", "name": "t"}, fetcher=failing)
    res = sync_live(src, store, tmp_path / "live")
    assert not res.ok and "preserved" in res.message
    assert store.count() == 0
    assert "live_sync_failed" in set(store.audit_log()["event"])


def test_live_sync_json_success(tmp_path):
    store = DrawStore(tmp_path / "s.sqlite")
    payload = json.dumps([{"draw_date": "2025-01-05T00:00:00", "nums": "1 2 3 4 5 6"}]).encode()
    src = LiveSource({"url": "https://example.invalid/x.json", "name": "t", "date_field": "draw_date",
                      "numbers_field": "nums"}, fetcher=lambda u, t, h: payload)
    res = sync_live(src, store, tmp_path / "live")
    assert res.ok and res.added == 1
