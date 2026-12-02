import pytest
from pydantic import ValidationError

from crm_arch import rules
from crm_arch.design import Design


def test_the_reference_design_follows_every_rule(design):
    assert all(not problems for problems in rules.check(design).values())


def test_a_second_owner_of_a_store_is_caught(broken):
    d = broken(lambda r: r["services"]["rag"].update(stores=["vectors", "crm-db"]))
    assert rules.one_owner_per_store(d) == ["crm-db is used by crm-api, rag: pick one owner, the others call its API"]


def test_an_unused_store_has_no_owner(broken):
    d = broken(lambda r: r["stores"].update(cache={"tech": "Redis", "holds": "answers"}))
    assert rules.one_owner_per_store(d) == ["cache has no owner"]


def test_calling_up_a_layer_and_a_cycle_are_caught(broken):
    d = broken(lambda r: r["services"]["prediction"].update(calls=[{"to": "crm-api", "timeout": 1}]))
    assert rules.layers_go_down(d) == [
        "prediction (ai) calls crm-api (domain): a lower layer must not depend on a higher one"
    ]
    assert rules.no_cycles(d) == ["cycle: crm-api → prediction → crm-api"]


def test_a_second_door_to_the_llm_provider_is_caught(broken):
    d = broken(lambda r: r["services"]["crm-api"]["calls"].append({"to": "llm-provider", "timeout": 30}))
    assert rules.one_door_per_external(d) == [
        "llm-provider is called by crm-api, llm-gateway: route them through one gateway"
    ]


def test_a_missing_health_check_is_caught(broken):
    d = broken(lambda r: r["services"]["web"].pop("health"))
    assert rules.health_checks(d) == ["web has no health check"]


def test_unknown_names_are_caught(broken):
    def change(r):
        r["services"]["web"]["layer"] = "frontend"
        r["services"]["web"]["calls"].append({"to": "billing", "timeout": 5})
        r["services"]["web"]["stores"] = ["sessions"]
        r["people"]["account-manager"]["uses"].append("admin")

    problems = rules.known_names(broken(change))
    assert len(problems) == 4
    assert "web calls 'billing', which is not a service or external system" in problems


def test_a_flow_step_outside_the_design_is_caught(broken):
    d = broken(lambda r: r["flows"]["insight"]["steps"].append({"web -> crm-db": "read directly"}))
    assert rules.flows_follow_the_design(d) == ["insight: 'web -> crm-db' is not in the design"]


def test_an_inner_timeout_longer_than_the_outer_one_is_caught(broken):
    def change(r):
        for call in r["services"]["crm-api"]["calls"]:
            if call["to"] == "llm-gateway":
                call["timeout"] = 150

    problems = rules.timeouts_shrink(broken(change))
    assert problems == [
        "insight: crm-api → llm-gateway waits 150 s, but web → crm-api gives up after 120 s: the work is wasted"
    ]


def test_a_typo_in_the_yaml_is_an_error(raw):
    raw["services"]["web"]["timeot"] = 3
    with pytest.raises(ValidationError):
        Design.model_validate(raw)


def test_every_rule_has_a_description():
    assert all(rules.describe(rule).endswith(".") for rule in rules.RULES)
