"""The same API on Postgres. Skipped unless CRM_API_TEST_DB_URL points at an empty database.

Module 12 runs it against the compose stack's Postgres:
    CRM_API_TEST_DB_URL=postgresql://crm:…@localhost:5432/crm make test
"""

import os

import pytest
from fastapi.testclient import TestClient

from crm_api.app import create_app
from crm_api.config import Settings
from crm_api.db import Row, count_customers, is_postgres, tasks_schema
from crm_api.seed import seed

from .conftest import SCENARIO

URL = os.environ.get("CRM_API_TEST_DB_URL", "")


def test_dialects():
    assert is_postgres("postgresql://u:p@h/db")
    assert not is_postgres("output/crm.db")
    assert "IDENTITY" in tasks_schema("postgresql://h/db")
    assert "AUTOINCREMENT" in tasks_schema("crm.db")
    row = Row(a=1, b=2)
    assert (row[1], row["a"], dict(row)) == (2, 1, {"a": 1, "b": 2})


def test_unreachable_postgres_is_not_ready():
    assert count_customers("postgresql://nobody@127.0.0.1:1/none?connect_timeout=1") == 0


@pytest.mark.skipif(not URL, reason="set CRM_API_TEST_DB_URL to run against Postgres")
def test_seed_and_api_on_postgres():
    assert seed(SCENARIO, URL) == 789
    assert seed(SCENARIO, URL) == 789  # idempotent here too
    client = TestClient(create_app(Settings(db_url=URL)))
    assert client.get("/readyz").json()["customers"] == 789
    assert client.get("/customers/C0754").json()["name"] == "Novabase Analytics"
    assert client.get("/customers/C0754/health").json()["method"] == "rules"
    new = {"customer_id": "C0754", "title": "Call to discuss the renewal", "due_date": "2026-07-15"}
    task = client.post("/tasks", json=new).json()
    assert task["id"] >= 1
    assert task in client.get("/tasks", params={"customer_id": "C0754"}).json()
