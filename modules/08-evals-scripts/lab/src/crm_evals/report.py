"""Turn rows into scores, check them against the thresholds, and keep a history in results.md."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path


def share(rows: list[dict], key: str) -> float:
    """Share of rows where `key` is true, among rows that have it."""
    values = [bool(r[key]) for r in rows if key in r]
    return sum(values) / len(values) if values else 1.0


def scores(results: dict[str, list[dict]]) -> dict[str, float]:
    """One number per metric, named like the keys in thresholds.yaml."""
    out: dict[str, float] = {}
    if rows := results.get("rag"):
        out |= {f"rag.{k}": share(rows, k) for k in ("facts", "cited", "refusals", "faithful")}
        out["rag.refusals"] = share(rows, "refused")
    if rows := results.get("summaries"):
        out |= {"summaries.valid": share(rows, "valid"), "summaries.grounded": share(rows, "grounded")}
    if rows := results.get("agent"):
        out["agent.success"] = share(rows, "success")
        out["agent.violations_max"] = float(sum(len(r["violations"]) for r in rows))
    return out


def failures(score: dict[str, float], thresholds: dict[str, float]) -> list[str]:
    """Metrics that break the gate. `*_max` metrics are upper limits, the rest lower limits."""
    bad = []
    for name, limit in thresholds.items():
        if name not in score:
            continue
        value = score[name]
        if (value > limit) if name.endswith("_max") else (value < limit):
            bad.append(f"{name} = {value:.2f} (limit {limit})")
    return bad


def append_history(path: Path, label: str, score: dict[str, float], cost: float, model: str) -> None:
    """One line per run, so you can see whether a change helped."""
    names = sorted(score)
    if not path.exists():
        path.write_text(
            "# Eval history\n\n| When | Label | Model | Cost | "
            + " | ".join(names)
            + " |\n|"
            + "---|" * (len(names) + 4)
            + "\n",
            encoding="utf-8",
        )
    cells = " | ".join(f"{score[n]:.2f}" for n in names)
    when = datetime.now().strftime("%Y-%m-%d %H:%M")
    with path.open("a", encoding="utf-8") as f:
        f.write(f"| {when} | {label} | {model} | ${cost:.3f} | {cells} |\n")
