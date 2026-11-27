"""Walk-forward backtesting.

For every out-of-sample draw t the model is (re)fitted only on draws before t
(expanding window by default, rolling if ``window`` is set) and predicts draw t.
The out-of-sample period is split chronologically into

    [warmup, tune_end)   tuning segment  - hyperparameter search, ensemble eligibility
    [tune_end, T)        holdout segment - all reported significance tests

so that no model-selection decision ever uses the data it is judged on.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from ..features.engineering import FeatureCache
from ..models import DataView, build_model

log = logging.getLogger(__name__)


@dataclass
class Split:
    T: int
    warmup: int
    tune_end: int

    @staticmethod
    def make(T: int, warmup: int, tuning_fraction: float) -> "Split":
        if T <= warmup + 20:
            raise ValueError(f"not enough draws ({T}) for warmup={warmup}; need > warmup + 20")
        tune_end = warmup + int(round(tuning_fraction * (T - warmup)))
        tune_end = min(max(tune_end, warmup), T - 10)
        return Split(T, warmup, tune_end)

    def to_dict(self) -> dict[str, int]:
        return {"T": self.T, "warmup": self.warmup, "tune_end": self.tune_end,
                "tuning_draws": self.tune_end - self.warmup, "holdout_draws": self.T - self.tune_end}


@dataclass
class ModelRun:
    name: str
    spec: dict[str, Any]
    start: int
    end: int
    P: np.ndarray                 # (end-start, N) out-of-sample marginal predictions
    seconds: float
    cached: bool = False
    meta: dict[str, Any] = field(default_factory=dict)


_CODE_HASH: str | None = None


def code_hash() -> str:
    """Hash of the model, feature and probability source code: cached backtests are invalidated
    automatically whenever an implementation changes."""
    global _CODE_HASH
    if _CODE_HASH is None:
        root = Path(__file__).resolve().parents[1]
        h = hashlib.sha256()
        for sub in ("models", "features", "probability"):
            for f in sorted((root / sub).glob("*.py")):
                h.update(f.read_bytes())
        h.update(Path(__file__).read_bytes())
        _CODE_HASH = h.hexdigest()[:12]
    return _CODE_HASH


def run_key(name: str, spec: dict, data_fp: str, start: int, end: int, refit_every: int,
            window: int | None, seed: int) -> str:
    blob = json.dumps({"n": name, "s": spec, "d": data_fp, "a": start, "b": end, "r": refit_every,
                       "w": window, "seed": seed, "code": code_hash()}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:20]


def walk_forward(name: str, spec: dict, X: np.ndarray, feats: FeatureCache, start: int, end: int,
                 refit_every: int, window: int | None, seed: int) -> np.ndarray:
    T, N = X.shape
    k = feats.k
    model = build_model(name, spec, k, N, seed)
    # a model may declare a slower default cadence (expensive refits); the mode can only make it more frequent
    refit = min(int(spec.get("refit_every", refit_every)), int(refit_every))
    P = np.empty((end - start, N))
    for t in range(start, end):
        lo = 0 if not window else max(0, t - window)
        view = DataView(X, feats, end=t, start=lo)
        if model.fitted_at is None or (t - start) % refit == 0:
            model.fit(view)
        P[t - start] = model.predict(view)
    return P


def _worker(args):
    name, spec, X, feats, start, end, refit_every, window, seed = args
    t0 = time.time()
    P = walk_forward(name, spec, X, feats, start, end, refit_every, window, seed)
    return name, P, time.time() - t0


def run_models(model_specs: dict[str, dict], X: np.ndarray, feats: FeatureCache, start: int, end: int,
               refit_every: int, window: int | None, seed: int, data_fp: str,
               cache_dir: Path | None = None, n_jobs: int = 1, progress=None) -> dict[str, ModelRun]:
    """Backtest several models, reusing cached results for identical experiments."""
    out: dict[str, ModelRun] = {}
    todo = []
    for name, spec in model_specs.items():
        key = run_key(name, spec, data_fp, start, end, refit_every, window, seed)
        f = cache_dir / f"{key}.npz" if cache_dir else None
        if f is not None and f.exists():
            P = np.load(f)["P"]
            out[name] = ModelRun(name, spec, start, end, P, 0.0, cached=True, meta={"cache_key": key})
            log.info("backtest %-14s cached (%s)", name, key)
            continue
        todo.append((name, spec, key, f))

    def _store(name, spec, key, f, P, secs):
        if f is not None:
            f.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(f, P=P)
        out[name] = ModelRun(name, spec, start, end, P, secs, meta={"cache_key": key})
        log.info("backtest %-14s done in %.1fs", name, secs)
        if progress:
            progress(name, secs)

    if n_jobs > 1 and len(todo) > 1:
        with ProcessPoolExecutor(max_workers=n_jobs) as ex:
            futs = {ex.submit(_worker, (n, s, X, feats, start, end, refit_every, window, seed)): (n, s, k, f)
                    for n, s, k, f in todo}
            for fut in as_completed(futs):
                n, s, k, f = futs[fut]
                _, P, secs = fut.result()
                _store(n, s, k, f, P, secs)
    else:
        for n, s, k, f in todo:
            _, P, secs = _worker((n, s, X, feats, start, end, refit_every, window, seed))
            _store(n, s, k, f, P, secs)
    return out


def final_predictions(model_specs: dict[str, dict], X: np.ndarray, feats: FeatureCache, window: int | None,
                      seed: int) -> dict[str, tuple[np.ndarray, Any]]:
    """Fit each model on all available draws and predict the next (unobserved) draw."""
    T, N = X.shape
    out = {}
    for name, spec in model_specs.items():
        model = build_model(name, spec, feats.k, N, seed)
        view = DataView(X, feats, end=T, start=0 if not window else max(0, T - window))
        model.fit(view)
        out[name] = (model.predict(view), model)
    return out
