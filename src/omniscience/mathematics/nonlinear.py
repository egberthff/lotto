"""Nonlinear dynamics, chaos and complexity diagnostics with surrogate testing.

Estimators such as Lyapunov exponents, recurrence determinism or fractal
dimensions return a number for *any* series, including pure noise. They are
therefore never interpreted in isolation: each statistic is compared with its
distribution over shuffled surrogates (which preserve the marginal distribution
exactly and destroy all temporal structure). Only a significant departure from
the surrogates is evidence of nonlinear/deterministic structure.

Series analysed are scalar projections of the draw sequence (e.g. draw sums).
"""
from __future__ import annotations

import math
from typing import Callable

import numpy as np

from ..validation.significance import mc_pvalue
from .randomness import TestResult, tail_pvalue


def embed(x: np.ndarray, m: int, tau: int = 1) -> np.ndarray:
    n = len(x) - (m - 1) * tau
    return np.stack([x[i * tau:i * tau + n] for i in range(m)], axis=1)


def permutation_entropy(x: np.ndarray, order: int = 4, tau: int = 1) -> float:
    """Normalised Bandt–Pompe permutation entropy (1 = maximally random ordinal patterns)."""
    E = embed(x + 1e-9 * np.arange(len(x)), order, tau)  # deterministic tie-break
    pats = np.argsort(E, axis=1, kind="stable")
    codes = (pats * (order ** np.arange(order))).sum(axis=1)
    _, cnt = np.unique(codes, return_counts=True)
    p = cnt / cnt.sum()
    return float(-(p * np.log(p)).sum() / math.log(math.factorial(order)))


def sample_entropy(x: np.ndarray, m: int = 2, r: float = 0.2) -> float:
    x = (x - x.mean()) / (x.std() + 1e-12)
    def _count(mm):
        E = embed(x, mm)
        c = 0
        for i in range(len(E) - 1):
            d = np.max(np.abs(E[i + 1:] - E[i]), axis=1)
            c += int((d <= r).sum())
        return c
    B, A = _count(m), _count(m + 1)
    return float(-math.log(A / B)) if A > 0 and B > 0 else float("inf")


