from __future__ import annotations

from acme_crm.cli import main


def test_info(capsys):
    assert main(["info"]) == 0
    assert "acme-crm" in capsys.readouterr().out


def test_health_lists_lowest_first(sample_csv, capsys):
    assert main(["health", str(sample_csv)]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert lines[1].startswith("C005")  # Harbor Analytics is the least healthy
    assert len(lines) == 6  # header + 5 customers


def test_missing_file_returns_2(tmp_path):
    assert main(["health", str(tmp_path / "nope.csv")]) == 2
