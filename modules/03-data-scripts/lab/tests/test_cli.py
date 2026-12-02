from __future__ import annotations

from crm_data import cli
from crm_data.config import Settings


def test_cli_all_then_sql(mini_scenario, tmp_path, monkeypatch, capsys):
    settings = Settings(scenario_dir=mini_scenario.root, output_dir=tmp_path / "out", inbox_dir=tmp_path / "inbox")
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    assert cli.main(["all"]) == 0
    assert (tmp_path / "out" / "quality_report.md").exists()
    assert cli.main(["sql", "SELECT count(*) AS n FROM silver.customers"]) == 0
    assert "2" in capsys.readouterr().out
