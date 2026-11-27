"""Backup / restore round trip (moving to a new PC) and archive safety."""
import copy
import zipfile

import pandas as pd
import pytest

from omniscience.config import settings_from_dicts
from omniscience.pipeline import open_store
from omniscience.portability import create_backup, inspect_backup, restore_backup


def _records(n=5):
    rows = []
    for i in range(n):
        d = pd.Timestamp("2026-01-04") + pd.Timedelta(days=7 * i)
        rows.append({"key": d.strftime("%Y-%m-%d"), "date": d, "numbers": [1 + i, 10 + i, 20 + i, 30 + i, 40 + i, 50 + i],
                     "bonus": None, "source": "pcso:official", "raw_index": i, "source_url": "https://www.pcso.gov.ph/x",
                     "jackpot": "49,500,000.00", "winners": "0", "game": "Ultra Lotto 6/58"})
    return pd.DataFrame(rows)


def _settings_in(base_dicts, root, monkeypatch=None):
    s, m = copy.deepcopy(base_dicts[0]), base_dicts[1]
    s["data"]["database"] = str(root / "data" / "processed" / "omniscience.sqlite")
    s["paths"] = {k: str(root / k) for k in ("experiments", "checkpoints", "models", "reports", "predictions", "logs")}
    st = settings_from_dicts(s, m)
    import pathlib
    # relative locations (data/live, config, backups/) live under this simulated PC's folder
    st.resolve = lambda rel, _r=root: pathlib.Path(rel) if pathlib.Path(rel).is_absolute() else _r / rel
    return st


def test_backup_restore_round_trip(base_dicts, tmp_path, monkeypatch):
    old_pc, new_pc = tmp_path / "old", tmp_path / "new"
    old = _settings_in(base_dicts, old_pc)
    store = open_store(old)
    store.merge(_records(), "pcso", official=True)
    store.apply_correction("2026-01-04", [2, 11, 21, 31, 41, 51], None, reason="test correction")
    (old_pc / "reports" / "exp1").mkdir(parents=True)
    (old_pc / "reports" / "exp1" / "results.json").write_text("{}")
    (old_pc / "models").mkdir(parents=True, exist_ok=True)
    (old_pc / "models" / "registry.json").write_text('{"champion": null, "history": []}')
    zpath = tmp_path / "backup.zip"
    m = create_backup(old, zpath)
    assert m["draws"] == 5 and inspect_backup(zpath)["format"] == 1
    with zipfile.ZipFile(zpath) as z:
        names = z.namelist()
    assert not any(n.startswith(("checkpoints/", "logs/", ".venv/")) for n in names)

    new = _settings_in(base_dicts, new_pc)
    (new_pc / "models").mkdir(parents=True)
    (new_pc / "models" / "registry.json").write_text("NEW PC FILE")
    r = restore_backup(new, zpath)
    assert r["restored_files"] >= 3 and r["previous_files_preserved"] == 1
    restored = open_store(new)
    assert restored.count() == 5
    assert restored.read_store().set_index("key").loc["2026-01-04", "numbers"] == "2 11 21 31 41 51"
    assert "correction" in set(restored.audit_log()["event"])          # audit history travels with the data
    assert restored.verify_integrity()["ok"]
    assert (new_pc / "reports" / "exp1" / "results.json").exists()
    preserved = list((new_pc / "backups").rglob("registry.json"))
    assert preserved and preserved[0].read_text() == "NEW PC FILE"     # nothing is lost on restore


def test_restore_rejects_unsafe_members(base_dicts, tmp_path):
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as z:
        z.writestr("omniscience_backup.json", '{"format": 1, "database": "data/processed/omniscience.sqlite", "draws": 0, '
                                              '"created_at": "x", "software_version": "x"}')
        z.writestr("../evil.txt", "x")
        z.writestr("src/omniscience/main.py", "x")          # code is never restored
        z.writestr("reports/ok.md", "fine")
    s = _settings_in(base_dicts, tmp_path / "pc")
    r = restore_backup(s, bad)
    assert r["skipped_files"] == 2
    assert not (tmp_path / "evil.txt").exists()


def test_not_a_backup(tmp_path):
    p = tmp_path / "x.zip"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("hello.txt", "x")
    with pytest.raises(ValueError):
        inspect_backup(p)
