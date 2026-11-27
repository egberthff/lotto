"""End-to-end research and prediction pipeline.

RESEARCH -> VALIDATE DATA -> ANALYSE -> TUNE -> BACKTEST -> ENSEMBLE ->
ROBUSTNESS -> PREDICT -> PROMOTE -> REPORT

Every stage is checkpointed inside the experiment directory, so an interrupted
deep/extended run resumes where it stopped (``--resume <experiment id>``), and
backtests of identical (model, parameters, data) configurations are reused from
the global cache instead of being recomputed.
"""
from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as _st

from . import __version__
from .config import Settings, game_to_dict
from .data_model import DrawHistory
from .ensemble.adaptive import combine, fixed_share_ensemble
from .experiment import Experiment, ResourceMonitor, read_snapshot, setup_logging
from .features.engineering import FeatureCache
from .ingestion.schedule import missing_scheduled_dates, parse_weekdays, weekday_profile
from .ingestion.store import DrawStore
from .mathematics.nonlinear import surrogate_tests
from .mathematics.randomness import per_number_table, run_battery
from .models import MODEL_CLASSES, DataView
from .optimization.promotion import ModelRegistry
from .optimization.search import tune_model
from .preprocessing.validation import validate_records
from .probability.engine import CBDistribution, hypergeom_match_pmf, n_combinations, uniform_set_logprob
from .simulation.generators import biased_draws, to_indicator, uniform_indicator
from .validation.backtest import Split, final_predictions, run_models, walk_forward
from .validation.metrics import bernoulli_loglik, calibration, set_loglik, summarise, topk_hits
from .validation.significance import (benjamini_hochberg, block_bootstrap_ci, diebold_mariano, holm,
                                      mc_pvalue)

log = logging.getLogger("omniscience")


# ---------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------
def open_store(settings: Settings) -> DrawStore:
    d = settings.section("data")
    return DrawStore(settings.resolve(d.get("database", "data/processed/omniscience.sqlite")),
                     compare_sorted=not settings.game.ordered)


def load_history(settings: Settings, store: DrawStore | None = None) -> tuple[DrawHistory, dict[str, Any]]:
    store = store or open_store(settings)
    records = store.load_records()
    hist, rep = validate_records(records, settings.game)
    info: dict[str, Any] = {"validation": rep.to_dict(), "n_draws": hist.T}
    if hist.T:
        sched = settings.section("schedule")
        wd = parse_weekdays(sched.get("weekdays", ["TUE", "FRI", "SUN"]))
        miss = missing_scheduled_dates(hist.dates, wd)
        df = store.read_store()
        info.update({
            "first_date": str(pd.Timestamp(hist.dates[0]).date()),
            "last_date": str(pd.Timestamp(hist.dates[-1]).date()),
            "weekday_profile": weekday_profile(hist.dates),
            "scheduled_weekdays": sched.get("weekdays"),
            "off_schedule_draws": int(np.sum(~pd.DatetimeIndex(hist.dates).day_of_week.isin(wd))),
            "missing_scheduled_dates_count": len(miss),
            "missing_scheduled_dates_sample": miss[-20:],
            "sources": {str(k): int(v) for k, v in pd.Series(hist.sources).value_counts().items()},
            "verified_records": int(df["verified_at"].notna().sum()) if "verified_at" in df else 0,
            "open_discrepancies": int(len(store.discrepancies("open"))),
            "store_integrity": store.verify_integrity(),
            "draw_order_available": bool(settings.game.ordered or not hist.is_sorted_by_source()),
            "data_fingerprint": hist.fingerprint(),
        })
    return hist, info


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _model_specs(settings: Settings, mode: dict[str, Any]) -> dict[str, dict]:
    all_specs = settings.models.get("models", {})
    names = mode.get("models") or list(all_specs)
    specs = {}
    for n in names:
        s = dict(all_specs[n] or {})
        cls = s.get("class", n)
        if cls not in MODEL_CLASSES:
            raise KeyError(f"model '{n}' has unknown class '{cls}'")
        specs[n] = s
    if "uniform" not in specs:
        specs = {"uniform": {"class": "uniform"}, **specs}
    return specs


