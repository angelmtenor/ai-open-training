"""Send the model 150 customers unlike any it was trained on, then print its drift report.

The prediction service is not reachable from outside the stack, so this script runs inside its
container: `docker compose exec -T prediction python - < scripts/drift.py`. Standard library only.
"""

from __future__ import annotations

import json
import random
import urllib.request

PREDICTION = "http://127.0.0.1:8101"


def unusual(i: int, rng: random.Random) -> dict:
    """A customer whose product usage collapsed and who files a lot of tickets."""
    return {
        "customer_id": f"C9{i:03d}",
        "plan": rng.choice(["starter", "business", "enterprise"]),
        "seats": rng.randint(5, 200),
        "discount_pct": 0,
        "mrr_eur": rng.uniform(100, 3000),
        "n_addons": 0,
        "tenure_months": rng.randint(6, 40),
        "months_to_renewal": rng.randint(1, 12),
        "active_ratio_3m": rng.uniform(0.0, 0.05),
        "active_ratio_trend": -0.5,
        "sessions_per_user_3m": rng.uniform(0.0, 1.0),
        "features_used_3m": 1.0,
        "tickets_3m": rng.randint(20, 40),
        "api_calls_3m": 0,
        "last_nps": rng.randint(0, 3),
        "nps_answers": 1,
        "notes_90d": 0,
        "problem_notes_90d": 0,
        "days_since_last_note": None,
    }


def post(path: str, body: dict) -> dict:
    """POST JSON, return JSON."""
    req = urllib.request.Request(  # noqa: S310 - the service in this container
        PREDICTION + path, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=10) as r:  # noqa: S310
        return json.load(r)


def main(n: int = 150) -> dict:
    """Score `n` unusual customers; return the drift report."""
    rng = random.Random(14)  # noqa: S311 - test data, not security
    levels: dict[str, int] = {}
    for i in range(n):
        level = post("/predict", unusual(i, rng))["level"]
        levels[level] = levels.get(level, 0) + 1
    with urllib.request.urlopen(PREDICTION + "/drift", timeout=10) as r:  # noqa: S310
        report = json.load(r)
    print(f"scored {n} unusual customers: {levels}")  # noqa: T201
    print(json.dumps(report, indent=2))  # noqa: T201
    return report


if __name__ == "__main__":
    main()
