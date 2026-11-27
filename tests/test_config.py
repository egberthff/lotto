import copy

import pytest

from omniscience.config import ConfigError, load_settings, settings_from_dicts


def test_default_config_is_ultra_lotto_658():
    s = load_settings()
    g = s.game
    assert (g.min_number, g.max_number, g.numbers_per_draw) == (1, 58, 6)
    assert g.pool_size == 58 and not g.replacement
    assert abs(g.base_rate - 6 / 58) < 1e-12


def test_all_modes_reference_defined_models():
    s = load_settings()
    for name in ("quick", "standard", "deep", "extended", "live"):
        mode = s.mode(name)
        assert mode["name"] == name
        assert set(mode["models"]) <= set(s.models["models"])


def test_invalid_game_rejected(base_dicts):
    s, m = base_dicts
    bad = copy.deepcopy(s)
    bad["game"]["numbers_per_draw"] = 70
    with pytest.raises(ConfigError):
        settings_from_dicts(bad, m)
    bad = copy.deepcopy(s)
    bad["game"]["unknown_key"] = 1
    with pytest.raises(ConfigError):
        settings_from_dicts(bad, m)


def test_mode_with_undefined_model_rejected(base_dicts):
    s, m = base_dicts
    m = copy.deepcopy(m)
    m["modes"]["broken"] = {"models": ["does_not_exist"]}
    with pytest.raises(ConfigError):
        settings_from_dicts(s, m)


def test_unknown_mode_raises(settings):
    with pytest.raises(ConfigError):
        settings.mode("nope")
