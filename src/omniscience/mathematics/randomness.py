"""Randomness test battery for k-of-N draws without replacement.

Every statistic is evaluated against a Monte Carlo null built from fair
simulated draws with the *same* N, k and number of draws, so p-values are exact
up to simulation error and do not rely on asymptotic approximations that the
without-replacement structure would violate. Where a classical asymptotic
p-value exists it is reported alongside. All p-values are later corrected for
multiple testing (Benjamini–Hochberg) in the report.
"""
from __future__ import annotations

import math
import zlib
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
from scipy import stats

from ..simulation.generators import uniform_draws
from ..validation.significance import mc_pvalue

PRIMES = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97}


@dataclass
class TestResult:
    name: str
    category: str
    statistic: float
    p_value: float
    method: str
    description: str
    alternative: str = "greater"
    asymptotic_p: float | None = None
    detail: dict[str, Any] = field(default_factory=dict)
    p_adjusted: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items()}


# ---------------------------------------------------------------------------
# exact reference distributions
# ---------------------------------------------------------------------------
def exact_sum_distribution(N: int, k: int, min_number: int = 1) -> tuple[np.ndarray, np.ndarray]:
    """Exact pmf of the sum of a uniformly random k-subset of {min..min+N-1}."""
    vals = np.arange(min_number, min_number + N)
    maxs = int(vals[-k:].sum())
    # dp[j][s] = number of j-subsets with sum s (object dtype avoids overflow for big N)
    dp = [np.zeros(maxs + 1, dtype=object) for _ in range(k + 1)]
    dp[0][0] = 1
    for v in vals:
        for j in range(k, 0, -1):
            dp[j][v:] = dp[j][v:] + dp[j - 1][: maxs + 1 - v]
    counts = dp[k].astype(float)
    sums = np.arange(maxs + 1)
    pmf = counts / counts.sum()
    m = pmf > 0
    return sums[m], pmf[m]


def hypergeom_class_pmf(N: int, k: int, n_class: int) -> np.ndarray:
    return stats.hypergeom(N, n_class, k).pmf(np.arange(k + 1))


