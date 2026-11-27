"""Proper scoring rules and calibration diagnostics for k-subset predictions."""
from __future__ import annotations

import math

import numpy as np
from scipy import stats

from ..probability.engine import CBDistribution, uniform_set_logprob

EPS = 1e-12


def bernoulli_loglik(P: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """Per-draw sum over numbers of log Bernoulli likelihood (higher is better)."""
    P = np.clip(P, EPS, 1 - EPS)
    return (Y * np.log(P) + (1 - Y) * np.log(1 - P)).sum(axis=-1)


def brier(P: np.ndarray, Y: np.ndarray) -> np.ndarray:
    return ((P - Y) ** 2).mean(axis=-1)


def topk_hits(P: np.ndarray, Y: np.ndarray, k: int) -> np.ndarray:
    top = np.argsort(-P, axis=-1, kind="stable")[..., :k]
    return np.take_along_axis(Y, top, axis=-1).sum(axis=-1)


def mean_rank_percentile(P: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """Average percentile rank (0 = top) of the drawn numbers under the predicted ordering.
    0.5 is expected under random ranking (a ranked-probability style score)."""
    N = P.shape[-1]
    ranks = np.argsort(np.argsort(-P, axis=-1, kind="stable"), axis=-1)
    return (ranks * Y).sum(axis=-1) / Y.sum(axis=-1) / (N - 1)


def set_loglik(P: np.ndarray, Y: np.ndarray, k: int) -> np.ndarray:
    """log P(actual draw) under the CB joint fitted to each prediction's marginals."""
    out = np.empty(P.shape[0])
    for t in range(P.shape[0]):
        d = CBDistribution(P[t], k)
        out[t] = d.set_logprob(np.flatnonzero(Y[t]))
    return out


def hits_expectation(N: int, k: int) -> tuple[float, float]:
    """Mean and variance of |top-k ∩ draw| under a fair draw (hypergeometric)."""
    rv = stats.hypergeom(N, k, k)
    return float(rv.mean()), float(rv.var())


def calibration(P: np.ndarray, Y: np.ndarray, n_bins: int = 10) -> dict:
    """Reliability table on quantile bins of predicted probability, ECE and a chi-square test."""
    p = P.ravel()
    y = Y.ravel().astype(float)
    if np.ptp(p) < 1e-12:
        return {"ece": float(abs(p.mean() - y.mean())), "bins": [{"p_mean": float(p.mean()), "y_rate": float(y.mean()),
                "n": int(len(p))}], "chi2": 0.0, "p_value": 1.0, "degenerate": True}
    edges = np.unique(np.quantile(p, np.linspace(0, 1, n_bins + 1)))
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, len(edges) - 2)
    bins, ece, chi2 = [], 0.0, 0.0
    for b in range(len(edges) - 1):
        m = idx == b
        if not m.any():
            continue
        pm, ym, n = float(p[m].mean()), float(y[m].mean()), int(m.sum())
        bins.append({"p_lo": float(edges[b]), "p_hi": float(edges[b + 1]), "p_mean": pm, "y_rate": ym, "n": n})
        ece += n / len(p) * abs(pm - ym)
        expv = n * pm
        var = n * pm * (1 - pm)
        if var > 0:
            chi2 += (y[m].sum() - expv) ** 2 / var
    dof = max(len(bins), 1)
    return {"ece": float(ece), "bins": bins, "chi2": float(chi2), "p_value": float(stats.chi2.sf(chi2, dof)),
            "degenerate": False}


def summarise(P: np.ndarray, Y: np.ndarray, k: int, with_set_ll: bool = True) -> dict:
    """Aggregate metrics for a block of predictions, including uniform-relative quantities."""
    T, N = P.shape
    base = np.full_like(P, k / N)
    ll = bernoulli_loglik(P, Y)
    ll0 = bernoulli_loglik(base, Y)
    hits = topk_hits(P, Y, k)
    mh, vh = hits_expectation(N, k)
    out = {
        "n_draws": int(T),
        "log_loss": float(-ll.mean() / N),
        "log_loss_uniform": float(-ll0.mean() / N),
        "loglik_gain_per_draw": float((ll - ll0).mean()),     # nats per draw vs uniform
        "brier": float(brier(P, Y).mean()),
        "brier_uniform": float(brier(base, Y).mean()),
        "topk_hits_mean": float(hits.mean()),
        "topk_hits_expected": mh,
        "topk_hits_z": float((hits.sum() - T * mh) / math.sqrt(T * vh)) if T else 0.0,
        "mean_rank_percentile": float(mean_rank_percentile(P, Y).mean()),
        "calibration_ece": calibration(P, Y)["ece"],
    }
    if with_set_ll:
        sll = set_loglik(P, Y, k)
        u = uniform_set_logprob(N, k)
        out["set_loglik_mean"] = float(sll.mean())
        out["set_loglik_uniform"] = float(u)
        out["set_loglik_gain"] = float(sll.mean() - u)
    return out
