"""Why does the model think a customer will churn? SHAP values.

A SHAP value says how much one feature pushed one customer's prediction up or down, compared with
the average customer, in log-odds. For each customer they add up exactly to the model's output, so
they faithfully explain *this model* (not proven causes in the real world).

LightGBM computes exact SHAP values for trees itself (`pred_contrib=True`); the `shap` library is
used only to draw the standard plots.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")  # no display needed
import matplotlib.pyplot as plt
import numpy as np
import shap
from lightgbm import LGBMClassifier


def shap_values(model: LGBMClassifier, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """SHAP values (one row per customer, one column per feature) and the base value per row."""
    raw = np.asarray(model.predict(x, pred_contrib=True))
    return raw[:, :-1], raw[:, -1]  # the last column is the base value (the average prediction)


def global_importance(model: LGBMClassifier, x: np.ndarray, names: list[str]) -> list[tuple[str, float]]:
    """Mean |SHAP| per feature, largest first."""
    mean_abs = np.abs(shap_values(model, x)[0]).mean(axis=0)
    return sorted(zip(names, mean_abs.tolist(), strict=True), key=lambda kv: -kv[1])


def top_reasons(contrib_row: np.ndarray, names: list[str], values: np.ndarray, n: int = 3) -> list[str]:
    """The n features that pushed this customer's risk up the most, as readable text."""
    order = np.argsort(-contrib_row)[:n]
    return [f"{names[i]} = {values[i]:.2f} (+{contrib_row[i]:.2f})" for i in order if contrib_row[i] > 0]


def _explanation(model: LGBMClassifier, x: np.ndarray, names: list[str]) -> shap.Explanation:
    values, base = shap_values(model, x)
    return shap.Explanation(values=values, base_values=base, data=x, feature_names=names)


def plot_beeswarm(model: LGBMClassifier, x: np.ndarray, names: list[str], path: Path) -> None:
    """Every customer is a dot: position = push on risk, colour = feature value (red high, blue low)."""
    shap.plots.beeswarm(_explanation(model, x, names), max_display=12, show=False)
    plt.title("SHAP: what drives churn risk, customer by customer")
    plt.tight_layout()
    plt.savefig(path, dpi=120)
    plt.close("all")


def plot_waterfall(model: LGBMClassifier, x_row: np.ndarray, names: list[str], path: Path, title: str) -> None:
    """One customer: from the average risk to theirs, feature by feature."""
    shap.plots.waterfall(_explanation(model, x_row.reshape(1, -1), names)[0], max_display=10, show=False)
    plt.title(title)
    plt.tight_layout()
    plt.savefig(path, dpi=120)
    plt.close("all")
