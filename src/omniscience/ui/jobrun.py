"""Runs one whitelisted CLI command as a background job and records its outcome.

    python -m omniscience.ui.jobrun <job-json-path> -- <omniscience CLI arguments>

stdout/stderr go to the job's log file; the job JSON is updated with the PID at
start and the exit code at the end. If the process is killed, the JSON keeps
status "running" with a dead PID, which the job manager reports as stopped or
interrupted.
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _update(path: Path, **fields) -> None:
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data.update(fields)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(path)


def main() -> int:
    job_path = Path(sys.argv[1])
    args = sys.argv[sys.argv.index("--") + 1:]
    job = json.loads(job_path.read_text(encoding="utf-8"))
    log = open(job["log"], "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log
    try:
        import psutil
        ct = psutil.Process(os.getpid()).create_time()
    except Exception:
        ct = None
    _update(job_path, status="running", pid=os.getpid(), pid_create_time=ct, started_at=_now())
    print(f"[job {job['id']}] omniscience {' '.join(args)}", flush=True)
    code = 1
    try:
        from omniscience.main import main as cli_main
        code = int(cli_main(args) or 0)
    except SystemExit as exc:
        code = int(exc.code or 0) if isinstance(exc.code, int) else 1
    except BaseException:
        traceback.print_exc()
        code = 1
    finally:
        _update(job_path, status="succeeded" if code == 0 else "failed", returncode=code, finished_at=_now())
        log.flush()
    return code


if __name__ == "__main__":
    sys.exit(main())
