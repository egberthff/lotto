"""Local web dashboard and control centre for OMNISCIENCE.

    python -m omniscience ui [--port 8658] [--no-browser]
    python -m omniscience ui --export dashboard.html [--id EXPERIMENT]
    (or double-click "Start OMNISCIENCE Dashboard.bat")

Standard library only, bound to 127.0.0.1. Read endpoints serve the files the
pipeline writes and the SQLite store. Action endpoints (POST) start whitelisted
background jobs or perform audited store operations; they require

* a per-session token that is embedded in the page served by this process, and
* a Host header naming this server (blocks DNS-rebinding attacks),

so other websites open in the browser cannot trigger actions.

Read:    GET /api/experiments  /api/results?id=  /api/draws?limit=  /api/status  /api/config
         GET /api/jobs  /api/job-log?id=  /api/runs  /api/validate  /api/discrepancies  /api/task
         GET /api/export?id=   (offline HTML download)
Actions: POST /api/jobs/start {kind, ...}  /api/jobs/stop {id}  /api/runs/stop {id}
         POST /api/discrepancies/accept {id}  /api/discrepancies/dismiss {id, note}
         POST /api/correct {key, numbers, reason}  /api/import?kind=...  /api/shutdown
"""
from __future__ import annotations

import json
import logging
import os
import re
import secrets
import socket
import subprocess
import threading
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from ..config import Settings
from ..experiment import _jsonable
from ..ingestion.schedule import DrawSchedule
from ..reporting.reports import verdicts
from .jobs import JobError, JobManager

log = logging.getLogger(__name__)
STATIC = Path(__file__).resolve().parent / "static"
TASK_NAME = "OMNISCIENCE-UltraLotto-Monitor"
UI_VERSION = "2.2"   # bump when the server API changes; an older running server is replaced on launch
MAX_UPLOAD = 25 * 2**20
MAX_RESTORE = 2 * 2**30
SAFE_NAME = re.compile(r"[^0-9A-Za-z._-]+")


