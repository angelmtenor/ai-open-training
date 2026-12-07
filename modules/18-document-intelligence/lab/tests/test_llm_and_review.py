import yaml

from crm_docs import cli
from crm_docs.extract import extract, make_llm
from crm_docs.pipeline import process
from crm_docs.review import parse_answer, review, save
from tests.conftest import FakeClient

D01_JSON = {
    "customer_id": "C0754",
    "customer_name": "Novabase Analytics",
    "order_date": "2026-11-03",
    "plan": "business",
    "seats": 40,
    "discount_pct": 10,
    "monthly_total": 1044.0,
}


def test_llm_extraction_is_validated_and_retried():
    client = FakeClient("not json at all", D01_JSON)
    record = extract("Order form ...", "order_form", "llm", make_llm(client))
    assert record.seats == 40
    assert len(client.calls) == 2  # the first reply failed validation and was retried
    assert "order form" in client.calls[0]["messages"][0]["content"]


def test_llm_values_go_through_the_same_checks(settings, documents, monkeypatch):
    client = FakeClient(D01_JSON | {"monthly_total": 1144.0})  # the model misread one digit
    monkeypatch.setattr("crm_docs.extract.make_llm", lambda: make_llm(client))
    result = process(documents / "D01.pdf", settings, "llm")
    assert result.review_fields == ["monthly_total"]


def test_review_keeps_or_replaces_values(processed, tmp_path, capsys):
    answers = iter(["C0754"] + [""] * 50)  # fix D06's customer ID, keep everything else
    reviewed = review([processed["D06"], processed["D01"]], ask=lambda _: next(answers))
    assert [r["id"] for r in reviewed] == ["D06"]  # D01 had nothing to review
    assert reviewed[0]["fields"]["customer_id"] == "C0754"
    save(reviewed, tmp_path / "reviewed.yaml")
    saved = yaml.safe_load((tmp_path / "reviewed.yaml").read_text())
    assert saved["documents"][0]["reviewed"][0] == "customer_id"
    assert "check failed: C9754 is not a customer" in capsys.readouterr().out


def test_parse_answer_for_invoice_lines():
    [row] = parse_answer("lines", "Acme Guard add-on | 1 | 348.00 | 348.00")
    assert row["quantity"] == 1
    assert str(row["amount"]) == "348.00"


def test_cli_commands(settings, documents, monkeypatch, capsys):
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    assert cli.main(["read", "D07"]) == 0
    assert "text layer" in capsys.readouterr().out
    assert cli.main(["extract", "D05"]) == 0
    assert "REVIEW" in capsys.readouterr().out
    assert cli.main(["compare", "D04"]) == 0
    assert "no text layer" in capsys.readouterr().out
    assert cli.main(["eval"]) == 0
    assert "quality gate passed" in capsys.readouterr().out
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert cli.main(["review"]) == 0
    assert (settings.output_dir / "reviewed.yaml").exists()
    assert cli.main(["generate"]) == 0
