"""Rules about the system as a whole, checked on the source code.

Module 09 decided that llm-gateway is the only door to LLMs. Here that is a test, not a promise.
"""

from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
SERVICES = sorted(p for p in (LAB / "services").iterdir() if p.is_dir())
LLM_ONLY = ("anthropic", "api_key", "ANTHROPIC")


def source_files(service: Path) -> list[Path]:
    return sorted((service / "src").rglob("*.py"))


def test_only_the_gateway_talks_to_llm_providers():
    offenders = [
        f"{py.relative_to(LAB)}: {word}"
        for service in SERVICES
        if service.name != "llm-gateway"
        for py in source_files(service)
        for word in LLM_ONLY
        if word in py.read_text(encoding="utf-8")
    ]
    assert offenders == []


def test_only_the_gateway_has_an_env_file_template():
    templates = sorted(p.parent.name for p in (LAB / "services").glob("*/.env.example"))
    assert templates == ["llm-gateway"]