def _strip_search(spec: dict) -> dict:
    return {k: v for k, v in spec.items() if k != "search"}


def _jsonable_tests(tests) -> list[dict]:
    return [t.to_dict() for t in tests]


def _restore_original_dataset(history: DrawHistory, data_info: dict | None, fingerprint: str,
                              resume_id: str) -> tuple[DrawHistory, dict]:
    """New draws may have arrived since the run started; resume on exactly the draws it began with."""
    for t in range(history.T, 0, -1):
        if history.slice(0, t).fingerprint() == fingerprint:
            log.warning("resume %s: using the original %d draws (cutoff %s); %d newer draws are ignored by this run",
                        resume_id, t, history.slice(0, t).cutoff, history.T - t)
            h = history.slice(0, t)
            info = dict(data_info or {})
            info.update({"n_draws": t, "last_date": h.cutoff, "data_fingerprint": fingerprint,
                         "note": f"resumed on original dataset; {history.T - t} newer draws excluded"})
            return h, info
    raise RuntimeError(f"cannot resume {resume_id}: its original dataset is no longer a prefix of the stored draws "
                       "(records were corrected). Start a new run instead.")


# ---------------------------------------------------------------------------
# main pipeline
# ---------------------------------------------------------------------------
def run_pipeline(settings: Settings, mode_name: str | None = None, seed: int | None = None,
                 resume_id: str | None = None, n_jobs: int | None = None,
                 history: DrawHistory | None = None, data_info: dict | None = None,
                 dataset_label: str = "official") -> dict[str, Any]:
    setup_logging(settings.section("logging").get("level", "INFO"), settings.resolve("logs"))
    exp_root = settings.resolve(settings.section("paths").get("experiments", "experiments"))
    snapshot = None
    if resume_id:
        # a resumed run always uses its own recorded mode, seed and dataset
        snapshot = read_snapshot(exp_root / resume_id)
        mode = snapshot["mode"]
        seed = int(snapshot["seed"])
    else:
        mode = settings.mode(mode_name)
    seed = int(seed if seed is not None else settings.seed)
    n_jobs = int(n_jobs or settings.section("execution").get("n_jobs", 1))
    if history is None:
        history, data_info = load_history(settings)
    data_info = data_info or {"n_draws": history.T}
    if history.T == 0:
        raise RuntimeError("No valid draws available. Ingest data first (see README: 'omniscience ingest').")
    if snapshot is not None and snapshot.get("data_fingerprint") and history.fingerprint() != snapshot["data_fingerprint"]:
        history, data_info = _restore_original_dataset(history, data_info, snapshot["data_fingerprint"], resume_id)
    game = settings.game
    N, k, T = history.N, history.k, history.T
    data_fp = history.fingerprint()
    exp = Experiment(exp_root, settings, mode, seed, data_fp, resume_id,
                     extra={"dataset_label": dataset_label, "n_draws": T, "dataset_cutoff": history.cutoff})
    log.info("experiment %s | mode=%s | draws=%d | N=%d k=%d", exp.id, mode["name"], T, N, k)
    cache_dir = settings.resolve(settings.section("paths").get("checkpoints", "checkpoints")) / "backtest_cache"
    X = history.indicator()
    D = history.numbers - game.min_number
    order_avail = bool(data_info.get("draw_order_available", not history.is_sorted_by_source()))
    results: dict[str, Any] = {
        "meta": {
            "project": "OMNISCIENCE", "software_version": __version__, "config_version": settings.version,
            "experiment_id": exp.id, "mode": mode["name"], "seed": seed, "dataset_label": dataset_label,
            "dataset_cutoff": history.cutoff, "data_fingerprint": data_fp,
            "config_fingerprint": settings.fingerprint(), "game": game_to_dict(game),
            "n_combinations": n_combinations(N, k), "uniform_combination_probability": 1 / n_combinations(N, k),
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "system": ResourceMonitor.system_info(),
        },
        "data": data_info,
    }
    rng_master = np.random.SeedSequence(seed)
    rngs = {name: np.random.default_rng(s) for name, s in
            zip(["battery", "nonlinear", "boot", "perm", "null", "power", "combo"], rng_master.spawn(7))}

    # ---------------------------------------------------------------- analysis
    if exp.done("analysis"):
        results["analysis"] = exp.load("analysis")
        log.info("analysis: loaded from checkpoint")
    else:
        t0 = time.time()
        log.info("analysis: randomness battery with %d Monte Carlo simulations", mode["mc_simulations"])
        battery = run_battery(X, D, N, k, game.min_number, int(mode["mc_simulations"]), rngs["battery"],
                              order_avail, progress=lambda s, n: log.info("  battery null sims %d/%d", s, n))
        sums = history.numbers.sum(axis=1).astype(float)
        series = {"draw_sum": sums}
        if order_avail:
            series["first_drawn"] = history.numbers[:, 0].astype(float)
        nonlin = surrogate_tests(series, int(mode.get("nonlinear_surrogates", 99)), rngs["nonlinear"],
                                 include_expensive=bool(mode.get("expensive_nonlinear", True)),
                                 n_surrogates_expensive=int(mode.get("nonlinear_surrogates_expensive", 49)),
                                 progress=lambda n: log.info("  nonlinear %s", n))
        tests = battery + nonlin
        adj = benjamini_hochberg({t.name: t.p_value for t in tests})
        for t in tests:
            t.p_adjusted = adj[t.name]
        alpha = float(settings.section("validation").get("significance_level", 0.05))
        results["analysis"] = {
            "per_number": per_number_table(X, game.min_number, recent=int(mode.get("recent_window", 50))),
            "tests": _jsonable_tests(tests),
            "summary": {
                "n_tests": len(tests), "alpha": alpha,
                "significant_raw": [t.name for t in tests if t.p_value < alpha],
                "significant_fdr": [t.name for t in tests if t.p_adjusted < alpha],
                "expected_false_positives_raw": alpha * len(tests),
            },
            "seconds": time.time() - t0,
        }
        exp.monitor.sample("analysis")
        exp.complete("analysis", results["analysis"])

    # ---------------------------------------------------------------- split / features
    vcfg = settings.section("validation")
    warmup = int(mode.get("warmup", 200))
    split = Split.make(T, warmup, float(vcfg.get("tuning_fraction", 0.4)))
    results["split"] = split.to_dict()
    log.info("split: %s", results["split"])
    feats = FeatureCache.build(X, k, game.min_number)
    specs = _model_specs(settings, mode)
    refit_every = int(mode.get("refit_every", 10))
    window = mode.get("window")

    # ---------------------------------------------------------------- tuning
    if exp.done("tuning"):
        tuning = exp.load("tuning")
    else:
        tuning = {}
        for name, spec in specs.items():
            if mode.get("tuning", False) and spec.get("search"):
                log.info("tuning %s on draws [%d, %d)", name, split.warmup, split.tune_end)
                chosen, trials = tune_model(name, spec, X, feats, split.warmup, split.tune_end, refit_every, window,
                                            seed, data_fp, cache_dir, max_trials=int(mode.get("max_trials", 20)),
                                            patience=int(mode.get("patience", 8)),
                                            time_budget_s=(float(mode["tuning_hours_per_model"]) * 3600
                                                           if mode.get("tuning_hours_per_model") else None))
                tuning[name] = {"chosen": chosen, "trials": trials}
            else:
                tuning[name] = {"chosen": _strip_search(spec), "trials": []}
        exp.complete("tuning", tuning)
    final_specs = {n: tuning[n]["chosen"] for n in specs}
    results["tuning"] = {n: {"chosen_params": v["chosen"].get("params", {}), "n_trials": len(v["trials"]),
                             "trials": v["trials"][:200]} for n, v in tuning.items()}
    exp.monitor.sample("tuning")

    # ---------------------------------------------------------------- backtest
    log.info("backtest: %d models over draws [%d, %d) refit_every=%d", len(final_specs), split.warmup, T, refit_every)
    runs = run_models(final_specs, X, feats, split.warmup, T, refit_every, window, seed, data_fp, cache_dir, n_jobs)
    exp.monitor.sample("backtest")
    Y = X[split.warmup:T].astype(float)
    h0 = split.tune_end - split.warmup        # index of the first holdout draw within the OOS arrays
    ll0 = bernoulli_loglik(np.full(Y.shape, k / N), Y)
    boot_cfg = dict(n_boot=int(vcfg.get("bootstrap", 2000)), block=int(vcfg.get("block_length", 10)))
    model_res: dict[str, Any] = {}
    dm_p = {}
    for name, run in runs.items():
        ll = bernoulli_loglik(run.P, Y)
        d_hold = (ll - ll0)[h0:]
        dm = diebold_mariano(d_hold)
        ci = block_bootstrap_ci(d_hold, rngs["boot"], **boot_cfg)
        model_res[name] = {
            "description": MODEL_CLASSES[final_specs[name].get("class", name)](k=k, N=N, **final_specs[name].get("params", {})).describe() | {"name": name},
            "tuning_metrics": summarise(run.P[:h0], Y[:h0], k, with_set_ll=False),
            "holdout_metrics": summarise(run.P[h0:], Y[h0:], k, with_set_ll=bool(mode.get("set_loglik", True))),
            "dm_vs_uniform": dm, "gain_ci95": ci, "seconds": run.seconds, "cached": run.cached,
        }
        if name != "uniform":
            dm_p[name] = dm["p_value"]
    for name, p in holm(dm_p).items():
        model_res[name]["dm_p_holm"] = p
    results["models"] = model_res

    # ---------------------------------------------------------------- ensemble
    ecfg = settings.models.get("ensemble", {})
    min_tune_gain = float(ecfg.get("min_tuning_gain", 0.0))
    eligible = ["uniform"] + [n for n in runs if n != "uniform" and
                              model_res[n]["tuning_metrics"]["loglik_gain_per_draw"] > min_tune_gain]
    ens = fixed_share_ensemble({n: runs[n].P for n in eligible}, Y, eta=float(ecfg.get("learning_rate", 1.0)),
                               share=float(ecfg.get("share", 0.01)), uniform_prior=float(ecfg.get("uniform_prior", 0.5)))
    ll_e = bernoulli_loglik(ens.P, Y)
    d_e = (ll_e - ll0)[h0:]
    results["ensemble"] = {
        "method": "fixed-share Bayesian model averaging", "params": ecfg, "eligible": eligible,
        "excluded": [n for n in runs if n not in eligible],
        "final_weights": ens.final_weights,
        "holdout_metrics": summarise(ens.P[h0:], Y[h0:], k, with_set_ll=bool(mode.get("set_loglik", True))),
        "dm_vs_uniform": diebold_mariano(d_e), "gain_ci95": block_bootstrap_ci(d_e, rngs["boot"], **boot_cfg),
        "calibration_holdout": calibration(ens.P[h0:], Y[h0:], int(vcfg.get("calibration_bins", 10))),
        "weight_trajectory": {n: [float(ens.W[i, j]) for i in np.linspace(0, len(ens.W) - 1, 25).astype(int)]
                              for j, n in enumerate(ens.names)},
    }
    exp.save_array("oos_predictions", Y=Y, ensemble=ens.P, **{f"m_{n}": r.P for n, r in runs.items()})
    exp.monitor.sample("ensemble")

    # ---------------------------------------------------------------- robustness
    rob: dict[str, Any] = {}
    if exp.done("robustness"):
        rob = exp.load("robustness")
    else:
        cheap = {n: s for n, s in final_specs.items() if not MODEL_CLASSES[s.get("class", n)].heavy}
        ranked = sorted([n for n in cheap if n != "uniform"],
                        key=lambda n: -model_res[n]["holdout_metrics"]["loglik_gain_per_draw"])
        n_perm = int(mode.get("permutation_trials", 0))
        positive = [n for n in ranked if model_res[n]["holdout_metrics"]["loglik_gain_per_draw"] > 0]
        if n_perm > 0 and not positive:
            rob["time_shuffle_permutation_note"] = ("not run: no model has a positive holdout gain, so there is no "
                                                    "advantage whose temporal origin could be tested")
        ranked = positive
        if n_perm > 0 and ranked:
            top = ranked[: int(mode.get("permutation_models", 3))]
            log.info("robustness: time-shuffle permutation test (%d trials) for %s", n_perm, top)
            perm: dict[str, Any] = {}
            for name in top:
                obs = model_res[name]["holdout_metrics"]["loglik_gain_per_draw"]
                null = []
                for i in range(n_perm):
                    Xp = X[rngs["perm"].permutation(T)]
                    fp = FeatureCache.build(Xp, k, game.min_number)
                    Pp = walk_forward(name, final_specs[name], Xp, fp, split.tune_end, T, refit_every, window, seed)
                    Yp = Xp[split.tune_end:T].astype(float)
                    null.append(float((bernoulli_loglik(Pp, Yp) - bernoulli_loglik(np.full(Yp.shape, k / N), Yp)).mean()))
                perm[name] = {"observed_gain": obs, "null_mean": float(np.mean(null)), "null_sd": float(np.std(null)),
                              "p_value": mc_pvalue(obs, np.array(null), "greater"), "trials": n_perm,
                              "interpretation": "tests temporal structure: order of draws shuffled, frequencies kept"}
            rob["time_shuffle_permutation"] = perm
        n_null = int(mode.get("null_trials", 0))
        if n_null > 0:
            log.info("robustness: %d fair-lottery simulations through the cheap-model ensemble", n_null)
            null_gains = {"ensemble": [], "best_single": []}
            for i in range(n_null):
                Xs = uniform_indicator(T, N, k, rngs["null"])
                fs = FeatureCache.build(Xs, k, game.min_number)
                Ps = {n: walk_forward(n, s, Xs, fs, split.warmup, T, refit_every, window, seed) for n, s in cheap.items()}
                Ys = Xs[split.warmup:T].astype(float)
                l0 = bernoulli_loglik(np.full(Ys.shape, k / N), Ys)
                tg = {n: (bernoulli_loglik(P, Ys) - l0)[:h0].mean() for n, P in Ps.items()}
                elig = ["uniform"] + [n for n in Ps if n != "uniform" and tg[n] > min_tune_gain]
                es = fixed_share_ensemble({n: Ps[n] for n in elig}, Ys, eta=float(ecfg.get("learning_rate", 1.0)),
                                          share=float(ecfg.get("share", 0.01)),
                                          uniform_prior=float(ecfg.get("uniform_prior", 0.5)))
                null_gains["ensemble"].append(float((bernoulli_loglik(es.P, Ys) - l0)[h0:].mean()))
                null_gains["best_single"].append(float(max((bernoulli_loglik(P, Ys) - l0)[h0:].mean()
                                                           for n, P in Ps.items() if n != "uniform")))
            best_obs = max(model_res[n]["holdout_metrics"]["loglik_gain_per_draw"] for n in cheap if n != "uniform")
            ens_obs = results["ensemble"]["holdout_metrics"]["loglik_gain_per_draw"]
            rob["fair_lottery_simulation"] = {
                "trials": n_null,
                "ensemble_observed_gain": ens_obs,
                "ensemble_null_mean": float(np.mean(null_gains["ensemble"])),
                "ensemble_null_q95": float(np.quantile(null_gains["ensemble"], 0.95)),
                "ensemble_p_value": mc_pvalue(ens_obs, np.array(null_gains["ensemble"]), "greater"),
                "best_single_observed_gain": best_obs,
                "best_single_null_mean": float(np.mean(null_gains["best_single"])),
                "best_single_null_q95": float(np.quantile(null_gains["best_single"], 0.95)),
                "best_single_p_value": mc_pvalue(best_obs, np.array(null_gains["best_single"]), "greater"),
                "interpretation": ("distribution of holdout gains when the identical pipeline is run on simulated "
                                   "fair draws; 'best single' accounts for picking the best of many models"),
                "note": "heavy models (gbm, mlp) excluded from simulations for cost",
            }
        if mode.get("power_analysis", False):
            rob["power_analysis"] = power_analysis(T, N, k, rngs["power"], int(mode.get("power_trials", 200)))
        seeds = int(mode.get("seed_trials", 0))
        if seeds > 1:
            stoch = [n for n, s in final_specs.items() if s.get("class", n) in ("mlp", "gbm", "analog_knn")]
            stab = {}
            for name in stoch:
                gains = []
                for sd in range(seeds):
                    P = walk_forward(name, final_specs[name], X, feats, split.tune_end, T, refit_every, window, seed + 1000 * (sd + 1))
                    Yh = X[split.tune_end:T].astype(float)
                    gains.append(float((bernoulli_loglik(P, Yh) - bernoulli_loglik(np.full(Yh.shape, k / N), Yh)).mean()))
                stab[name] = {"seeds": seeds, "gain_mean": float(np.mean(gains)), "gain_sd": float(np.std(gains)),
                              "gains": gains}
            rob["seed_stability"] = stab
        exp.complete("robustness", rob)
    results["robustness"] = rob
    exp.monitor.sample("robustness")

    # ---------------------------------------------------------------- prediction
    results["prediction"] = make_prediction(history, final_specs, feats, ens, runs, model_res, mode, window, seed,
                                            rngs["combo"])
    exp.monitor.sample("prediction")

    # ---------------------------------------------------------------- promotion
    reg = ModelRegistry(settings.resolve(settings.section("paths").get("models", "models")))
    hold_dates = history.dates[split.tune_end:T]
    desc = {"experiment": exp.id, "ensemble_eligible": eligible, "specs": {n: final_specs[n] for n in eligible},
            "ensemble_params": ecfg, "data_fingerprint": data_fp, "dataset_label": dataset_label}
    if dataset_label == "official":
        results["promotion"] = reg.consider(exp.id, desc, hold_dates, ll_e[h0:], ll0[h0:],
                                            alpha=float(settings.models.get("promotion", {}).get("alpha", 0.05)))
    else:
        results["promotion"] = {"promoted": False, "reason": f"dataset '{dataset_label}' is not official; registry untouched"}
    results["resources"] = exp.monitor.samples
    results["experiment_dir"] = str(exp.dir)
    exp.complete("finished")
    return results


