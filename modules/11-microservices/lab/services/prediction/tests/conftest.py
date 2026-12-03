"""A small model bundle, trained in a second on made-up customers, shaped like module 04's."""

import joblib
import numpy as np
import polars as pl
import pytest
from crm_churn.features import NUMERIC, FeatureBuilder
from crm_churn.models import lightgbm
from fastapi.testclient import TestClient

from prediction_service.app import create_app
from prediction_service.config import Settings

NOVABASE = {
    "customer_id": "C0754",
    "name": "Novabase Analytics",  # extra fields are ignored
    "plan": "business",
    "seats": 22,
    "discount_pct": 10.0,
    "mrr_eur": 1870.0,
    "n_addons": 1,
    "tenure_months": 31,
    "months_to_renewal": 2,
    "active_ratio_3m": 0.33,
    "active_ratio_trend": -0.2,
    "sessions_per_user_3m": 4.1,
    "features_used_3m": 3.0,
    "tickets_3m": 8,
    "api_calls_3m": 120,
    "last_nps": 6,
    "nps_answers": 2,
    "notes_90d": 3,
    "problem_notes_90d": 2,
    "days_since_last_note": 16,
}


@pytest.fixture(scope="session")
def model_path(tmp_path_factory):
    rng = np.random.default_rng(0)
    n = 300
    frame = pl.DataFrame({c: rng.uniform(0, 10, n) for c in NUMERIC}).with_columns(
        pl.Series("plan", rng.choice(["starter", "business", "enterprise"], n)),
        pl.Series("active_ratio_3m", rng.uniform(0, 1, n)),
        pl.Series("months_to_renewal", rng.integers(1, 12, n)),
    )
    y = (frame["active_ratio_3m"].to_numpy() < 0.35).astype(int)  # low usage = churn, in this toy world
    fb = FeatureBuilder().fit(frame)
    model = lightgbm(fb.transform(frame), y, {"n_estimators": 30})
    path = tmp_path_factory.mktemp("models") / "churn_model.joblib"
    joblib.dump({"model": model, "features": fb, "threshold": 0.5, "k": 30}, path)
    return path


@pytest.fixture
def client(model_path):
    with TestClient(create_app(Settings(model_dir=model_path.parent))) as c:
        yield c
