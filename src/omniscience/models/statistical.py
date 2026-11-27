"""Conventional statistical models and baselines."""
from __future__ import annotations

import numpy as np

from .base import DataView, Model


def eb_shrink(freq: np.ndarray, n_eff: float, base: float) -> tuple[np.ndarray, float]:
    """Positive-part James–Stein / empirical-Bayes shrinkage of per-number rates toward k/N.

    Sampling variance of a rate under a fair draw is base(1-base)/n_eff. The between-number
    variance of the *true* rates is estimated as tau2 = max(0, var(freq) - sampling variance).
    The posterior mean is base + (1 - B)(freq - base) with B = samp / (samp + tau2); when the
    observed spread is no larger than chance (tau2 = 0) every number is shrunk fully to uniform.
    Returns (shrunk rates, B).
    """
    if n_eff <= 1:
        return np.full_like(freq, base), 1.0
    samp = base * (1 - base) / n_eff
    tau2 = max(0.0, float(np.var(freq, ddof=1)) - samp)
    B = samp / (samp + tau2) if (samp + tau2) > 0 else 1.0
    return base + (1 - B) * (freq - base), B


def _alpha_rates(counts: np.ndarray, n: float, base: float, alpha, n_eff: float | None = None) -> np.ndarray:
    if isinstance(alpha, str) and alpha.lower() == "auto":
        f = counts / max(n, 1e-12)
        return eb_shrink(f, n if n_eff is None else n_eff, base)[0]
    alpha = float(alpha)
    return (counts + alpha * base) / (n + alpha)


class UniformModel(Model):
    name = family = "uniform"
    assumptions = "Fair draw: every number has inclusion probability k/N; every combination 1/C(N,k)."

    def _scores(self, view: DataView) -> np.ndarray:
        return np.full(self.N, self.base)


class FrequencyModel(Model):
    """Bayesian long-run frequency: empirical-Bayes shrinkage (alpha='auto') or a fixed Dirichlet prior."""

    name = family = "frequency"
    assumptions = "Stationary per-number bias; posterior mean shrunk toward k/N (empirical Bayes or fixed prior)."

    def _scores(self, view: DataView) -> np.ndarray:
        X = view.X
        return _alpha_rates(X.sum(axis=0), X.shape[0], self.base, self.params.get("alpha", "auto"))


class WindowFrequencyModel(Model):
    """Frequency over the most recent ``window`` draws (recent-frequency baseline)."""

    name = family = "window"
    assumptions = "Locally stationary bias over the last `window` draws."

    def _scores(self, view: DataView) -> np.ndarray:
        w = int(self.params.get("window", 50))
        X = view.X[-w:]
        return _alpha_rates(X.sum(axis=0), X.shape[0], self.base, self.params.get("alpha", "auto"))


class EWMAModel(Model):
    """Exponentially weighted frequency (adapts to drift)."""

    name = family = "ewma"
    assumptions = "Slowly drifting per-number bias with exponential memory (half-life in draws)."

    def _scores(self, view: DataView) -> np.ndarray:
        h = float(self.params.get("half_life", 50.0))
        X = view.X
        t = X.shape[0]
        wts = 0.5 ** (np.arange(t)[::-1] / h)
        num = wts @ X
        den = wts.sum()
        n_eff = den ** 2 / (wts @ wts)          # effective sample size of the exponential weights
        return _alpha_rates(num, den, self.base, self.params.get("alpha", "auto"), n_eff=n_eff)


class AntiFrequencyModel(Model):
    """'Due number' hypothesis: numbers below expectation are favoured (gambler's-fallacy test)."""

    name = family = "anti_frequency"
    assumptions = "Negative feedback: under-drawn numbers become more likely (false for an i.i.d. draw)."

    def _scores(self, view: DataView) -> np.ndarray:
        w = int(self.params.get("window", 100))
        strength = float(self.params.get("strength", 0.5))
        X = view.X[-w:]
        f = X.mean(axis=0) if X.shape[0] else np.full(self.N, self.base)
        return np.clip(self.base + strength * (self.base - f), 1e-6, None)
