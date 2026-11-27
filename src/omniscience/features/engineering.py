"""Causal feature engineering.

``FeatureCache.build(X)`` returns a tensor F of shape (T + 1, N, d) where
F[s] is computed **only from draws X[:s]** (strictly before draw s). Row F[T]
holds the features for predicting the next, not-yet-observed draw. Because
every row depends only on the past, slicing F[:t] can never leak information
from draw t onward; a unit test enforces this by perturbing future draws.

Normalisation statistics are *not* computed here (they would leak); models
standardise using training rows only.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

PRIMES = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97}


@dataclass
class FeatureCache:
    F: np.ndarray            # (T+1, N, d) float32
    names: list[str]
    gaps: np.ndarray         # (T+1, N) draws since last appearance (as of time s)
    counts: np.ndarray       # (T+1, N) cumulative appearance counts before s
    k: int
    min_number: int

    @property
    def T(self) -> int:
        return self.F.shape[0] - 1

    @staticmethod
    def build(X: np.ndarray, k: int, min_number: int = 1, windows=(10, 25, 50, 100, 200),
              ewma_half_lives=(5, 20, 80)) -> "FeatureCache":
        X = np.asarray(X, dtype=np.float64)
        T, N = X.shape
        base = k / N
        C = np.zeros((T + 1, N))
        C[1:] = np.cumsum(X, axis=0)
        feats: list[np.ndarray] = []
        names: list[str] = []
        s_idx = np.arange(T + 1)

        # windowed frequency relative to expectation
        for w in windows:
            lo = np.maximum(s_idx - w, 0)
            n = np.maximum(s_idx - lo, 1)[:, None]
            f = (C - C[lo]) / n
            f[0] = base
            feats.append(f / base - 1.0)
            names.append(f"freq_rel_w{w}")
        allf = C / np.maximum(s_idx, 1)[:, None]
        allf[0] = base
        feats.append(allf / base - 1.0)
        names.append("freq_rel_all")

        # standardised long-run count deviation (binomial z-score)
        n = np.maximum(s_idx, 1)[:, None]
        z = (C - n * base) / np.sqrt(n * base * (1 - base))
        z[0] = 0
        feats.append(z)
        names.append("count_z")

        # gaps (draws since last seen), computed recursively and causally
        gaps = np.zeros((T + 1, N))
        never = np.ones((T + 1, N))
        g = np.zeros(N)
        seen = np.zeros(N, dtype=bool)
        gaps[0] = 0
        for s in range(1, T + 1):
            hit = X[s - 1] > 0
            g = np.where(hit, 1.0, g + 1.0)
            seen |= hit
            gaps[s] = g
            never[s] = ~seen
        feats.append(np.log1p(gaps))
        names.append("log_gap")
        feats.append(gaps * base - 1.0)  # gap relative to expected recurrence time
        names.append("gap_rel")
        feats.append(never)
        names.append("never_seen")

        # recent indicators
        for lag in (1, 2, 3):
            L = np.zeros((T + 1, N))
            L[lag:] = X[: T + 1 - lag]
            feats.append(L)
            names.append(f"in_lag{lag}")

        # exponentially weighted frequency
        for h in ewma_half_lives:
            decay = 0.5 ** (1.0 / h)
            E = np.zeros((T + 1, N))
            E[0] = base
            for s in range(1, T + 1):
                E[s] = decay * E[s - 1] + (1 - decay) * X[s - 1]
            feats.append(E / base - 1.0)
            names.append(f"ewma_rel_h{h}")

        # neighbourhood: distance to nearest number in previous draw
        nums = np.arange(N)
        prevdist = np.zeros((T + 1, N))
        for s in range(1, T + 1):
            idx = np.flatnonzero(X[s - 1])
            prevdist[s] = np.min(np.abs(nums[:, None] - idx[None, :]), axis=1) if len(idx) else N
        feats.append(np.minimum(prevdist, 10) / 10.0)
        names.append("dist_prev_draw")

        # draw-level context (same for all numbers; enables interactions in nonlinear models)
        values = nums + min_number
        prev_sum = np.zeros(T + 1)
        prev_sum[1:] = X @ values
        exp_sum = k * values.mean()
        sd_sum = np.sqrt(k * values.var() * (N - k) / (N - 1))
        feats.append(np.repeat(((prev_sum - exp_sum) / sd_sum)[:, None], N, axis=1))
        feats[-1][0] = 0
        names.append("prev_sum_z")
        prev_odd = np.zeros(T + 1)
        prev_odd[1:] = X @ (values % 2)
        feats.append(np.repeat((prev_odd / k - 0.5)[:, None], N, axis=1))
        names.append("prev_odd_share")

        # number-intrinsic properties (constant over time)
        intrinsic = {
            "value_scaled": (values - values.min()) / max(values.max() - values.min(), 1),
            "is_odd": values % 2,
            "mod3": (values % 3) / 2.0,
            "mod5": (values % 5) / 4.0,
            "last_digit": (values % 10) / 9.0,
            "is_prime": np.array([v in PRIMES for v in values], dtype=float),
            "decade": (values // 10) / max(values.max() // 10, 1),
        }
        for nm, v in intrinsic.items():
            feats.append(np.repeat(v[None, :].astype(float), T + 1, axis=0))
            names.append(nm)

        F = np.stack(feats, axis=-1).astype(np.float32)
        return FeatureCache(F=F, names=names, gaps=gaps, counts=C, k=k, min_number=min_number)

    def training_rows(self, X: np.ndarray, start: int, end: int, min_history: int = 20):
        """Feature rows and targets for draws s in [max(start, min_history), end)."""
        s0 = max(start, min_history)
        if s0 >= end:
            return np.empty((0, self.F.shape[2]), np.float32), np.empty(0, np.int8), np.empty(0, np.int64)
        Fs = self.F[s0:end]                       # features built from X[:s]
        ys = np.asarray(X[s0:end], dtype=np.int8)  # target draw s
        times = np.repeat(np.arange(s0, end), Fs.shape[1])
        return Fs.reshape(-1, Fs.shape[2]), ys.reshape(-1), times
