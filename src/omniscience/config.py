"""Configuration management for OMNISCIENCE.

All game rules (number range, numbers per draw, ordering, replacement, bonus
balls) are configuration, never hardcoded. Configuration is loaded from YAML,
validated, and snapshotted with every experiment for reproducibility.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class ConfigError(ValueError):
    """Raised when a configuration is invalid."""


@dataclass
class BonusConfig:
    enabled: bool = False
    count: int = 1
    same_pool: bool = True          # drawn from the same pool as the main numbers
    min_number: int | None = None
    max_number: int | None = None


@dataclass
class GameConfig:
    name: str = "custom"
    min_number: int = 1
    max_number: int = 49
    numbers_per_draw: int = 6
    ordered: bool = False           # does draw order carry meaning?
    replacement: bool = False       # can a number appear twice in one draw?
    effective_from: str | None = None  # ignore draws before this date (rule changes)
    effective_until: str | None = None
    bonus: BonusConfig = field(default_factory=BonusConfig)

    @property
    def pool_size(self) -> int:
        return self.max_number - self.min_number + 1

    @property
    def numbers(self) -> list[int]:
        return list(range(self.min_number, self.max_number + 1))

    @property
    def base_rate(self) -> float:
        """Marginal inclusion probability of any number under uniform sampling."""
        if self.replacement:
            return 1.0 - (1.0 - 1.0 / self.pool_size) ** self.numbers_per_draw
        return self.numbers_per_draw / self.pool_size

    def validate(self) -> None:
        if self.max_number < self.min_number:
            raise ConfigError("game.max_number must be >= game.min_number")
        if self.numbers_per_draw < 1:
            raise ConfigError("game.numbers_per_draw must be >= 1")
        if not self.replacement and self.numbers_per_draw > self.pool_size:
            raise ConfigError("numbers_per_draw exceeds pool size for a draw without replacement")
        if self.bonus.enabled and self.bonus.count < 1:
            raise ConfigError("bonus.count must be >= 1 when bonus is enabled")


@dataclass
class Settings:
    raw: dict[str, Any]
    game: GameConfig
    models: dict[str, Any]
    path: Path | None = None

    # convenience accessors -------------------------------------------------
    def section(self, name: str) -> dict[str, Any]:
        return self.raw.get(name, {}) or {}

    @property
    def seed(self) -> int:
        return int(self.section("project").get("seed", 12345))

    @property
    def version(self) -> str:
        return str(self.section("project").get("version", "0.0.0"))

    def resolve(self, rel: str | Path) -> Path:
        p = Path(rel)
        return p if p.is_absolute() else PROJECT_ROOT / p

    def mode(self, name: str | None = None) -> dict[str, Any]:
        name = name or self.section("execution").get("mode", "standard")
        modes = self.models.get("modes", {})
        if name not in modes:
            raise ConfigError(f"Unknown execution mode '{name}'. Available: {sorted(modes)}")
        out = copy.deepcopy(modes[name])
        out["name"] = name
        return out

    def snapshot(self) -> dict[str, Any]:
        return {"settings": self.raw, "model_config": self.models}

    def fingerprint(self) -> str:
        blob = json.dumps(self.snapshot(), sort_keys=True, default=str).encode()
        return hashlib.sha256(blob).hexdigest()[:12]


def _build_game(d: dict[str, Any]) -> GameConfig:
    d = dict(d or {})
    bonus = BonusConfig(**(d.pop("bonus", None) or {}))
    known = {f for f in GameConfig.__dataclass_fields__}
    unknown = set(d) - known
    if unknown:
        raise ConfigError(f"Unknown game keys: {sorted(unknown)}")
    g = GameConfig(**d, bonus=bonus)
    g.validate()
    return g


def _validate_models(models: dict[str, Any]) -> None:
    if "modes" not in models or not models["modes"]:
        raise ConfigError("model_config must define 'modes'")
    defined = set(models.get("models", {}))
    for mname, mode in models["modes"].items():
        for m in mode.get("models", []):
            if m not in defined:
                raise ConfigError(f"mode '{mname}' references undefined model '{m}'")
        for key in ("warmup", "refit_every"):
            if key in mode and int(mode[key]) < 1:
                raise ConfigError(f"mode '{mname}': {key} must be >= 1")


def load_settings(settings_path: str | Path | None = None,
                  model_config_path: str | Path | None = None,
                  overrides: dict[str, Any] | None = None) -> Settings:
    settings_path = Path(settings_path) if settings_path else PROJECT_ROOT / "config" / "settings.yaml"
    with open(settings_path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    if overrides:
        raw = deep_merge(raw, overrides)
    if model_config_path is None:
        model_config_path = raw.get("model_config", "config/model_config.yaml")
    mpath = Path(model_config_path)
    if not mpath.is_absolute():
        mpath = PROJECT_ROOT / mpath
    with open(mpath, "r", encoding="utf-8") as fh:
        models = yaml.safe_load(fh) or {}
    _validate_models(models)
    game = _build_game(raw.get("game", {}))
    return Settings(raw=raw, game=game, models=models, path=Path(settings_path))


def settings_from_dicts(settings: dict[str, Any], model_config: dict[str, Any]) -> Settings:
    """Build Settings directly from dictionaries (used by tests and notebooks)."""
    _validate_models(model_config)
    return Settings(raw=settings, game=_build_game(settings.get("game", {})), models=model_config)


def deep_merge(base: dict[str, Any], upd: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in upd.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def game_to_dict(game: GameConfig) -> dict[str, Any]:
    return asdict(game)
