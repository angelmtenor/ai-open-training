from __future__ import annotations

import pytest
from pydantic import ValidationError

from acme_crm.health import health_score, load_customers


def test_perfect_customer_scores_100(make_customer):
    assert health_score(make_customer()) == 100


def test_worst_customer_scores_0(make_customer):
    c = make_customer(monthly_active_ratio=0, days_since_last_login=90, support_tickets_90d=20, nps=0)
    assert health_score(c) == 0


def test_unknown_nps_is_neutral(make_customer):
    # Unknown NPS counts as 5/10: the customer loses half of the 15 sentiment points.
    assert health_score(make_customer(nps=None)) == 92  # 100 - 7.5 = 92.5, rounded half to even


@pytest.mark.parametrize("field", ["monthly_active_ratio", "nps"])
def test_score_increases_with_good_signals(make_customer, field):
    low = make_customer(**{field: 0})
    high = make_customer(**{field: 1 if field == "monthly_active_ratio" else 10})
    assert health_score(high) > health_score(low)


def test_load_sample_customers(sample_csv):
    customers = load_customers(sample_csv)
    assert [c.customer_id for c in customers] == ["C001", "C002", "C003", "C004", "C005"]
    assert customers[2].nps is None  # empty cell → None, not 0


def test_invalid_row_fails_loudly(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text(
        "customer_id,name,plan,seats,monthly_active_ratio,support_tickets_90d,days_since_last_login,nps\n"
        "C001,X,platinum,10,0.5,0,1,5\n"  # 'platinum' is not a plan
    )
    with pytest.raises(ValidationError):
        load_customers(bad)
