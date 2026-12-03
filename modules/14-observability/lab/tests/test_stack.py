"""The promises of this module, checked on its files. No Docker needed."""

import json
import re
from pathlib import Path

import yaml

LAB = Path(__file__).resolve().parents[1]
MODULE_12 = LAB.parents[1] / "12-docker-compose-app" / "lab"
BASE = yaml.safe_load((MODULE_12 / "compose.yaml").read_text())["services"]
OVERRIDE = yaml.safe_load((LAB / "compose.otel.yaml").read_text())["services"]
COMPOSE = yaml.safe_load((LAB / "compose.yaml").read_text())
DASHBOARD = json.loads((LAB / "grafana" / "crm-copilot.json").read_text())
ALERTS = yaml.safe_load((LAB / "grafana" / "alerting.yaml").read_text())
SERVERS = {"crm-api", "prediction", "web", "llm-gateway", "rag", "crm-mcp", "course-mcp"}
# What the services export (checked against a running stack when this module was written).
METRICS = {
    "http_server_request_duration_seconds",
    "gen_ai_client_token_usage",
    "gen_ai_client_operation_duration_seconds",
    "llm_gateway_cost_USD_total",
    "model_feature_psi",
}


def test_it_extends_module_12_with_an_override():
    [included] = COMPOSE["include"]
    assert [(LAB / p).resolve() for p in included["path"]] == [MODULE_12 / "compose.yaml", LAB / "compose.otel.yaml"]
    assert COMPOSE["name"] == "crm-copilot"
    assert set(COMPOSE["services"]) == {"lgtm"}


def test_every_long_running_python_service_runs_under_opentelemetry():
    assert set(OVERRIDE) == SERVERS
    for name, service in OVERRIDE.items():
        assert service["command"] == ["opentelemetry-instrument", *BASE[name]["command"]], name
        env = service["environment"]
        assert env["OTEL_SERVICE_NAME"] == name
        assert env["OTEL_EXPORTER_OTLP_ENDPOINT"] == "http://lgtm:4318"
        assert "healthz" in env["OTEL_PYTHON_EXCLUDED_URLS"]


def test_no_secret_reaches_the_telemetry_backend():
    lgtm = COMPOSE["services"]["lgtm"]
    assert "environment" not in lgtm
    assert re.search(r"@sha256:[0-9a-f]{64}$", lgtm["image"])
    assert "mem_limit" in lgtm
    assert "healthcheck" in lgtm
    assert "ports" not in lgtm  # Grafana is reached through module 12's proxy
    assert "@grafana host grafana.localhost" in (MODULE_12 / "Caddyfile").read_text()


def queries():
    return [
        t["expr"] for p in DASHBOARD["panels"] for t in p.get("targets", []) if t["datasource"]["type"] == "prometheus"
    ]


def test_dashboard_covers_red_llm_and_drift_with_known_metrics():
    used = {m for q in queries() for m in METRICS if m in q}
    assert used == METRICS
    titles = [p["title"] for p in DASHBOARD["panels"]]
    for expected in ("Requests per second", "Errors per second (5xx)", "Tokens per minute", "PSI per feature"):
        assert any(t.startswith(expected) for t in titles), expected
    assert DASHBOARD["uid"] == "crm-copilot"


def test_drift_alert_uses_the_services_threshold():
    drift = (LAB.parents[1] / "11-microservices/lab/services/prediction/src/prediction_service/drift.py").read_text()
    found = re.search(r"^THRESHOLD = ([0-9.]+)$", drift, re.M)
    assert found
    threshold = float(found.group(1))
    [rule] = ALERTS["groups"][0]["rules"]
    query, condition = rule["data"]
    assert "model_feature_psi" in query["model"]["expr"]
    assert condition["model"]["conditions"][0]["evaluator"] == {"type": "gt", "params": [threshold]}
    assert rule["noDataState"] == "OK"