# ---------------------------------------------------------------------------
def make_prediction(history: DrawHistory, specs: dict, feats: FeatureCache, ens, runs, model_res: dict,
                    mode: dict, window, seed: int, rng: np.random.Generator) -> dict[str, Any]:
    X = history.indicator()
    T, N = X.shape
    k = history.k
    mn = history.game.min_number
    fp = final_predictions(specs, X, feats, window, seed)
    preds = {n: v[0] for n, v in fp.items()}
    weights = {n: w for n, w in ens.final_weights.items()}
    p_ens = combine(preds, weights)
    dist = CBDistribution(p_ens, k)
    stack = np.stack([preds[n] for n in preds])
    elig = [n for n in weights if weights[n] > 0]
    stack_e = np.stack([preds[n] for n in elig])
    recent_ens = ens.P[-20:] if len(ens.P) >= 20 else ens.P
    counts = X.sum(axis=0)
    rw = int(mode.get("recent_window", 50))
    recent = X[-rw:].sum(axis=0) / min(rw, T)
    cond = None
    if "markov" in fp:
        cond = fp["markov"][1].conditional(DataView(X, feats, end=T))
    base = k / N
    ranks = np.argsort(np.argsort(-stack, axis=1), axis=1)
    # Exploratory consensus: unweighted mean of all non-uniform models. NOT validated; used only to
    # order numbers/combinations that the validated ensemble cannot distinguish (ties).
    explor_names = [n for n in preds if specs[n].get("class", n) != "uniform"]
    explor = (np.mean([preds[n] for n in explor_names], axis=0) if explor_names else np.full(N, base))
    degenerate = float(np.ptp(p_ens)) < 1e-9 * base
    order = np.lexsort((-explor, -np.round(p_ens, 12)))      # primary: ensemble; tie-break: exploratory
    numbers = []
    for i in order:
        lo, hi = _st.beta.ppf([0.025, 0.975], counts[i] + 1, T - counts[i] + 1)
        contrib = {n: float(weights[n] * (preds[n][i] - base)) for n in elig}
        numbers.append({
            "number": int(i + mn),
            "probability": float(p_ens[i]),
            "uniform_probability": base,
            "lift_vs_uniform": float(p_ens[i] / base),
            "historical_frequency": float(counts[i] / T),
            "recent_frequency": float(recent[i]),
            "conditional_probability_given_last_draw": None if cond is None else float(cond[i]),
            "model_range": [float(stack_e[:, i].min()), float(stack_e[:, i].max())],
            "model_agreement_sd": float(stack_e[:, i].std()),
            "median_rank_across_models": float(np.median(ranks[:, i]) + 1),
            "stability_sd_last20": float(recent_ens[:, i].std()),
            "long_run_rate_ci95": [float(lo), float(hi)],
            "ensemble_contribution": contrib,
            "per_model_probability": {n: float(preds[n][i]) for n in preds},
            "exploratory_score": float(explor[i]),
            "exploratory_lift": float(explor[i] / base),
        })
    n_combo = int(mode.get("combinations", 20))
    u = uniform_set_logprob(N, k)
    pmf_fair = hypergeom_match_pmf(N, k)
    explor_dist = CBDistribution(explor, k)
    rank_dist = explor_dist if degenerate else dist
    top = rank_dist.top_combinations(n_combo)
    combos = []
    for idx, _lp in top:
        lp = dist.set_logprob(list(idx))
        combos.append({"numbers": [int(j + mn) for j in idx], "probability": float(math.exp(lp)),
                       "uniform_probability": float(math.exp(u)), "lift_vs_uniform": float(math.exp(lp - u)),
                       "exploratory_lift": float(math.exp(explor_dist.set_logprob(list(idx)) - u))})
    if combos:
        best = [j - mn for j in combos[0]["numbers"]]
        mdist = dist.match_distribution(best, int(mode.get("match_samples", 20000)), rng)
        match = {"ticket": combos[0]["numbers"], "model_pmf": mdist.tolist(), "fair_pmf": pmf_fair.tolist(),
                 "model_p_3plus": float(mdist[3:].sum()), "fair_p_3plus": float(pmf_fair[3:].sum())}
    else:
        match = None
    entropy_model = float(-(np.log(dist.p) * dist.p).sum())
    return {
        "target": "next draw after dataset cutoff",
        "dataset_cutoff": history.cutoff,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ensemble_weights": weights,
        "ensemble_is_uniform": bool(degenerate),
        "ranking_basis": ("exploratory consensus of non-uniform models (validated ensemble is uniform: every "
                          "number and combination is equally likely)" if degenerate else
                          "validated ensemble probability (ties broken by exploratory consensus)"),
        "exploratory_models": explor_names,
        "numbers": numbers,
        "combinations": combos,
        "match_distribution_top_combination": match,
        "max_lift_number": float(max(p_ens) / base), "min_lift_number": float(min(p_ens) / base),
        "max_combination_lift": combos[0]["lift_vs_uniform"] if combos else None,
        "marginal_entropy": entropy_model,
        "probability_semantics": ("probabilities are out-of-sample-weighted ensemble estimates under a conditional-"
                                  "Bernoulli joint law; their calibration is reported in Report D"),
    }


def power_analysis(T: int, N: int, k: int, rng: np.random.Generator, trials: int = 200,
                   strengths=(0.05, 0.1, 0.2, 0.3, 0.5), n_biased: int = 5, alpha: float = 0.05) -> list[dict]:
    """How large a per-number bias would this sample size reliably detect (frequency chi-square)?"""
    corr = (N - 1) / (N - k)
    crit = _st.chi2.ppf(1 - alpha, N - 1)
    out = []
    for s in strengths:
        det = 0
        for _ in range(trials):
            d, _w = biased_draws(T, N, k, rng, n_biased=n_biased, strength=s)
            C = to_indicator(d, N).sum(axis=0)
            E = T * k / N
            det += (((C - E) ** 2).sum() / E * corr) > crit
        out.append({"bias_strength": s, "n_biased_numbers": n_biased, "draws": T, "detection_rate": det / trials,
                    "description": f"{n_biased} numbers drawn with weight {1 + s:.2f}x"})
    return out
