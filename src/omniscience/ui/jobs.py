"""Background job manager for the dashboard.

Only whitelisted actions with validated arguments can be started; nothing from
the browser is ever passed to a shell. Jobs run as detached processes, so they
survive closing the dashboard, and their state lives in ``logs/jobs/*.json``.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None

from ..config import Settings
from ..experiment import experiment_process_alive, read_snapshot

ID_RE = re.compile(r"^[0-9A-Za-z_.-]{1,120}$")
DATA_KINDS = {"sync", "fetch", "reconcile", "first_run"}       # jobs that write to the draw store
RUN_KINDS = {"run", "resume", "synthetic", "first_run"}


class JobError(ValueError):
    """Invalid request (reported to the user as a 400)."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _alive(pid: int | None, create_time: float | None) -> bool:
    if not pid or not psutil:
        return False
    try:
        p = psutil.Process(int(pid))
        if create_time is not None and abs(p.create_time() - float(create_time)) > 2:
            return False
        return p.is_running() and p.status() != psutil.STATUS_ZOMBIE
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        return False


def _kill_tree(pid: int) -> None:
    if not psutil:
        raise JobError("psutil is required to stop processes")
    try:
        parent = psutil.Process(int(pid))
    except psutil.NoSuchProcess:
        return
    procs = parent.children(recursive=True) + [parent]
    for p in procs:
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass
    psutil.wait_procs(procs, timeout=10)


