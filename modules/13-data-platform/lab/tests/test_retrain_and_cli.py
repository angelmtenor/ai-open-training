import json
from datetime import date
from types import SimpleNamespace

import pytest
from mlflow import MlflowClient

from crm_platform import cli, retrain
from crm_platform.pipeline import run
from crm_platform.source import export


@pytest.fixture
def published(settings, lake, bus):
    export(settings, lake, date(2026, 7, 1))
    run(settings, lake, date(2026, 7, 1), bus)


@pytest.fixture
def registry(settings, tmp_path, monkeypatch):
    monkeypatch.setenv("MLFLOW_ALLOW_FILE_STORE", "true")  # the stack uses an MLflow server; the tests, files
    monkeypatch.setenv("MLFLOW_DISABLE_AGENT_HINT", "1")
    return settings.model_copy(update={"mlflow_url": (tmp_path / "mlruns").as_uri()})


def test_retrain_needs_published_data(settings, lake):
    with pytest.raises(RuntimeError, match="nothing published"):
        retrain.retrain(settings, lake)


def test_retrain_registers_and_promotes_only_a_better_model(registry, lake, published, monkeypatch):
    first = retrain.retrain(registry, lake, trials=2)  # module 04's real training, on the lake's gold
    assert first["promoted"] is True
    assert first["champion_before"] is None
    assert first["data_run"] == "2026-07-01"
    client = MlflowClient()
    champion = client.get_model_version_by_alias("churn-model", "champion")
    assert str(champion.version) == first["version"] == "1"
    assert client.get_run(champion.run_id).data.tags["data.run"] == "2026-07-01"

    def worse(churn):
        churn.output_dir.mkdir(parents=True, exist_ok=True)
        (churn.output_dir / "churn_model.joblib").write_bytes(b"model")
        metrics = {retrain.TUNED: {"pr_auc": first["pr_auc"] - 0.1, "roc_auc": 0.5}}
        return SimpleNamespace(metrics=metrics, cv={retrain.TUNED: 0.4}, params={}, model_path=churn.model_path)

    monkeypatch.setattr(retrain, "train_model", worse)
    second = retrain.retrain(registry, lake)
    assert second["promoted"] is False
    assert second["version"] == "2"
    assert str(client.get_model_version_by_alias("churn-model", "champion").version) == "1"


def test_cli(settings, lake, monkeypatch, capsys, make_bus):
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "Lake", lambda s: lake)
    monkeypatch.setattr(cli, "setup_logging", lambda *a: None)
    monkeypatch.setattr("crm_platform.events.KafkaBus", lambda s: make_bus())

    assert cli.main(["export", "--date", "2026-07-01"]) == 0
    assert cli.main(["run", "--date", "2026-07-01"]) == 0
    assert cli.main(["export", "--date", "2026-07-02", "--bad"]) == 0
    assert cli.main(["run", "--date", "2026-07-02"]) == 1  # blocked
    capsys.readouterr()

    assert cli.main(["status"]) == 0
    status = json.loads(capsys.readouterr().out)
    assert status["runs"] == {"2026-07-01": "published, 789 event(s)", "2026-07-02": "blocked"}
    assert status["published"]["run"] == "2026-07-01"
    assert status["landed"] == ["2026-07-01", "2026-07-02"]

    assert cli.main(["ls", "runs/2026-07-02/quarantine/"]) == 0
    assert capsys.readouterr().out.strip() == "runs/2026-07-02/quarantine/monthly_usage.csv"
    assert cli.main(["cat", "published/current.json"]) == 0
    assert '"run": "2026-07-01"' in capsys.readouterr().out
