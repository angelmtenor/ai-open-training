from crm_docs.generate import document_pdf, long_date, money
from crm_docs.read import read, text_layer


def test_every_golden_document_is_written(golden, documents):
    assert sorted(p.stem for p in documents.glob("*.pdf")) == [d.id for d in golden]


def test_generation_is_deterministic(golden):
    for doc in (golden[0], next(d for d in golden if d.scan)):
        assert document_pdf(doc) == document_pdf(doc)


def test_typed_pdfs_have_a_text_layer_and_scans_do_not(golden, documents):
    for doc in golden:
        assert bool(text_layer(documents / f"{doc.id}.pdf").lines) == (doc.scan is None)


def test_text_layer_is_exact_and_keeps_columns(documents):
    page = read(documents / "D07.pdf")
    assert page.method == "text layer"
    assert {line.confidence for line in page.lines} == {1.0}
    assert "Enterprise plan seats  615  EUR 49.00  EUR 30,135.00" in page.text.splitlines()


def test_a_scan_is_read_with_ocr_and_a_confidence_below_one(documents):
    page = read(documents / "D04.pdf")
    assert page.method == "ocr"
    assert "C0233" in page.text
    assert all(0 < line.confidence < 1 for line in page.lines)


def test_ocr_can_read_a_typed_page_too(documents):
    page = read(documents / "D01.pdf", force_ocr=True)
    assert page.method == "ocr"
    assert "C0754" in page.text


def test_formatting_helpers():
    assert money(1044) == "EUR 1,044.00"
    assert long_date(__import__("datetime").date(2026, 11, 3)) == "3 November 2026"
