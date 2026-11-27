import copy
from pathlib import Path

import numpy as np
import pytest
import yaml

from omniscience.config import settings_from_dicts

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def rng():
    return np.random.default_rng(12345)


@pytest.fixture
def base_dicts(tmp_path):
    with open(ROOT / "config" / "settings.yaml", encoding="utf-8") as fh:
        settings = yaml.safe_load(fh)
    with open(ROOT / "config" / "model_config.yaml", encoding="utf-8") as fh:
        models = yaml.safe_load(fh)
    settings = copy.deepcopy(settings)
    settings["data"]["database"] = str(tmp_path / "test.sqlite")
    settings["paths"] = {k: str(tmp_path / k) for k in ("experiments", "checkpoints", "models", "reports", "predictions", "logs")}
    settings["validation"]["bootstrap"] = 200
    models["modes"]["test"] = {"models": ["uniform", "frequency", "ewma", "markov", "gap_hazard", "logistic"],
                               "warmup": 80, "refit_every": 20, "mc_simulations": 19, "nonlinear_surrogates": 9,
                               "expensive_nonlinear": False, "tuning": True, "max_trials": 2, "patience": 2,
                               "set_loglik": True, "combinations": 5, "match_samples": 500,
                               "null_trials": 1, "permutation_trials": 1, "permutation_models": 1,
                               "power_analysis": True, "power_trials": 5}
    return settings, models


@pytest.fixture
def settings(base_dicts):
    s, m = base_dicts
    return settings_from_dicts(s, m)
