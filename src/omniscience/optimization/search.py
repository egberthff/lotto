"""Hyperparameter search on the tuning segment with adaptive stopping.

Only draws in [warmup, tune_end) are used to score candidates, so the holdout
segment remains untouched by model selection. Selection is conservative: the
simplest/default configuration is kept unless a candidate beats it by more than
one standard error (the "one-SE rule"), limiting selection-induced overfitting.
"""
from __future__ import annotations

import copy
import itertools
import logging
import math
import time
from typing import Any

import numpy as np

from ..features.engineering import FeatureCache
from ..validation.backtest import run_models
from ..validation.metrics import bernoulli_loglik

log = logging.getLogger(__name__)


def candidate_grid(space: dict[str, list[Any]], rng: np.random.Generator, max_trials: int) -> list[dict[str, Any]]:
    keys = sorted(space)
    combos = [dict(zip(keys, vals)) for vals in itertools.product(*(space[k] for k in keys))]
    if len(combos) > max_trials:
        idx = rng.choice(len(combos), size=max_trials, replace=False)
        combos = [combos[i] for i in idx]
    else:
        rng.shuffle(combos)
    return combos


def tune_model(name: str, spec: dict[str, Any], X: np.ndarray, feats: FeatureCache, start: int, end: int,
               refit_every: int, window: int | None, seed: int, data_fp: str, cache_dir,
               max_trials: int = 30, patience: int = 10, min_delta: float = 1e-4,
               time_budget_s: float | None = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    space = spec.get("search") or {}
    Y = X[start:end].astype(float)
    k, N = feats.k, X.shape[1]
    ll0 = bernoulli_loglik(np.full(Y.shape, k / N), Y)

    def score(s: dict) -> tuple[float, float]:
        run = run_models({name: s}, X, feats, start, end, refit_every, window, seed, data_fp, cache_dir)[name]
        d = bernoulli_loglik(run.P, Y) - ll0
        return float(d.mean()), float(d.std(ddof=1) / math.sqrt(len(d)))

    base_spec = {k_: v for k_, v in spec.items() if k_ != "search"}
    default_score, default_se = score(base_spec)
    trials = [{"params": dict(base_spec.get("params", {})), "score": default_score, "se": default_se, "default": True}]
    if not space:
        return base_spec, trials
    rng = np.random.default_rng(seed + 7919)
    best_score, best_spec, since = default_score, base_spec, 0
    t0 = time.time()
    for cand in candidate_grid(space, rng, max_trials):
        s = copy.deepcopy(base_spec)
        s["params"] = {**s.get("params", {}), **cand}
        sc, se = score(s)
        trials.append({"params": s["params"], "score": sc, "se": se, "default": False})
        if sc > best_score + min_delta:
            best_score, best_spec, since = sc, s, 0
        else:
            since += 1
        if since >= patience:
            log.info("tune %s: adaptive stop after %d trials without improvement", name, since)
            break
        if time_budget_s and time.time() - t0 > time_budget_s:
            log.info("tune %s: time budget reached", name)
            break
    # one-SE rule: keep the default unless the best clearly beats it
    if best_spec is not base_spec and best_score - default_score <= default_se:
        log.info("tune %s: best %.5f within 1 SE of default %.5f -> keep default", name, best_score, default_score)
        best_spec = base_spec
    return best_spec, trials