class JobManager:
    def __init__(self, settings: Settings):
        self.s = settings
        self.root = settings.resolve(".")
        self.dir = settings.resolve(settings.section("paths").get("logs", "logs")) / "jobs"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.exp_dir = settings.resolve(settings.section("paths").get("experiments", "experiments"))
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ listing
    def _read(self, path: Path) -> dict[str, Any] | None:
        try:
            job = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if job.get("status") in ("queued", "running") and not _alive(job.get("pid"), job.get("pid_create_time")):
            started = job.get("pid") is not None
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(job["created_at"])).total_seconds()
            if started or age > 60:   # a queued job that never started within a minute is dead too
                job["status"] = "stopped" if job.get("stop_requested") else "interrupted"
        return job

    def list(self, limit: int = 30) -> list[dict[str, Any]]:
        jobs = [j for j in (self._read(p) for p in self.dir.glob("*.json")) if j]
        jobs.sort(key=lambda j: j.get("created_at", ""), reverse=True)
        for j in jobs[:limit]:
            if j["kind"] in RUN_KINDS and not j.get("experiment_id"):
                j["experiment_id"] = self._experiment_from_log(j)
        return jobs[:limit]

    def get(self, job_id: str) -> dict[str, Any]:
        if not ID_RE.match(job_id or ""):
            raise JobError("bad job id")
        p = self.dir / f"{job_id}.json"
        job = self._read(p) if p.exists() else None
        if not job:
            raise FileNotFoundError(f"unknown job {job_id}")
        return job

    def log_tail(self, job_id: str, max_bytes: int = 60_000) -> str:
        job = self.get(job_id)
        p = Path(job["log"])
        if not p.exists():
            return ""
        size = p.stat().st_size
        with open(p, "rb") as fh:
            fh.seek(max(0, size - max_bytes))
            return fh.read().decode("utf-8", errors="replace")

    @staticmethod
    def _experiment_from_log(job: dict) -> str | None:
        try:
            with open(job["log"], encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    m = re.search(r"experiment (\S+) \| mode=", line)
                    if m:
                        return m.group(1)
        except OSError:
            pass
        return None

    def running(self, kinds: set[str]) -> list[dict]:
        return [j for j in self.list(200) if j["kind"] in kinds and j["status"] in ("queued", "running")]

    # ------------------------------------------------------------------ experiments
    def _legacy_owner(self, state: dict) -> int | None:
        """Find the process of a run started before PIDs were recorded (match on start time and mode)."""
        if not psutil or not state.get("created_at"):
            return None
        created = datetime.fromisoformat(state["created_at"]).timestamp()
        for p in psutil.process_iter(["pid", "cmdline", "create_time"]):
            cmd = p.info.get("cmdline") or []
            if "omniscience" in cmd and "run" in cmd and abs((p.info.get("create_time") or 0) - created) < 120:
                return p.info["pid"]
        return None

    def experiments(self) -> list[dict[str, Any]]:
        out = []
        if not self.exp_dir.exists():
            return out
        for st in self.exp_dir.glob("*/state.json"):
            try:
                state = json.loads(st.read_text(encoding="utf-8"))
            except Exception:
                continue
            exp_id = state.get("id", st.parent.name)
            finished = "finished" in state.get("completed_stages", [])
            alive = experiment_process_alive(state)
            pid = state.get("pid")
            if alive is None and not finished:
                pid = self._legacy_owner(state)
                alive = pid is not None
            try:
                snap = read_snapshot(st.parent)
                mode = state.get("mode") or snap.get("mode", {}).get("name")
                seed = state.get("seed", snap.get("seed"))
            except Exception:
                mode, seed = state.get("mode"), state.get("seed")
            reports_dir = self.s.resolve(self.s.section("paths").get("reports", "reports")) / exp_id
            label = state.get("dataset_label")
            if label is None and (reports_dir / "results.json").exists():
                try:
                    label = json.loads((reports_dir / "results.json").read_text(encoding="utf-8"))["meta"]["dataset_label"]
                except Exception:
                    label = None
            if finished:
                status = "finished"
            elif alive:
                status = "running"
            else:
                status = "interrupted"
            resumable = status == "interrupted" and (label in (None, "official"))
            out.append({"id": exp_id, "status": status, "mode": mode, "seed": seed, "dataset_label": label,
                        "created_at": state.get("created_at"), "completed_stages": state.get("completed_stages", []),
                        "last_update": datetime.fromtimestamp(st.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
                        "pid": pid if status == "running" else None, "resumable": resumable,
                        "resume_count": state.get("resume_count", 0), "n_draws": state.get("n_draws"),
                        "has_results": (reports_dir / "results.json").exists()})
        out.sort(key=lambda e: e.get("created_at") or "", reverse=True)
        return out

    def stop_experiment(self, exp_id: str) -> dict:
        if not ID_RE.match(exp_id or ""):
            raise JobError("bad experiment id")
        for e in self.experiments():
            if e["id"] == exp_id:
                if e["status"] != "running" or not e["pid"]:
                    raise JobError("that experiment is not running")
                for j in self.running(RUN_KINDS):
                    if j.get("experiment_id") == exp_id:
                        self._mark(j["id"], stop_requested=True)
                _kill_tree(e["pid"])
                return {"stopped": exp_id}
        raise FileNotFoundError(f"unknown experiment {exp_id}")

    # ------------------------------------------------------------------ starting jobs
    def _mark(self, job_id: str, **fields) -> None:
        p = self.dir / f"{job_id}.json"
        data = json.loads(p.read_text(encoding="utf-8"))
        data.update(fields)
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _spawn(self, kind: str, label: str, args: list[str], extra: dict | None = None) -> dict:
        with self._lock:
            if kind in DATA_KINDS and self.running(DATA_KINDS):
                raise JobError("another data update is already running; wait for it to finish")
            job_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + kind + "-" + uuid.uuid4().hex[:6]
            job = {"id": job_id, "kind": kind, "label": label, "args": args, "status": "queued",
                   "created_at": _now(), "log": str(self.dir / f"{job_id}.log"), **(extra or {})}
            path = self.dir / f"{job_id}.json"
            path.write_text(json.dumps(job, indent=2), encoding="utf-8")
            Path(job["log"]).touch()
            flags = 0
            if os.name == "nt":
                flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
            cmd = [sys.executable, "-m", "omniscience.ui.jobrun", str(path), "--"]
            if self.s.path:
                cmd += ["--config", str(self.s.path)]
            cmd += args
            env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
            subprocess.Popen(cmd, cwd=str(self.root), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=flags, close_fds=True, env=env,
                             start_new_session=(os.name != "nt"))
            return job

    def start(self, kind: str, params: dict[str, Any]) -> dict:
        modes = set(self.s.models.get("modes", {}))
        cpu = os.cpu_count() or 1

        def _int(name, lo, hi, default=None):
            v = params.get(name, default)
            if v in (None, ""):
                return None
            try:
                v = int(v)
            except (TypeError, ValueError):
                raise JobError(f"{name} must be an integer")
            if not lo <= v <= hi:
                raise JobError(f"{name} must be between {lo} and {hi}")
            return v

        def _date(name):
            v = params.get(name)
            if v in (None, ""):
                return None
            try:
                return date.fromisoformat(str(v)).isoformat()
            except ValueError:
                raise JobError(f"{name} must be a date (YYYY-MM-DD)")

        if kind in ("run", "synthetic"):
            mode = params.get("mode")
            if mode not in modes:
                raise JobError(f"mode must be one of {sorted(modes)}")
            busy = self.running(RUN_KINDS) or [e for e in self.experiments() if e["status"] == "running"]
            if busy and not params.get("allow_parallel"):
                raise JobError("an analysis is already running; tick 'run alongside' to start another anyway")
            args = ["run" if kind == "run" else "run-synthetic", "--mode", mode]
            seed = _int("seed", 0, 2**31 - 1)
            jobs_n = _int("n_jobs", 1, cpu)
            if seed is not None:
                args += ["--seed", str(seed)]
            if jobs_n:
                args += ["--n-jobs", str(jobs_n)]
            label = f"{mode} analysis"
            if kind == "synthetic":
                syn = params.get("synthetic_kind", "uniform")
                if syn not in ("uniform", "biased", "carryover"):
                    raise JobError("synthetic kind must be uniform, biased or carryover")
                draws = _int("draws", 300, 20000, 1500)
                args += ["--kind", syn, "--draws", str(draws)]
                strength = params.get("strength")
                if syn != "uniform" and strength not in (None, ""):
                    try:
                        st = float(strength)
                    except ValueError:
                        raise JobError("strength must be a number")
                    if not 0 < st <= 2:
                        raise JobError("strength must be in (0, 2]")
                    args += ["--strength", str(st)]
                label = f"{mode} analysis on SYNTHETIC {syn} data"
            return self._spawn(kind, label, args)
        if kind == "resume":
            exp_id = params.get("experiment_id", "")
            if not ID_RE.match(exp_id):
                raise JobError("bad experiment id")
            match = [e for e in self.experiments() if e["id"] == exp_id]
            if not match:
                raise JobError(f"unknown experiment {exp_id}")
            if not match[0]["resumable"]:
                raise JobError(f"experiment is {match[0]['status']} and cannot be resumed")
            args = ["run", "--resume", exp_id]
            jobs_n = _int("n_jobs", 1, cpu)
            if jobs_n:
                args += ["--n-jobs", str(jobs_n)]
            return self._spawn(kind, f"resume {exp_id}", args, {"experiment_id": exp_id})
        if kind == "first_run":
            if self.running(RUN_KINDS | DATA_KINDS):
                raise JobError("another job is running; wait for it to finish")
            jobs_n = _int("n_jobs", 1, cpu)
            args = ["first-run", "--mode", "standard"] + (["--n-jobs", str(jobs_n)] if jobs_n else [])
            return self._spawn(kind, "get started: download official archive + first analysis", args)
        if kind == "sync":
            days = _int("days", 1, 3650, 14)
            return self._spawn(kind, f"check for new results (last {days} days)", ["sync", "--days", str(days)])
        if kind == "fetch":
            a, b = _date("start"), _date("end")
            args = ["fetch-pcso"] + (["--start", a] if a else []) + (["--end", b] if b else [])
            return self._spawn(kind, f"download official archive {a or 'start'} → {b or 'today'}", args)
        if kind == "reconcile":
            a, b = _date("start"), _date("end")
            args = ["reconcile"] + (["--start", a] if a else []) + (["--end", b] if b else [])
            if params.get("apply"):
                args.append("--apply")
            return self._spawn(kind, "reconcile with official PCSO records" + (" (apply)" if params.get("apply") else ""), args)
        raise JobError(f"unknown action {kind}")

    def stop(self, job_id: str) -> dict:
        job = self.get(job_id)
        if job["status"] not in ("queued", "running"):
            raise JobError(f"job is already {job['status']}")
        self._mark(job_id, stop_requested=True)
        if job.get("pid"):
            _kill_tree(job["pid"])
        return {"stopped": job_id}
