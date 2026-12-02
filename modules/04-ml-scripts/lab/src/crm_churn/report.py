"""Plots, a metrics table and a model card, written to output/."""

from __future__ import annotations

from typing import Any

import matplotlib as mpl

mpl.use("Agg")  # no display needed
import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import precision_recall_curve

from crm_churn.config import Settings


def write_reports(
    settings: Settings,
    metrics: dict[str, dict[str, float]],
    scores: dict[str, np.ndarray],
    y: np.ndarray,
    importance: list[tuple[str, float]],
    k: int,
    leaky: bool,
    cv: dict[str, float],
    params: dict[str, Any],
    n_train: int,
) -> None:
    """Write metrics.md, model_card.md, pr_curve.png, calibration.png and importance.png."""
    out, chosen = settings.output_dir, "LightGBM (tuned)"
    fig, ax = plt.subplots(figsize=(6, 4.5))
    for name, s in scores.items():
        p, r, _ = precision_recall_curve(y, s)
        ax.plot(r, p, label=f"{name} (AP {metrics[name]['pr_auc']:.2f})")
    ax.set(xlabel="Recall", ylabel="Precision", title="Precision-recall on the test snapshot")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "pr_curve.png", dpi=120)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(5, 4.5))
    for name in ("LightGBM (default)", "LightGBM (tuned)"):
        frac, mean_pred = calibration_curve(y, scores[name], n_bins=6, strategy="quantile")
        ax.plot(mean_pred, frac, marker="o", label=name)
    ax.plot([0, 1], [0, 1], "k--", lw=1, label="perfect")
    ax.set(xlabel="Predicted churn probability", ylabel="Observed churn rate", title="Calibration")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out / "calibration.png", dpi=120)
    plt.close(fig)

    top = importance[:12][::-1]
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.barh([n for n, _ in top], [v for _, v in top])
    ax.set(xlabel="Mean |SHAP value| (log-odds)", title="What drives the churn predictions")
    fig.tight_layout()
    fig.savefig(out / "importance.png", dpi=120)
    plt.close(fig)

    cols = ["pr_auc", "roc_auc", "brier", f"precision@{k}", f"recall@{k}"]
    lines = [f"# Churn model — metrics on the test snapshot ({settings.test_snapshot})", ""]
    if leaky:
        lines += ["> ⚠️ Trained WITH the leaky feature `has_cancellation_reason`. These numbers are not real.", ""]
    lines += ["| Model | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    lines += [f"| {name} | " + " | ".join(f"{m[c]:.3f}" for c in cols) + " |" for name, m in metrics.items()]
    lines += [
        "",
        f"k = {k} customers (the 10% that customer success can call).",
        "",
        "Cross-validated PR-AUC on the training snapshots (5 folds, grouped by customer): "
        + ", ".join(f"{n} {v:.3f}" for n, v in cv.items())
        + ".",
        "",
        "Tuned parameters (Optuna): " + ", ".join(f"`{p}={_fmt(v)}`" for p, v in params.items()),
        "",
        "![PR curve](pr_curve.png) ![Calibration](calibration.png) ![SHAP](shap_beeswarm.png)",
        "",
    ]
    (out / "metrics.md").write_text("\n".join(lines), encoding="utf-8")

    best, rule = metrics[chosen], metrics["rule (module 01)"]
    card = f"""# Model card — CRM Copilot churn model

**Model:** LightGBM, parameters tuned with Optuna by cross-validation on the training data only.
**What it predicts:** the probability that an active Acme Cloud customer churns in the next 6 months.
**Intended use:** rank customers so customer success can prioritise outreach. Not for pricing,
contract or credit decisions about individual customers.

## Data
- Training: {n_train} rows, customers active on {", ".join(map(str, settings.train_snapshots))};
  label = churned in the 6 months after each date.
- Test: customers active on {settings.test_snapshot}, label = churned in the 6 months after (unseen period).
- Synthetic data generated for this course (`scenarios/acme_crm`). No real customers.

## Performance (test snapshot)
| | PR-AUC | precision@{k} | recall@{k} |
|---|---|---|---|
| {chosen} (deployed) | {best["pr_auc"]:.3f} | {best[f"precision@{k}"]:.3f} | {best[f"recall@{k}"]:.3f} |
| Rule baseline | {rule["pr_auc"]:.3f} | {rule[f"precision@{k}"]:.3f} | {rule[f"recall@{k}"]:.3f} |

## Main drivers (mean |SHAP value|)
{chr(10).join(f"- `{n}`" for n, _ in importance[:5])}

## Limitations
- Small data (~800 customers per snapshot): expect noisy estimates and re-check on every retrain.
- Explanations (SHAP values) describe what the *model* uses, not proven causes of churn.
- Drift: if usage patterns change (new pricing, new product), performance can drop silently.
  Monitor it (module 14).
{"- ⚠️ This run used a LEAKY feature. Do not deploy it." if leaky else ""}
"""
    (out / "model_card.md").write_text(card, encoding="utf-8")


def _fmt(v: object) -> str:
    return f"{v:.3g}" if isinstance(v, float) else str(v)
