"""Experiment tracking, logging, checkpoints and resource monitoring."""
from __future__ import annotations

import json
import logging
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import yaml

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None


def _jsonable(o: Any) -> Any:
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, (datetime, np.datetime64)):
        return str(o)
    return str(o)


def dump_json(obj: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=_jsonable), encoding="utf-8")
    tmp.replace(path)


class ResourceMonitor:
    def __init__(self, min_free_mem_gb: float = 1.0):
        self.t0 = time.time()
        self.samples: list[dict[str, Any]] = []
        self.min_free = min_free_mem_gb
        self.proc = psutil.Process(os.getpid()) if psutil else None
        if self.proc:
            self.proc.cpu_percent(None)

    def sample(self, stage: str) -> dict[str, Any]:
        s: dict[str, Any] = {"stage": stage, "elapsed_s": round(time.time() - self.t0, 2)}
        if psutil:
            vm = psutil.virtual_memory()
            s.update({"rss_mb": round(self.proc.memory_info().rss / 2**20, 1),
                      "cpu_percent_process": self.proc.cpu_percent(None),
                      "cpu_percent_system": psutil.cpu_percent(None),
                      "mem_available_gb": round(vm.available / 2**30, 2)})
            if vm.available / 2**30 < self.min_free:
                logging.getLogger(__name__).warning("low memory: %.2f GB available", vm.available / 2**30)
        self.samples.append(s)
        return s

    @staticmethod
    def system_info() -> dict[str, Any]:
        info = {"python": sys.version.split()[0], "platform": platform.platform(),
                "cpu_count": os.cpu_count()}
        if psutil:
            info["memory_total_gb"] = round(psutil.virtual_memory().total / 2**30, 1)
        return info


class Experiment:
    """One reproducible run: id, seed, config snapshot, logs, checkpoints, results."""

    def __init__(self, root: Path, settings, mode: dict[str, Any], seed: int, data_fp: str,
                 resume_id: str | None = None, extra: dict[str, Any] | None = None):
        self.root = Path(root)
        if resume_id:
            self.id = resume_id
            self.dir = self.root / resume_id
            if not self.dir.exists():
                raise FileNotFoundError(f"no experiment {resume_id} to resume")
        else:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            self.id = f"{stamp}-{mode['name']}-{settings.fingerprint()[:6]}-{data_fp[:6]}"
            self.dir = self.root / self.id
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "checkpoints").mkdir(exist_ok=True)
        self.seed = seed
        self.mode = mode
        self.monitor = ResourceMonitor()
        self.state_path = self.dir / "state.json"
        self.state: dict[str, Any] = json.loads(self.state_path.read_text()) if self.state_path.exists() else {
            "id": self.id, "completed_stages": [], "created_at": datetime.now(timezone.utc).isoformat()}
        if not resume_id:
            with open(self.dir / "config_snapshot.yaml", "w", encoding="utf-8") as fh:
                yaml.safe_dump({**settings.snapshot(), "mode": mode, "seed": seed, "data_fingerprint": data_fp},
                               fh, sort_keys=False)
        # record which process owns the run, so tools can tell "running" from "interrupted"
        pid_ct = None
        if psutil:
            try:
                pid_ct = psutil.Process(os.getpid()).create_time()
            except Exception:
                pid_ct = None
        self.state.update({"pid": os.getpid(), "pid_create_time": pid_ct, "mode": mode["name"], "seed": seed,
                           "data_fingerprint": data_fp,
                           "last_started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           **(extra or {})})
        if resume_id:
            self.state["resume_count"] = int(self.state.get("resume_count", 0)) + 1
        dump_json(self.state, self.state_path)
        self._attach_log()

    def _attach_log(self) -> None:
        self.log_path = self.dir / "run.log"
        root = logging.getLogger()
        for h in list(root.handlers):
            if isinstance(h, logging.FileHandler) and getattr(h, "_omni", False):
                root.removeHandler(h)
        fh = logging.FileHandler(self.log_path, encoding="utf-8")
        fh._omni = True  # type: ignore[attr-defined]
        fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        root.addHandler(fh)

    # checkpointing -----------------------------------------------------------
    def done(self, stage: str) -> bool:
        return stage in self.state["completed_stages"]

    def complete(self, stage: str, result: Any | None = None) -> None:
        if result is not None:
            dump_json(result, self.dir / "checkpoints" / f"{stage}.json")
        if stage not in self.state["completed_stages"]:
            self.state["completed_stages"].append(stage)
        self.state["resources"] = self.monitor.samples
        dump_json(self.state, self.state_path)

    def mark_failed(self, error: str) -> None:
        self.state["last_error"] = error
        dump_json(self.state, self.state_path)

    def load(self, stage: str) -> Any:
        return json.loads((self.dir / "checkpoints" / f"{stage}.json").read_text(encoding="utf-8"))

    def save_array(self, name: str, **arrays: np.ndarray) -> None:
        np.savez_compressed(self.dir / "checkpoints" / f"{name}.npz", **arrays)

    def load_array(self, name: str) -> dict[str, np.ndarray]:
        z = np.load(self.dir / "checkpoints" / f"{name}.npz", allow_pickle=False)
        return {k: z[k] for k in z.files}


def read_snapshot(exp_dir: Path) -> dict[str, Any]:
    with open(Path(exp_dir) / "config_snapshot.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def experiment_process_alive(state: dict[str, Any]) -> bool | None:
    """True/False if the owning process can be determined, None if unknown (legacy state)."""
    if not psutil or not state.get("pid"):
        return None
    try:
        p = psutil.Process(int(state["pid"]))
        ct = state.get("pid_create_time")
        if ct is not None and abs(p.create_time() - float(ct)) > 2:
            return False          # PID was reused by another process
        return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
    except (psutil.NoSuchProcess, psutil.AccessDenied, ValueError):
        return False


def setup_logging(level: str = "INFO", log_dir: Path | None = None) -> None:
    root = logging.getLogger()
    root.setLevel(level)
    if not any(isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler) for h in root.handlers):
        sh = logging.StreamHandler()
        sh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
        root.addHandler(sh)
    if log_dir:
        log_dir.mkdir(parents=True, exist_ok=True)
        if not any(isinstance(h, logging.FileHandler) and getattr(h, "_global", False) for h in root.handlers):
            fh = logging.FileHandler(log_dir / "omniscience.log", encoding="utf-8")
            fh._global = True  # type: ignore[attr-defined]
            fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
            root.addHandler(fh)
