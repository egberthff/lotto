"""Integration test: synthetic file -> store -> validation -> full pipeline -> reports."""
import json

import numpy as np
import pandas as pd

from omniscience.ingestion import load_file
from omniscience.pipeline import load_history, open_store, run_pipeline
from omniscience.reporting.reports import write_reports
from omniscience.simulation.generators import synthetic_frame, uniform_draws


def test_end_to_end(settings, tmp_path, rng):
    draws = uniform_draws(320, 58, 6, rng)
    csv = tmp_path / "synthetic.csv"
    synthetic_frame(draws, 1).to_csv(csv, index=False)
    recs = load_file(csv, {"date_column": "draw_date", "numbers_column": "combination", "numbers_delimiter": "-"})
    store = open_store(settings)
    assert store.merge(recs, "test")["added"] == 320
    hist, info = load_history(settings, store)
    assert hist.T == 320 and info["store_integrity"]["ok"]

    res = run_pipeline(settings, "test", seed=7, history=hist, data_info=info, dataset_label="SYNTHETIC-test")
    assert set(res["models"]) >= {"uniform", "frequency", "markov"}
    pred = res["prediction"]
    assert len(pred["numbers"]) == 58
    assert abs(sum(x["probability"] for x in pred["numbers"]) - 6) < 1e-6
    assert len(pred["combinations"]) == 5
    assert all(len(set(c["numbers"])) == 6 for c in pred["combinations"])
    assert res["promotion"]["promoted"] is False          # synthetic data never touches the registry
    files = write_reports(res, tmp_path / "reports", tmp_path / "predictions")
    for key in ("A_dataset_intelligence", "B_algorithmic_discoveries", "C_predictive_results",
                "D_reliability_assessment", "E_implementation"):
        text = open(files[key], encoding="utf-8").read()
        assert "REPORT" in text and "SYNTHETIC-test" in text
    out = json.load(open(files["prediction"], encoding="utf-8"))
    assert out["meta"]["dataset_cutoff"] == hist.cutoff

    # resumability: rerunning the same experiment id reuses checkpoints and gives identical predictions
    res2 = run_pipeline(settings, "test", seed=7, history=hist, data_info=info, dataset_label="SYNTHETIC-test",
                        resume_id=res["meta"]["experiment_id"])
    p1 = [x["probability"] for x in res["prediction"]["numbers"]]
    p2 = [x["probability"] for x in res2["prediction"]["numbers"]]
    assert np.allclose(p1, p2)
