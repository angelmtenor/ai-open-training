"""Tests for scripts/build_site.py's organisation editions (EDITIONS.md).

Each test runs the real script in a subprocess, so the module-level output paths never leak between tests.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "edition"


def build(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "scripts/build_site.py", *args], cwd=ROOT, capture_output=True, text=True, env=env
    )


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("site")
    result = build("--edition", str(FIXTURE), "--out", str(out))
    assert result.returncode == 0, result.stderr
    return out


def test_branding_and_language(site: Path) -> None:
    index = (site / "index.html").read_text(encoding="utf-8")
    assert '<html lang="es">' in index
    assert "<title>Home · Acme Cloud AI Academy</title>" in index
    assert 'href="https://example.com/acme-cloud/ai-academy">GitHub</a>' in index
    assert '<img class="logo" src="assets/edition-logo.svg" alt="">' in index
    assert (site / "assets" / "edition-logo.svg").read_bytes() == (FIXTURE / "logo.svg").read_bytes()


def test_theme_loads_after_the_course_stylesheet(site: Path) -> None:
    page = (site / "modules" / "05-llm-scripts.html").read_text(encoding="utf-8")
    assert page.index("assets/style.css") < page.index("assets/edition.css")
    assert (site / "assets" / "edition.css").read_text(encoding="utf-8").endswith((FIXTURE / "theme.css").read_text())


def test_module_notes_only_where_the_edition_has_them(site: Path) -> None:
    page = (site / "modules" / "02-coding-agents.html").read_text(encoding="utf-8")
    assert '<p class="edition-notes-title">En tu organización</p>' in page
    assert "<strong>internal coding agent</strong>" in page
    assert 'href="../modules/00-environment.html"' in page  # course links still work from the notes
    assert page.index('class="edition-notes"') < page.index('class="pager"')
    assert "edition-notes" not in (site / "modules" / "03-data-scripts.html").read_text(encoding="utf-8")


def test_course_links_keep_pointing_at_the_course_repo(site: Path) -> None:
    page = (site / "modules" / "15-security-cicd.html").read_text(encoding="utf-8")
    assert "https://github.com/angelmtenor/ai-open-training/blob/main/" in page


def test_an_edition_never_touches_the_course() -> None:
    """Without an edition the site and README are unchanged, and an edition cannot write into docs/."""
    assert build("--no-edition", "--check").returncode == 0
    refused = build("--edition", str(FIXTURE), "--out", str(ROOT / "docs"))
    assert refused.returncode != 0
    assert "never writes into the course's docs/" in refused.stderr
    assert build("--no-edition", "--check").returncode == 0


def test_unknown_site_keys_are_rejected(tmp_path: Path) -> None:
    (tmp_path / "site.yaml").write_text("title: X\ncolour: red\n", encoding="utf-8")
    result = build("--edition", str(tmp_path), "--out", str(tmp_path / "site"))
    assert result.returncode != 0
    assert "unknown keys ['colour']" in result.stderr
