"""The secured stack and the pipeline, checked as files (no Docker needed)."""

import json
import re
from pathlib import Path

import yaml

LAB = Path(__file__).resolve().parents[1]
REPO = LAB.parents[2]
M12 = REPO / "modules" / "12-docker-compose-app" / "lab"


class Loader(yaml.SafeLoader):
    pass


Loader.add_constructor("!reset", lambda loader, node: "!reset")  # Compose's tag to remove a value


def load(path: Path) -> dict:
    return yaml.load(path.read_text(), Loader=Loader)  # noqa: S506 - our own files, SafeLoader subclass


OVERRIDE = load(LAB / "compose.security.yaml")["services"]
COMPOSE = load(LAB / "compose.yaml")
REALM = json.loads((LAB / "keycloak" / "acme-realm.json").read_text())
PIPELINE = load(REPO / ".github" / "workflows" / "crm-copilot.yml")


def test_compose_includes_module_12_with_the_override():
    include = COMPOSE["include"][0]
    assert include["path"] == ["../../12-docker-compose-app/lab/compose.yaml", "compose.security.yaml"]
    assert COMPOSE["name"] == load(M12 / "compose.yaml")["name"]


def test_every_service_that_holds_data_checks_tokens():
    issuer = "http://auth.localhost:${PROXY_PORT:-8080}/realms/acme"
    assert OVERRIDE["crm-api"]["environment"]["CRM_API_AUTH_ISSUER"] == issuer
    assert OVERRIDE["web"]["environment"]["WEB_AUTH_ISSUER"] == issuer
    assert COMPOSE["services"]["signin"]["environment"]["OAUTH2_PROXY_OIDC_ISSUER_URL"] == issuer
    assert COMPOSE["services"]["keycloak"]["environment"]["KC_HOSTNAME"] + "/realms/acme" == issuer


def test_every_caller_of_crm_api_sends_a_token():
    callers = [name for name, s in load(M12 / "compose.yaml")["services"].items() if "http://crm-api:8100" in str(s)]
    assert sorted(callers) == ["course-mcp", "crm-mcp", "web"]
    assert OVERRIDE["crm-mcp"]["environment"]["MCP_TOKEN_URL"].endswith("/openid-connect/token")
    assert COMPOSE["services"]["signin"]["environment"]["OAUTH2_PROXY_PASS_ACCESS_TOKEN"] == "true"  # → web → crm-api
    # course-mcp only reads the course and asks rag: it never calls crm-api, so it needs no token.
    course = (REPO / "modules/12-docker-compose-app/lab/services/mcp/src/copilot_mcp/course.py").read_text()
    assert "crm_api_url" not in course


def test_the_llm_key_is_a_secret_file_not_an_environment_variable():
    gateway = OVERRIDE["llm-gateway"]
    assert gateway["environment"]["LLM_GATEWAY_ANTHROPIC_API_KEY"] == "!reset"
    assert gateway["secrets"] == [{"source": "anthropic_api_key", "target": "anthropic_api_key"}]
    secret = load(LAB / "compose.security.yaml")["secrets"]["anthropic_api_key"]["file"]
    assert secret == "../../15-security-cicd/lab/secrets/anthropic_api_key"  # relative to module 12's folder


def test_no_secret_is_written_in_the_files():
    for path in (LAB / "compose.yaml", LAB / "compose.security.yaml", LAB / "keycloak" / "acme-realm.json"):
        text = path.read_text()
        for key in ("PASSWORD", "SECRET"):
            for value in re.findall(rf'{key}["\']?\s*[:=]\s*["\']?([^"\'\s,}}]+)', text):
                assert value.startswith("${"), f"{path.name}: {key} = {value}"


def test_every_placeholder_has_a_value_in_the_env_example():
    names = set(re.findall(r"\$\{(\w+)", (LAB / "keycloak" / "acme-realm.json").read_text()))
    env = (LAB / ".env.example").read_text()
    assert names - {"PROXY_PORT"} <= set(re.findall(r"^(\w+)=", env, re.M))
    assert names <= set(COMPOSE["services"]["keycloak"]["environment"])


def test_realm_roles_users_and_audience():
    roles = {u["username"]: set(u["realmRoles"]) for u in REALM["users"]}
    assert roles["alex"] == {"crm-reader"}
    assert roles["morgan"] == {"crm-reader", "crm-writer"}
    assert roles["service-account-crm-cli"] == {"crm-reader"}
    for client in REALM["clients"]:
        mapper = client["protocolMappers"][0]["config"]
        assert mapper["included.custom.audience"] == "crm-api", client["clientId"]
        assert client["directAccessGrantsEnabled"] is False  # no passwords sent to clients
    web = next(c for c in REALM["clients"] if c["clientId"] == "crm-web")
    assert web["attributes"]["pkce.code.challenge.method"] == "S256"


def test_the_web_app_is_only_reachable_through_sign_in():
    caddy = (LAB / "Caddyfile").read_text()
    default = caddy[caddy.rindex("handle {") :]
    assert "reverse_proxy signin:4180" in default
    assert "web:8104" not in caddy
    assert COMPOSE["services"]["signin"]["environment"]["OAUTH2_PROXY_UPSTREAMS"] == "http://web:8104"
    assert "ports" not in COMPOSE["services"]["signin"] and "ports" not in COMPOSE["services"]["keycloak"]


def test_pipeline_least_privilege_and_pinned_actions():
    assert PIPELINE["permissions"] == {"contents": "read"}
    jobs = PIPELINE["jobs"]
    assert jobs["images"]["needs"] == "eval"
    assert jobs["images"]["permissions"]["packages"] == "write"
    for job in jobs.values():
        for step in job["steps"]:
            if "uses" in step:
                assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", step["uses"]), step["uses"]


def test_every_workflow_pins_its_actions_by_commit():
    """The rule holds for the repository's other workflows too, not just the pipeline."""
    for path in sorted((REPO / ".github" / "workflows").glob("*.yml")):
        for job in load(path)["jobs"].values():
            for step in job["steps"]:
                if "uses" in step:
                    assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", step["uses"]), f"{path.name}: {step['uses']}"


def test_pipeline_scans_and_only_publishes_from_main():
    steps = {s.get("name", s.get("uses")): s for s in PIPELINE["jobs"]["images"]["steps"]}
    scan = steps["Scan (fail on a CRITICAL vulnerability that has a fix)"]["with"]
    assert scan["exit-code"] == "1" and scan["severity"] == "CRITICAL"
    for name in ("Log in to GHCR", "Publish"):
        assert steps[name]["if"] == "github.event_name == 'push' && github.ref == 'refs/heads/main'"
    images = {m["name"] for m in PIPELINE["jobs"]["images"]["strategy"]["matrix"]["include"]}
    built = {
        s["image"].split("/")[1].split(":")[0] for s in load(M12 / "compose.yaml")["services"].values() if "build" in s
    }
    assert images == built


def test_pipeline_runs_the_eval_this_lab_defines():
    run = PIPELINE["jobs"]["eval"]["steps"][-1]["run"]
    assert run == "make -C modules/15-security-cicd/lab eval"
    assert re.search(r"^eval:", (LAB / "Makefile").read_text(), re.M)
