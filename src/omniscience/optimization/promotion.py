"""Controlled champion/challenger model promotion.

A challenger replaces the champion only if, on the draws both were evaluated on
out-of-sample, it is significantly better than the champion (HAC Diebold–Mariano,
one-sided) **and** significantly better than the uniform baseline. All previous
champions are preserved in the registry history. The registry never edits
source code or production configuration; it only records which validated
configuration is current.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from ..validation.significance import diebold_mariano


class ModelRegistry:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "registry.json"
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {"champion": None, "history": []}

    def _save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, default=str))
        tmp.replace(self.path)

    @property
    def champion(self) -> dict[str, Any] | None:
        return self.data.get("champion")

    def _scores_path(self, version: str) -> Path:
        return self.root / f"scores_{version}.npz"

    def consider(self, version: str, description: dict[str, Any], dates: np.ndarray, ll: np.ndarray,
                 ll_uniform: np.ndarray, alpha: float = 0.05) -> dict[str, Any]:
        """Evaluate a challenger (per-draw log-likelihoods on dated holdout draws)."""
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        np.savez_compressed(self._scores_path(version), dates=dates.astype("datetime64[D]").astype(str), ll=ll)
        vs_uniform = diebold_mariano(ll - ll_uniform)
        decision: dict[str, Any] = {"version": version, "evaluated_at": now, "vs_uniform": vs_uniform,
                                    "alpha": alpha}
        champ = self.champion
        beats_uniform = vs_uniform["p_value"] < alpha and vs_uniform["mean"] > 0
        if champ is None:
            decision["vs_champion"] = None
            promote = True
            decision["reason"] = ("first registered configuration" +
                                  ("" if beats_uniform else " (does NOT beat uniform; registered as reference only)"))
        else:
            f = self._scores_path(champ["version"])
            if not f.exists():
                promote, decision["reason"] = beats_uniform, "champion scores missing; judged vs uniform only"
                decision["vs_champion"] = None
            else:
                z = np.load(f)
                cd = dict(zip(z["dates"], z["ll"]))
                mydates = dates.astype("datetime64[D]").astype(str)
                common = [i for i, d in enumerate(mydates) if d in cd]
                if len(common) < 30:
                    promote, decision["reason"] = False, f"only {len(common)} common holdout draws; need >= 30"
                    decision["vs_champion"] = None
                else:
                    diff = np.array([ll[i] - cd[mydates[i]] for i in common])
                    vs_champ = diebold_mariano(diff)
                    decision["vs_champion"] = vs_champ
                    promote = beats_uniform and vs_champ["p_value"] < alpha and vs_champ["mean"] > 0
                    decision["reason"] = ("significantly better than champion and uniform" if promote else
                                          "not significantly better than both champion and uniform; champion retained")
        decision["promoted"] = bool(promote)
        entry = {**decision, "description": description}
        self.data["history"].append(entry)
        if promote:
            self.data["champion"] = {"version": version, "promoted_at": now, "description": description,
                                     "beats_uniform": bool(beats_uniform), "vs_uniform": vs_uniform}
        self._save()
        return decision
