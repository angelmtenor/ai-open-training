"""Read a scenario.yaml: the single description of a scenario's data and documents."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Scenario:
    """The parts of scenario.yaml this lab uses."""

    id: str
    root: Path
    tables: dict[str, str]  # table name -> CSV file name
    snapshots: dict[str, date]  # "train"/"test" -> snapshot date

    @property
    def raw_dir(self) -> Path:
        """Folder with the raw CSV files."""
        return self.root / "data" / "raw"


def load_scenario(root: Path) -> Scenario:
    """Load and minimally validate a scenario folder."""
    spec = yaml.safe_load((root / "scenario.yaml").read_text(encoding="utf-8"))
    return Scenario(
        id=spec["id"],
        root=root,
        tables={name: t["file"] for name, t in spec["data"]["tables"].items()},
        snapshots={k: date.fromisoformat(str(v)) for k, v in spec["ml"]["snapshots"].items()},
    )
