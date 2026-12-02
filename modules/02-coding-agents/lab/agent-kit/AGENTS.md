# AGENTS.md — acme-crm

Instructions for any coding agent working in this repository. Humans: this is also the
onboarding page.

## Project

`acme-crm` is the core package of the CRM Copilot: customer models, a rule-based health score and
a CLI. Python 3.12+, managed with uv. Source in `src/acme_crm/`, tests in `tests/`.

## Commands

| Task | Command |
|---|---|
| Install / refresh | `make setup` |
| Lint + types + tests (**the definition of done**) | `make check` |
| Auto-fix style | `make format` |
| Run the CLI | `uv run acme-crm --help` |

Never use `pip` or bare `python`; always `uv add` / `uv run`.

## Architecture rules

- Business logic lives in library modules (`health.py`, `models.py`). They do no printing and no
  file I/O inside formulas.
- `cli.py` is a thin shell: parse args → call library → print. No business logic there.
- Data enters only through Pydantic models (`models.py`). Never pass raw dicts between functions.
- Settings come only from `config.get_settings()`. Never call `os.getenv` elsewhere.
- Use `logging.getLogger(__name__)`; `print` only in `cli.py`.

## Workflow

1. For anything bigger than a one-line fix, **propose a plan first** and wait for approval.
2. Write or update the **test first**, see it fail, then implement.
3. Run `make check`. Do not report a task as done until it is green, and show its output.
4. Keep changes small and focused; one concern per commit, Conventional Commits
   (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`).

## Never

- Read, print or commit `.env` or any secret. Use `.env.example` for documentation.
- Weaken a check to make it pass (deleting tests, lowering coverage, adding `noqa` without a reason).
- Add a dependency without saying why in the plan.
- Push, or rewrite git history, unless explicitly asked.
