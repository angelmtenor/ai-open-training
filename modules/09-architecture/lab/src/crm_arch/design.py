"""The architecture file as typed Python objects."""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

LAB_DIR = Path(__file__).resolve().parents[2]
DESIGN_FILE = LAB_DIR / "architecture.yaml"


class Strict(BaseModel):
    """A model that rejects unknown keys, so a typo in the YAML is an error, not a silent no-op."""

    model_config = ConfigDict(extra="forbid")


class Call(Strict):
    """One service calling another (or an external system)."""

    to: str
    timeout: float = Field(gt=0, description="Seconds the caller waits")
    fallback: str | None = None


class Service(Strict):
    """A process we run: stateless unless it owns a store."""

    layer: str
    tech: str
    module: str
    does: str
    health: str | None = None
    stores: list[str] = []
    jobs: list[str] = []
    calls: list[Call] = []


class Person(Strict):
    """Someone who uses the system."""

    does: str
    uses: list[str]


class External(Strict):
    """A system we call but do not run."""

    does: str


class Store(Strict):
    """Where state lives."""

    tech: str
    holds: str


class Step(Strict):
    """One hop of a request: `source -> target: note`."""

    source: str
    target: str
    note: str = ""


class Flow(Strict):
    """One request, followed hop by hop."""

    ask: str
    steps: list[Step]

    @model_validator(mode="before")
    @classmethod
    def _parse_steps(cls, data: Any) -> Any:  # noqa: ANN401 (raw YAML)
        steps = []
        for item in data.get("steps", []):
            text, note = next(iter(item.items())) if isinstance(item, dict) else (item, "")
            source, _, target = str(text).partition("->")
            steps.append({"source": source.strip(), "target": target.strip(), "note": note or ""})
        return {**data, "steps": steps}

    def parent(self, i: int) -> int | None:
        """Index of the step that step `i` runs inside: the latest earlier step that reached its source."""
        for j in range(i - 1, -1, -1):
            if self.steps[j].target == self.steps[i].source:
                return j
        return None

    def depth(self, i: int) -> int:
        """How deep step `i` is nested (0 for the first hop)."""
        p = self.parent(i)
        return 0 if p is None else self.depth(p) + 1


class Design(Strict):
    """The whole architecture."""

    name: str
    layers: dict[str, str]
    people: dict[str, Person] = {}
    external: dict[str, External] = {}
    stores: dict[str, Store] = {}
    services: dict[str, Service]
    flows: dict[str, Flow] = {}

    def call(self, source: str, target: str) -> Call | None:
        """The declared call from `source` to `target`, if there is one."""
        service = self.services.get(source)
        return next((c for c in service.calls if c.to == target), None) if service else None

    def rank(self, service: str) -> int:
        """Position of a service's layer: 0 is the top."""
        return list(self.layers).index(self.services[service].layer)

    def owners(self, store: str) -> list[str]:
        """Services that use a store directly."""
        return [name for name, s in self.services.items() if store in s.stores]


def load(path: Path = DESIGN_FILE) -> Design:
    """Read and validate an architecture file."""
    return Design.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
