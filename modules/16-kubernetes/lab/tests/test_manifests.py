"""Every profile, built with Kustomize and checked: security, probes, limits, and the match with Compose.

The tests need `kubectl` (it bundles Kustomize), not a cluster. Without kubectl they are skipped.
"""

import re
import shutil
import subprocess
from functools import cache
from pathlib import Path

import pytest
import yaml

LAB = Path(__file__).resolve().parents[1]
MODULES = LAB.parents[1]
COMPOSE = yaml.safe_load((MODULES / "12-docker-compose-app/lab/compose.yaml").read_text())["services"]
OTEL = yaml.safe_load((MODULES / "14-observability/lab/compose.otel.yaml").read_text())["services"]
PROFILES = ("lite", "full", "obs")

pytestmark = pytest.mark.skipif(shutil.which("kubectl") is None, reason="kubectl (with Kustomize) is not installed")


@cache
def build(profile: str) -> list[dict]:
    out = subprocess.run(
        ["kubectl", "kustomize", "--load-restrictor", "LoadRestrictionsNone", str(LAB / "k8s/overlays" / profile)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [d for d in yaml.safe_load_all(out) if d]


def objects(profile: str, kind: str) -> dict[str, dict]:
    return {o["metadata"]["name"]: o for o in build(profile) if o["kind"] == kind}


def pod_specs(profile: str) -> dict[str, dict]:
    """Every pod template, by workload name."""
    specs = {}
    for o in build(profile):
        if o["kind"] in {"Deployment", "StatefulSet", "Job"}:
            specs[o["metadata"]["name"]] = o["spec"]["template"]["spec"]
        elif o["kind"] == "CronJob":
            specs[o["metadata"]["name"]] = o["spec"]["jobTemplate"]["spec"]["template"]["spec"]
    return specs


def mebibytes(value: str) -> int:
    number, unit = re.fullmatch(r"(\d+)(\w+)", value).groups()  # type: ignore[union-attr]
    return int(number) * {"Mi": 1, "Gi": 1024, "m": 1, "g": 1024}[unit]


def test_each_profile_runs_what_it_promises():
    lite = set(objects("lite", "Deployment"))
    assert lite == {"crm-api", "prediction", "web", "llm-gateway", "crm-mcp"}
    assert set(objects("full", "Deployment")) == lite | {"rag", "course-mcp"}
    assert set(objects("obs", "Deployment")) == lite | {"rag", "course-mcp", "lgtm"}
    assert set(objects("full", "StatefulSet")) == {"postgres", "qdrant"}
    for profile in PROFILES:
        assert all(o["metadata"].get("namespace") == "crm-copilot" for o in build(profile) if o["kind"] != "Namespace")
        assert all(o["metadata"]["labels"]["app.kubernetes.io/part-of"] == "crm-copilot" for o in build(profile))


@pytest.mark.parametrize("profile", PROFILES)
def test_pods_meet_the_restricted_security_standard(profile):
    for name, spec in pod_specs(profile).items():
        if name == "lgtm":  # runs as root: the obs profile relaxes the namespace to baseline (see below)
            continue
        assert spec["securityContext"]["runAsNonRoot"] is True, name
        assert spec["securityContext"]["seccompProfile"] == {"type": "RuntimeDefault"}, name
        for c in spec.get("initContainers", []) + spec["containers"]:
            assert c["securityContext"]["allowPrivilegeEscalation"] is False, (name, c["name"])
            assert c["securityContext"]["capabilities"] == {"drop": ["ALL"]}, (name, c["name"])


def test_namespace_is_restricted_except_with_the_root_grafana_stack():
    labels = {p: objects(p, "Namespace")["crm-copilot"]["metadata"]["labels"] for p in PROFILES}
    assert labels["lite"]["pod-security.kubernetes.io/enforce"] == "restricted"
    assert labels["full"]["pod-security.kubernetes.io/enforce"] == "restricted"
    assert labels["obs"]["pod-security.kubernetes.io/enforce"] == "baseline"
    assert labels["obs"]["pod-security.kubernetes.io/warn"] == "restricted"


def test_only_the_retrain_job_gets_a_kubernetes_api_token():
    for name, spec in pod_specs("obs").items():
        assert spec["enableServiceLinks"] is False, name  # no CRM_API_PORT=tcp://… clashing with our settings
        if name == "retrain":
            assert spec["serviceAccountName"] == "retrain"
        else:
            assert spec["automountServiceAccountToken"] is False, name


def test_retrain_may_restart_prediction_and_nothing_else():
    role = objects("lite", "Role")["restart-prediction"]
    assert role["rules"] == [
        {
            "apiGroups": ["apps"],
            "resources": ["deployments"],
            "resourceNames": ["prediction"],
            "verbs": ["get", "patch"],
        }
    ]
    cron = objects("lite", "CronJob")["retrain"]["spec"]
    assert cron["concurrencyPolicy"] == "Forbid"
    spec = cron["jobTemplate"]["spec"]["template"]["spec"]
    assert spec["initContainers"][0]["command"] == ["prediction-service", "train"]
    assert spec["containers"][0]["command"] == ["kubectl", "rollout", "restart", "deployment/prediction"]


@pytest.mark.parametrize("profile", PROFILES)
def test_services_have_probes_requests_and_limits(profile):
    for name, d in objects(profile, "Deployment").items():
        main = d["spec"]["template"]["spec"]["containers"][0]
        assert "readinessProbe" in main, name
        assert "memory" in main["resources"]["limits"], name
        assert "memory" in main["resources"]["requests"], name
        if name != "lgtm":
            assert "livenessProbe" in main, name


def test_images_are_ours_or_pinned_by_digest():
    for profile in PROFILES:
        for name, spec in pod_specs(profile).items():
            for c in spec.get("initContainers", []) + spec["containers"]:
                image = c["image"]
                assert image.startswith("crm-copilot/") or "@sha256:" in image, (name, image)


# Settings that differ on purpose: Compose variable -> why it is not in the Kubernetes manifest.
LEFT_OUT = {
    "llm-gateway": {
        "LLM_GATEWAY_ANTHROPIC_API_KEY": "a Secret file (module 15)",
        "LLM_GATEWAY_OLLAMA_URL": "no host Ollama",
    },
    "crm-mcp": {"MCP_COURSE_DIR": "only course-mcp reads it"},
    "course-mcp": {"MCP_CRM_API_URL": "only crm-mcp calls crm-api"},
}
ADDED = {"POSTGRES_PASSWORD", "HF_HOME"}  # from the Secret; the Hugging Face cache on the volume


def test_the_same_services_as_compose_with_the_same_commands_env_and_memory():
    for name, d in objects("full", "Deployment").items():
        service = COMPOSE[name]
        main = d["spec"]["template"]["spec"]["containers"][0]
        assert main["command"] == service["command"], name
        assert main["image"] == service["image"], name
        k8s_env = {e["name"] for e in main.get("env", [])} - ADDED
        if "envFrom" in main:  # llm-gateway: the settings that are not secret come from a ConfigMap
            config = objects("full", "ConfigMap")
            k8s_env |= set(next(c for n, c in config.items() if n.startswith("llm-settings"))["data"])
        assert k8s_env == set(service["environment"]) - set(LEFT_OUT.get(name, {})), name
        assert mebibytes(main["resources"]["limits"]["memory"]) == mebibytes(service["mem_limit"]), name


def test_compose_jobs_became_a_job_and_init_containers():
    jobs = objects("full", "Job")
    assert jobs["seed"]["spec"]["template"]["spec"]["containers"][0]["command"] == COMPOSE["seed"]["command"]
    prediction = objects("full", "Deployment")["prediction"]["spec"]["template"]["spec"]
    assert prediction["initContainers"][0]["command"] == COMPOSE["train"]["command"]
    rag = objects("full", "Deployment")["rag"]["spec"]["template"]["spec"]
    assert rag["initContainers"][0]["command"][-1] == COMPOSE["index"]["command"][0]


def test_the_llm_key_is_a_secret_file_only_the_gateway_reads():
    gateway = objects("lite", "Deployment")["llm-gateway"]["spec"]["template"]["spec"]
    volume = next(v for v in gateway["volumes"] if v["name"] == "llm-key")
    assert volume["secret"] == {"secretName": "llm-key", "defaultMode": 0o440}
    mount = next(m for m in gateway["containers"][0]["volumeMounts"] if m["name"] == "llm-key")
    assert mount == {"name": "llm-key", "mountPath": "/run/secrets", "readOnly": True}
    others = [n for n, s in pod_specs("full").items() if n != "llm-gateway" and "llm-key" in str(s)]
    assert others == []


def test_obs_starts_every_python_service_like_module_14():
    for name, d in objects("obs", "Deployment").items():
        if name in {"lgtm"}:
            continue
        main = d["spec"]["template"]["spec"]["containers"][0]
        assert main["command"] == OTEL[name]["command"], name
        env = {e["name"]: e for e in main["env"]}
        assert env["OTEL_EXPORTER_OTLP_ENDPOINT"]["value"] == "http://lgtm:4318"
        assert env["OTEL_SERVICE_NAME"]["valueFrom"]["fieldRef"]["fieldPath"] == "metadata.labels['app']"
        assert d["spec"]["template"]["metadata"]["labels"]["app"] == name  # so the service name is right


def test_ingress_routes_like_module_12s_proxy():
    rules = {
        r["host"]: r["http"]["paths"][0]["backend"]["service"]["name"]
        for i in objects("obs", "Ingress").values()
        for r in i["spec"]["rules"]
    }
    assert rules == {"localhost": "web", "api.localhost": "crm-api", "grafana.localhost": "lgtm"}
