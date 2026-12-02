from __future__ import annotations

import joblib

from crm_churn import cli
from crm_churn.train import train


def test_train_beats_baselines_and_writes_outputs(settings):
    result = train(settings)
    m = result.metrics
    assert m["LightGBM (tuned)"]["pr_auc"] > m["base rate"]["pr_auc"] + 0.2
    assert set(result.cv) == {"LightGBM (default)", "LightGBM (tuned)"}
    assert "num_leaves" in result.params
    for f in (
        "metrics.md",
        "model_card.md",
        "pr_curve.png",
        "calibration.png",
        "importance.png",
        "shap_beeswarm.png",
        "predictions_test.csv",
        "churn_model.joblib",
    ):
        assert (settings.output_dir / f).exists(), f
    bundle = joblib.load(settings.model_path)
    assert 0 < bundle["threshold"] < 1


def test_leakage_makes_the_test_score_too_good_to_be_true(settings):
    honest = train(settings)
    leaky = train(settings, leaky=True)
    tuned = "LightGBM (tuned)"
    assert leaky.metrics[tuned]["pr_auc"] > 0.95
    assert leaky.metrics[tuned]["pr_auc"] > honest.metrics[tuned]["pr_auc"]
    assert "LEAKY" in (settings.output_dir / "model_card.md").read_text()


def test_cli_predict_and_errors(settings, monkeypatch, capsys):
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    assert cli.main(["train"]) == 0
    assert cli.main(["predict", "C2000"]) == 0
    out = capsys.readouterr().out
    assert "churn risk" in out
    assert (settings.output_dir / "why_C2000.png").exists()
    assert cli.main(["predict", "C9999"]) == 1
    assert cli.main(["errors"]) == 0
    assert "churners outside the top" in capsys.readouterr().out
