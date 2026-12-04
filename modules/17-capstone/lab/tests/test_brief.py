"""The brief checker: the template fails, the example passes, and each rule catches its gap."""

from pathlib import Path

import pytest

from capstone.brief import check, check_file, items, sections

LAB = Path(__file__).resolve().parents[1]
EXAMPLE = (LAB / "examples/dev-copilot/brief.md").read_text()


def test_the_empty_template_fails_on_every_section():
    report = check_file(LAB / "templates/brief.md")
    assert "Title: give the product a name" in report.problems
    assert len(report.problems) == 11  # the title and the ten sections


def test_the_example_passes_without_warnings():
    report = check(EXAMPLE)
    assert report.ok, report.problems
    assert report.warnings == []


def edit(section: str, body: str) -> str:
    text, current = EXAMPLE, sections(EXAMPLE)[section]
    return text.replace(current, body, 1)


@pytest.mark.parametrize(
    ("section", "body", "problem"),
    [
        ("Success metric", "Reviewers like it.", "Success metric: no number"),
        ("Scope", "**In (MVP):**\n\n- Scores\n\n**Out (not now):**\n\n- …", "Scope: nothing listed as out"),
        ("Rung", "The best one, because it scales.", "Rung: name one"),
        ("Risks", "- Labels may be noisy", "Risks: 1 listed, give at least 3"),
        ("Cost", "Cheap.", "Cost: no number"),
    ],
)
def test_each_rule(section, body, problem):
    assert any(p.startswith(problem) for p in check(edit(section, body)).problems)


def test_warnings_are_advice_not_blockers():
    text = edit("Rung", "Docker Compose.")
    text = text.replace("The baseline is the rule", "We compare with the rule")
    report = check(text)
    assert report.ok
    assert {w.split(":")[0] for w in report.warnings} == {"Rung", "Approach"}


def test_a_long_brief_gets_a_warning():
    report = check(EXAMPLE + "\n" + "word " * 400)
    assert any(w.startswith("Length") for w in report.warnings)


def test_items_ignore_placeholders():
    assert items("- …\n- real one\n1. second\n-") == ["real one", "second"]
