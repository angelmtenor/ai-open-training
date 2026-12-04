"""GET /customers/{id}/insight: the happy path, each fallback, and one request id across services."""

import json
import logging
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from crm_insight import cli
from crm_insight.app import create_app
from crm_insight.config import Settings

from .conftest import PREDICTION, SCENARIO, FakeService, llm_reply

CONTRACT = Path(__file__).resolve().parents[1] / "openapi.json"


def app(db, prediction, gateway) -> TestClient:
    settings = Settings(db_path=db, scenario_dir=SCENARIO)
    return TestClient(
        create_app(
            settings, prediction.client("prediction", caller="crm-api"), gateway.client("llm-gateway", caller="crm-api")
        )
    )


def test_insight_with_both_services(seeded_db):
    prediction, gateway = FakeService(PREDICTION), FakeService(llm_reply("Usage fell. Dear Novabase…"))
    with app(seeded_db, prediction, gateway) as c:
        r = c.get("/customers/C0754/insight")
    body = r.json()
    assert r.status_code == 200
    assert body["name"] == "Novabase Analytics"
    assert body["risk"]["method"] == "model"
    assert body["risk"]["churn_probability"] == 0.83
    assert body["risk"]["reasons"][0].startswith("active_ratio_3m = 0.333")
    assert body["summary"] == "Usage fell. Dear Novabase…"
    assert body["degraded"] == []
    # prediction got the customer's features; the gateway got a prompt with the model's reasons
    assert prediction.sent()["months_to_renewal"] >= 1
    prompt = gateway.sent()["messages"][0]["content"]
    assert "Novabase Analytics" in prompt
    assert "active_ratio_3m" in prompt
    assert "churn model" in prompt


def test_prediction_down_falls_back_to_rules(seeded_db):
    prediction, gateway = FakeService(httpx.ConnectError("refused")), FakeService(llm_reply("Summary"))
    with app(seeded_db, prediction, gateway) as c:
        body = c.get("/customers/C0754/insight").json()
    assert body["risk"]["method"] == "rules"
    assert body["risk"]["churn_probability"] is None
    assert 0 <= body["risk"]["health_score"] <= 100
    assert body["summary"] == "Summary"  # the LLM still writes, from the rule-based reasons
    assert "rule-based health score" in gateway.sent()["messages"][0]["content"]
    assert body["degraded"] == ["prediction: connection refused — used the rule-based health score"]
    assert len(prediction.requests) == 2  # one retry: POST /predict is idempotent


def test_gateway_down_keeps_the_risk(seeded_db):
    prediction, gateway = FakeService(PREDICTION), FakeService(httpx.ReadTimeout("slow"))
    with app(seeded_db, prediction, gateway) as c:
        body = c.get("/customers/C0754/insight").json()
    assert body["risk"]["method"] == "model"
    assert body["summary"] is None
    assert body["degraded"][0].startswith("llm-gateway: no answer within")
    assert len(gateway.requests) == 1  # never retried on a timeout: the tokens may be spent already


def test_both_down_is_still_an_answer(seeded_db):
    prediction, gateway = FakeService(503), FakeService(429)
    with app(seeded_db, prediction, gateway) as c:
        r = c.get("/customers/C0754/insight")
    assert r.status_code == 200
    assert [d.split(":")[0] for d in r.json()["degraded"]] == ["prediction", "llm-gateway"]


def test_one_request_id_everywhere(seeded_db, caplog):
    caplog.set_level(logging.INFO)
    prediction, gateway = FakeService(PREDICTION), FakeService(llm_reply("ok"))
    with app(seeded_db, prediction, gateway) as c:
        r = c.get("/customers/C0754/insight", headers={"X-Request-ID": "trace-me"})
    assert r.headers["x-request-id"] == "trace-me"
    assert prediction.requests[0].headers["x-request-id"] == "trace-me"
    assert gateway.requests[0].headers["x-request-id"] == "trace-me"
    assert prediction.requests[0].headers["x-client-id"] == "crm-api"
    access = [rec for rec in caplog.records if rec.name == "crm_api.access"]
    assert access[-1].fields["request_id"] == "trace-me"  # module 10's own log line sees the same id


