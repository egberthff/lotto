"""Model interface and leak-proof data view."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from ..features.engineering import FeatureCache
from ..probability.engine import coherent_marginals


@dataclass
class DataView:
    """What a model may see when predicting draw index ``end``.

    Only draws strictly before ``end`` are reachable. ``start`` > 0 implements a
    rolling training window.
    """

    _X: np.ndarray
    feats: FeatureCache
    end: int
    start: int = 0

    @property
    def X(self) -> np.ndarray:
        v = self._X[self.start:self.end]
        v = v.view()
        v.flags.writeable = False
        return v

    @property
    def k(self) -> int:
        return self.feats.k

    @property
    def N(self) -> int:
        return self._X.shape[1]

    @property
    def n_obs(self) -> int:
        return self.end - self.start

    def features_now(self) -> np.ndarray:
        return self.feats.F[self.end]

    def gaps_now(self) -> np.ndarray:
        return self.feats.gaps[self.end]

    def training_rows(self, min_history: int = 20, max_times: int | None = None):
        start = self.start
        if max_times is not None:
            start = max(start, self.end - max_times)
        return self.feats.training_rows(self._X, start, self.end, min_history)

    def gaps_history(self) -> np.ndarray:
        """gaps[s] for s in [start, end): gap state before each historical draw."""
        return self.feats.gaps[self.start:self.end]


class Model:
    """Base class. Subclasses implement ``_scores`` (and optionally ``fit``)."""

    name: str = "base"
    family: str = "base"
    heavy: bool = False
    assumptions: str = ""

    def __init__(self, k: int, N: int, shrink: float = 0.0, seed: int = 0, **params: Any):
        self.k, self.N = k, N
        self.base = k / N
        self.shrink = float(shrink)
        self.seed = seed
        self.params = dict(params)
        self.fitted_at: int | None = None

    def fit(self, view: DataView) -> None:
        self.fitted_at = view.end

    def _scores(self, view: DataView) -> np.ndarray:
        raise NotImplementedError

    def predict(self, view: DataView) -> np.ndarray:
        """Coherent marginal inclusion probabilities for draw ``view.end`` (sum = k)."""
        s = np.asarray(self._scores(view), dtype=float)
        if not np.all(np.isfinite(s)) or s.sum() <= 0:
            s = np.full(self.N, self.base)
        p = coherent_marginals(s, self.k)
        if self.shrink > 0:
            p = (1 - self.shrink) * p + self.shrink * self.base
        return p

    def describe(self) -> dict[str, Any]:
        return {"name": self.name, "family": self.family, "params": {**self.params, "shrink": self.shrink},
                "assumptions": self.assumptions}
