"""The seed job is idempotent and keeps tasks; the CLI and logging work."""

import json
import logging

from crm_api import cli
from crm_api.db import connect, count_customers
from crm_api.logs import FieldsJsonFormatter
from crm_api.seed import seed

from .conftest import SCENARIO


def test_seed_is_idempotent_and_keeps_tasks(tmp_path):
    db = tmp_path / "crm.db"
    assert count_customers(db) == 0
    assert seed(SCENARIO, db) == 789
    with connect(db) as con:
        con.execute("INSERT INTO tasks (customer_id, title, due_date, created_at) VALUES ('C0754', 't', 'd', 'c')")
    assert seed(SCENARIO, db) == 789
    assert count_customers(db) == 789
    with connect(db) as con:
        assert con.execute("SELECT count(*) FROM tasks").fetchone()[0] == 1
        columns = [r[1] for r in con.execute("PRAGMA table_info(customers)")]
    assert "churned_next_6m" not in columns


def test_cli_openapi(capsys):
    assert cli.main(["openapi"]) == 0
    assert json.loads(capsys.readouterr().out)["info"]["title"] == "crm-api"


def test_cli_seed(tmp_path, monkeypatch):
    monkeypatch.setenv("CRM_API_DB_PATH", str(tmp_path / "crm.db"))
    monkeypatch.setenv("CRM_API_SCENARIO_DIR", str(SCENARIO))
    cli.get_settings.cache_clear()
    try:
        assert cli.main(["seed"]) == 0
    finally:
        cli.get_settings.cache_clear()
    assert count_customers(tmp_path / "crm.db") == 789


def test_json_log_line_has_fields():
    record = logging.LogRecord("crm_api.access", logging.INFO, __file__, 1, "GET / 200", None, None)
    record.fields = {"status": 200, "ms": 1.5}
    line = json.loads(FieldsJsonFormatter().format(record))
    assert line["msg"] == "GET / 200"
    assert line["status"] == 200
