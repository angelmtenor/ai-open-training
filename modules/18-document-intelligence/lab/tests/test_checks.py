from datetime import date
from decimal import Decimal

from crm_docs.confidence import FAILED_CHECK, NOT_ON_PAGE, score_fields
from crm_docs.documents import Invoice, LineItem, OrderForm
from crm_docs.read import Line, Page
from crm_docs.validate import validate

AS_OF = date(2026, 12, 31)


def order(**changes) -> OrderForm:
    fields = {
        "customer_id": "C0754",
        "customer_name": "Novabase Analytics",
        "order_date": date(2026, 11, 3),
        "plan": "business",
        "seats": 40,
        "discount_pct": 10,
        "monthly_total": Decimal("1044.00"),
    }
    return OrderForm(**(fields | changes))


def invoice(**changes) -> Invoice:
    fields = {
        "invoice_number": "INV-1",
        "customer_id": "C0754",
        "customer_name": "Novabase Analytics",
        "invoice_date": date(2026, 11, 5),
        "due_date": date(2026, 12, 5),
        "lines": [LineItem(description="Seats", quantity=40, unit_price=Decimal(29), amount=Decimal(1160))],
        "subtotal": Decimal(1160),
        "vat": Decimal("243.60"),
        "total": Decimal("1403.60"),
    }
    return Invoice(**(fields | changes))


def messages(record, settings):
    return {(i.field, i.message.split(" ")[0]) for i in validate(record, settings.crm_dir, AS_OF)}


def test_clean_documents_pass(settings):
    assert validate(order(), settings.crm_dir, AS_OF) == []
    assert validate(invoice(), settings.crm_dir, AS_OF) == []


def test_plan_names_are_compared_without_case(settings):
    """An LLM copies 'Business' as printed; the rules lowercase it. Both are the business plan."""
    assert validate(order(plan="Business"), settings.crm_dir, AS_OF) == []


def test_order_checks(settings):
    assert {f for f, _ in messages(order(monthly_total=Decimal(1054)), settings)} == {"monthly_total"}
    assert {f for f, _ in messages(order(customer_id="C9754"), settings)} == {"customer_id"}
    assert {f for f, _ in messages(order(customer_name="Someone Else"), settings)} == {"customer_name"}
    assert {f for f, _ in messages(order(order_date=date(2027, 1, 1)), settings)} == {"order_date"}
    assert {f for f, _ in messages(order(plan="platinum"), settings)} == {"plan"}
    assert {f for f, _ in messages(order(seats=None), settings)} == {"seats"}


def test_invoice_checks(settings):
    assert {f for f, _ in messages(invoice(due_date=date(2026, 10, 5)), settings)} == {"due_date"}
    assert {f for f, _ in messages(invoice(total=Decimal("1423.60")), settings)} == {"total"}
    assert {f for f, _ in messages(invoice(subtotal=Decimal(1100), vat=Decimal("303.60")), settings)} == {"subtotal"}
    bad_line = [LineItem(description="Seats", quantity=40, unit_price=Decimal(29), amount=Decimal(1100))]
    assert "lines" in {f for f, _ in messages(invoice(lines=bad_line), settings)}
    lost = [LineItem(description="Seats", quantity=None, unit_price=Decimal(29), amount=Decimal(1160))]
    assert {f for f, _ in messages(invoice(lines=lost), settings)} == {"lines"}


def test_confidence_comes_from_the_line_and_the_checks(settings):
    page = Page(
        "ocr",
        [
            Line("CustomerID:  C0754", 0.97, 0.1),
            Line("Seats:  40", 0.91, 0.2),
            Line("Monthly total:  EUR1,054.00", 0.99, 0.3),
        ],
    )
    record = order(monthly_total=Decimal(1054), customer_name=None)
    scores = score_fields(record, page, validate(record, settings.crm_dir, AS_OF))
    assert scores["customer_id"].confidence == 0.97
    assert scores["seats"].confidence == 0.91
    assert scores["customer_name"].confidence == 0.0
    assert scores["plan"].confidence == NOT_ON_PAGE  # "business" is nowhere on this page
    assert scores["monthly_total"].confidence == FAILED_CHECK
    assert any("check failed" in r for r in scores["monthly_total"].reasons)
