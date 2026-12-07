# AGENTS.md — instructions for coding agents

This file is the source of truth for any coding agent (Claude Code, Copilot, Gemini, Codex…)
working on this repository. `CLAUDE.md` only points here.

## What this repo is

A public, vendor-neutral training course: 18 core modules plus optional ones (`modules/NN-slug/`; optional modules take the next free number, so the core ones are never renumbered) mapped to DeepLearning.AI's
AI Engineering Skills Map. Each module has a `README.md` (the lesson) and usually a `lab/` folder (a
self-contained, working reference: its own `pyproject.toml` + `uv.lock`, or a compose stack).

- `curriculum.yaml` is the single source of truth for module titles, levels, rungs, hours and Skills
  Map tags. The README module table and the HTML site in `docs/` are **generated** from it by
  `make site`. Never edit `docs/*.html` or the README table by hand.
- `assessment/questions.yaml` is the quiz bank. `make site` turns it into `docs/assessment.html`
  (interactive) and `assessment/quiz.md` (GitHub-native, answers in `<details>`), and turns every
  module's "Done when…" list into `.github/ISSUE_TEMPLATE/progress.md`. Never edit those by hand.

## Rules

1. **Neutral content.** Never mention employers, clients or internal projects. Examples use the
   fictional company *Acme Cloud* and open-source components. Any LLM provider must be swappable
   (Claude API or a local model through Ollama).
2. **Labs must run.** Any change to a lab must keep `make test` green inside that lab. Run
   `make test-labs` at the root before declaring work done.
3. **Beginner-first writing.** Short sentences, one idea per paragraph, every command copy-pasteable,
   expected output shown. Explain *why* before *how*. No unexplained jargon.
4. **No secrets.** Never commit `.env` files, API keys or tokens. Labs read keys from environment
   variables and ship a `.env.example`.
5. **Small, reviewable changes.** One module or one concern per change. Conventional Commits
   (`feat(module-05): …`, `fix(site): …`, `docs: …`).
6. **Regenerate, don't hand-edit.** After touching `curriculum.yaml` or any module README, run
   `make site` and commit the regenerated `docs/` together with the source change.

## Verification

```bash
make check      # ruff + every lab's tests + the site is up to date
```

## Module README structure

Every module README follows the same sections, in this order:

1. Title + one-line goal, level, rung, time, Skills Map tags
2. Why this matters
3. Concepts (short, with a diagram when it helps)
4. Lab (numbered steps, each with commands and expected result)
5. Challenges (2–4 optional extensions)
6. Done when… (checklist)
7. Going further (links)