# ---------------------------------------------------------------------------
# statistic functions: f(X, D) -> float, X (T,N) indicator, D (T,k) 0-based draw-order indices
# ---------------------------------------------------------------------------
class Battery:
    def __init__(self, N: int, k: int, min_number: int, T: int, draw_order_available: bool,
                 max_lag: int = 10, blocks: int = 4):
        self.N, self.k, self.mn, self.T = N, k, min_number, T
        self.vals = np.arange(min_number, min_number + N)
        self.base = k / N
        self.order = draw_order_available
        self.max_lag = max_lag
        self.blocks = blocks
        self.sum_support, self.sum_pmf = exact_sum_distribution(N, k, min_number)
        self.sum_cdf = np.cumsum(self.sum_pmf)
        self.sum_mu = k * self.vals.mean()
        self.sum_var = k * self.vals.var() * (N - k) / (N - 1)
        # per-draw overlap between two independent fair draws: hypergeometric(N, k, k)
        hg = stats.hypergeom(N, k, k)
        self.ov_mu, self.ov_var = float(hg.mean()), float(hg.var())
        self.adj_expect = (N - 1) * math.comb(N - 2, k - 2) / math.comb(N, k)
        self.class_defs = {
            "odd": self.vals % 2 == 1,
            "low_half": self.vals <= (self.vals.min() + self.vals.max()) / 2,
            "prime": np.array([v in PRIMES for v in self.vals]),
        }
        self.class_pmfs = {c: hypergeom_class_pmf(N, k, int(m.sum())) for c, m in self.class_defs.items()}
        self.mods = (3, 4, 5, 7, 10)
        self.stats: dict[str, tuple[Callable, str, str, str]] = {}
        self._register()

    # -- helpers ----------------------------------------------------------
    def _counts_chi2(self, counts: np.ndarray, expected: np.ndarray, corr: float = 1.0) -> float:
        m = expected > 0
        return float(((counts[m] - expected[m]) ** 2 / expected[m]).sum() * corr)

    def _corr(self) -> float:
        return (self.N - 1) / (self.N - self.k)

    # -- statistics ---------------------------------------------------------
    def s_freq_chi2(self, X, D):
        C = X.sum(axis=0)
        return self._counts_chi2(C, np.full(self.N, X.shape[0] * self.base), self._corr())

    def s_entropy_deficit(self, X, D):
        f = X.sum(axis=0) / X.sum()
        f = f[f > 0]
        return float(math.log(self.N) + (f * np.log(f)).sum())

    def _sums(self, X):
        return X @ self.vals

    def s_sum_mean_absz(self, X, D):
        s = self._sums(X)
        return float(abs(s.mean() - self.sum_mu) / math.sqrt(self.sum_var / len(s)))

    def s_sum_var_logratio(self, X, D):
        s = self._sums(X)
        return float(abs(math.log(max(s.var(), 1e-9) / self.sum_var)))

    def s_sum_ks(self, X, D):
        s = np.sort(self._sums(X))
        emp = np.searchsorted(s, self.sum_support, side="right") / len(s)
        return float(np.max(np.abs(emp - self.sum_cdf)))

    def _overlap_z(self, X, lag):
        ov = (X[lag:] * X[:-lag]).sum(axis=1)
        return (ov.mean() - self.ov_mu) / math.sqrt(self.ov_var / len(ov))

    def s_overlap_lag1_absz(self, X, D):
        return float(abs(self._overlap_z(X, 1)))

    def s_overlap_maxlag_absz(self, X, D):
        return float(max(abs(self._overlap_z(X, L)) for L in range(1, self.max_lag + 1)))

    def s_pair_chi2(self, X, D):
        """Pair co-occurrence beyond what the observed per-number frequencies imply."""
        Xf = X.astype(np.float64)
        Cm = Xf.T @ Xf
        iu = np.triu_indices(self.N, 1)
        obs = Cm[iu]
        f = Xf.sum(axis=0)
        f = f / f.sum()
        ff = np.outer(f, f)[iu]
        exp = X.shape[0] * self.k * (self.k - 1) / 2 * ff / ff.sum()
        return float(((obs - exp) ** 2 / exp).sum())

    def s_transition_chi2(self, X, D):
        """Lag-1 contingency (independence of consecutive draws given marginal frequencies)."""
        Xf = X.astype(np.float64)
        M = Xf[:-1].T @ Xf[1:]
        exp = M.sum(axis=1, keepdims=True) * M.sum(axis=0, keepdims=True) / M.sum()
        m = exp > 0
        return float(((M[m] - exp[m]) ** 2 / exp[m]).sum())

    def s_gap_chi2(self, X, D):
        gaps = []
        for i in range(self.N):
            t = np.flatnonzero(X[:, i])
            if len(t) > 1:
                gaps.append(np.diff(t))
        g = np.concatenate(gaps) if gaps else np.array([1])
        cap = int(math.ceil(math.log(0.01) / math.log(1 - self.base)))  # tail bin holds ~1%
        obs = np.bincount(np.minimum(g, cap), minlength=cap + 1)[1:]
        q = 1 - self.base
        pm = np.array([q ** (j - 1) * self.base for j in range(1, cap)] + [q ** (cap - 1)])
        return self._counts_chi2(obs.astype(float), pm * len(g))

    def s_runs_absz(self, X, D):
        T = X.shape[0]
        n1 = X.sum(axis=0).astype(float)
        n0 = T - n1
        runs = 1 + (X[1:] != X[:-1]).sum(axis=0)
        mu = 1 + 2 * n1 * n0 / T
        var = 2 * n1 * n0 * (2 * n1 * n0 - T) / (T ** 2 * (T - 1))
        z = (runs - mu) / np.sqrt(np.maximum(var, 1e-12))
        return float(abs(z.sum() / math.sqrt(self.N)))

    def s_spectral_max_g(self, X, D):
        Xc = X - X.mean(axis=0)
        I = np.abs(np.fft.rfft(Xc, axis=0)[1:]) ** 2   # drop the zero frequency
        if X.shape[0] % 2 == 0:
            I = I[:-1]                                 # drop Nyquist
        g = I.max(axis=0) / np.maximum(I.sum(axis=0), 1e-12)
        return float(g.max())

    def _class_chi2(self, X, cls):
        cnt = X[:, self.class_defs[cls]].sum(axis=1)
        obs = np.bincount(cnt, minlength=self.k + 1).astype(float)
        exp = self.class_pmfs[cls] * X.shape[0]
        keep = exp >= 1
        # pool sparse cells into a tail cell
        o = np.append(obs[keep], obs[~keep].sum())
        e = np.append(exp[keep], exp[~keep].sum())
        return self._counts_chi2(o, e)

    def s_odd_count_chi2(self, X, D):
        return self._class_chi2(X, "odd")

    def s_low_high_chi2(self, X, D):
        return self._class_chi2(X, "low_half")

    def s_prime_count_chi2(self, X, D):
        return self._class_chi2(X, "prime")

    def _mod_chi2(self, X, m):
        C = X.sum(axis=0)
        res = self.vals % m
        obs = np.array([C[res == r].sum() for r in range(m)], dtype=float)
        exp = np.array([(res == r).sum() for r in range(m)]) * X.shape[0] * self.base
        return self._counts_chi2(obs, exp, self._corr())

    def s_consecutive_absz(self, X, D):
        adj = (X[:, 1:] * X[:, :-1]).sum(axis=1)
        # variance estimated from the exact null is not closed-form here; use MC p-value on |mean dev|
        return float(abs(adj.mean() - self.adj_expect))

    def s_compression(self, X, D):
        packed = np.packbits(X.astype(np.uint8), axis=1).tobytes()
        return float(len(zlib.compress(packed, 9)) / len(packed))

    def s_block_homogeneity(self, X, D):
        B = self.blocks
        edges = np.linspace(0, X.shape[0], B + 1).astype(int)
        tot = 0.0
        for b in range(B):
            Xb = X[edges[b]:edges[b + 1]]
            C = Xb.sum(axis=0)
            tot += self._counts_chi2(C, np.full(self.N, Xb.shape[0] * self.base), self._corr())
        # remove the overall-frequency component -> pure between-block heterogeneity
        return float(tot - self.s_freq_chi2(X, D))

    def s_cusum_sum(self, X, D):
        z = (self._sums(X) - self.sum_mu) / math.sqrt(self.sum_var)
        return float(np.max(np.abs(np.cumsum(z))) / math.sqrt(len(z)))

    def s_positional_chi2(self, X, D):
        """Position x number contingency chi-square (position effects beyond marginal frequency)."""
        M = np.zeros((D.shape[1], self.N))
        for j in range(D.shape[1]):
            M[j] = np.bincount(D[:, j], minlength=self.N)
        exp = M.sum(axis=1, keepdims=True) * M.sum(axis=0, keepdims=True) / M.sum()
        m = exp > 0
        return float(((M[m] - exp[m]) ** 2 / exp[m]).sum())

    def _register(self):
        R = self.stats
        R["frequency_uniformity"] = (self.s_freq_chi2, "distribution", "greater",
                                     "Chi-square of per-number counts (without-replacement corrected)")
        R["entropy_deficit"] = (self.s_entropy_deficit, "information", "greater",
                                "log N minus Shannon entropy of number frequencies")
        R["sum_mean"] = (self.s_sum_mean_absz, "distribution", "greater", "|z| of the mean draw sum vs exact mean")
        R["sum_variance"] = (self.s_sum_var_logratio, "distribution", "greater",
                             "|log ratio| of draw-sum variance to exact variance")
        R["sum_distribution_ks"] = (self.s_sum_ks, "distribution", "greater",
                                    "KS distance of draw sums to the exact sum distribution")
        R["repeat_lag1"] = (self.s_overlap_lag1_absz, "temporal", "greater",
                            "|z| of numbers repeated from the previous draw (hypergeometric expectation)")
        R["repeat_any_lag_1_10"] = (self.s_overlap_maxlag_absz, "temporal", "greater",
                                    "max |z| of overlap at lags 1..10 (delayed dependencies)")
        R["pair_cooccurrence"] = (self.s_pair_chi2, "structure", "greater",
                                  "Pair co-occurrence chi-square conditional on observed number frequencies")
        R["transition_matrix"] = (self.s_transition_chi2, "temporal", "greater",
                                  "Lag-1 N x N contingency chi-square given marginal frequencies (Markov dependence)")
        R["gap_distribution"] = (self.s_gap_chi2, "temporal", "greater",
                                 "Chi-square of reappearance gaps vs geometric law")
        R["runs"] = (self.s_runs_absz, "temporal", "greater", "Combined Wald–Wolfowitz runs |z| across numbers")
        R["spectral_peak"] = (self.s_spectral_max_g, "periodicity", "greater",
                              "Max Fisher g (periodogram peak share) across numbers")
        R["odd_even_split"] = (self.s_odd_count_chi2, "number_theory", "greater",
                               "Odd-count per draw vs hypergeometric")
        R["low_high_split"] = (self.s_low_high_chi2, "distribution", "greater", "Low-half count per draw vs hypergeometric")
        R["prime_count"] = (self.s_prime_count_chi2, "number_theory", "greater", "Prime count per draw vs hypergeometric")
        for m in self.mods:
            R[f"residue_mod_{m}"] = ((lambda X, D, m=m: self._mod_chi2(X, m)), "number_theory", "greater",
                                     f"Chi-square of residues mod {m} (corrected)")
        R["consecutive_numbers"] = (self.s_consecutive_absz, "structure", "greater",
                                    "|deviation| of adjacent-number pairs per draw from exact expectation")
        R["compressibility"] = (self.s_compression, "information", "less",
                                "zlib compression ratio of the draw matrix (lower = more structure)")
        R["regime_heterogeneity"] = (self.s_block_homogeneity, "drift", "greater",
                                     f"Between-block frequency heterogeneity across {self.blocks} eras")
        R["sum_cusum"] = (self.s_cusum_sum, "drift", "greater", "Max standardised CUSUM of draw sums")
        if self.order:
            R["positional_uniformity"] = (self.s_positional_chi2, "positional", "greater",
                                          "Position x number contingency chi-square (draw-order data only)")


