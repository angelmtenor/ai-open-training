from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from crm_api.app import create_app
from crm_api.config import Settings
from crm_api.seed import seed

SCENARIO = Path(__file__).resolve().parents[4] / "scenarios" / "acme_crm"


@pytest.fixture(scope="session")
def seeded_db(tmp_path_factory) -> Path:
    db = tmp_path_factory.mktemp("crm") / "crm.db"
    seed(SCENARIO, db)
    return db


@pytest.fixture
def client(seeded_db) -> TestClient:
    return TestClient(create_app(Settings(db_path=seeded_db, scenario_dir=SCENARIO)))
