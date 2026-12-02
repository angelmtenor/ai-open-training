from crm_arch import cli, render
from crm_arch.walk import if_down, walk


def test_insight_degrades_when_prediction_or_the_llm_is_down(design):
    effects = if_down(design, design.flows["insight"])
    assert effects["prediction"] == "degraded: the rule-based health score from module 01"
    assert effects["llm-provider"].startswith("degraded: show the risk")
    assert effects["crm-db"] == "the request fails"


def test_the_chat_needs_the_llm(design):
    assert if_down(design, design.flows["follow-up"])["llm-gateway"] == "the request fails"


def test_walk_report(design):
    text = walk(design, "insight")
    assert "Longest wait before an error: 150 s (the timeout of proxy → web)." in text
    assert "      crm-api → prediction" in text  # nested three levels deep


def test_diagrams(design):
    containers = render.container_diagram(design)
    assert "crm_api -->|2 s| prediction" in containers
    assert 'crm_db[("crm-db<br/>Postgres")]' in containers
    assert "actor account_manager as account-manager" in render.sequence_diagram(design, design.flows["insight"])
    assert "| `crm-api` | domain |" in render.services_table(design)


def test_refresh_block_replaces_only_the_marked_part(design):
    readme = f"before\n{render.BEGIN}\nold\n{render.END}\nafter\n"
    out = render.refresh_block(readme, design)
    assert out.startswith("before\n") and out.endswith("after\n")
    assert "old" not in out and "flowchart TB" in out
    assert render.refresh_block("no markers", design) == "no markers"


def test_committed_docs_match_the_design():
    assert cli.main(["diagram", "--check"]) == 0, "run `make diagram` and commit the result"
