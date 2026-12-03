"""Data drift (module 14): are today's customers still like the ones the model learned from?

The training job saves a **reference**: for a few key features, the decile edges of the training
rows and the share of rows in each bin. The service keeps the last 200 customers it scored and
compares the two with the Population Stability Index:

    PSI = sum over bins of (actual% - expected%) * ln(actual% / expected%)

    < 0.10  stable · 0.10 to 0.25  moderate shift · > 0.25  major shift: check the data, maybe retrain

Drift is not an error: predictions still work. It warns that the model may be wrong more often.
It is exposed at `GET /drift` and, with OpenTelemetry on, as the gauge `model.feature.psi`.
"""

from __future__ import annotations

import json
import math
from collections import deque
from pathlib import Path

import numpy as np
import polars as pl
from opentelemetry import metrics
from opentelemetry.metrics import CallbackOptions, Observation

FEATURES = ["active_ratio_3m", "sessions_per_user_3m", "tickets_3m", "last_nps", "mrr_eur"]
THRESHOLD = 0.25
EPS = 1e-4  # an empty bin would make ln(0)


def reference(rows: pl.DataFrame, bins: int = 10) -> dict[str, dict[str, list[float]]]:
    """Decile edges and the share of rows per bin, for each feature."""
    ref = {}
    for feature in FEATURES:
        values = rows[feature].drop_nulls().to_numpy().astype(float)
        edges = np.unique(np.quantile(values, np.linspace(0, 1, bins + 1)[1:-1]))
        counts = np.bincount(np.searchsorted(edges, values, side="right"), minlength=len(edges) + 1)
        ref[feature] = {"edges": edges.round(6).tolist(), "expected": (counts / counts.sum()).round(6).tolist()}
    return ref


def psi(expected: list[float], actual: list[float]) -> float:
    """Population Stability Index between two distributions over the same bins."""
    total = 0.0
    for e, a in zip(expected, actual, strict=True):
        e, a = max(e, EPS), max(a, EPS)
        total += (a - e) * math.log(a / e)
    return total


class DriftMonitor:
    """The last `window` values of each feature, compared with the reference."""

    def __init__(self, ref: dict[str, dict[str, list[float]]], window: int = 200, min_samples: int = 100) -> None:
        """Start empty: no PSI until `min_samples` customers were scored (fewer is mostly noise)."""
        self.ref, self.min_samples = ref, min_samples
        self.values: dict[str, deque[float]] = {f: deque(maxlen=window) for f in ref}

    @classmethod
    def load(cls, path: Path) -> DriftMonitor | None:
        """The monitor for a saved reference, or None if the model has none (trained before module 14)."""
        return cls(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else None

    def observe(self, features: dict[str, float | int | None]) -> None:
        """Remember one scored customer."""
        for f, values in self.values.items():
            if (value := features.get(f)) is not None:
                values.append(float(value))

    def psi(self) -> dict[str, float | None]:
        """PSI per feature; None while there are too few samples."""
        out: dict[str, float | None] = {}
        for f, values in self.values.items():
            if len(values) < self.min_samples:
                out[f] = None
                continue
            edges, expected = self.ref[f]["edges"], self.ref[f]["expected"]
            counts = np.bincount(np.searchsorted(edges, list(values), side="right"), minlength=len(expected))
            out[f] = round(psi(expected, (counts / counts.sum()).tolist()), 4)
        return out


# The gauge reads whichever monitor the running app registered (one per process).
_active: list[DriftMonitor] = []


def _observe(_: CallbackOptions) -> list[Observation]:
    if not _active:
        return []
    return [Observation(v, {"feature": f}) for f, v in _active[0].psi().items() if v is not None]


metrics.get_meter("prediction").create_observable_gauge(
    "model.feature.psi", callbacks=[_observe], description="Population Stability Index of a feature vs training"
)


def activate(monitor: DriftMonitor | None) -> None:
    """Make this monitor the one the gauge reports."""
    _active[:] = [monitor] if monitor else []
