"""Statistical significance, resampling and multiple-testing corrections."""
from __future__ import annotations

import math

import numpy as np
from scipy import stats


def newey_west_var(d: np.ndarray, lag: int | None = None) -> float:
    """HAC (Newey-West) long-run variance of a series."""
    d = np.asarray(d, dtype=float)
    T = len(d)
    if T < 2:
        return float("nan")
    lag = int(lag if lag is not None else max(1, round(T ** (1 / 3))))
    x = d - d.mean()
    v = x @ x / T
    for L in range(1, min(lag, T - 1) + 1):
        g = x[L:] @ x[:-L] / T
        v += 2 * (1 - L / (lag + 1)) * g
    return float(max(v, 1e-300))


def diebold_mariano(d: np.ndarray, alternative: str = "greater") -> dict:
    """Test mean(d) = 0 for a loss/score differential series with HAC variance.

    d_t = score_model(t) - score_baseline(t); 'greater' tests whether the model is better.
    """
    d = np.asarray(d, dtype=float)
    T = len(d)
    if T < 10:
        return {"stat": float("nan"), "p_value": 1.0, "mean": float(d.mean()) if T else 0.0, "n": T}
    se = math.sqrt(newey_west_var(d) / T)
    stat = d.mean() / se if se > 0 else 0.0
    if alternative == "greater":
        p = stats.norm.sf(stat)
    elif alternative == "less":
        p = stats.norm.cdf(stat)
    else:
        p = 2 * stats.norm.sf(abs(stat))
    return {"stat": float(stat), "p_value": float(p), "mean": float(d.mean()), "se": float(se), "n": T}


def block_bootstrap_ci(d: np.ndarray, rng: np.random.Generator, n_boot: int = 2000, block: int = 10,
                       level: float = 0.95) -> tuple[float, float]:
    """Moving-block bootstrap confidence interval for the mean."""
    d = np.asarray(d, dtype=float)
    T = len(d)
    if T < 2:
        return (float("nan"), float("nan"))
    block = max(1, min(block, T))
    nb = int(math.ceil(T / block))
    starts = rng.integers(0, T - block + 1, size=(n_boot, nb))
    offs = np.arange(block)
    idx = (starts[:, :, None] + offs[None, None, :]).reshape(n_boot, -1)[:, :T]
    means = d[idx].mean(axis=1)
    a = (1 - level) / 2
    return float(np.quantile(means, a)), float(np.quantile(means, 1 - a))


def holm(pvals: dict[str, float]) -> dict[str, float]:
    """Holm-Bonferroni adjusted p-values (family-wise error control)."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    out, running = {}, 0.0
    for i, (k, p) in enumerate(items):
        adj = min(1.0, (m - i) * p)
        running = max(running, adj)
        out[k] = running
    return out


def benjamini_hochberg(pvals: dict[str, float]) -> dict[str, float]:
    """BH adjusted p-values (false-discovery-rate control)."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    adj = [0.0] * m
    prev = 1.0
    for i in range(m - 1, -1, -1):
        k, p = items[i]
        prev = min(prev, p * m / (i + 1))
        adj[i] = prev
    return {items[i][0]: float(min(1.0, adj[i])) for i in range(m)}


def binomial_hits_test(total_hits: float, n_draws: int, mean: float, var: float) -> dict:
    z = (total_hits - n_draws * mean) / math.sqrt(n_draws * var) if n_draws else 0.0
    return {"z": float(z), "p_value": float(stats.norm.sf(z))}


def mc_pvalue(observed: float, null_samples: np.ndarray, alternative: str = "greater") -> float:
    """Monte Carlo p-value with the +1 correction (never exactly 0)."""
    null_samples = np.asarray(null_samples, dtype=float)
    n = len(null_samples)
    if alternative == "greater":
        c = np.sum(null_samples >= observed)
    elif alternative == "less":
        c = np.sum(null_samples <= observed)
    else:
        med = np.median(null_samples)
        c = np.sum(np.abs(null_samples - med) >= abs(observed - med))
    return float((c + 1) / (n + 1))
