from __future__ import annotations

from crm_data.ingest import validate_rows

GOOD = {
    "customer_id": "C0001",
    "month": "2026-01-01",
    "seats": "10",
    "active_users": "8",
    "sessions": "90",
    "api_calls": "0",
    "features_used": "12",
    "tickets_opened": "1",
}


def test_valid_row_is_typed():
    valid, bad = validate_rows("monthly_usage", [GOOD])
    assert not bad
    assert valid[0]["seats"] == 10


def test_each_broken_rule_is_quarantined_with_a_reason():
    rows = [
        GOOD | {"customer_id": "X9999"},  # bad id
        GOOD | {"month": "2026-13-01"},  # not a date
        GOOD | {"month": "2026-01-15"},  # not first of month
        GOOD | {"active_users": "11"},  # more active than seats
        GOOD | {"sessions": "-5"},  # negative
    ]
    valid, bad = validate_rows("monthly_usage", rows)
    assert not valid
    assert len(bad) == 5
    assert all(row["_error"] for row in bad)
    assert "active_users cannot exceed seats" in bad[3]["_error"]


def test_subscription_status_must_match_end_date():
    row = {
        "customer_id": "C0001",
        "plan": "business",
        "seats": "10",
        "addons": "",
        "discount_pct": "0",
        "mrr_eur": "290",
        "start_date": "2024-01-01",
        "end_date": "",
        "status": "churned",
        "cancellation_reason": "",
    }
    _, bad = validate_rows("subscriptions", [row])
    assert "requires an end_date" in bad[0]["_error"]


def test_unknown_column_is_rejected():
    _, bad = validate_rows("monthly_usage", [GOOD | {"surprise": "1"}])
    assert bad
