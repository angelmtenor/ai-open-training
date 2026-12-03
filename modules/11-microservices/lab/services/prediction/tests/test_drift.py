"""Drift: the reference, the PSI, the monitor and GET /drift (module 14)."""

import json
import shutil

import numpy as np
import polars as pl
import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from prediction_service import drift
from prediction_service.app import create_app
from prediction_service.config import Settings

from .conftest import NOVABASE


def training_rows(n=1000, seed=1):
    rng = np.random.default_rng(seed)
    return pl.DataFrame(
        {
            "active_ratio_3m": rng.uniform(0.2, 1.0, n),
            "sessions_per_user_3m": rng.uniform(2, 20, n),
            "tickets_3m": rng.integers(0, 6, n),
            "last_nps": rng.choice([None, *range(11)], n).tolist(),
            "mrr_eur": rng.uniform(50, 5000, n),
        },
        strict=False,
    )


def test_reference_has_deciles_per_feature():
    ref = drift.reference(training_rows())
    assert set(ref) == set(drift.FEATURES)
    usage = ref["active_ratio_3m"]
    assert len(usage["edges"]) == 9
    assert sum(usage["expected"]) == pytest.approx(1)
    assert all(e == pytest.approx(0.1, abs=0.01) for e in usage["expected"])


def test_psi():
    assert drift.psi([0.5, 0.5], [0.5, 0.5]) == 0
    assert drift.psi([0.5, 0.5], [0.6, 0.4]) == pytest.approx(0.0405, abs=1e-4)
    assert drift.psi([0.5, 0.5], [1.0, 0.0]) > 1  # an empty bin does not divide by zero


def test_monitor_stays_quiet_on_similar_data_and_flags_a_shift():
    ref = drift.reference(training_rows())
    monitor = drift.DriftMonitor(ref, window=200, min_samples=50)
    assert monitor.psi()["active_ratio_3m"] is None  # too few samples yet
    for row in training_rows(200, seed=2).iter_rows(named=True):
        monitor.observe(row)
    assert all(v < 0.1 for v in monitor.psi().values())
    for _ in range(200):  # now everybody stopped using the product
        monitor.observe({"active_ratio_3m": 0.01, "tickets_3m": 25})
    shifted = monitor.psi()
    assert shifted["active_ratio_3m"] > drift.THRESHOLD
    assert shifted["tickets_3m"] > drift.THRESHOLD
    assert shifted["mrr_eur"] < 0.1  # untouched features keep their earlier window


@pytest.fixture
def drift_client(model_path, tmp_path):
    shutil.copy(model_path, tmp_path / model_path.name)
    (tmp_path / "reference.json").write_text(json.dumps(drift.reference(training_rows())))
    with TestClient(create_app(Settings(model_dir=tmp_path))) as c:
        yield c
    drift.activate(None)


def test_drift_endpoint_and_gauge(drift_client):
    reader = InMemoryMetricReader()
    provider = MeterProvider(metric_readers=[reader])
    gauge = provider.get_meter("test").create_observable_gauge("model.feature.psi", callbacks=[drift._observe])
    assert gauge is not None
    unusual = {**NOVABASE, "active_ratio_3m": 0.01, "tickets_3m": 30}
    for _ in range(99):
        assert drift_client.post("/predict", json=unusual).status_code == 200
    assert drift_client.get("/drift").json()["psi"]["active_ratio_3m"] is None  # 99 < 100: too few to judge
    assert drift_client.post("/predict", json=unusual).status_code == 200
    body = drift_client.get("/drift").json()
    assert body["window"] == 100
    assert body["threshold"] == 0.25
    assert {"active_ratio_3m", "tickets_3m"} <= set(body["drifting"])
    points = reader.get_metrics_data().resource_metrics[0].scope_metrics[0].metrics[0].data.data_points
    assert {p.attributes["feature"]: p.value for p in points}["active_ratio_3m"] == body["psi"]["active_ratio_3m"]


def test_drift_without_a_reference(client):
    assert client.get("/drift").json()["status"].startswith("no reference")
