# Changelog

Notable changes per release, newest first. Versions follow [Semantic Versioning](https://semver.org/); every release
is a git tag, and commits follow [Conventional Commits](https://www.conventionalcommits.org/). Each module's
`status` lives in [curriculum.yaml](curriculum.yaml).

## Unreleased

### Added
- **Organisation editions, fully as an overlay** ([#4](https://github.com/angelmtenor/ai-open-training/issues/4)):
  `make edition-site` builds the site with an edition's `site.yaml` (title, tagline, link, language, logo), its
  `theme.css` and its module notes (`modules/NN/*.md`, shown in an "In your organisation" box), into the edition's own
  folder. Module 15's red-team suite also runs the cases named by `REDTEAM_CASES`. Without an edition, nothing changes:
  `docs/` is byte-identical. See [EDITIONS.md](EDITIONS.md).
- `make test-scripts`, part of `make check`: tests for the site generator, with a small example edition.

## v1.0.0 — 2026-12-07

**The course is complete.** All 18 modules in four levels are ready, each a short read and a lab with tests that CI
runs, mapped to DeepLearning.AI's AI Engineering Skills Map. From here on, Semantic Versioning covers the module
numbers and their order, the labs' `make` targets and the site's URLs: renumbering modules or breaking a lab's
targets means a new major version. New optional modules or sections land in minor releases.

### Added since v0.5.0
- **Module 00:** working behind a corporate proxy with a company CA.
- **Module 01:** commit messages, versions, a changelog and git-flow.
- **Module 04:** permutation importance as a second opinion to SHAP.
- **Going further:** pointers to tools beyond the course, in the AI Open Toolkit landscape.
- **[EDITIONS.md](EDITIONS.md):** the extension points for an organisation edition (LLM provider and gateway, proxy and
  certificates, CI runners, sign-in, documents), kept as an overlay so upstream updates merge cleanly.
- **The AI Open family:** the README and the site carry the family's tagline and a note on the name, and the modules
  link to AI Open Platform, Starter and Toolkit by name.

### Fixed
- CI: every workflow action pinned by commit, with a test that keeps them pinned.

## v0.5.0 — 2026-12-05
- A figure for every module, and the White Tron theme for the site.

## v0.4.0 — 2026-12-04
- Modules 15 (security and CI/CD), 16 (the CRM Copilot on Kubernetes) and 17 (capstone kit), with quiz questions.
- Module 11: token checks in servicekit and the LLM key from a secrets file; module 12: sign-in for the web app and
  client credentials for crm-mcp.
- The `python:3.14-slim` digest bumped for a critical CVE found by Trivy.

## v0.3.0 — 2026-12-03
- Modules 11 (microservices that talk to each other), 12 (the whole CRM Copilot in Docker Compose), 13 (a small data
  platform) and 14 (observability), with quiz questions; module 10's crm-api also speaks Postgres.

## v0.2.0 — 2026-12-02
- Module 10: crm-api, the first microservice. Module 01's sample data is tracked.

## v0.1.0 — 2026-12-02
- Modules 00–09: from the development environment to the architecture the services follow.