def run_battery(X: np.ndarray, D: np.ndarray, N: int, k: int, min_number: int, n_sims: int,
                rng: np.random.Generator, draw_order_available: bool, progress=None) -> list[TestResult]:
    T = X.shape[0]
    bat = Battery(N, k, min_number, T, draw_order_available)
    names = list(bat.stats)
    obs = {n: bat.stats[n][0](X, D) for n in names}
    null = {n: np.empty(n_sims) for n in names}
    for s in range(n_sims):
        Ds = uniform_draws(T, N, k, rng)
        Xs = np.zeros((T, N), dtype=np.int8)
        Xs[np.repeat(np.arange(T), k), Ds.ravel()] = 1
        for n in names:
            null[n][s] = bat.stats[n][0](Xs, Ds)
        if progress and (s + 1) % max(1, n_sims // 10) == 0:
            progress(s + 1, n_sims)
    out = []
    for n in names:
        fn, cat, alt, desc = bat.stats[n]
        p, how = tail_pvalue(obs[n], null[n], alt)
        detail = {"p_method": how, "null_mean": float(null[n].mean()), "null_sd": float(null[n].std()),
                  "null_q95": float(np.quantile(null[n], 0.95 if alt == "greater" else 0.05))}
        asym = None
        if n == "frequency_uniformity":
            asym = float(stats.chi2.sf(obs[n], N - 1))
        elif n.startswith("residue_mod_"):
            asym = float(stats.chi2.sf(obs[n], int(n.split("_")[-1]) - 1))
        out.append(TestResult(n, cat, float(obs[n]), p, f"Monte Carlo ({n_sims} fair simulations)", desc, alt,
                              asym, detail))
    return out


def tail_pvalue(obs: float, null: np.ndarray, alternative: str, min_exceed: int = 10) -> tuple[float, str]:
    """Monte Carlo p-value; when fewer than ``min_exceed`` null samples are as extreme as the
    observation, the tail is extrapolated from a moment-matched gamma (right tail of a positive
    statistic) or normal (left tail) fit to the null samples. Never larger than the MC estimate's
    resolution bound, never exactly zero."""
    null = np.asarray(null, dtype=float)
    p_mc = mc_pvalue(obs, null, alternative)
    extreme = np.sum(null >= obs) if alternative == "greater" else np.sum(null <= obs)
    if extreme >= min_exceed:
        return p_mc, "monte_carlo"
    mu, sd = float(null.mean()), float(null.std(ddof=1))
    if sd <= 0:
        return p_mc, "monte_carlo"
    if alternative == "greater" and null.min() >= 0 and mu > 0:
        shape, scale = (mu / sd) ** 2, sd ** 2 / mu
        p_fit = float(stats.gamma.sf(obs, shape, scale=scale))
        how = "monte_carlo+gamma_tail"
    elif alternative == "greater":
        p_fit, how = float(stats.norm.sf((obs - mu) / sd)), "monte_carlo+normal_tail"
    else:
        p_fit, how = float(stats.norm.cdf((obs - mu) / sd)), "monte_carlo+normal_tail"
    return float(max(min(p_fit, p_mc), 1e-300)), how


def per_number_table(X: np.ndarray, min_number: int, recent: int = 50) -> list[dict[str, Any]]:
    """Per-number descriptive statistics with exact binomial tests and Beta credible intervals."""
    T, N = X.shape
    base = X.sum() / (T * N)
    C = X.sum(axis=0)
    Cr = X[-recent:].sum(axis=0)
    rows = []
    last = np.full(N, -1)
    for i in range(N):
        idx = np.flatnonzero(X[:, i])
        last[i] = idx[-1] if len(idx) else -1
    for i in range(N):
        p_two = float(stats.binomtest(int(C[i]), T, base).pvalue)
        lo, hi = stats.beta.ppf([0.025, 0.975], C[i] + 1, T - C[i] + 1)
        rows.append({
            "number": int(i + min_number), "count": int(C[i]), "frequency": float(C[i] / T),
            "expected_frequency": float(base), "z": float((C[i] - T * base) / math.sqrt(T * base * (1 - base))),
            "binom_p_two_sided": p_two, "ci95_low": float(lo), "ci95_high": float(hi),
            "recent_count": int(Cr[i]), "recent_frequency": float(Cr[i] / min(recent, T)),
            "draws_since_seen": int(T - 1 - last[i]) if last[i] >= 0 else None,
        })
    return rows
