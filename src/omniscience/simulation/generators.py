"""Synthetic draw generators (null models, planted-signal tests, power analysis).

Synthetic data is always labelled as such and is never written to the official store.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def uniform_draws(T: int, N: int, k: int, rng: np.random.Generator) -> np.ndarray:
    """(T, k) fair draws without replacement, in random draw order (0-based indices)."""
    return np.argsort(rng.random((T, N)), axis=1)[:, :k]


def uniform_indicator(T: int, N: int, k: int, rng: np.random.Generator) -> np.ndarray:
    idx = uniform_draws(T, N, k, rng)
    X = np.zeros((T, N), dtype=np.int8)
    X[np.repeat(np.arange(T), k), idx.ravel()] = 1
    return X


def weighted_draws(T: int, weights: np.ndarray, k: int, rng: np.random.Generator) -> np.ndarray:
    """Sequential weighted sampling without replacement (Efraimidis–Spirakis keys)."""
    w = np.asarray(weights, dtype=float)
    keys = rng.random((T, len(w))) ** (1.0 / w)
    return np.argsort(-keys, axis=1)[:, :k]


def biased_draws(T: int, N: int, k: int, rng: np.random.Generator, n_biased: int = 5,
                 strength: float = 0.2) -> tuple[np.ndarray, np.ndarray]:
    """A few numbers have selection weight (1 + strength). Returns (draws, weights)."""
    w = np.ones(N)
    hot = rng.choice(N, size=n_biased, replace=False)
    w[hot] *= 1 + strength
    return weighted_draws(T, w, k, rng), w


def carryover_draws(T: int, N: int, k: int, rng: np.random.Generator, carry_prob: float = 0.1) -> np.ndarray:
    """Temporal dependence: each number of draw t-1 is boosted in draw t."""
    out = np.empty((T, k), dtype=np.int64)
    prev = rng.choice(N, size=k, replace=False)
    for t in range(T):
        w = np.ones(N)
        w[prev] *= 1 + carry_prob * N / k
        d = weighted_draws(1, w, k, rng)[0]
        out[t] = d
        prev = d
    return out


def to_indicator(draws: np.ndarray, N: int) -> np.ndarray:
    T, k = draws.shape
    X = np.zeros((T, N), dtype=np.int8)
    X[np.repeat(np.arange(T), k), draws.ravel()] = 1
    return X


def synthetic_frame(draws: np.ndarray, min_number: int, start: str = "2015-01-04",
                    weekdays=(1, 4, 6), label: str = "synthetic") -> pd.DataFrame:
    """Wrap synthetic draws in a dated frame following a weekday schedule."""
    T = draws.shape[0]
    rng_dates = pd.date_range(start, periods=T * 4, freq="D")
    dates = rng_dates[rng_dates.day_of_week.isin(weekdays)][:T]
    df = pd.DataFrame({"draw_date": dates.strftime("%Y-%m-%d")})
    df["combination"] = ["-".join(f"{int(x) + min_number:02d}" for x in row) for row in draws]
    df["source"] = label
    return df
