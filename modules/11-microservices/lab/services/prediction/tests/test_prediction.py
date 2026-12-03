"""POST /predict, the probes, and the training job's wiring."""

import json

from crm_churn.features import NUMERIC
from fastapi.testclient import TestClient

from prediction_service import cli
from prediction_service.app import create_app
from prediction_service.config import Settings
from prediction_service.drift import FEATURES
from prediction_service.model import CustomerFeatures

from .conftest import NOVABASE


def test_predict_low_usage_customer(client):
    r = client.post("/predict", json=NOVABASE)
    assert r.status_code == 200
    p = r.json()
    assert p["customer_id"] == "C0754"
    assert 0.5 <= p["churn_probability"] <= 1
    assert p["level"] == "high"
    assert len(p["model_version"]) == 12
    assert p["reasons"][0]["feature"] == "active_ratio_3m"
    assert all(reason["impact"] > 0 for reason in p["reasons"])


def test_levels(client):
    healthy = {**NOVABASE, "active_ratio_3m": 0.9}
    assert client.post("/predict", json=healthy).json()["level"] == "low"


def test_missing_values_are_fine(client):
    unknown = {**NOVABASE, "last_nps": None, "days_since_last_note": None, "active_ratio_3m": None}
    assert client.post("/predict", json=unknown).status_code == 200


def test_bad_input_is_422(client):
    assert client.post("/predict", json={**NOVABASE, "plan": "gold"}).status_code == 422
    assert client.post("/predict", json={"customer_id": "C0754"}).status_code == 422


def test_request_carries_every_model_feature():
    # The contract with module 04: the request has a field for every numeric feature, plus the plan.
    assert set(CustomerFeatures.model_fields) == {"customer_id", "plan", *NUMERIC}


def test_probes(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json()["status"] == "ready"


def test_without_model_alive_but_not_ready(tmp_path):
    with TestClient(create_app(Settings(model_dir=tmp_path))) as c:
        assert c.get("/healthz").status_code == 200
        assert c.get("/readyz").status_code == 503
        assert c.post("/predict", json=NOVABASE).status_code == 503


def test_train_job_builds_gold_then_uses_module_04(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(cli, "setup_logging", lambda *a: None)
    monkeypatch.setattr("prediction_service.train.train_model", lambda s: seen.setdefault("settings", s))
    monkeypatch.setenv("PREDICTION_MODEL_DIR", str(tmp_path))
    cli.get_settings.cache_clear()
    try:
        assert cli.main(["train", "--trials", "3"]) == 0
        assert seen["settings"].n_trials == 3
        assert seen["settings"].output_dir == tmp_path
        (tmp_path / "churn_model.joblib").write_bytes(b"x")
        seen.clear()
        assert cli.main(["train", "--if-missing"]) == 0  # a model exists: nothing to do
    finally:
        cli.get_settings.cache_clear()
    assert seen == {}
    assert (tmp_path / "lake" / "gold" / "customer_360.parquet").exists()
    assert set(json.loads((tmp_path / "reference.json").read_text())) == set(FEATURES)  # for drift (module 14)


def test_cli_serve(monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "setup_logging", lambda *a: None)
    monkeypatch.setattr("uvicorn.run", lambda app, **kw: calls.append(kw))
    assert cli.main(["serve"]) == 0
    assert calls[0]["port"] == 8101
