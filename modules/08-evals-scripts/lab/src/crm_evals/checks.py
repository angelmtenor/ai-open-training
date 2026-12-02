"""Code checks: fast, free, deterministic. Use them for everything a rule can decide."""

from __future__ import annotations

import re

from crm_rag.rag import NO_ANSWER


def has_facts(answer: str, facts: list[list[str]]) -> bool:
    """Every fact is present, in at least one of its accepted spellings (case-insensitive)."""
    low = answer.lower()
    return all(any(option.lower() in low for option in options) for options in facts)


def is_cited(answer: str) -> bool:
    """At least one [n] citation."""
    return bool(re.search(r"\[\d+\]", answer))


def refused(answer: str) -> bool:
    """The exact refusal sentence from module 06's prompt."""
    return NO_ANSWER.lower().rstrip(".") in answer.lower()


def quotes_a_number(text: str) -> bool:
    """A risk such as "33% of seats active" is grounded; "low engagement" alone is not."""
    return bool(re.search(r"\d", text))
