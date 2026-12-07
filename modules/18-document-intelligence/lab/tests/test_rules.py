from datetime import date
from decimal import Decimal

import pytest

from crm_docs import rules


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("EUR 1,044.00", Decimal("1044.00")),
        ("EUR1,044.00", Decimal("1044.00")),
        ("1.044.00", Decimal("1044.00")),
        ("EUR 50.40", Decimal("50.40")),
        ("725", Decimal("725.00")),
        ("no amount", None),
    ],
)
def test_parse_money(text, value):
    assert rules.parse_money(text) == value


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("2026-11-03", date(2026, 11, 3)),
        ("3 November 2026", date(2026, 11, 3)),
        ("10November2026", date(2026, 11, 10)),
        ("2026-13-40", None),
        ("31 Smarch 2026", None),
        ("soon", None),
    ],
)
def test_parse_date(text, value):
    assert rules.parse_date(text) == value


@pytest.mark.parametrize(
    ("text", "value"),
    [("C0754", "C0754"), ("CO008", "C0008"), ("C 0I2O", "C0120"), ("X0754", None), ("C07", None)],
)
def test_parse_customer_id_repairs_ocr_swaps(text, value):
    assert rules.parse_customer_id(text) == value


def test_extract_order_form_from_squashed_ocr_text():
    text = (
        "ACMECLOUD\nOrder form\nCustomerID:  C0233\nCustomername:  BluecrestMotors\nOrderdate:  10November2026\n"
        "Plan:  Business\nSeats:  60\nDiscount:  5%\nMonthly total:  EUR1,653.00"
    )
    record = rules.extract(text, rules.doc_type(text))
    assert record.model_dump() == {
        "customer_id": "C0233",
        "customer_name": "BluecrestMotors",
        "order_date": date(2026, 11, 10),
        "plan": "business",
        "seats": 60,
        "discount_pct": 5,
        "monthly_total": Decimal("1653.00"),
    }


def test_extract_invoice_with_a_misread_label_and_a_split_row():
    text = (
        "Invoice\nlnvoicenumber:  INV-2026-1106\nDescription  Qty  Unit price\nAmount\n"
        "Business plan seats  40  EUR29.00\nEUR1,160.00\nSubtotal:  EUR1,160.00\nTotal:  EUR1,403.60"
    )
    record = rules.extract(text, rules.doc_type(text))
    assert record.invoice_number == "INV-2026-1106"
    assert [(i.quantity, i.unit_price, i.amount) for i in record.lines] == [(40, Decimal("29.00"), Decimal("1160.00"))]
    assert record.total == Decimal("1403.60")
    assert record.vat is None


def test_a_row_with_a_lost_quantity_keeps_its_prices():
    [item] = rules.table_rows(["Description  Qty  Unit price  Amount", "AcmeGuardadd-on  EUR348.00  EUR348.00"])
    assert (item.quantity, item.unit_price, item.amount) == (None, Decimal("348.00"), Decimal("348.00"))
