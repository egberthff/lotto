"""OMNISCIENCE command-line interface.

    python -m omniscience <command> [options]

Run ``python -m omniscience -h`` for the command list.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .config import load_settings
from .data_model import DrawHistory
from .experiment import setup_logging
from .ingestion import (DrawStore, LiveSource, PCSOAccessError, PCSOClient, PCSOStructureError, chunked_ranges,
                        import_saved_html, load_file, sync_live)
from .ingestion.schedule import DrawSchedule
from .pipeline import load_history, open_store, run_pipeline
from .preprocessing.validation import validate_records
from .reporting.reports import verdicts, write_reports
from .simulation.generators import biased_draws, carryover_draws, synthetic_frame, uniform_draws

log = logging.getLogger("omniscience.cli")


def _settings(args):
    return load_settings(args.config) if args.config else load_settings()


def _pcso_client(settings) -> PCSOClient:
    oc = settings.section("official_source")
    return PCSOClient(url=oc.get("url", "https://www.pcso.gov.ph/SearchLottoResult.aspx"),
                      timeout=float(oc.get("timeout_seconds", 60)), game_pattern=oc.get("game_pattern", r"ultra\s*lotto\s*6\s*/\s*58"),
                      snapshot_dir=settings.resolve(oc.get("snapshot_dir", "data/live")),
                      user_agent=oc.get("user_agent", "omniscience-data-client/1.0"))


def _register_snapshots(store: DrawStore, client: PCSOClient) -> None:
    for url, path, raw in client.snapshots:
        store.register_snapshot(url, path, raw, note="pcso")
    client.snapshots.clear()


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, default=str))


# ---------------------------------------------------------------------------
def cmd_ingest(args):
    s = _settings(args)
    store = open_store(s)
    specs = s.section("data").get("historical_files") or []
    if args.file:
        specs = [{"path": args.file, "format": args.format, "date_column": args.date_column,
                  "numbers_column": args.numbers_column, "numbers_delimiter": args.delimiter,
                  "game_column": args.game_column, "game_filter": args.game_filter}]
        specs = [{k: v for k, v in sp.items() if v is not None} for sp in specs]
    if not specs:
        print("No historical files configured (data.historical_files) and no --file given.")
        return 1
    for sp in specs:
        path = s.resolve(sp["path"])
        try:
            recs = load_file(path, sp)
        except Exception as exc:
            print(f"FAILED {path}: {exc}")
            continue
        _, rep = validate_records(recs, s.game)
        summary = store.merge(recs, origin=f"file:{path.name}", official=bool(sp.get("official", False)))
        print(f"{path.name}: {summary} | validation issues: {rep.counts()}")
    return 0


def cmd_import_pcso_html(args):
    s = _settings(args)
    store = open_store(s)
    pattern = s.section("official_source").get("game_pattern", r"ultra\s*lotto\s*6\s*/\s*58")
    rc = 0
    for f in args.files:
        try:
            recs, diag = import_saved_html(f, pattern, source_url=args.source_url)
        except PCSOStructureError as exc:
            print(f"STRUCTURE ERROR in {f}: {exc}")
            rc = 2
            continue
        raw = Path(f).read_bytes()
        store.register_snapshot(args.source_url or f"saved:{Path(f).name}", Path(f).resolve(), raw, note="saved PCSO page")
        _, rep = validate_records(recs, s.game)
        summary = store.merge(recs, origin=f"pcso_saved:{Path(f).name}", official=True)
        print(f"{Path(f).name}: matched {diag['matched_rows']} of {diag['rows_in_table']} rows; {summary}; "
              f"validation: {rep.counts()}")
        if diag.get("warning"):
            print("  WARNING:", diag["warning"], "games seen:", list(diag["games_seen"])[:10])
    return rc


def _fetch_official(s, start: date, end: date):
    client = _pcso_client(s)
    store = open_store(s)
    frames, diags = [], []
    years = int(s.section("official_source").get("years_per_request", 1))
    for a, b in chunked_ranges(start, end, years):
        try:
            recs, diag = client.search(a, b)
        finally:
            _register_snapshots(store, client)
        frames.append(recs)
        diags.append({"range": [str(a), str(b)], **{k: v for k, v in diag.items() if k != "games_seen"}})
        time.sleep(float(s.section("official_source").get("delay_seconds", 3)))
    recs = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    return store, recs, diags


def cmd_fetch_pcso(args):
    s = _settings(args)
    oc = s.section("official_source")
    start = date.fromisoformat(args.start or oc.get("archive_start", "2015-01-01"))
    end = date.fromisoformat(args.end) if args.end else date.today()
    try:
        store, recs, diags = _fetch_official(s, start, end)
    except PCSOAccessError as exc:
        open_store(s).audit("official_fetch_failed", error=str(exc))
        print(f"OFFICIAL SOURCE UNAVAILABLE: {exc}\nThe last verified dataset is unchanged. "
              "Alternative: save the PCSO results page from a browser and run 'import-pcso-html'.")
        return 3
    except PCSOStructureError as exc:
        open_store(s).audit("official_structure_error", error=str(exc))
        print(f"PCSO PAGE STRUCTURE CHANGED: {exc}\nSnapshots saved under data/live for diagnosis; dataset unchanged.")
        return 2
    summary = store.merge(recs, origin="pcso:official", official=True)
    print(json.dumps({"chunks": diags, "merge": summary}, indent=2, default=str))
    return 0


def cmd_sync(args):
    """Check for newly published results (official PCSO first, optional configured live API second)."""
    s = _settings(args)
    store = open_store(s)
    before = store.count()
    end = date.today()
    start = end - timedelta(days=int(args.days))
    status = {"official": None, "live_api": None}
    try:
        _, recs, _ = _fetch_official(s, start, end)
        status["official"] = store.merge(recs, origin="pcso:official", official=True)
    except (PCSOAccessError, PCSOStructureError) as exc:
        store.audit("official_sync_failed", error=str(exc))
        status["official"] = f"FAILED: {exc}"
    live = s.section("live")
    if live.get("enabled") and live.get("source"):
        res = sync_live(LiveSource(live["source"], timeout=float(live.get("timeout_seconds", 30))), store,
                        s.resolve(live.get("snapshot_dir", "data/live")))
        status["live_api"] = res.__dict__
    status["new_records"] = store.count() - before
    _print(status)
    return 0 if status["new_records"] >= 0 else 1


def cmd_reconcile(args):
    s = _settings(args)
    store = open_store(s)
    hist, _ = load_history(s, store)
    start = date.fromisoformat(args.start) if args.start else (pd.Timestamp(hist.dates[0]).date() if hist.T else date(2015, 1, 1))
    end = date.fromisoformat(args.end) if args.end else date.today()
    try:
        _, recs, _ = _fetch_official(s, start, end)
    except (PCSOAccessError, PCSOStructureError) as exc:
        print(f"Reconciliation impossible: {exc}")
        return 3
    summary = store.merge(recs, origin="pcso:reconcile", official=True)
    disc = store.discrepancies("open")
    print(json.dumps({"merge": summary, "open_discrepancies": len(disc)}, indent=2))
    if len(disc):
        print(disc.to_string(index=False))
        if args.apply:
            for row in disc.itertuples(index=False):
                if not str(row.incoming_source).startswith("pcso"):
                    continue
                nums = [int(x) for x in str(row.incoming_numbers).split()]
                store.apply_correction(row.key, nums, None, reason="reconciled against official PCSO record",
                                       author="reconcile --apply", source_url=row.incoming_url)
                print(f"corrected {row.key} -> {nums}")
    return 0


def cmd_discrepancies(args):
    s = _settings(args)
    d = open_store(s).discrepancies(None if args.all else "open")
    print(d.to_string(index=False) if len(d) else "No discrepancies.")
    return 0


def cmd_correct(args):
    s = _settings(args)
    nums = [int(x) for x in args.numbers.replace("-", " ").replace(",", " ").split()]
    open_store(s).apply_correction(args.key, nums, None, reason=args.reason, author=args.author,
                                   source_url=args.source_url)
    print(f"corrected {args.key} -> {nums} (logged)")
    return 0


def cmd_validate(args):
    s = _settings(args)
    hist, info = load_history(s)
    out = {k: v for k, v in info.items() if k != "validation"}
    out["validation_counts"] = info["validation"]["issue_counts"]
    out["errors"] = [i for i in info["validation"]["issues"] if i["severity"] == "error"][:50]
    _print(out)
    return 0


def cmd_status(args):
    s = _settings(args)
    store = open_store(s)
    hist, info = load_history(s, store)
    sched = DrawSchedule.from_config(s.section("schedule"))
    from .optimization.promotion import ModelRegistry
    reg = ModelRegistry(s.resolve(s.section("paths").get("models", "models")))
    champ = reg.champion
    _print({"game": s.game.name, "draws": hist.T, "last_draw": info.get("last_date"),
            "verified_records": info.get("verified_records"), "open_discrepancies": info.get("open_discrepancies"),
            "next_scheduled_draw": sched.next_draw().isoformat(), "next_check": sched.next_check().isoformat(),
            "champion": None if not champ else {"version": champ["version"], "beats_uniform": champ.get("beats_uniform")}})
    return 0


def _run_and_report(s, args, history=None, info=None, label="official"):
    res = run_pipeline(s, args.mode, args.seed, getattr(args, "resume", None), args.n_jobs, history, info, label)
    files = write_reports(res, s.resolve(s.section("paths").get("reports", "reports")),
                          s.resolve(s.section("paths").get("predictions", "predictions")))
    v = verdicts(res)
    print("\n=== OMNISCIENCE RESULT ===")
    print("Data:      ", v["data"])
    print("Prediction:", v["prediction"])
    top = res["prediction"]["numbers"][:6]
    print("Ranking basis:", res["prediction"]["ranking_basis"])
    print("Top-ranked numbers:", [x["number"] for x in top],
          "| probabilities:", [round(x["probability"], 5) for x in top], f"(uniform {6/58:.5f})")
    c = res["prediction"]["combinations"][0] if res["prediction"]["combinations"] else None
    if c:
        print("Top combination:", c["numbers"], f"P={c['probability']:.3e} vs fair {c['uniform_probability']:.3e}")
    print("Reports:", json.dumps(files, indent=2))
    return 0


def cmd_run(args):
    s = _settings(args)
    return _run_and_report(s, args)


def cmd_simulate(args):
    s = _settings(args)
    g = s.game
    rng = np.random.default_rng(args.seed)
    if args.kind == "uniform":
        d = uniform_draws(args.draws, g.pool_size, g.numbers_per_draw, rng)
    elif args.kind == "biased":
        d, _ = biased_draws(args.draws, g.pool_size, g.numbers_per_draw, rng, strength=args.strength)
    else:
        d = carryover_draws(args.draws, g.pool_size, g.numbers_per_draw, rng, carry_prob=args.strength)
    df = synthetic_frame(d, g.min_number, label=f"synthetic:{args.kind}:seed{args.seed}")
    out = Path(args.out) if args.out else s.resolve(f"data/synthetic/synthetic_{args.kind}_{args.draws}_seed{args.seed}.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(f"wrote {len(df)} SYNTHETIC draws to {out} (not added to the official store)")
    return 0


def cmd_run_synthetic(args):
    """Run the full pipeline on a synthetic dataset in memory (store and registry untouched)."""
    s = _settings(args)
    g = s.game
    rng = np.random.default_rng(args.data_seed)
    if args.kind == "uniform":
        d = uniform_draws(args.draws, g.pool_size, g.numbers_per_draw, rng)
    elif args.kind == "biased":
        d, _ = biased_draws(args.draws, g.pool_size, g.numbers_per_draw, rng, strength=args.strength)
    else:
        d = carryover_draws(args.draws, g.pool_size, g.numbers_per_draw, rng, carry_prob=args.strength)
    df = synthetic_frame(d, g.min_number)
    hist = DrawHistory(g, d + g.min_number, pd.to_datetime(df["draw_date"]).values,
                       sources=np.array([f"synthetic:{args.kind}"] * len(d), dtype=object))
    info = {"n_draws": hist.T, "first_date": str(df["draw_date"].iloc[0]), "last_date": str(df["draw_date"].iloc[-1]),
            "sources": {f"synthetic:{args.kind}": hist.T}, "draw_order_available": True,
            "validation": {"total_records": hist.T, "valid_records": hist.T, "issue_counts": {}, "issues": []},
            "data_fingerprint": hist.fingerprint()}
    return _run_and_report(s, args, hist, info, label=f"SYNTHETIC-{args.kind}")


def cmd_monitor(args):
    """Live monitoring: after each scheduled draw, check for new official results and re-run predictions."""
    s = _settings(args)
    sched = DrawSchedule.from_config(s.section("schedule"))
    retry = int(s.section("schedule").get("retry_minutes", 30))
    max_retries = int(s.section("schedule").get("max_retries", 12))
    while True:
        if not args.once:
            nxt = sched.next_check()
            wait = (nxt - datetime.now(timezone.utc)).total_seconds()
            log.info("next check at %s (in %.1f h)", nxt.isoformat(), wait / 3600)
            time.sleep(max(0, wait))
        store = open_store(s)
        before = store.count()
        for attempt in range(max_retries):
            ns = argparse.Namespace(**{**vars(args), "days": 14})
            cmd_sync(ns)
            if store.count() > before:
                break
            if attempt + 1 < max_retries:
                log.info("no new result yet (attempt %d/%d); retrying in %d min", attempt + 1, max_retries, retry)
                time.sleep(retry * 60)
        if store.count() > before:
            _run_and_report(s, argparse.Namespace(**{**vars(args), "mode": args.mode or "live", "resume": None}))
        if args.once:
            return 0


def cmd_backup(args):
    from .portability import create_backup
    s = _settings(args)
    out = Path(args.out) if args.out else s.resolve("backups") / f"omniscience_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    m = create_backup(s, out, include_experiments=not args.no_experiments)
    print(f"backup written: {m['path']} ({m['size_bytes'] / 2**20:.1f} MB, {m['draws']} draws, {m['files']} files)")
    return 0


def cmd_restore(args):
    from .portability import inspect_backup, restore_backup
    s = _settings(args)
    m = inspect_backup(args.file)
    print(f"backup from {m['created_at']} (OMNISCIENCE {m['software_version']}, {m['draws']} draws)")
    r = restore_backup(s, args.file, restore_config=args.with_config)
    print(json.dumps({k: v for k, v in r.items() if k != "backup"}, indent=2))
    return 0


def cmd_first_run(args):
    """New installation: download the official archive if the store is empty, then run a first analysis."""
    from .portability import store_is_empty
    s = _settings(args)
    if store_is_empty(s):
        print("Local database is empty - downloading the official PCSO archive...")
        rc = cmd_fetch_pcso(argparse.Namespace(**{**vars(args), "start": None, "end": None}))
        if rc != 0 or store_is_empty(s):
            print("Could not download the archive automatically. Import saved PCSO pages or restore a backup, "
                  "then start an analysis.")
            return rc or 3
    else:
        print(f"Local database already has {open_store(s).count()} draws - checking for newer results first.")
        cmd_sync(argparse.Namespace(**{**vars(args), "days": 30}))
    return _run_and_report(s, argparse.Namespace(**{**vars(args), "mode": args.mode or "standard", "resume": None}))


def cmd_ui(args):
    """Serve the local results dashboard, or export a self-contained HTML snapshot."""
    from .ui.server import export_static, serve
    s = _settings(args)
    if args.export:
        out = export_static(s, Path(args.export), args.id)
        print(f"wrote offline dashboard to {out}")
        return 0
    serve(s, port=args.port, open_browser=not args.no_browser)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="omniscience", description="OMNISCIENCE — Ultra Lotto 6/58 research platform")
    p.add_argument("--config", help="path to settings.yaml")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("ingest", help="import configured historical files (CSV/Excel/JSON/SQLite)")
    a.add_argument("--file"); a.add_argument("--format"); a.add_argument("--date-column")
    a.add_argument("--numbers-column"); a.add_argument("--delimiter"); a.add_argument("--game-column")
    a.add_argument("--game-filter")
    a.set_defaults(func=cmd_ingest)

    a = sub.add_parser("import-pcso-html", help="import PCSO results pages saved from a browser")
    a.add_argument("files", nargs="+"); a.add_argument("--source-url")
    a.set_defaults(func=cmd_import_pcso_html)

    a = sub.add_parser("fetch-pcso", help="download the official PCSO archive for a date range")
    a.add_argument("--start"); a.add_argument("--end")
    a.set_defaults(func=cmd_fetch_pcso)

    a = sub.add_parser("sync", help="check for newly published results")
    a.add_argument("--days", type=int, default=14)
    a.set_defaults(func=cmd_sync)

    a = sub.add_parser("reconcile", help="compare stored records with official PCSO records")
    a.add_argument("--start"); a.add_argument("--end"); a.add_argument("--apply", action="store_true")
    a.set_defaults(func=cmd_reconcile)

    a = sub.add_parser("discrepancies", help="list discrepancies")
    a.add_argument("--all", action="store_true")
    a.set_defaults(func=cmd_discrepancies)

    a = sub.add_parser("correct", help="apply an explicit, audited correction")
    a.add_argument("key"); a.add_argument("--numbers", required=True); a.add_argument("--reason", required=True)
    a.add_argument("--author", default="operator"); a.add_argument("--source-url")
    a.set_defaults(func=cmd_correct)

    for name, fn, hlp in (("validate", cmd_validate, "data-quality summary"), ("status", cmd_status, "system status")):
        a = sub.add_parser(name, help=hlp)
        a.set_defaults(func=fn)

    def run_opts(a):
        a.add_argument("--mode", help="quick | standard | deep | extended | live")
        a.add_argument("--seed", type=int)
        a.add_argument("--n-jobs", type=int)

    a = sub.add_parser("run", help="full analysis, validation, prediction and reports")
    run_opts(a); a.add_argument("--resume", help="experiment id to resume")
    a.set_defaults(func=cmd_run)

    a = sub.add_parser("simulate", help="write a SYNTHETIC dataset (never enters the official store)")
    a.add_argument("--kind", choices=["uniform", "biased", "carryover"], default="uniform")
    a.add_argument("--draws", type=int, default=1500); a.add_argument("--seed", type=int, default=1)
    a.add_argument("--strength", type=float, default=0.2); a.add_argument("--out")
    a.set_defaults(func=cmd_simulate)

    a = sub.add_parser("run-synthetic", help="run the pipeline on in-memory SYNTHETIC data")
    run_opts(a)
    a.add_argument("--kind", choices=["uniform", "biased", "carryover"], default="uniform")
    a.add_argument("--draws", type=int, default=1500); a.add_argument("--data-seed", type=int, default=1)
    a.add_argument("--strength", type=float, default=0.2)
    a.set_defaults(func=cmd_run_synthetic)

    a = sub.add_parser("backup", help="write a backup zip (database, audit log, registry, reports, run states)")
    a.add_argument("--out"); a.add_argument("--no-experiments", action="store_true")
    a.set_defaults(func=cmd_backup)

    a = sub.add_parser("restore", help="restore a backup zip (existing files are preserved under backups/)")
    a.add_argument("file"); a.add_argument("--with-config", action="store_true")
    a.set_defaults(func=cmd_restore)

    a = sub.add_parser("first-run", help="new installation: download the archive (if empty) and run a first analysis")
    run_opts(a)
    a.set_defaults(func=cmd_first_run)

    a = sub.add_parser("ui", help="open the results dashboard in a browser (local only)")
    a.add_argument("--port", type=int, default=8658)
    a.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    a.add_argument("--export", help="write a self-contained HTML snapshot to this path instead of serving")
    a.add_argument("--id", help="experiment id for --export (default: latest official run)")
    a.set_defaults(func=cmd_ui)

    a = sub.add_parser("monitor", help="live monitoring after each scheduled draw")
    run_opts(a)
    a.add_argument("--once", action="store_true", help="check now (with retries) and exit; for Task Scheduler")
    a.add_argument("--days", type=int, default=14)
    a.set_defaults(func=cmd_monitor)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging()
    return int(args.func(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
