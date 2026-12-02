"""The OpenAPI document is the contract. A change to it must be deliberate and reviewed.

If this test fails, you changed what clients see. If that was the plan, run `make openapi`
and commit openapi.json with the change, so the reviewer sees the contract diff.
"""

import json
from pathlib import Path

from crm_api.app import create_app

CONTRACT = Path(__file__).resolve().parents[1] / "openapi.json"


def test_openapi_matches_committed_contract():
    assert create_app().openapi() == json.loads(CONTRACT.read_text(encoding="utf-8"))


def test_every_operation_is_documented():
    paths = create_app().openapi()["paths"]
    for path, ops in paths.items():
        for method, op in ops.items():
            assert op.get("description") or op.get("summary"), f"{method.upper()} {path} has no docs"
            assert "200" in op["responses"] or "201" in op["responses"], f"{method.upper()} {path}"
