import yaml

from crm_arch import cli


def test_show_check_and_walk(capsys):
    assert cli.main(["show"]) == 0
    assert cli.main(["check"]) == 0
    assert cli.main(["walk", "insight"]) == 0
    out = capsys.readouterr().out
    assert "crm-api      domain  owns crm-db" in out
    assert "✓ the design follows every rule" in out


def test_unknown_flow(capsys):
    assert cli.main(["walk", "nope"]) == 1
    assert "Flows: insight" in capsys.readouterr().out


def test_a_broken_design_fails_the_check(raw, tmp_path, capsys):
    raw["services"]["web"].pop("health")
    path = tmp_path / "architecture.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False))
    assert cli.main(["--file", str(path), "check"]) == 1
    assert "✗ 1 problem(s)" in capsys.readouterr().out


def test_an_invalid_file(tmp_path, capsys):
    path = tmp_path / "architecture.yaml"
    path.write_text("name: x\n")
    assert cli.main(["--file", str(path), "show"]) == 1
    assert "not a valid design" in capsys.readouterr().out


def test_diagram_writes_stale_files(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "DOC_FILE", tmp_path / "docs" / "architecture.md")
    monkeypatch.setattr(cli, "README", tmp_path / "README.md")
    assert cli.main(["diagram", "--check"]) == 1
    assert cli.main(["diagram"]) == 0
    assert (tmp_path / "docs" / "architecture.md").read_text().startswith("# CRM Copilot")
    assert cli.main(["diagram", "--check"]) == 0