def dfa_alpha(x: np.ndarray, scales: np.ndarray | None = None) -> float:
    """Detrended fluctuation analysis exponent (0.5 for uncorrelated noise)."""
    y = np.cumsum(x - x.mean())
    n = len(y)
    if scales is None:
        scales = np.unique(np.floor(np.logspace(np.log10(8), np.log10(n // 4), 12)).astype(int))
    F = []
    for s in scales:
        nseg = n // s
        if nseg < 2:
            continue
        segs = y[: nseg * s].reshape(nseg, s)
        t = np.arange(s)
        A = np.vstack([t, np.ones(s)]).T
        coef, *_ = np.linalg.lstsq(A, segs.T, rcond=None)
        resid = segs.T - A @ coef
        F.append((s, math.sqrt((resid ** 2).mean())))
    F = np.array(F)
    return float(np.polyfit(np.log(F[:, 0]), np.log(F[:, 1]), 1)[0])


def higuchi_fd(x: np.ndarray, kmax: int = 10) -> float:
    """Higuchi fractal dimension (≈2 for white noise, ≈1 for smooth curves)."""
    n = len(x)
    L = []
    for k in range(1, kmax + 1):
        Lk = []
        for m in range(k):
            idx = np.arange(m, n, k)
            if len(idx) < 2:
                continue
            Lm = np.abs(np.diff(x[idx])).sum() * (n - 1) / ((len(idx) - 1) * k) / k
            Lk.append(Lm)
        L.append(np.mean(Lk))
    ks = np.arange(1, kmax + 1)
    return float(-np.polyfit(np.log(ks), np.log(L), 1)[0])


def rqa_determinism(x: np.ndarray, m: int = 3, tau: int = 1, recurrence_rate: float = 0.05,
                    lmin: int = 2, max_points: int = 1500) -> float:
    """Recurrence quantification: fraction of recurrence points on diagonal lines (DET)."""
    x = x[-max_points:]
    E = embed((x - x.mean()) / (x.std() + 1e-12), m, tau)
    D = np.max(np.abs(E[:, None, :] - E[None, :, :]), axis=2)
    n = len(E)
    iu = np.triu_indices(n, 1)
    eps = np.quantile(D[iu], recurrence_rate)
    R = D <= eps
    np.fill_diagonal(R, False)
    total = R[iu].sum()
    if total == 0:
        return 0.0
    det_pts = 0
    for off in range(1, n):
        diag = np.diagonal(R, off).astype(np.int8)
        if not diag.any():
            continue
        padded = np.concatenate([[0], diag, [0]])
        dif = np.diff(padded)
        starts, ends = np.flatnonzero(dif == 1), np.flatnonzero(dif == -1)
        lens = ends - starts
        det_pts += lens[lens >= lmin].sum()
    return float(det_pts / total)


def lyapunov_rosenstein(x: np.ndarray, m: int = 4, tau: int = 1, horizon: int = 8, theiler: int = 10,
                        max_points: int = 1200) -> float:
    """Largest Lyapunov exponent estimate (Rosenstein). Positive values arise for noise too:
    interpret only relative to surrogates."""
    x = x[-max_points:]
    E = embed((x - x.mean()) / (x.std() + 1e-12), m, tau)
    n = len(E) - horizon
    if n < 50:
        return float("nan")
    D = np.sqrt(((E[:n, None, :] - E[None, :n, :]) ** 2).sum(axis=2))
    for i in range(n):
        D[i, max(0, i - theiler):i + theiler + 1] = np.inf
    nn = np.argmin(D, axis=1)
    div = []
    for h in range(horizon + 1):
        d = np.linalg.norm(E[np.arange(n) + h] - E[nn + h], axis=1)
        div.append(np.mean(np.log(d + 1e-12)))
    return float(np.polyfit(np.arange(horizon + 1), div, 1)[0])


def bds_statistic(x: np.ndarray, m: int = 3, eps_sd: float = 0.7, max_points: int = 1200) -> float:
    """BDS statistic numerator C_m(ε) - C_1(ε)^m (scaled by √n); 0 in expectation for i.i.d. data."""
    x = x[-max_points:]
    x = (x - x.mean()) / (x.std() + 1e-12)
    eps = eps_sd
    n = len(x) - m + 1
    A = np.abs(x[:, None] - x[None, :]) <= eps
    iu = np.triu_indices(n, 1)
    c1 = A[: n, : n][iu].mean()
    B = np.ones((n, n), dtype=bool)
    for j in range(m):
        B &= A[j:j + n, j:j + n]
    cm = B[iu].mean()
    return float(math.sqrt(n) * (cm - c1 ** m))


def symbolic_transition_chi2(x: np.ndarray, n_symbols: int = 4) -> float:
    """Symbolic dynamics: quantile-coded series, chi-square of the symbol transition table."""
    q = np.quantile(x, np.linspace(0, 1, n_symbols + 1)[1:-1])
    s = np.searchsorted(q, x, side="right")
    M = np.zeros((n_symbols, n_symbols))
    np.add.at(M, (s[:-1], s[1:]), 1)
    exp = M.sum(axis=1, keepdims=True) * M.sum(axis=0, keepdims=True) / M.sum()
    m = exp > 0
    return float(((M[m] - exp[m]) ** 2 / exp[m]).sum())


def lag1_autocorr(x: np.ndarray) -> float:
    xc = x - x.mean()
    return float((xc[1:] @ xc[:-1]) / (xc @ xc))


NONLINEAR_STATS: dict[str, tuple[Callable[[np.ndarray], float], str, str, bool]] = {
    # name: (function, alternative, description, expensive)
    "autocorrelation_lag1": (lambda x: abs(lag1_autocorr(x)), "greater", "|lag-1 autocorrelation|", False),
    "permutation_entropy": (lambda x: permutation_entropy(x, 4), "less",
                            "Bandt–Pompe permutation entropy, order 4 (lower = ordinal structure)", False),
    "dfa_exponent": (lambda x: abs(dfa_alpha(x) - 0.5), "greater",
                     "|DFA exponent - 0.5| (long-range correlation)", False),
    "higuchi_fractal_dim": (lambda x: abs(higuchi_fd(x) - 2.0), "greater",
                            "|Higuchi fractal dimension - 2|", False),
    "symbolic_dynamics": (symbolic_transition_chi2, "greater", "Quartile-symbol transition chi-square", False),
    "sample_entropy": (lambda x: sample_entropy(x[-800:], 2, 0.2), "less",
                       "Sample entropy m=2 r=0.2 (lower = more regularity)", True),
    "rqa_determinism": (rqa_determinism, "greater", "Recurrence determinism (DET) at 5% recurrence rate", True),
    "lyapunov_exponent": (lyapunov_rosenstein, "less",
                          "Largest Lyapunov exponent (lower than surrogates = predictable divergence)", True),
    "bds": (lambda x: abs(bds_statistic(x)), "greater", "|BDS statistic| m=3 (nonlinear dependence)", True),
}


def surrogate_tests(series: dict[str, np.ndarray], n_surrogates: int, rng: np.random.Generator,
                    include_expensive: bool = True, n_surrogates_expensive: int | None = None,
                    progress=None) -> list[TestResult]:
    out = []
    for sname, x in series.items():
        x = np.asarray(x, dtype=float)
        for name, (fn, alt, desc, expensive) in NONLINEAR_STATS.items():
            if expensive and not include_expensive:
                continue
            ns = n_surrogates_expensive if (expensive and n_surrogates_expensive) else n_surrogates
            obs = fn(x)
            null = np.array([fn(rng.permutation(x)) for _ in range(ns)])
            null = null[np.isfinite(null)]
            p, how = tail_pvalue(obs, null, alt) if len(null) > 2 else (1.0, "insufficient surrogates")
            out.append(TestResult(f"{name}[{sname}]", "nonlinear", float(obs), p,
                                  f"shuffle surrogates (n={ns})", desc, alt, None,
                                  {"p_method": how, "surrogate_mean": float(null.mean()) if len(null) else None,
                                   "surrogate_sd": float(null.std()) if len(null) else None}))
            if progress:
                progress(f"{name}[{sname}]")
    return out
