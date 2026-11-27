"""Adaptive, conservative ensemble.

Online Bayesian model averaging with *fixed share* (Herbster & Warmuth):

    w_{t+1, m} ∝ w_{t, m} · exp(η · loglik_m(t))        (Bayes update on proper log score)
    w_{t+1}    ← (1 - α) · w_{t+1} + α · prior           (fixed share toward the uniform-heavy prior:
                                                          tracks regime changes, no weight collapses to 0)

The uniform model is always an expert and receives a large prior weight, so the
ensemble only departs from the fair-draw baseline when experts *earn* weight
out-of-sample. Weights at draw t use scores of draws < t only (no leakage).
Model complexity plays no role in weighting; only predictive log score does.
Because each expert is a coherent distribution, the mixture of marginals sums to k.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..validation.metrics import bernoulli_loglik


@dataclass
class EnsembleResult:
    names: list[str]
    P: np.ndarray            # (T, N) ensemble predictions for the backtested draws
    W: np.ndarray            # (T + 1, M) weights before each draw (last row = weights for next draw)

    @property
    def final_weights(self) -> dict[str, float]:
        return {n: float(w) for n, w in zip(self.names, self.W[-1])}


def fixed_share_ensemble(preds: dict[str, np.ndarray], Y: np.ndarray, uniform_name: str = "uniform",
                         eta: float = 1.0, share: float = 0.01, uniform_prior: float = 0.5) -> EnsembleResult:
    names = list(preds)
    if uniform_name not in names:
        raise ValueError("the uniform baseline must be part of the ensemble")
    M = len(names)
    T = Y.shape[0]
    stack = np.stack([preds[n] for n in names])          # (M, T, N)
    LL = np.stack([bernoulli_loglik(stack[m], Y) for m in range(M)])  # (M, T)
    prior = np.full(M, (1 - uniform_prior) / max(M - 1, 1))
    prior[names.index(uniform_name)] = uniform_prior if M > 1 else 1.0
    prior /= prior.sum()
    logw = np.log(prior)
    W = np.empty((T + 1, M))
    P = np.empty_like(stack[0])
    for t in range(T):
        w = np.exp(logw - logw.max())
        w /= w.sum()
        W[t] = w
        P[t] = np.tensordot(w, stack[:, t, :], axes=1)
        logw = logw + eta * (LL[:, t] - LL[:, t].max())
        w = np.exp(logw - logw.max())
        w /= w.sum()
        w = (1 - share) * w + share * prior     # share back toward the prior (uniform-heavy)
        logw = np.log(w)
    w = np.exp(logw - logw.max())
    W[T] = w / w.sum()
    return EnsembleResult(names, P, W)


def combine(final_preds: dict[str, np.ndarray], weights: dict[str, float]) -> np.ndarray:
    names = [n for n in weights if n in final_preds]
    w = np.array([weights[n] for n in names])
    w = w / w.sum()
    return np.tensordot(w, np.stack([final_preds[n] for n in names]), axes=1)
