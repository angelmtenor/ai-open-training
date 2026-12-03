"""The rules this module adds to the stack, checked on compose.yaml itself. No Docker needed."""

import re
from pathlib import Path

import yaml

LAB = Path(__file__).resolve().parents[1]
COMPOSE = yaml.safe_load((LAB / "compose.yaml").read_text(encoding="utf-8"))
SERVICES: dict = COMPOSE["services"]
MODULE_12 = LAB.parents[1] / "12-docker-compose-app" / "lab"


def env(name):
    return SERVICES[name].get("environment") or {}


def test_it_extends_module_12_instead_of_copying_it():
    assert COMPOSE["name"] == "crm-copilot"  # the same project: one network, one set of volumes
    [included] = COMPOSE["include"]
    assert (LAB / included["path"]).resolve() == MODULE_12 / "compose.yaml"
    assert not set(SERVICES) & set(yaml.safe_load((MODULE_12 / "compose.yaml").read_text())["services"])


def test_images_are_pinned_or_built_here():
    for name, service in SERVICES.items():
        image = service["image"]
        assert re.search(r"@sha256:[0-9a-f]{64}$", image) or image == "crm-copilot/platform:dev", name


def test_long_running_services_have_health_checks_and_memory_limits():
    for name, service in SERVICES.items():
        assert "mem_limit" in service, name
        if name != "platform":  # the one-off tools container
            assert "healthcheck" in service, name


def test_the_lake_keys_come_from_env_and_reach_only_the_lake_and_the_platform():
    for name in SERVICES:
        for key, value in env(name).items():
            if "SECRET" in key or "ACCESS_KEY" in key:
                assert str(value).startswith("${LAKE_"), f"{name}.{key}"
    holders = {n for n in SERVICES if any("LAKE_SECRET_KEY" in str(v) for v in env(n).values())}
    assert holders == {"seaweedfs", "scheduler", "scorer", "platform"}
    for line in (LAB / ".env.example").read_text().splitlines():
        if line.startswith("LAKE_SECRET_KEY="):
            assert line == "LAKE_SECRET_KEY="


def test_only_the_proxy_publishes_a_port():
    assert not [n for n, s in SERVICES.items() if "ports" in s]


def test_workers_wait_for_what_they_need():
    for worker in ("scheduler", "scorer"):
        deps = SERVICES[worker]["depends_on"]
        assert {"seaweedfs", "redpanda"} <= set(deps)
        assert all(d["condition"] == "service_healthy" for d in deps.values())
    assert "prediction" in SERVICES["scorer"]["depends_on"]  # it scores with module 11's model service


def test_mlflow_is_reachable_through_the_proxy():
    caddy = (MODULE_12 / "Caddyfile").read_text()
    assert "@mlflow host mlflow.localhost" in caddy
    assert "header_up Host mlflow:5000" in caddy
    assert "--allowed-hosts=mlflow:5000,mlflow" in SERVICES["mlflow"]["command"]
