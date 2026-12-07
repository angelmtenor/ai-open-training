from crm_docs import pipeline, rules
from crm_docs.pipeline import Report, evaluate


def test_the_gate_passes_with_the_rules_extractor(evaluated):
    report, _ = evaluated
    assert report.failures() == []
    assert report.metrics["straight_through.accuracy"] == 1.0
    assert report.metrics["straight_through.rate"] >= 0.6


def test_every_wrong_paper_goes_to_a_person(processed):
    assert "monthly_total" in processed["D05"].review_fields  # 12 × 12 is not 154
    assert "customer_id" in processed["D06"].review_fields  # C9754 is not a customer
    assert "due_date" in processed["D11"].review_fields  # due before issued
    assert "total" in processed["D12"].review_fields  # subtotal + VAT is not the total


def test_typed_documents_go_straight_through(processed):
    for doc_id in ("D01", "D02", "D03", "D07", "D08", "D09"):
        assert processed[doc_id].review_fields == [], doc_id


def test_the_crm_repairs_names_ocr_squashed(processed):
    assert processed["D04"].record.customer_name == "Bluecrest Motors"
    assert processed["D04"].page.method == "ocr"


def test_report_tables(evaluated):
    report, _ = evaluated
    assert set(report.metrics) >= {"accuracy.invoice", "accuracy.order_form", "review.catches_errors"}
    assert report.per_field()["customer_id"][0] == 12
    assert sum(n for _, n, _ in report.calibration()) == len(report.fields)


def test_a_bad_extractor_with_no_review_fails_the_gate(settings, golden, documents, monkeypatch):
    """An eval that cannot fail is not an eval: wrong values that nobody reviews must trip it."""
    real = rules.extract

    def careless(text, kind):
        record = real(text, kind)
        if hasattr(record, "seats") and record.seats:
            record.seats += 1  # off by one, on every order form
        return record

    monkeypatch.setattr(rules, "extract", careless)
    report, _ = evaluate(settings.model_copy(update={"review_below": 0.0}), golden)
    assert any(f.startswith("straight_through.accuracy") for f in report.failures())
    assert report.metrics["review.catches_errors"] == 0.0


def test_normalise():
    assert pipeline.normalise("Bluecrest Motors") == pipeline.normalise("BluecrestMotors")
    assert pipeline.normalise([]) is None


def test_empty_report_is_neutral():
    assert Report([], {}).metrics["review.catches_errors"] == 1.0
