import itertools
import math

import numpy as np
import pytest

from omniscience.ensemble.adaptive import fixed_share_ensemble
from omniscience.ingestion.schedule import DrawSchedule, missing_scheduled_dates
from omniscience.mathematics.nonlinear import dfa_alpha, permutation_entropy, surrogate_tests
from omniscience.mathematics.randomness import exact_sum_distribution, run_battery, tail_pvalue
from omniscience.simulation.generators import biased_draws, to_indicator, uniform_draws, uniform_indicator
from omniscience.validation.metrics import bernoulli_loglik, calibration, summarise
from omniscience.validation.significance import (benjamini_hochberg, block_bootstrap_ci, diebold_mariano, holm,
                                                 mc_pvalue)


def test_exact_sum_distribution_matches_bruteforce():
    sums, pmf = exact_sum_distribution(10, 3)
    brute = np.bincount([sum(c) for c in itertools.combinations(range(1, 11), 3)])
    brute = brute[brute > 0] / brute.sum()
    assert np.allclose(pmf, brute)
    s58, p58 = exact_sum_distribution(58, 6)
    assert math.isclose((s58 * p58).sum(), 6 * 59 / 2, rel_tol=1e-12)


def test_metrics_zero_gain_for_uniform(rng):
    Y = uniform_indicator(100, 58, 6, rng).astype(float)
    m = summarise(np.full(Y.shape, 6 / 58), Y, 6)
    assert abs(m["loglik_gain_per_draw"]) < 1e-12 and abs(m["set_loglik_gain"]) < 1e-9


def test_dm_detects_and_rejects(rng):
    assert diebold_mariano(rng.normal(0.2, 1, 2000))["p_value"] < 0.001
    assert diebold_mariano(rng.normal(0.0, 1, 2000))["p_value"] > 0.001
    lo, hi = block_bootstrap_ci(rng.normal(1.0, 1, 500), rng, n_boot=500)
    assert lo < 1.0 < hi


def test_multiple_testing_corrections():
    p = {"a": 0.001, "b": 0.02, "c": 0.04, "d": 0.5}
    h, b = holm(p), benjamini_hochberg(p)
    assert h["a"] == pytest.approx(0.004) and h["d"] == 1.0 or h["d"] >= 0.5
    assert all(h[k] >= p[k] and b[k] >= p[k] for k in p)
    assert all(b[k] <= h[k] + 1e-12 for k in p)


def test_mc_and_tail_pvalues(rng):
    null = rng.chisquare(10, 999)
    assert mc_pvalue(1e9, null) == pytest.approx(1 / 1000)
    p, how = tail_pvalue(60.0, null, "greater")
    assert p < 1e-5 and "tail" in how
    p2, how2 = tail_pvalue(10.0, null, "greater")
    assert how2 == "monte_carlo" and 0.2 < p2 < 0.8


def test_battery_calibrated_on_fair_and_detects_bias(rng):
    D = uniform_draws(800, 58, 6, rng)
    res = {t.name: t.p_value for t in run_battery(to_indicator(D, 58), D, 58, 6, 1, 49, rng, True)}
    assert min(res.values()) > 1e-4        # no absurd p-values on fair data
    Db, _ = biased_draws(1500, 58, 6, rng, n_biased=5, strength=0.8)
    res_b = {t.name: t.p_value for t in run_battery(to_indicator(Db, 58), Db, 58, 6, 1, 49, rng, True)}
    assert res_b["frequency_uniformity"] < 1e-3
    assert res_b["pair_cooccurrence"] > 1e-3    # pair test is conditional on marginals: not confounded


def test_nonlinear_stats_sane(rng):
    x = rng.normal(size=1500)
    assert 0.35 < dfa_alpha(x) < 0.65
    assert permutation_entropy(x, 4) > 0.98
    out = surrogate_tests({"noise": x}, 19, rng, include_expensive=False)
    assert all(0 < t.p_value <= 1 for t in out)


def test_ensemble_weights_follow_performance(rng):
    T, N, k = 300, 20, 4
    w = np.ones(N)
    w[:3] = 2.0
    Y = to_indicator(np.argsort(-(rng.random((T, N)) ** (1 / w)), axis=1)[:, :k], N).astype(float)
    good = np.tile(w / w.sum() * k, (T, 1))
    bad = np.tile(np.roll(w / w.sum() * k, 10), (T, 1))
    res = fixed_share_ensemble({"uniform": np.full((T, N), k / N), "good": good, "bad": bad}, Y)
    assert np.allclose(res.W.sum(axis=1), 1)
    assert res.final_weights["good"] > res.final_weights["bad"]
    assert np.allclose(res.P.sum(axis=1), k)


def test_calibration_perfect_model(rng):
    p = np.full((2000, 10), 0.3)
    y = (rng.random((2000, 10)) < 0.3).astype(float)
    c = calibration(p, y)
    assert c["ece"] < 0.02


def test_schedule_next_draw_and_missing():
    from datetime import datetime, timezone
    s = DrawSchedule(["TUE", "FRI", "SUN"], "21:00", 8)
    now = datetime(2026, 11, 27, 13, 0, tzinfo=timezone.utc)   # Fri 21:00 PHT
    nd = s.next_draw(now)
    assert nd.weekday() == 6 and nd.hour == 21                 # Sunday (Friday's draw is not in the future)
    import pandas as pd
    dates = pd.to_datetime(["2026-11-03", "2026-11-06", "2026-11-10"]).values
    assert missing_scheduled_dates(dates, [1, 4, 6]) == ["2026-11-08"]
