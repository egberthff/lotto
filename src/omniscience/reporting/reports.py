"""Generation of Reports A–E and prediction exports."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from ..experiment import dump_json


def _f(x, nd=4):
    if x is None:
        return "—"
    if isinstance(x, float):
        if abs(x) >= 1e5 or (abs(x) < 1e-3 and x != 0):
            return f"{x:.3e}"
        return f"{x:.{nd}f}"
    return str(x)


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(_f(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _header(r: dict, title: str) -> str:
    m = r["meta"]
    g = m["game"]
    return (f"# {title}\n\n"
            f"**Project:** OMNISCIENCE v{m['software_version']} · **Experiment:** `{m['experiment_id']}`  \n"
            f"**Game:** {g['name']} ({g['numbers_per_draw']} distinct numbers from {g['min_number']}–{g['max_number']}) · "
            f"**Dataset:** {m['dataset_label']} · **Cutoff:** {m['dataset_cutoff']} · **Mode:** {m['mode']} · "
            f"**Seed:** {m['seed']}  \n**Generated:** {m['generated_at']} · **Data fingerprint:** `{m['data_fingerprint']}` · "
            f"**Config fingerprint:** `{m['config_fingerprint']}`\n\n")


def verdicts(r: dict) -> dict[str, Any]:
    alpha = r["analysis"]["summary"]["alpha"]
    sig_fdr = r["analysis"]["summary"]["significant_fdr"]
    models = r["models"]
    credible = []
    for n, m in models.items():
        if n == "uniform":
            continue
        ci = m["gain_ci95"]
        if m.get("dm_p_holm", 1) < alpha and ci[0] > 0:
            credible.append(n)
    ens = r["ensemble"]
    ens_sig = ens["dm_vs_uniform"]["p_value"] < alpha and ens["gain_ci95"][0] > 0
    sim = r.get("robustness", {}).get("fair_lottery_simulation")
    sim_ok = None if sim is None else sim["ensemble_p_value"] < alpha
    if sig_fdr:
        data_v = (f"{len(sig_fdr)} of {r['analysis']['summary']['n_tests']} randomness tests remain significant after "
                  f"false-discovery-rate correction: {', '.join(sig_fdr)}. These are candidate departures from a fair "
                  "draw and require confirmation on future data.")
    else:
        data_v = (f"None of the {r['analysis']['summary']['n_tests']} randomness tests is significant after "
                  "false-discovery-rate correction. The dataset is statistically indistinguishable from fair, "
                  "independent draws of 6 distinct numbers from 58 at the tested resolution.")
    if credible or (ens_sig and sim_ok is not False):
        pred_v = ("Evidence of out-of-sample predictive advantage was found for: "
                  f"{', '.join(credible) if credible else 'the ensemble'}. The effect size must be judged against "
                  "the combination odds below; statistical significance does not imply a profitable or reliable edge.")
        has_signal = True
    else:
        pred_v = ("No model achieved a statistically reliable out-of-sample advantage over the uniform fair-draw "
                  "baseline (Holm-corrected Diebold–Mariano tests on the holdout, block-bootstrap intervals"
                  + (", and fair-lottery simulations" if sim else "") + "). Ranked numbers and combinations below are "
                  "therefore effectively equivalent to random selection: every combination retains a probability of "
                  f"about 1 in {r['meta']['n_combinations']:,}.")
        has_signal = False
    return {"data": data_v, "prediction": pred_v, "credible_models": credible, "ensemble_significant": ens_sig,
            "has_signal": has_signal}


# ---------------------------------------------------------------------------
def report_a(r: dict) -> str:
    d, a = r["data"], r["analysis"]
    v = d.get("validation", {})
    s = _header(r, "REPORT A — DATASET INTELLIGENCE")
    s += "## Dataset\n\n"
    s += _table(["Property", "Value"], [
        ["Valid draws analysed", d.get("n_draws")],
        ["Date range", f"{d.get('first_date')} → {d.get('last_date')}"],
        ["Records ingested / valid", f"{v.get('total_records')} / {v.get('valid_records')}"],
        ["Sources", ", ".join(f"{k} ({c})" for k, c in (d.get("sources") or {}).items())],
        ["Records verified against official source", d.get("verified_records")],
        ["Open discrepancies vs official source", d.get("open_discrepancies")],
        ["Store integrity (hash check)", "OK" if (d.get("store_integrity") or {}).get("ok") else "MISMATCH"],
        ["Draw order available", d.get("draw_order_available")],
        ["Possible combinations C(58,6)", f"{r['meta']['n_combinations']:,}"],
    ]) + "\n\n"
    s += "## Data quality\n\n"
    ic = v.get("issue_counts") or {}
    s += (_table(["Issue", "Count"], [[k, c] for k, c in sorted(ic.items())]) if ic else "No validation issues.") + "\n\n"
    if d.get("weekday_profile"):
        s += f"**Draws by weekday:** {d['weekday_profile']} (configured schedule: {d.get('scheduled_weekdays')}); "
        s += (f"{d.get('off_schedule_draws')} draws fall on unscheduled weekdays; "
              f"{d.get('missing_scheduled_dates_count')} scheduled dates have no record (holidays, suspensions or "
              "archive gaps).\n\n")
    s += "## Per-number distribution\n\n"
    pn = sorted(a["per_number"], key=lambda x: -x["count"])
    s += _table(["Number", "Count", "Freq", "Expected", "z", "Binomial p (2-sided)", "95% CI rate", "Recent freq",
                 "Draws since seen"],
                [[x["number"], x["count"], x["frequency"], x["expected_frequency"], x["z"], x["binom_p_two_sided"],
                  f"{x['ci95_low']:.3f}–{x['ci95_high']:.3f}", x["recent_frequency"], x["draws_since_seen"]] for x in pn])
    s += ("\n\nWith 58 numbers tested individually, about 3 are expected to show |z| > 1.96 by chance alone; "
          "per-number p-values above are *not* multiplicity-corrected — use the omnibus tests below.\n\n")
    s += "## Randomness assessment\n\n"
    rows = [[t["name"], t["category"], t["statistic"], t["p_value"], t["p_adjusted"], t["method"]]
            for t in sorted(a["tests"], key=lambda t: t["p_value"])]
    s += _table(["Test", "Category", "Statistic", "p (raw)", "p (BH-FDR)", "Null"], rows) + "\n\n"
    s += (f"Raw p < {a['summary']['alpha']}: {len(a['summary']['significant_raw'])} tests "
          f"(≈{a['summary']['expected_false_positives_raw']:.1f} expected by chance). "
          f"Significant after FDR correction: {a['summary']['significant_fdr'] or 'none'}.\n\n")
    s += "### Test descriptions\n\n" + "\n".join(f"- **{t['name']}** — {t['description']}" for t in a["tests"]) + "\n\n"
    s += "## Conclusion\n\n" + verdicts(r)["data"] + "\n"
    return s


def report_b(r: dict) -> str:
    s = _header(r, "REPORT B — ALGORITHMIC DISCOVERIES")
    s += "## Methods investigated\n\n"
    s += _table(["Model", "Family", "Hypothesis tested", "Parameters"],
                [[n, m["description"]["family"], m["description"]["assumptions"],
                  json.dumps(m["description"]["params"])] for n, m in r["models"].items()]) + "\n\n"
    s += ("Analytical (non-predictive) investigations — distributional, temporal, number-theoretic, positional, "
          "information-theoretic, periodicity, drift, nonlinear-dynamics and chaos diagnostics — are reported "
          "in Report A.\n\n")
    s += "## Model comparison (holdout segment, never used for tuning or selection)\n\n"
    rows = []
    for n, m in sorted(r["models"].items(), key=lambda kv: -kv[1]["holdout_metrics"]["loglik_gain_per_draw"]):
        h = m["holdout_metrics"]
        rows.append([n, h["loglik_gain_per_draw"], f"[{m['gain_ci95'][0]:.4f}, {m['gain_ci95'][1]:.4f}]",
                     m["dm_vs_uniform"]["p_value"], m.get("dm_p_holm"), h["topk_hits_mean"], h["topk_hits_expected"],
                     h.get("set_loglik_gain"), h["calibration_ece"], m["seconds"]])
    s += _table(["Model", "LogLik gain/draw (nats)", "95% block-bootstrap CI", "DM p", "DM p (Holm)",
                 "Top-6 hits", "Expected", "Set log-lik gain", "ECE", "Seconds"], rows) + "\n\n"
    s += ("*Log-likelihood gain* is the per-draw improvement of the proper log score over the uniform baseline; "
          "positive = better than a fair-draw model. *Set log-lik gain* is log P(actual 6-set) under the model's "
          "coherent joint distribution minus log(1/40,475,358).\n\n")
    s += "## Hyperparameter search (tuning segment only)\n\n"
    tr = [[n, t["n_trials"], json.dumps(t["chosen_params"])] for n, t in r["tuning"].items()]
    s += _table(["Model", "Trials", "Selected parameters"], tr) + "\n\n"
    v = verdicts(r)
    failed = [n for n in r["models"] if n != "uniform" and n not in v["credible_models"]]
    s += "## Detected relationships\n\n"
    s += (f"Models with Holm-significant, CI-positive holdout gain: {v['credible_models']}.\n\n" if v["credible_models"]
          else "No model produced a validated predictive relationship.\n\n")
    s += "## Failed hypotheses\n\n"
    s += ("\n".join(f"- **{n}** — {r['models'][n]['description']['assumptions']} → not supported out-of-sample "
                    f"(gain {r['models'][n]['holdout_metrics']['loglik_gain_per_draw']:+.4f} nats/draw, "
                    f"Holm p = {_f(r['models'][n].get('dm_p_holm'))})" for n in failed) or "None.") + "\n\n"
    ens = r["ensemble"]
    s += "## Ensemble\n\n"
    s += (f"Method: {ens['method']} (η={ens['params'].get('learning_rate')}, share={ens['params'].get('share')}, "
          f"uniform prior={ens['params'].get('uniform_prior')}). Eligible experts (positive tuning-segment gain): "
          f"{ens['eligible']}. Excluded: {ens['excluded']}.\n\n")
    s += _table(["Expert", "Final weight"], [[n, w] for n, w in sorted(ens["final_weights"].items(), key=lambda kv: -kv[1])])
    s += "\n"
    return s


def report_c(r: dict) -> str:
    p = r["prediction"]
    m = r["meta"]
    v = verdicts(r)
    s = _header(r, "REPORT C — PREDICTIVE RESULTS")
    s += "> **Read first.** " + v["prediction"] + "\n\n"
    s += (f"**Target:** {p['target']} · **Dataset cutoff:** {p['dataset_cutoff']} · **Prediction timestamp:** "
          f"{p['generated_at']} · **Model version:** OMNISCIENCE {m['software_version']} / experiment `{m['experiment_id']}`\n\n")
    s += (f"Uniform inclusion probability per number: 6/58 = {6/58:.5f}. Ensemble probabilities range from "
          f"{p['min_lift_number']:.4f}× to {p['max_lift_number']:.4f}× that value.\n\n")
    s += f"**Ranking basis:** {p.get('ranking_basis', 'ensemble probability')}.\n\n"
    if p.get("ensemble_is_uniform"):
        s += ("> The validated ensemble assigns every number exactly 6/58. The order below follows an *exploratory* "
              "consensus score (unweighted mean of the non-uniform models, all of which failed validation). It is "
              "provided because a ranking was requested; it carries **no demonstrated predictive value** and must "
              "not be read as a probability.\n\n")
    s += "## Ranked numbers\n\n"
    rows = []
    for i, x in enumerate(p["numbers"], 1):
        rows.append([i, x["number"], x["probability"], x["lift_vs_uniform"], x.get("exploratory_lift"),
                     x["historical_frequency"], x["recent_frequency"], x["conditional_probability_given_last_draw"],
                     f"{x['model_range'][0]:.4f}–{x['model_range'][1]:.4f}", x["model_agreement_sd"],
                     x["stability_sd_last20"], f"{x['long_run_rate_ci95'][0]:.3f}–{x['long_run_rate_ci95'][1]:.3f}"])
    s += _table(["Rank", "No.", "P(in next draw)", "Validated lift", "Exploratory lift", "Hist. freq",
                 "Recent freq", "P(· given last draw)", "Model range", "Model SD", "Stability SD",
                 "95% CI long-run rate"], rows) + "\n\n"
    s += ("*Model range* is the spread across ensemble experts (agreement); *Stability SD* is the variation of the "
          "ensemble probability over the last 20 walk-forward predictions; the long-run-rate interval is the Beta "
          "posterior for the number's stationary inclusion rate; *Recent freq* covers the last 50 draws.\n\n")
    s += "## Strongest candidate combinations\n\n"
    s += _table(["Rank", "Combination", "Validated probability", "Fair probability", "Validated lift",
                 "Exploratory lift"],
                [[i, " - ".join(f"{n:02d}" for n in c["numbers"]), c["probability"], c["uniform_probability"],
                  c["lift_vs_uniform"], c.get("exploratory_lift")]
                 for i, c in enumerate(p["combinations"], 1)]) + "\n\n"
    s += ("Combination probabilities come from the conditional-Bernoulli joint law (maximum-entropy distribution over "
          "6-subsets consistent with the ensemble marginals) — they respect drawing without replacement and do not "
          "assume independence between numbers.\n\n")
    md = p.get("match_distribution_top_combination")
    if md:
        s += "### Match distribution for the top combination\n\n"
        s += _table(["Matches", "Model P", "Fair P"], [[i, a, b] for i, (a, b) in enumerate(zip(md["model_pmf"], md["fair_pmf"]))])
        s += f"\n\nP(≥3 matches): model {md['model_p_3plus']:.5f} vs fair {md['fair_p_3plus']:.5f} (model value is Monte Carlo).\n\n"
    s += "## Baseline comparison and limitations\n\n"
    eh = r["ensemble"]["holdout_metrics"]
    s += (f"Ensemble holdout gain {eh['loglik_gain_per_draw']:+.5f} nats/draw "
          f"(95% CI {r['ensemble']['gain_ci95'][0]:+.5f} to {r['ensemble']['gain_ci95'][1]:+.5f}; DM p = "
          f"{r['ensemble']['dm_vs_uniform']['p_value']:.3f}); top-6 hits {eh['topk_hits_mean']:.3f} vs "
          f"{eh['topk_hits_expected']:.3f} expected at random.\n\n")
    s += ("- Lottery draws are designed to be random; no analysis can guarantee or reliably forecast a jackpot.\n"
          "- Probabilities are estimates under the stated models; deviations from 6/58 that are not validated in "
          "Report D should be treated as noise.\n"
          "- Combination choice cannot change the odds of a fair draw, but choosing unpopular combinations can reduce "
          "the chance of sharing a prize; that consideration is outside the scope of this analysis.\n")
    return s


def report_d(r: dict) -> str:
    s = _header(r, "REPORT D — RELIABILITY ASSESSMENT")
    sp = r["split"]
    s += "## Validation design\n\n"
    s += (f"Walk-forward, expanding window, models refitted on past draws only. Warm-up: {sp['warmup']} draws; "
          f"tuning segment: {sp['tuning_draws']} draws (hyperparameter search and ensemble eligibility); "
          f"holdout segment: {sp['holdout_draws']} draws (all significance tests). Features are strictly causal "
          "(unit-tested against future-data perturbation).\n\n")
    s += "## Out-of-sample performance vs. uniform (holdout)\n\n"
    rows = []
    for n, m in r["models"].items():
        if n == "uniform":
            continue
        t, h = m["tuning_metrics"], m["holdout_metrics"]
        rows.append([n, t["loglik_gain_per_draw"], h["loglik_gain_per_draw"], m["dm_vs_uniform"]["stat"],
                     m["dm_vs_uniform"]["p_value"], m.get("dm_p_holm"), h["topk_hits_z"], h["brier"] - h["brier_uniform"]])
    ens = r["ensemble"]
    eh = ens["holdout_metrics"]
    rows.append(["ENSEMBLE", None, eh["loglik_gain_per_draw"], ens["dm_vs_uniform"]["stat"],
                 ens["dm_vs_uniform"]["p_value"], None, eh["topk_hits_z"], eh["brier"] - eh["brier_uniform"]])
    s += _table(["Model", "Tuning gain", "Holdout gain", "DM stat", "DM p", "Holm p", "Top-6 hits z",
                 "Brier − uniform"], rows) + "\n\n"
    s += ("**Evidence of overfitting:** compare tuning and holdout gains. A model whose tuning gain is positive but "
          "holdout gain is ≤ 0 learned noise.\n\n")
    s += "## Calibration (ensemble, holdout)\n\n"
    cal = ens["calibration_holdout"]
    s += f"Expected calibration error {cal['ece']:.5f}; calibration chi-square p = {cal['p_value']:.3f}.\n\n"
    s += _table(["Bin", "Mean predicted", "Observed rate", "n"],
                [[f"{b.get('p_lo', b['p_mean']):.4f}–{b.get('p_hi', b['p_mean']):.4f}", b["p_mean"], b["y_rate"], b["n"]]
                 for b in cal["bins"]]) + "\n\n"
    rob = r.get("robustness", {})
    if rob.get("fair_lottery_simulation"):
        f = rob["fair_lottery_simulation"]
        s += "## Fair-lottery simulation (selection-aware null)\n\n"
        s += (f"The complete cheap-model pipeline was rerun on {f['trials']} simulated fair datasets of identical size. "
              f"Ensemble holdout gain: observed {f['ensemble_observed_gain']:+.5f} vs null mean "
              f"{f['ensemble_null_mean']:+.5f} (95th pct {f['ensemble_null_q95']:+.5f}), p = {f['ensemble_p_value']:.3f}. "
              f"Best single model: observed {f['best_single_observed_gain']:+.5f} vs null 95th pct "
              f"{f['best_single_null_q95']:+.5f}, p = {f['best_single_p_value']:.3f}.\n\n")
    if rob.get("time_shuffle_permutation"):
        s += "## Time-shuffle permutation test (temporal structure)\n\n"
        s += _table(["Model", "Observed gain", "Null mean", "Null SD", "p", "Trials"],
                    [[n, x["observed_gain"], x["null_mean"], x["null_sd"], x["p_value"], x["trials"]]
                     for n, x in rob["time_shuffle_permutation"].items()]) + "\n\n"
    if rob.get("time_shuffle_permutation_note"):
        s += "## Time-shuffle permutation test\n\n" + rob["time_shuffle_permutation_note"] + ".\n\n"
    if rob.get("power_analysis"):
        s += "## Statistical power (what this sample could detect)\n\n"
        s += _table(["Bias", "Detection rate (α=0.05)"], [[x["description"], x["detection_rate"]]
                                                          for x in rob["power_analysis"]]) + "\n\n"
        s += ("A bias too small to detect at this sample size cannot be exploited reliably either; failing to "
              "reject randomness is therefore bounded by this power.\n\n")
    if rob.get("seed_stability"):
        s += "## Model stability across random seeds\n\n"
        s += _table(["Model", "Seeds", "Mean gain", "SD"], [[n, x["seeds"], x["gain_mean"], x["gain_sd"]]
                                                           for n, x in rob["seed_stability"].items()]) + "\n\n"
    pr = r.get("promotion", {})
    s += "## Model promotion\n\n" + f"Promoted: **{pr.get('promoted')}** — {pr.get('reason')}\n\n"
    s += "## Assessment of genuine predictive advantage\n\n" + verdicts(r)["prediction"] + "\n"
    return s


def report_e(r: dict) -> str:
    s = _header(r, "REPORT E — FINAL ALGORITHM AND IMPLEMENTATION")
    s += ("Full installation, architecture, configuration, data-format, testing and troubleshooting documentation is "
          "in `README.md` and `docs/ARCHITECTURE.md`. This report records the exact configuration and resources of "
          "this run.\n\n")
    s += "## Reproduce this run\n\n"
    s += (f"```\n.venv\\Scripts\\python -m omniscience run --mode {r['meta']['mode']} --seed {r['meta']['seed']}\n```\n\n"
          f"Configuration snapshot: `{r['experiment_dir']}/config_snapshot.yaml`; log: `{r['experiment_dir']}/run.log`; "
          "checkpoints: `checkpoints/`. Identical data fingerprint + config + seed reproduces identical results.\n\n")
    s += "## Final ensemble specification\n\n```json\n" + json.dumps({
        "eligible": r["ensemble"]["eligible"], "weights": r["ensemble"]["final_weights"],
        "params": r["ensemble"]["params"],
        "models": {n: r["tuning"][n]["chosen_params"] for n in r["ensemble"]["eligible"]}}, indent=2) + "\n```\n\n"
    s += "## Computation log (resources by stage)\n\n"
    s += _table(["Stage", "Elapsed s", "RSS MB", "CPU % (proc)", "Mem avail GB"],
                [[x["stage"], x["elapsed_s"], x.get("rss_mb"), x.get("cpu_percent_process"), x.get("mem_available_gb")]
                 for x in r.get("resources", [])]) + "\n\n"
    s += f"System: {json.dumps(r['meta']['system'])}\n\n"
    s += ("## Prediction output format\n\n`predictions/<cutoff>_<experiment>.json` (full structure) and "
          "`..._numbers.csv` / `..._combinations.csv` (tabular). Fields are documented in README §Outputs.\n")
    return s


def write_reports(results: dict, reports_root: Path, predictions_root: Path) -> dict[str, str]:
    eid = results["meta"]["experiment_id"]
    rdir = Path(reports_root) / eid
    rdir.mkdir(parents=True, exist_ok=True)
    files = {}
    for key, fn in (("A_dataset_intelligence", report_a), ("B_algorithmic_discoveries", report_b),
                    ("C_predictive_results", report_c), ("D_reliability_assessment", report_d),
                    ("E_implementation", report_e)):
        p = rdir / f"REPORT_{key}.md"
        p.write_text(fn(results), encoding="utf-8")
        files[key] = str(p)
    dump_json(results, rdir / "results.json")
    files["results"] = str(rdir / "results.json")
    pdir = Path(predictions_root)
    pdir.mkdir(parents=True, exist_ok=True)
    stem = f"{results['meta']['dataset_cutoff']}_{eid}"
    pred = {"meta": results["meta"], "verdict": verdicts(results), "prediction": results["prediction"],
            "validation": {"ensemble_holdout": results["ensemble"]["holdout_metrics"],
                           "ensemble_dm_vs_uniform": results["ensemble"]["dm_vs_uniform"],
                           "ensemble_gain_ci95": results["ensemble"]["gain_ci95"],
                           "calibration_ece": results["ensemble"]["calibration_holdout"]["ece"]},
            "limitations": "See Report C. No guarantee of any outcome; fair-draw odds are 1 in "
                           f"{results['meta']['n_combinations']:,} per combination."}
    dump_json(pred, pdir / f"{stem}.json")
    with open(pdir / f"{stem}_numbers.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["rank", "number", "probability", "uniform_probability", "lift", "historical_frequency",
                    "recent_frequency", "conditional_given_last", "model_min", "model_max", "stability_sd"])
        for i, x in enumerate(results["prediction"]["numbers"], 1):
            w.writerow([i, x["number"], x["probability"], x["uniform_probability"], x["lift_vs_uniform"],
                        x["historical_frequency"], x["recent_frequency"], x["conditional_probability_given_last_draw"],
                        x["model_range"][0], x["model_range"][1], x["stability_sd_last20"]])
    with open(pdir / f"{stem}_combinations.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["rank", "combination", "probability", "uniform_probability", "lift"])
        for i, c in enumerate(results["prediction"]["combinations"], 1):
            w.writerow([i, "-".join(f"{n:02d}" for n in c["numbers"]), c["probability"], c["uniform_probability"],
                        c["lift_vs_uniform"]])
    files["prediction"] = str(pdir / f"{stem}.json")
    return files
