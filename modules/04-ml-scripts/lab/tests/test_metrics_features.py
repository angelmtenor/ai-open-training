from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from crm_churn.features import FeatureBuilder
from crm_churn.metrics import evaluate, precision_at_k, recall_at_k
from tests.conftest import fake_gold


def test_precision_and_recall_at_k():
    y = np.array([1, 0, 1, 0, 0, 1])
    scores = np.array([0.9, 0.8, 0.7, 0.1, 0.2, 0.05])
    assert precision_at_k(y, scores, 2) == 0.5  # top 2 = rows 0 and 1 → one churner
    assert recall_at_k(y, scores, 3) == pytest.approx(2 / 3)  # top 3 holds 2 of the 3 churners


def test_random_scores_have_auc_near_half():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 5000)
    m = evaluate(y, rng.uniform(size=5000), k=500)
    assert m["roc_auc"] == pytest.approx(0.5, abs=0.03)


def test_feature_builder_fills_nulls_with_training_medians():
    frame = fake_gold(50, date(2025, 12, 31), 3)
    fb = FeatureBuilder().fit(frame)
    x = fb.transform(frame)
    assert x.shape == (50, len(fb.names))
    assert not np.isnan(x).any()
    assert "last_nps_missing" in fb.names
    assert "plan=starter" in fb.names


def test_transform_before_fit_fails():
    with pytest.raises(RuntimeError):
        FeatureBuilder().transform(fake_gold(5, date(2025, 12, 31), 4))