class DashboardData:
    """Reads pipeline outputs; caches parsed results by file modification time."""

    def __init__(self, settings: Settings):
        self.s = settings
        paths = settings.section("paths")
        self.reports = settings.resolve(paths.get("reports", "reports"))
        self.jobs = JobManager(settings)
        self._cache: dict[str, tuple[float, dict]] = {}
        self._lock = threading.Lock()
        self._store_lock = threading.Lock()

    def _load(self, path: Path) -> dict:
        mtime = path.stat().st_mtime
        key = str(path)
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[0] == mtime:
                return hit[1]
        data = json.loads(path.read_text(encoding="utf-8"))
        with self._lock:
            self._cache[key] = (mtime, data)
        return data

    def store(self):
        from ..pipeline import open_store
        return open_store(self.s)

    # ------------------------------------------------------------------ read
    def experiments(self) -> list[dict[str, Any]]:
        out = []
        if not self.reports.exists():
            return out
        for f in self.reports.glob("*/results.json"):
            try:
                r = self._load(f)
                m = r["meta"]
                v = verdicts(r)
                out.append({"id": m["experiment_id"], "mode": m["mode"], "dataset_label": m["dataset_label"],
                            "cutoff": m["dataset_cutoff"], "generated_at": m["generated_at"],
                            "n_draws": r["data"].get("n_draws"), "has_signal": v["has_signal"]})
            except Exception as exc:  # a partially written or foreign file must not break the list
                log.warning("skipping %s: %s", f, exc)
        out.sort(key=lambda e: e["generated_at"], reverse=True)
        return out

    def results(self, exp_id: str | None) -> dict[str, Any]:
        exps = self.experiments()
        if not exps:
            raise FileNotFoundError("no completed experiments yet - start an analysis in the Control tab")
        if not exp_id:
            official = [e for e in exps if e["dataset_label"] == "official"]
            exp_id = (official or exps)[0]["id"]
        f = self.reports / exp_id / "results.json"
        if not f.exists() or f.resolve().parent.parent != self.reports.resolve():
            raise FileNotFoundError(f"unknown experiment {exp_id}")
        r = dict(self._load(f))
        r["tuning"] = {n: {k: v for k, v in t.items() if k != "trials"} for n, t in r.get("tuning", {}).items()}
        r["verdict"] = verdicts(r)
        r["report_files"] = sorted(p.name for p in (self.reports / exp_id).glob("REPORT_*.md"))
        return r

    def draws(self, limit: int = 20) -> list[dict[str, Any]]:
        try:
            df = self.store().read_store()
        except Exception as exc:
            log.warning("store unavailable: %s", exc)
            return []
        df = df.sort_values("draw_date").tail(max(1, min(limit, 500))).iloc[::-1]
        return [{"date": r.draw_date, "numbers": [int(x) for x in str(r.numbers).split()],
                 "jackpot": r.jackpot, "winners": r.winners, "verified": bool(r.verified_at),
                 "source_url": r.source_url} for r in df.itertuples(index=False)]

    def status(self) -> dict[str, Any]:
        out: dict[str, Any] = {"game": self.s.game.name, "now": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        try:
            store = self.store()
            df = store.read_store()
            out.update({"draws": int(len(df)), "last_draw": df["draw_date"].max() if len(df) else None,
                        "verified": int(df["verified_at"].notna().sum()) if len(df) else 0,
                        "open_discrepancies": int(len(store.discrepancies("open")))})
        except Exception as exc:
            out["store_error"] = str(exc)
        out["next_draw"] = DrawSchedule.from_config(self.s.section("schedule")).next_draw().isoformat()
        out["store_empty"] = not out.get("draws")
        out["has_results"] = bool(self.experiments())
        out["unfinished_experiments"] = [e for e in self.jobs.experiments() if e["status"] != "finished"][:10]
        return out

    def config(self) -> dict[str, Any]:
        modes = {}
        for name, m in self.s.models.get("modes", {}).items():
            modes[name] = {"models": m.get("models", []), "mc_simulations": m.get("mc_simulations"),
                           "refit_every": m.get("refit_every"), "tuning": bool(m.get("tuning")),
                           "null_trials": m.get("null_trials", 0), "permutation_trials": m.get("permutation_trials", 0)}
        return {"modes": modes, "default_mode": self.s.section("execution").get("mode", "standard"),
                "default_seed": self.s.seed, "cpu_count": os.cpu_count() or 1,
                "default_n_jobs": int(self.s.section("execution").get("n_jobs", 1)),
                "archive_start": self.s.section("official_source").get("archive_start"),
                "game": self.s.game.name, "task_name": TASK_NAME, "ui_version": UI_VERSION}

    def validate(self) -> dict[str, Any]:
        from ..pipeline import load_history
        _, info = load_history(self.s)
        v = info.pop("validation", {})
        info["issue_counts"] = v.get("issue_counts", {})
        info["errors"] = [i for i in v.get("issues", []) if i["severity"] == "error"][:100]
        info["warnings"] = [i for i in v.get("issues", []) if i["severity"] == "warning"][:100]
        info["total_records"] = v.get("total_records")
        info["valid_records"] = v.get("valid_records")
        return info

    def discrepancies(self, include_resolved: bool = False) -> list[dict]:
        df = self.store().discrepancies(None if include_resolved else "open")
        return json.loads(df.to_json(orient="records")) if len(df) else []

    def task_status(self) -> dict[str, Any]:
        if os.name != "nt":
            return {"supported": False}
        try:
            r = subprocess.run(["schtasks", "/Query", "/TN", TASK_NAME, "/FO", "LIST", "/V"], capture_output=True,
                               text=True, timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception as exc:
            return {"supported": True, "registered": False, "error": str(exc)}
        if r.returncode != 0:
            return {"supported": True, "registered": False}
        fields = {}
        for line in r.stdout.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                fields[k.strip()] = v.strip()
        keep = ("Status", "Next Run Time", "Last Run Time", "Last Result", "Schedule Type", "Days", "Start Time")
        return {"supported": True, "registered": True, **{k: fields.get(k) for k in keep if k in fields}}

    # ------------------------------------------------------------------ actions on the store
    def accept_discrepancy(self, disc_id: int) -> dict:
        with self._store_lock:
            store = self.store()
            d = store.discrepancies("open")
            row = d[d["id"] == disc_id]
            if row.empty:
                raise JobError("no open discrepancy with that id")
            r = row.iloc[0]
            if not str(r["incoming_source"]).startswith("pcso"):
                raise JobError("only discrepancies reported by the official PCSO source can be accepted automatically")
            nums = [int(x) for x in str(r["incoming_numbers"]).split()]
            store.apply_correction(r["key"], nums, None, reason="accepted official PCSO record (dashboard)",
                                   author="dashboard", source_url=r["incoming_url"])
            return {"corrected": r["key"], "numbers": nums}

    def dismiss_discrepancy(self, disc_id: int, note: str) -> dict:
        note = (note or "").strip()[:500] or "dismissed in dashboard"
        with self._store_lock:
            store = self.store()
            if store.discrepancies("open").query("id == @disc_id").empty:
                raise JobError("no open discrepancy with that id")
            store.resolve_discrepancy(int(disc_id), f"dismissed: {note}")
        return {"dismissed": disc_id}

    def correct(self, key: str, numbers: Any, reason: str) -> dict:
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(key or "")):
            raise JobError("key must be a draw date YYYY-MM-DD")
        if isinstance(numbers, str):
            numbers = re.split(r"[\s,;\-]+", numbers.strip())
        try:
            nums = [int(x) for x in numbers if str(x).strip()]
        except ValueError:
            raise JobError("numbers must be integers")
        g = self.s.game
        if len(nums) != g.numbers_per_draw or len(set(nums)) != len(nums) or \
                any(n < g.min_number or n > g.max_number for n in nums):
            raise JobError(f"need {g.numbers_per_draw} distinct numbers between {g.min_number} and {g.max_number}")
        reason = (reason or "").strip()
        if len(reason) < 5:
            raise JobError("please give a reason (at least 5 characters); it is written to the audit log")
        with self._store_lock:
            try:
                self.store().apply_correction(key, nums, None, reason=reason[:500], author="dashboard")
            except KeyError:
                raise JobError(f"no stored draw for {key}")
        return {"corrected": key, "numbers": nums}

    def import_upload(self, kind: str, filename: str, body: bytes, q: dict[str, list[str]]) -> dict:
        from ..ingestion import import_saved_html, load_file
        from ..preprocessing.validation import validate_records
        if not body:
            raise JobError("empty upload")
        name = SAFE_NAME.sub("_", Path(filename or "upload").name)[-120:] or "upload"
        dest_dir = self.s.resolve("data") / "imports"
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{name}"
        dest.write_bytes(body)
        with self._store_lock:
            store = self.store()
            if kind == "pcso_html":
                pattern = self.s.section("official_source").get("game_pattern", r"ultra\s*lotto\s*6\s*/\s*58")
                recs, diag = import_saved_html(dest, pattern)
                store.register_snapshot(f"upload:{name}", dest, body, note="PCSO page uploaded in dashboard")
                official = True
                summary_extra = {"rows_in_table": diag["rows_in_table"], "matched_rows": diag["matched_rows"],
                                 "warning": diag.get("warning")}
            elif kind == "file":
                spec = {k: (q.get(k) or [None])[0] for k in ("date_column", "numbers_column", "numbers_delimiter",
                                                              "game_column", "game_filter", "format")}
                spec = {k: v for k, v in spec.items() if v}
                recs = load_file(dest, spec)
                official = False
                summary_extra = {}
            else:
                raise JobError("kind must be pcso_html or file")
            _, rep = validate_records(recs, self.s.game)
            summary = store.merge(recs, origin=f"dashboard_upload:{name}", official=official)
        return {"file": str(dest), **summary, **summary_extra, "validation": rep.counts()}


def _make_handler(data: DashboardData, token: str, port_ref: list[int], shutdown_cb):
    class Handler(BaseHTTPRequestHandler):
        server_version = "OmniscienceUI/2.0"

        def log_message(self, fmt, *args):
            log.debug("ui %s - %s", self.address_string(), fmt % args)

        def _send(self, code: int, body: bytes, ctype: str, extra_headers: dict | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj: Any, code: int = 200) -> None:
            self._send(code, json.dumps(obj, default=_jsonable).encode("utf-8"), "application/json; charset=utf-8")

        def _host_ok(self) -> bool:
            host = (self.headers.get("Host") or "").lower()
            return host in (f"127.0.0.1:{port_ref[0]}", f"localhost:{port_ref[0]}")

        def _page(self) -> bytes:
            html = (STATIC / "index.html").read_text(encoding="utf-8")
            return html.replace("<!--TOKEN-->", f'<meta name="omni-token" content="{token}">').encode("utf-8")

        def do_GET(self):  # noqa: N802
            if not self._host_ok():
                return self._json({"error": "forbidden host"}, 403)
            url = urlparse(self.path)
            q = parse_qs(url.query)
            one = lambda k, d=None: (q.get(k) or [d])[0]
            try:
                p = url.path
                if p in ("/", "/index.html"):
                    self._send(200, self._page(), "text/html; charset=utf-8")
                elif p == "/api/experiments":
                    self._json(data.experiments())
                elif p == "/api/results":
                    self._json(data.results(one("id")))
                elif p == "/api/draws":
                    self._json(data.draws(int(one("limit", "20"))))
                elif p == "/api/status":
                    self._json(data.status())
                elif p == "/api/config":
                    self._json(data.config())
                elif p == "/api/jobs":
                    self._json(data.jobs.list(int(one("limit", "30"))))
                elif p == "/api/job-log":
                    self._json({"id": one("id"), "log": data.jobs.log_tail(one("id", "")), "job": data.jobs.get(one("id", ""))})
                elif p == "/api/runs":
                    self._json(data.jobs.experiments())
                elif p == "/api/validate":
                    self._json(data.validate())
                elif p == "/api/discrepancies":
                    self._json(data.discrepancies(one("all") == "1"))
                elif p == "/api/task":
                    self._json(data.task_status())
                elif p == "/api/backup":
                    import tempfile
                    from ..portability import create_backup
                    with tempfile.TemporaryDirectory() as tmp:
                        name = f"omniscience_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
                        create_backup(data.s, Path(tmp) / name, include_experiments=one("experiments", "1") == "1")
                        blob = (Path(tmp) / name).read_bytes()
                    self._send(200, blob, "application/zip", {"Content-Disposition": f'attachment; filename="{name}"'})
                elif p == "/api/export":
                    html = export_html(data, one("id"))
                    self._send(200, html.encode("utf-8"), "text/html; charset=utf-8",
                               {"Content-Disposition": 'attachment; filename="omniscience_dashboard.html"'})
                else:
                    self._json({"error": "not found"}, 404)
            except FileNotFoundError as exc:
                self._json({"error": str(exc)}, 404)
            except JobError as exc:
                self._json({"error": str(exc)}, 400)
            except Exception as exc:
                log.exception("ui error")
                self._json({"error": repr(exc)}, 500)

        def do_POST(self):  # noqa: N802
            if not self._host_ok():
                return self._json({"error": "forbidden host"}, 403)
            if not secrets.compare_digest(self.headers.get("X-Omni-Token", ""), token):
                return self._json({"error": "missing or invalid session token; reload the page"}, 403)
            url = urlparse(self.path)
            q = parse_qs(url.query)
            length = int(self.headers.get("Content-Length") or 0)
            if url.path == "/api/restore":
                return self._restore(length, (q.get("config") or ["0"])[0] == "1")
            if length > MAX_UPLOAD:
                return self._json({"error": "upload too large (25 MB max)"}, 413)
            raw = self.rfile.read(length) if length else b""
            try:
                p = url.path
                if p == "/api/import":
                    kind = (q.get("kind") or [""])[0]
                    return self._json(data.import_upload(kind, self.headers.get("X-Filename", "upload"), raw, q))
                body = json.loads(raw or b"{}")
                if not isinstance(body, dict):
                    raise JobError("expected a JSON object")
                if p == "/api/jobs/start":
                    self._json(data.jobs.start(str(body.get("kind")), body))
                elif p == "/api/jobs/stop":
                    self._json(data.jobs.stop(str(body.get("id", ""))))
                elif p == "/api/runs/stop":
                    self._json(data.jobs.stop_experiment(str(body.get("id", ""))))
                elif p == "/api/discrepancies/accept":
                    self._json(data.accept_discrepancy(int(body.get("id"))))
                elif p == "/api/discrepancies/dismiss":
                    self._json(data.dismiss_discrepancy(int(body.get("id")), str(body.get("note", ""))))
                elif p == "/api/correct":
                    self._json(data.correct(body.get("key"), body.get("numbers"), str(body.get("reason", ""))))
                elif p == "/api/shutdown":
                    self._json({"stopping": True})
                    threading.Timer(0.3, shutdown_cb).start()
                else:
                    self._json({"error": "not found"}, 404)
            except (JobError, ValueError, TypeError) as exc:
                self._json({"error": str(exc)}, 400)
            except FileNotFoundError as exc:
                self._json({"error": str(exc)}, 404)
            except Exception as exc:
                log.exception("ui action error")
                self._json({"error": repr(exc)}, 500)

        def _restore(self, length: int, with_config: bool):
            import tempfile
            from ..portability import restore_backup
            if not 0 < length <= MAX_RESTORE:
                return self._json({"error": "backup file missing or too large"}, 413)
            busy = [e for e in data.jobs.experiments() if e["status"] == "running"] + data.jobs.running(
                {"run", "resume", "synthetic", "first_run", "sync", "fetch", "reconcile"})
            if busy:
                self.rfile.read(length)
                return self._json({"error": "stop running analyses and jobs before restoring a backup"}, 409)
            fd, tmp = tempfile.mkstemp(suffix=".zip")
            try:
                with os.fdopen(fd, "wb") as fh:
                    left = length
                    while left > 0:
                        chunk = self.rfile.read(min(left, 2**20))
                        if not chunk:
                            break
                        fh.write(chunk)
                        left -= len(chunk)
                with data._store_lock:
                    result = restore_backup(data.s, tmp, restore_config=with_config)
                data._cache.clear()
                self._json(result)
            except (ValueError, OSError) as exc:
                self._json({"error": f"restore failed: {exc}"}, 400)
            finally:
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    return Handler


def _running_version(port: int) -> str | None:
    """UI version of an OMNISCIENCE dashboard already on the port ('' = older build), None if none."""
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/config", headers={"Host": f"127.0.0.1:{port}"})
        with urllib.request.urlopen(req, timeout=2) as r:
            data = json.loads(r.read())
            return str(data.get("ui_version", "")) if "modes" in data else None
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            return None
    except Exception:
        return None
    try:  # first dashboard build had no /api/config but did serve /api/experiments
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/experiments", timeout=2) as r:
            return "" if isinstance(json.loads(r.read()), list) else None
    except Exception:
        return None


def _stop_old_dashboard(port: int) -> bool:
    """Terminate an outdated OMNISCIENCE dashboard process listening on the port (never other programs)."""
    try:
        import psutil
    except ImportError:
        return False
    stopped = False
    for p in psutil.process_iter(["pid", "cmdline"]):
        cmd = p.info.get("cmdline") or []
        if "omniscience" not in cmd or "ui" not in cmd:
            continue
        try:
            listening = any(c.status == psutil.CONN_LISTEN and c.laddr and c.laddr.port == port
                            for c in p.net_connections(kind="inet"))
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            continue
        if listening:
            for q in p.children(recursive=True) + [p]:
                try:
                    q.kill()
                except psutil.NoSuchProcess:
                    pass
            stopped = True
    if stopped:
        import time
        time.sleep(1.0)
    return stopped


class _ExclusiveServer(ThreadingHTTPServer):
    """On Windows SO_REUSEADDR lets several processes bind the same port at once (requests then go to an
    arbitrary, possibly outdated, server). Bind exclusively instead so a second launch is detected."""
    allow_reuse_address = os.name != "nt"
    daemon_threads = True

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def make_server(settings: Settings, port: int = 8658) -> tuple[ThreadingHTTPServer, str]:
    data = DashboardData(settings)
    token = secrets.token_urlsafe(24)
    port_ref = [port]
    holder: dict[str, ThreadingHTTPServer] = {}
    handler = _make_handler(data, token, port_ref, lambda: holder["s"].shutdown())
    httpd = _ExclusiveServer(("127.0.0.1", port), handler)
    port_ref[0] = httpd.server_address[1]
    holder["s"] = httpd
    return httpd, token


def serve(settings: Settings, port: int = 8658, open_browser: bool = True) -> None:
    url = f"http://127.0.0.1:{port}/"
    try:
        httpd, _ = make_server(settings, port)
    except OSError:
        ver = _running_version(port)
        if ver == UI_VERSION:
            print(f"OMNISCIENCE dashboard is already running at {url}")
            if open_browser:
                webbrowser.open(url)
            return
        if ver is not None and _stop_old_dashboard(port):
            _stop_old_dashboard(port)   # stacked legacy listeners (pre-2.1 builds could share the port)
            print(f"Replaced an older dashboard (version {ver or 'pre-2.1'}) on port {port}")
            httpd, _ = make_server(settings, port)
        else:
            raise
    print(f"OMNISCIENCE dashboard running at {url}  (close this window or use 'Stop dashboard' to quit)")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


def export_html(data: DashboardData, exp_id: str | None = None) -> str:
    payload = {"experiments": data.experiments(), "results": data.results(exp_id), "draws": data.draws(20),
               "status": data.status()}
    blob = json.dumps(payload, default=_jsonable).replace("</", "<\\/")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    return html.replace("<!--EMBED-->", f'<script id="embedded-data" type="application/json">{blob}</script>')


def export_static(settings: Settings, out: Path, exp_id: str | None = None) -> Path:
    """Write a single self-contained HTML file with one experiment's data embedded (works offline)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(export_html(DashboardData(settings), exp_id), encoding="utf-8")
    return out
