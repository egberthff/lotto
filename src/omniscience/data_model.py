"""Core in-memory representation of a draw history."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import GameConfig


@dataclass
class DrawHistory:
    """Validated, chronologically ordered draws for one game.

    numbers: (T, k) integer array in the order reported by the source.
    dates:   (T,) datetime64[ns] array.
    bonus:   (T, b) integer array or None.
    sources: (T,) source identifiers.
    """

    game: GameConfig
    numbers: np.ndarray
    dates: np.ndarray
    bonus: np.ndarray | None = None
    sources: np.ndarray | None = None
    meta: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.numbers = np.asarray(self.numbers, dtype=np.int64)
        self.dates = np.asarray(self.dates, dtype="datetime64[ns]")
        if self.numbers.ndim != 2:
            raise ValueError("numbers must be a 2-D array (draws x numbers)")
        if len(self.dates) != len(self.numbers):
            raise ValueError("dates and numbers must have equal length")
        if self.sources is None:
            self.sources = np.array(["unknown"] * len(self.numbers), dtype=object)

    # ------------------------------------------------------------------
    def __len__(self) -> int:
        return int(self.numbers.shape[0])

    @property
    def T(self) -> int:
        return len(self)

    @property
    def N(self) -> int:
        return self.game.pool_size

    @property
    def k(self) -> int:
        return self.game.numbers_per_draw

    def indicator(self) -> np.ndarray:
        """(T, N) 0/1 matrix: X[t, i] = 1 iff number (min+i) appeared in draw t."""
        X = np.zeros((self.T, self.N), dtype=np.int8)
        idx = self.numbers - self.game.min_number
        rows = np.repeat(np.arange(self.T), self.numbers.shape[1])
        X[rows, idx.ravel()] = 1
        return X

    def sorted_numbers(self) -> np.ndarray:
        return np.sort(self.numbers, axis=1)

    def is_sorted_by_source(self) -> bool:
        """True if every source row was already in ascending order (draw order lost)."""
        return bool(np.all(np.diff(self.numbers, axis=1) > 0))

    def slice(self, start: int, end: int) -> "DrawHistory":
        return DrawHistory(self.game, self.numbers[start:end], self.dates[start:end],
                           None if self.bonus is None else self.bonus[start:end],
                           self.sources[start:end], dict(self.meta))

    def fingerprint(self) -> str:
        h = hashlib.sha256()
        h.update(self.numbers.tobytes())
        h.update(self.dates.astype("int64").tobytes())
        return h.hexdigest()[:16]

    @property
    def cutoff(self) -> str | None:
        if self.T == 0:
            return None
        return str(pd.Timestamp(self.dates[-1]).date())

    def to_frame(self) -> pd.DataFrame:
        df = pd.DataFrame({"date": pd.to_datetime(self.dates)})
        for j in range(self.numbers.shape[1]):
            df[f"n{j + 1}"] = self.numbers[:, j]
        if self.bonus is not None:
            for j in range(self.bonus.shape[1]):
                df[f"bonus{j + 1}"] = self.bonus[:, j]
        df["source"] = self.sources
        return df
