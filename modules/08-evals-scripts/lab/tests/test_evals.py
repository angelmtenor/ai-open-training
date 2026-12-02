from __future__ import annotations

import pytest

from crm_evals import cli
from crm_evals.checks import has_facts, is_cited, quotes_a_number, refused
from crm_evals.report import failures, scores


def test_code_checks():
    assert has_facts("Refunds within 14 days.", [["14 days", "fourteen days"]])
    assert not has_facts("Refunds within two weeks.", [["14 days"]])
    assert has_facts("No: 30 days notice", [["no"], ["30 days"]])
    assert is_cited("Yes [2].") and not is_cited("Yes.")
    assert refused("Sorry: I don't know based on the documents.")
    assert quotes_a_number("33% of seats") and not quotes_a_number("low engagement")


def test_scores_and_gate():
    results = {
        "rag": [{"facts": True, "cited": True, "faithful": False}, {"refused": True}],
        "agent": [{"success": True, "violations": ["create_task"]}],
    }
    s = scores(results)
    assert s["rag.facts"] == 1.0 and s["rag.faithful"] == 0.0 and s["rag.refusals"] == 1.0
    assert s["agent.violations_max"] == 1.0
    bad = failures(s, {"rag.faithful": 0.9, "agent.violations_max": 0, "summaries.valid": 1.0})
    assert len(bad) == 2 and bad[0].startswith("rag.faithful")


def test_full_eval_passes_the_gate(offline, capsys, tmp_path):
    offline()
    assert cli.main(["run", "--label", "test"]) == 0
    out = capsys.readouterr().out
    assert "✓ quality gate passed" in out
    assert "rag.facts" in out and "agent.success" in out and "summaries.grounded" in out
    history = (tmp_path / "results.md").read_text()
    assert "| test |" in history
    assert (tmp_path / "output" / "last_run.json").exists()


def test_a_quality_drop_fails_the_command(offline, capsys):
    offline(broken=True)
    assert cli.main(["run", "--suite", "rag", "--label", "broken"]) == 1
    out = capsys.readouterr().out
    assert "✗ rag.facts" in out and "quality gate FAILED" in out


@pytest.mark.parametrize("suite", ["summaries", "agent"])
def test_single_suites(offline, suite):
    offline()
    assert cli.main(["run", "--suite", suite]) == 0
