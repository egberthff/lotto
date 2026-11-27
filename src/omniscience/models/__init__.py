"""Model registry."""
from __future__ import annotations

from typing import Any

from .base import DataView, Model
from .ml import GradientBoostingModel, LogisticModel, MLPModel
from .statistical import AntiFrequencyModel, EWMAModel, FrequencyModel, UniformModel, WindowFrequencyModel
from .temporal import AnalogKNNModel, GapHazardModel, MarkovLagModel, SpectralModel

MODEL_CLASSES: dict[str, type[Model]] = {
    "uniform": UniformModel,
    "frequency": FrequencyModel,
    "window": WindowFrequencyModel,
    "ewma": EWMAModel,
    "anti_frequency": AntiFrequencyModel,
    "markov": MarkovLagModel,
    "gap_hazard": GapHazardModel,
    "spectral": SpectralModel,
    "analog_knn": AnalogKNNModel,
    "logistic": LogisticModel,
    "gbm": GradientBoostingModel,
    "mlp": MLPModel,
}


def build_model(spec_name: str, spec: dict[str, Any], k: int, N: int, seed: int = 0) -> Model:
    """Instantiate a configured model. ``spec`` comes from model_config.yaml (models.<name>)."""
    cls_name = spec.get("class", spec_name)
    if cls_name not in MODEL_CLASSES:
        raise KeyError(f"Unknown model class '{cls_name}'. Known: {sorted(MODEL_CLASSES)}")
    params = dict(spec.get("params", {}) or {})
    m = MODEL_CLASSES[cls_name](k=k, N=N, seed=seed, **params)
    m.name = spec_name
    return m


__all__ = ["DataView", "Model", "MODEL_CLASSES", "build_model"]
