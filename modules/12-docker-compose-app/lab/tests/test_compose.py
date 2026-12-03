"""The rules this stack promises, checked on compose.yaml itself. No Docker needed."""

import re
from pathlib import Path

import yaml

LAB = Path(__file__).resolve().parents[1]
COMPOSE = yaml.safe_load((LAB / "compose.yaml").read_text(encoding="utf-8"))
SERVICES: dict = COMPOSE["services"]
JOBS = {"seed", "train", "index"}
SECRET_WORDS = ("PASSWORD", "SECRET", "API_KEY", "TOKEN")
NOT_SECRET = {"OPENAI_API_KEYS"}  # the chat app's "key" to the gateway is just a client name (see compose.yaml)


def env(service: dict) -> dict:
    return service.get("environment") or {}


def test_no_secret_is_written_in_compose():
    for name, service in SERVICES.items():
        for key, value in env(service).items():
            if any(word in key for word in SECRET_WORDS) and key not in NOT_SECRET:
                assert "${" in str(value), f"{name}.{key} must come from .env"
        for key, value in env(service).items():
            if key.endswith("_DB_URL"):
                assert "${POSTGRES_PASSWORD}" in value, f"{name}.{key}"


def test_env_example_holds_no_values_for_secrets():
    for line in (LAB / ".env.example").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            if any(word in key for word in SECRET_WORDS):
                assert value == "", key


def test_only_the_proxy_publishes_a_port():
    assert [n for n, s in SERVICES.items() if "ports" in s] == ["proxy"]


def test_images_are_pinned_or_built_here():
    for name, service in SERVICES.items():
        image = service["image"]
        assert re.search(r"@sha256:[0-9a-f]{64}$", image) or (
            image.startswith("crm-copilot/") and "build" in service
        ), name


def test_every_long_running_service_has_a_health_check_and_a_memory_limit():
    for name, service in SERVICES.items():
        if name in JOBS:
            assert service["restart"] == "no", name
            continue
        assert "healthcheck" in service, name
        assert "mem_limit" in service, name


def test_jobs_gate_their_services():
    assert SERVICES["crm-api"]["depends_on"]["seed"]["condition"] == "service_completed_successfully"
    assert SERVICES["prediction"]["depends_on"]["train"]["condition"] == "service_completed_successfully"
    assert SERVICES["rag"]["depends_on"]["index"]["condition"] == "service_completed_successfully"


def test_crm_api_starts_without_its_ai_dependencies():
    # Module 11: prediction and llm-gateway have fallbacks, so crm-api must not wait for them.
    assert not {"prediction", "llm-gateway"} & set(SERVICES["crm-api"]["depends_on"])


def test_profiles():
    core = {n for n, s in SERVICES.items() if "profiles" not in s}
    assert core == {"postgres", "seed", "train", "crm-api", "prediction", "web", "proxy"}
    assert SERVICES["chat"]["profiles"] == ["chat"]
    for name in ("llm-gateway", "qdrant", "index", "rag", "crm-mcp", "course-mcp"):
        assert SERVICES[name]["profiles"] == ["ai", "chat"], name  # the chat needs the ai part


def test_only_the_gateway_gets_the_llm_key():
    holders = [n for n, s in SERVICES.items() if any("ANTHROPIC" in str(v) for v in env(s).values())]
    assert holders == ["llm-gateway"]


def test_the_chat_reaches_the_gateway_and_both_mcp_servers_by_service_name():
    chat = env(SERVICES["chat"])
    assert chat["OPENAI_API_BASE_URLS"] == "http://llm-gateway:8103/v1"
    connections = chat["TOOL_SERVER_CONNECTIONS"]
    assert "http://crm-mcp:8001/mcp" in connections
    assert "http://course-mcp:8002/mcp" in connections


def test_proxy_routes():
    caddy = (LAB / "Caddyfile").read_text(encoding="utf-8")
    for upstream in ("web:8104", "crm-api:8100", "chat:8080"):
        assert f"reverse_proxy {upstream}" in caddy