def test_new_request_id_is_shared_too(seeded_db, caplog):
    caplog.set_level(logging.INFO)
    prediction, gateway = FakeService(PREDICTION), FakeService(llm_reply("ok"))
    with app(seeded_db, prediction, gateway) as c:
        r = c.get("/customers/C0754/insight")
    rid = r.headers["x-request-id"]
    assert prediction.requests[0].headers["x-request-id"] == rid
    access = [rec for rec in caplog.records if rec.name == "crm_api.access"]
    assert access[-1].fields["request_id"] == rid


def test_without_summary_no_llm_call(seeded_db):
    prediction, gateway = FakeService(PREDICTION), FakeService(llm_reply("ok"))
    with app(seeded_db, prediction, gateway) as c:
        body = c.get("/customers/C0754/insight", params={"summary": "false"}).json()
    assert body["risk"]["method"] == "model"
    assert body["summary"] is None
    assert body["degraded"] == []
    assert gateway.requests == []


def test_unknown_customer_never_calls_anyone(seeded_db):
    prediction, gateway = FakeService(PREDICTION), FakeService(llm_reply("ok"))
    with app(seeded_db, prediction, gateway) as c:
        assert c.get("/customers/C9999/insight").status_code == 404
    assert prediction.requests == gateway.requests == []


def test_module_10_endpoints_still_work(seeded_db):
    with app(seeded_db, FakeService(PREDICTION), FakeService(llm_reply("ok"))) as c:
        assert c.get("/customers/C0754/health").json()["method"] == "rules"
        assert c.get("/readyz").json()["status"] == "ready"


def test_openapi_matches_committed_contract():
    assert create_app(Settings()).openapi() == json.loads(CONTRACT.read_text(encoding="utf-8"))


def test_default_clients_follow_the_architecture():
    application = create_app(Settings())
    assert application.version == "0.2.0"
    s = Settings()
    assert (s.prediction_timeout, s.gateway_timeout) == (2.0, 90.0)  # module 09's architecture.yaml


def test_cli(monkeypatch, tmp_path, capsys):
    calls = []
    monkeypatch.setattr(cli, "setup_logging", lambda *a: None)
    monkeypatch.setattr("uvicorn.run", lambda app, **kw: calls.append(kw))
    monkeypatch.setattr("crm_api.seed.seed", lambda scenario, db: calls.append(db))
    monkeypatch.setenv("CRM_API_DB_PATH", str(tmp_path / "crm.db"))
    cli.get_settings.cache_clear()
    try:
        assert cli.main(["seed"]) == 0
        assert cli.main(["openapi"]) == 0
        assert cli.main(["serve"]) == 0
    finally:
        cli.get_settings.cache_clear()
    assert calls[0] == tmp_path / "crm.db"
    assert json.loads(capsys.readouterr().out)["info"]["version"] == "0.2.0"
    assert calls[1]["port"] == 8100


def test_with_an_issuer_set_every_data_endpoint_needs_a_token(seeded_db):
    # Module 15 turns auth on with settings. The probes and the docs stay open; data does not.
    settings = Settings(
        db_path=seeded_db, scenario_dir=SCENARIO, auth_issuer="http://kc/realms/acme", auth_jwks_url="http://kc/certs"
    )
    prediction, gateway = FakeService(PREDICTION), FakeService(llm_reply("x"))
    api = create_app(settings, prediction.client("prediction"), gateway.client("llm-gateway"))
    with TestClient(api) as c:
        assert c.get("/healthz").status_code == 200
        assert c.get("/openapi.json").status_code == 200
        for path in ("/customers", "/customers/C0754", "/customers/C0754/insight", "/tasks?customer_id=C0754"):
            r = c.get(path)
            assert r.status_code == 401, path
            assert r.json() == {"detail": "missing bearer token"}
        assert c.post("/tasks", json={}).status_code == 401
    assert prediction.requests == []  # rejected before any work
