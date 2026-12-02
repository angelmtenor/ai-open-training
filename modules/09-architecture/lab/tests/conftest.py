"""Shared fixtures: the real design, and a way to break a copy of it."""

from collections.abc import Callable
from typing import Any

import pytest
import yaml

from crm_arch.design import DESIGN_FILE, Design


@pytest.fixture
def raw() -> dict[str, Any]:
    return yaml.safe_load(DESIGN_FILE.read_text(encoding="utf-8"))


@pytest.fixture
def design(raw: dict[str, Any]) -> Design:
    return Design.model_validate(raw)


@pytest.fixture
def broken(raw: dict[str, Any]) -> Callable[[Callable[[dict[str, Any]], None]], Design]:
    """Apply a change to a copy of the YAML and return the resulting design."""

    def make(change: Callable[[dict[str, Any]], None]) -> Design:
        change(raw)
        return Design.model_validate(raw)

    return make
