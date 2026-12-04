"""Check a one-page brief: every section filled, and the few things reviewers always ask for.

It cannot tell you whether the idea is good. It tells you whether the brief answers the questions
anyone will ask before they give you time, data or money: who, what decision, how you will know it
works, what is out, which rung, what can go wrong, and what it costs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

SECTIONS = [
    "Problem",
    "Users",
    "Decision supported",
    "Success metric",
    "Scope",
    "Approach",
    "Rung",
    "Risks",
    "Cost",
    "Plan",
]
RUNGS = re.compile(r"\b(scripts?|local services|microservices|docker compose|compose|kubernetes|k3s|k8s)\b", re.I)
WORDS_PER_PAGE = 650  # about one printed page of prose with headings and lists


@dataclass
class Report:
    """What `check` found: problems block, warnings are advice."""

    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when nothing blocks."""
        return not self.problems


def sections(text: str) -> dict[str, str]:
    """The body of every `## Heading`, without the template's `> hints`."""
    found: dict[str, str] = {}
    for match in re.finditer(r"^## (.+?)\n(.*?)(?=^## |\Z)", text, re.M | re.S):
        body = "\n".join(line for line in match.group(2).splitlines() if not line.lstrip().startswith(">"))
        found[match.group(1).strip()] = body.strip()
    return found


def items(body: str) -> list[str]:
    """List items with content (a bare `…` or `-` is a placeholder, not an item)."""
    lines = (
        re.sub(r"^\s*(?:[-*]|\d+\.)\s*", "", line)
        for line in body.splitlines()
        if re.match(r"\s*(?:[-*]|\d+\.)\s", line)
    )
    return [line for line in lines if line.strip(" .…")]


def check(text: str) -> Report:
    """Check the brief's text."""
    report = Report()
    found = sections(text)
    if re.search(r"^# <", text, re.M):
        report.problems.append("Title: give the product a name")
    for name in SECTIONS:
        body = found.get(name)
        if body is None:
            report.problems.append(f"{name}: section missing")
        elif not re.sub(r"\*\*[^*]+\*\*", "", body).strip(" .…-*0123456789\n"):  # bold labels are not content
            report.problems.append(f"{name}: still empty")
    if report.problems:
        return report  # the rest only makes sense on a filled brief

    if not re.search(r"\d", found["Success metric"]):
        report.problems.append("Success metric: no number. Give a target you can measure")
    scope = found["Scope"]
    in_part, _, out_part = scope.partition("**Out")
    if not items(in_part):
        report.problems.append("Scope: nothing listed as in")
    if not items(out_part):
        report.problems.append("Scope: nothing listed as out. Saying what you will NOT build is the point")
    if not RUNGS.search(found["Rung"]):
        report.problems.append("Rung: name one (scripts, local services, Docker Compose, Kubernetes)")
    if not re.search(r"\bbecause\b|\bwhy\b|\bnot\b|\bso\b", found["Rung"], re.I):
        report.warnings.append("Rung: say why, and why not one rung higher")
    if len(items(found["Risks"])) < 3:
        report.problems.append(f"Risks: {len(items(found['Risks']))} listed, give at least 3")
    if not re.search(r"\d", found["Cost"]):
        report.problems.append("Cost: no number. Estimate the cost per user per month")
    if not re.search(r"baseline", found["Approach"], re.I):
        report.warnings.append("Approach: name the baseline you must beat")
    if not 3 <= len(items(found["Plan"])) <= 6:
        report.warnings.append(f"Plan: {len(items(found['Plan']))} batches; 3 to 5 small, demoable ones work best")
    words = len(re.findall(r"\w+", text))
    if words > WORDS_PER_PAGE:
        report.warnings.append(f"Length: {words} words, more than a page ({WORDS_PER_PAGE}). Cut")
    return report


def check_file(path: Path) -> Report:
    """Check a brief on disk."""
    return check(path.read_text(encoding="utf-8"))
