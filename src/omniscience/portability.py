"""Moving OMNISCIENCE between PCs: backup, restore and first-run bootstrap.

A backup is one zip file containing everything that cannot be regenerated:

* the SQLite draw store (copied with SQLite's online backup API, so it is consistent
  even while the dashboard is open) - draws, verification stamps, audit log,
  discrepancies, raw-page registry
* raw PCSO page snapshots and imported files (data/live, data/imports, data/historical)
* the model registry (models/), reports/ and predictions/
* configuration (restored only on request)
* optionally experiments/ (needed to resume interrupted runs on the new PC)

Regenerable caches (checkpoints/, logs/, .venv) are never included. Restoring
never deletes anything: every file it would overwrite is first moved to
backups/pre-restore-<timestamp>/.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from . import __version__
from .config import Settings

FORMAT = 1
DATA_DIRS = ["data/live", "data/imports", "data/historical"]


DB_NAME = "data/processed/omniscience.sqlite"


def _locations(settings: Settings, include_experiments: bool = True, include_config: bool = True) -> dict[str, Path]:
    """Logical archive prefix -> directory on this PC (honours configured paths)."""
    p = settings.section("paths")
    locs = {d: settings.resolve(d) for d in DATA_DIRS}
    for k in ("models", "reports", "predictions"):
        locs[k] = settings.resolve(p.get(k, k))
    if include_experiments:
        locs["experiments"] = settings.resolve(p.get("experiments", "experiments"))
    if include_config:
        locs["config"] = settings.resolve("config")
    return locs


def _db_path(settings: Settings) -> Path:
    return settings.resolve(settings.section("data").get("database", DB_NAME))


def create_backup(settings: Settings, out: str | Path, include_experiments: bool = True) -> dict[str, Any]:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    db = _db_path(settings)
    files: list[str] = []
    draws = 0
    tmp = tempfile.mkdtemp()
    try:
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            if db.exists():
                snap = Path(tmp) / "db.sqlite"
                src, dst = sqlite3.connect(str(db)), sqlite3.connect(str(snap))
                try:
                    src.backup(dst)          # consistent copy even while the database is in use
                    try:
                        draws = int(dst.execute("SELECT COUNT(*) FROM draws").fetchone()[0])
                    except sqlite3.Error:
                        draws = 0
                finally:
                    src.close()
                    dst.close()
                z.write(snap, DB_NAME)
                files.append(DB_NAME)
            out_resolved = out.resolve()
            for prefix, base in _locations(settings, include_experiments).items():
                if not base.is_dir():
                    continue
                for f in base.rglob("*"):
                    if f.is_file() and not f.name.endswith((".tmp", ".pyc")) and f.resolve() != out_resolved:
                        arc = f"{prefix}/{f.relative_to(base).as_posix()}"
                        z.write(f, arc)
                        files.append(arc)
            manifest = {"format": FORMAT, "software_version": __version__,
                        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "game": settings.game.name, "draws": draws, "database": DB_NAME,
                        "includes_experiments": include_experiments, "files": len(files)}
            z.writestr("omniscience_backup.json", json.dumps(manifest, indent=2))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {**manifest, "path": str(out), "size_bytes": out.stat().st_size}


def _safe_name(name: str) -> bool:
    p = PurePosixPath(name)
    return not (p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name)


def inspect_backup(path: str | Path) -> dict[str, Any]:
    with zipfile.ZipFile(path) as z:
        try:
            manifest = json.loads(z.read("omniscience_backup.json"))
        except KeyError:
            raise ValueError("not an OMNISCIENCE backup (manifest missing)")
    if manifest.get("format") != FORMAT:
        raise ValueError(f"unsupported backup format {manifest.get('format')}")
    return manifest


def restore_backup(settings: Settings, path: str | Path, restore_config: bool = False) -> dict[str, Any]:
    manifest = inspect_backup(path)
    locs = _locations(settings, include_experiments=True, include_config=restore_config)
    db_target = _db_path(settings)
    root = settings.resolve(".")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    keep = root / "backups" / f"pre-restore-{stamp}"
    restored = skipped = preserved = 0
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            name = info.filename
            if info.is_dir() or name == "omniscience_backup.json":
                continue
            target = None
            if _safe_name(name):
                if name == manifest.get("database", DB_NAME):
                    target = db_target
                else:
                    for prefix in sorted(locs, key=len, reverse=True):   # longest prefix first (data/live before data)
                        if name.startswith(prefix + "/"):
                            target = locs[prefix] / name[len(prefix) + 1:]
                            break
            if target is None:
                skipped += 1
                continue
            if target.exists():
                dest = keep / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(target), str(dest))
                preserved += 1
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)
            restored += 1
    return {"restored_files": restored, "skipped_files": skipped, "previous_files_preserved": preserved,
            "preserved_in": str(keep) if preserved else None, "backup": manifest}


def store_is_empty(settings: Settings) -> bool:
    from .pipeline import open_store
    return open_store(settings).count() == 0
