"""Temporal, dynamical and nonlinear models."""
from __future__ import annotations

import numpy as np

from .base import DataView, Model


class MarkovLagModel(Model):
    """P(i in draw t | j in draw t - lag), Dirichlet-smoothed, averaged over the j drawn at t - lag.

    lag = 1 is a first-order Markov transition model; larger lags test delayed dependencies.
    """

    name = family = "markov"
    assumptions = "Number-to-number transition dependence at a fixed lag."

    def fit(self, view: DataView) -> None:
        lag = int(self.params.get("lag", 1))
        alpha = float(self.params.get("alpha", 200.0))
        X = view.X.astype(np.float64)
        if X.shape[0] <= lag:
            self.P = np.full((self.N, self.N), self.base)
        else:
            M = X[:-lag].T @ X[lag:]             # M[j, i] = #(j at s-lag and i at s)
            n = X[:-lag].sum(axis=0)[:, None]     # n_j
            self.P = (M + alpha * self.base) / (n + alpha)
        super().fit(view)

    def conditional(self, view: DataView) -> np.ndarray:
        lag = int(self.params.get("lag", 1))
        if view.n_obs < lag:
            return np.full(self.N, self.base)
        prev = np.flatnonzero(view.X[-lag])
        return self.P[prev].mean(axis=0) if len(prev) else np.full(self.N, self.base)

    def _scores(self, view: DataView) -> np.ndarray:
        return self.conditional(view)


class GapHazardModel(Model):
    """Empirical hazard of reappearance as a function of the current gap (draws since last seen).

    For an i.i.d. draw the hazard is flat at k/N (geometric gaps).
    """

    name = family = "gap_hazard"
    assumptions = "Reappearance probability depends on time since last appearance (renewal process)."

    def fit(self, view: DataView) -> None:
        cap = int(self.params.get("max_gap", 40))
        beta = float(self.params.get("beta", 300.0))
        G = np.minimum(view.gaps_history(), cap).astype(np.int64).ravel()
        y = view.X.ravel().astype(np.float64)
        hits = np.bincount(G, weights=y, minlength=cap + 1)
        trials = np.bincount(G, minlength=cap + 1).astype(np.float64)
        self.hazard = (hits + beta * self.base) / (trials + beta)
        self.cap = cap
        super().fit(view)

    def _scores(self, view: DataView) -> np.ndarray:
        g = np.minimum(view.gaps_now(), self.cap).astype(np.int64)
        return self.hazard[g]


class SpectralModel(Model):
    """Hidden-periodicity model: per-number sinusoid fitted at the periodogram peak, extrapolated one step.

    Frequencies are searched on a dense grid (not only the Fourier frequencies j/n, whose
    one-step extrapolation is trivially periodic). Predictions are shrunk heavily.
    """

    name = family = "spectral"
    assumptions = "Each number's indicator series contains a stable periodic component."

    def fit(self, view: DataView) -> None:
        X = view.X.astype(np.float64)
        n = X.shape[0]
        max_period = float(self.params.get("max_period", min(200, n / 3)))
        n_grid = int(self.params.get("n_grid", 400))
        freqs = np.linspace(1.0 / max(max_period, 2.5), 0.5, n_grid)
        t = np.arange(n)
        Xc = X - X.mean(axis=0)
        cosM = np.cos(2 * np.pi * np.outer(t, freqs))
        sinM = np.sin(2 * np.pi * np.outer(t, freqs))
        power = (cosM.T @ Xc) ** 2 + (sinM.T @ Xc) ** 2  # (grid, N)
        best = np.argmax(power, axis=0)
        self.freq = freqs[best]
        self.coef = np.zeros((self.N, 2))
        for i in range(self.N):
            D = np.column_stack([cosM[:, best[i]], sinM[:, best[i]]])
            self.coef[i] = np.linalg.lstsq(D, Xc[:, i], rcond=None)[0]
        self.t0 = view.start
        super().fit(view)

    def _scores(self, view: DataView) -> np.ndarray:
        damp = float(self.params.get("amplitude_shrink", 0.5))
        X = view.X
        t = view.end - self.t0
        comp = self.coef[:, 0] * np.cos(2 * np.pi * self.freq * t) + self.coef[:, 1] * np.sin(2 * np.pi * self.freq * t)
        mean = X.mean(axis=0) if X.shape[0] else np.full(self.N, self.base)
        return np.clip(mean + damp * comp, 1e-4, None)


class AnalogKNNModel(Model):
    """Method of analogues (nonlinear state-space reconstruction).

    The state is the last ``embed`` draws. The K most similar historical states
    (overlap similarity, lag-weighted) are found, and their successor draws form
    the forecast. Under deterministic chaos close analogues have close futures;
    under randomness this reduces to noisy frequency estimation.
    """

    name = family = "analog_knn"
    assumptions = "Low-dimensional deterministic dynamics: similar recent histories precede similar draws."

    def _scores(self, view: DataView) -> np.ndarray:
        m = int(self.params.get("embed", 2))
        K = int(self.params.get("neighbors", 50))
        alpha = float(self.params.get("alpha", 50.0))
        decay = float(self.params.get("lag_decay", 0.7))
        X = view.X.astype(np.float64)
        n = X.shape[0]
        if n <= m + 1:
            return np.full(self.N, self.base)
        # candidate times s in [m, n): state = X[s-m:s], successor = X[s]
        sim = np.zeros(n - m)
        for lag in range(1, m + 1):
            cur = X[n - lag]
            sim += (decay ** (lag - 1)) * (X[m - lag:n - lag] @ cur)
        K = min(K, len(sim))
        rng = np.random.default_rng(self.seed + n)
        jitter = rng.random(len(sim)) * 1e-6        # random tie-breaking (reproducible)
        idx = np.argpartition(-(sim + jitter), K - 1)[:K]
        succ = X[m + idx].sum(axis=0)
        return (succ + alpha * self.base) / (K + alpha)
