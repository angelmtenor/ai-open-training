"""`crm-churn` command: train, explain one customer, and list the model's misses."""

from __future__ import annotations

import argparse
import logging
import sys

import joblib
import polars as pl

from crm_churn.config import get_settings
from crm_churn.explain import plot_waterfall, shap_values, top_reasons
from crm_churn.features import LABEL
from crm_churn.models import predict_risk
from crm_churn.train import train


def cmd_predict(customer_id: str) -> int:
    """Print one customer's risk and the top reasons, at the latest snapshot."""
    settings = get_settings()
    bundle = joblib.load(settings.model_path)  # only ever load model files you created yourself
    gold = pl.read_parquet(settings.gold_path).filter(
        (pl.col("snapshot") == settings.test_snapshot) & (pl.col("customer_id") == customer_id)
    )
    if gold.is_empty():
        print(f"{customer_id}: not an active customer on {settings.test_snapshot}")  # noqa: T201
        return 1
    fb = bundle["features"]
    x = fb.transform(gold)
    risk = float(predict_risk(bundle["model"], x)[0])
    band = "HIGH" if risk >= bundle["threshold"] else "normal"
    row = gold.row(0, named=True)
    print(f"{customer_id} {row['name']} · {row['plan']} · MRR €{row['mrr_eur']:,.0f}")  # noqa: T201
    print(f"churn risk (6 months): {risk:.0%} → {band} (call list threshold {bundle['threshold']:.0%})")  # noqa: T201
    print("top reasons (SHAP, log-odds):")  # noqa: T201
    for reason in top_reasons(shap_values(bundle["model"], x)[0][0], fb.names, x[0]):
        print(f"  ↑ {reason}")  # noqa: T201
    path = settings.output_dir / f"why_{customer_id}.png"
    plot_waterfall(bundle["model"], x[0], fb.names, path, f"{customer_id}: churn risk {risk:.0%}")
    print(f"waterfall plot → {path}")  # noqa: T201
    return 0


def cmd_errors() -> int:
    """Churners the model did not put on the call list: start error analysis here."""
    settings = get_settings()
    preds = pl.read_csv(settings.output_dir / "predictions_test.csv")
    k = joblib.load(settings.model_path)["k"]
    missed = preds.with_row_index("rank", offset=1).filter((pl.col(LABEL) == 1) & (pl.col("rank") > k))
    print(f"{missed.height} churners outside the top {k}:")  # noqa: T201
    print(missed.select("rank", "customer_id", "name", "plan", "risk", "risk_rule"))  # noqa: T201
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(message)s")
    parser = argparse.ArgumentParser(prog="crm-churn", description="Churn model for the CRM Copilot (module 04).")
    sub = parser.add_subparsers(dest="command", required=True)
    t = sub.add_parser("train", help="train and compare models")
    t.add_argument("--leaky", action="store_true", help="add a feature that leaks the future (for learning only)")
    t.add_argument("--trials", type=int, help="Optuna trials (default: CHURN_N_TRIALS or 40)")
    p = sub.add_parser("predict", help="explain one customer's risk")
    p.add_argument("customer_id")
    sub.add_parser("errors", help="churners the model missed")
    args = parser.parse_args(argv)
    if args.command == "train":
        settings = get_settings()
        if args.trials:
            settings = settings.model_copy(update={"n_trials": args.trials})
        train(settings, leaky=args.leaky)
        return 0
    if args.command == "predict":
        return cmd_predict(args.customer_id)
    return cmd_errors()


if __name__ == "__main__":
    sys.exit(main())
