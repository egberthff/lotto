"""Dashboard server, control actions, background jobs and resume tests."""
import copy
import json
import threading
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd
import pytest
import yaml

from omniscience.config import load_settings
from omniscience.data_model import DrawHistory
from omniscience.pipeline import run_pipeline
from omniscience.reporting.reports import write_reports
from omniscience.simulation.generators import synthetic_frame, uniform_draws
from omniscience.ui.jobs import JobError, JobManager
from omniscience.ui.server import export_static, make_server


def _hist(settings, rng, T=260):
    d = uniform_draws(T, 58, 6, rng)
    df = synthetic_frame(d, 1)
    return DrawHistory(settings.game, d + 1, pd.to_datetime(df["draw_date"]).values,
                       sources=np.array(["synthetic"] * len(d), dtype=object))


def _info(h):
    return {"n_draws": h.T, "first_date": str(pd.Timestamp(h.dates[0]).date()), "last_date": h.cutoff,
            "validation": {"issue_counts": {}}, "draw_order_available": True}


@pytest.fixture
def experiment(settings, rng):
    h = _hist(settings, rng)
    res = run_pipeline(settings, "test", seed=3, history=h, data_info=_info(h), dataset_label="SYNTHETIC-ui")
    write_reports(res, settings.resolve(settings.section("paths")["reports"]),
                  settings.resolve(settings.section("paths")["predictions"]))
    return res


@pytest.fixture
def server(settings, experiment):
    httpd, token = make_server(settings, 0)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield port, token
    httpd.shutdown()
    httpd.server_close()


def _req(port, path, method="GET", body=None, token=None, host=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method=method)
    r.add_header("Content-Type", "application/json")
    if token:
        r.add_header("X-Omni-Token", token)
    if host:
        r.add_header("Host", host)
    return urllib.request.urlopen(r, timeout=15)


def test_read_endpoints(server, experiment):
    port, token = server
    page = _req(port, "/").read().decode()
    assert "OMNISCIENCE" in page and token in page          # session token embedded in the served page
    assert json.load(_req(port, "/api/experiments"))[0]["id"] == experiment["meta"]["experiment_id"]
    r = json.load(_req(port, "/api/results"))
    assert len(r["prediction"]["numbers"]) == 58 and all("trials" not in t for t in r["tuning"].values())
    runs = json.load(_req(port, "/api/runs"))
    assert runs[0]["status"] == "finished" and runs[0]["has_results"]
    cfg = json.load(_req(port, "/api/config"))
    assert "test" in cfg["modes"]
    assert isinstance(json.load(_req(port, "/api/jobs")), list)
    html = _req(port, "/api/export").read().decode()
    assert 'id="embedded-data"' in html


def test_actions_require_token_and_local_host(server):
    port, token = server
    for kwargs in ({}, {"token": "wrong"}):
        with pytest.raises(urllib.error.HTTPError) as e:
            _req(port, "/api/jobs/start", "POST", {"kind": "sync"}, **kwargs)
        assert e.value.code == 403
    with pytest.raises(urllib.error.HTTPError) as e:     # DNS-rebinding style request
        _req(port, "/api/config", host="evil.example:80")
    assert e.value.code == 403
    with pytest.raises(urllib.error.HTTPError) as e:     # validated arguments
        _req(port, "/api/jobs/start", "POST", {"kind": "run", "mode": "nonexistent"}, token=token)
    assert e.value.code == 400
    with pytest.raises(urllib.error.HTTPError) as e:
        _req(port, "/api/jobs/start", "POST", {"kind": "rm -rf"}, token=token)
    assert e.value.code == 400


def test_correction_validation(server):
    port, token = server
    with pytest.raises(urllib.error.HTTPError) as e:
        _req(port, "/api/correct", "POST", {"key": "2026-01-01", "numbers": "1-2-3", "reason": "too few numbers"}, token=token)
    assert e.value.code == 400


def test_static_export_embeds_data(settings, experiment, tmp_path):
    html = export_static(settings, tmp_path / "dash.html").read_text(encoding="utf-8")
    blob = html.split('<script id="embedded-data" type="application/json">')[1].split("</script>")[0]
    assert json.loads(blob.replace("<\\/", "</"))["results"]["meta"]["experiment_id"] == experiment["meta"]["experiment_id"]


def test_resume_uses_original_dataset(settings, rng):
    """New draws arriving between interruption and resume must not leak into a resumed run."""
    h = _hist(settings, rng, 300)
    short = h.slice(0, 280)
    res = run_pipeline(settings, "test", seed=5, history=short, data_info=_info(short), dataset_label="official")
    eid = res["meta"]["experiment_id"]
    res2 = run_pipeline(settings, None, seed=None, history=h, data_info=_info(h), dataset_label="official", resume_id=eid)
    assert res2["meta"]["dataset_cutoff"] == short.cutoff and res2["data"]["n_draws"] == 280
    assert res2["meta"]["mode"] == "test" and res2["meta"]["seed"] == 5     # mode/seed come from the snapshot
    assert np.allclose([x["probability"] for x in res["prediction"]["numbers"]],
                       [x["probability"] for x in res2["prediction"]["numbers"]])


@pytest.mark.slow
def test_background_job_lifecycle(base_dicts, tmp_path):
    s, m = base_dicts
    s = copy.deepcopy(s)
    (tmp_path / "m.yaml").write_text(yaml.safe_dump(m), encoding="utf-8")
    s["model_config"] = str(tmp_path / "m.yaml")
    (tmp_path / "s.yaml").write_text(yaml.safe_dump(s), encoding="utf-8")
    settings = load_settings(tmp_path / "s.yaml")
    jm = JobManager(settings)
    with pytest.raises(JobError):
        jm.start("synthetic", {"mode": "test", "synthetic_kind": "nope"})
    job = jm.start("synthetic", {"mode": "test", "synthetic_kind": "uniform", "draws": 320, "n_jobs": 1})
    deadline = time.time() + 240
    while time.time() < deadline:
        j = jm.get(job["id"])
        if j["status"] not in ("queued", "running"):
            break
        time.sleep(1)
    log = jm.log_tail(job["id"])
    assert j["status"] == "succeeded", log[-3000:]
    assert "OMNISCIENCE RESULT" in log
    exps = jm.experiments()
    assert exps and exps[0]["status"] == "finished" and exps[0]["dataset_label"] == "SYNTHETIC-uniform"
