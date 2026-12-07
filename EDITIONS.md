# Organisation editions

An organisation that teaches this course to its own people usually needs a few things changed: its
own LLM gateway, its network's proxy and certificates, its CI runners, its sign-in, sometimes its
own documents for the RAG labs. This page lists every such **extension point** and where it lives,
so that an organisation edition is an **overlay**: files and settings kept beside the course, never
edits to it. Then the edition takes every upstream update with a `git pull` and no merge conflicts.

## The extension points

| Extension point | Where it lives | How an edition changes it |
|---|---|---|
| **LLM provider** (scripts, modules 05–08) | Each lab's `.env`: `LLM_PROVIDER` (`claude` or `ollama`), `LLM_MODEL`, `ANTHROPIC_API_KEY` | Its own `.env` values. A company gateway that speaks the Anthropic Messages API plugs in with `ANTHROPIC_BASE_URL`, which the SDK reads |
| **LLM gateway** (services, modules 11 on) | `llm-gateway`'s `.env`: `LLM_GATEWAY_PROVIDER` (`claude`, `ollama` or `fake`), `LLM_GATEWAY_MODEL_DEFAULT`, `LLM_GATEWAY_MODEL_FAST`, `LLM_GATEWAY_DAILY_TOKEN_BUDGET` | The same: env values, and `ANTHROPIC_BASE_URL` for a company endpoint |
| **Proxy and certificates** | Module 00, [Behind a corporate proxy](modules/00-environment/README.md#behind-a-corporate-proxy): shell variables, `~/.docker/config.json`, a `compose.override.yaml` (gitignored), a build secret for the CA | Ships the company CA and a ready `compose.override.yaml`; nothing is baked into an image |
| **Sign-in** (module 15) | `compose.security.yaml`: the issuer and clients come from environment values (`CRM_API_AUTH_ISSUER`, `WEB_AUTH_ISSUER`, …); the demo realm is `keycloak/` | A `compose.override.yaml` that points those values at the company's identity provider |
| **Data corpus** (RAG, modules 06 on) | `scenarios/<id>/` with a `scenario.yaml`; the RAG lab reads `RAG_SCENARIOS_DIR` and takes `--scenario <id>` | Its own scenario folder outside the course, with `RAG_SCENARIOS_DIR` pointing at it |
| **Kubernetes target** (module 16) | Kustomize: `k8s/base`, `components/`, `overlays/` (`lite`, `full`, `obs`) | Its own overlay on the course's base: registry, hostnames, limits, storage class |
| **CI runner** | `.github/workflows/*.yml`: `runs-on: ${{ vars.CI_RUNNER \|\| 'ubuntu-latest' }}` | The repository variable `CI_RUNNER` (Settings → Secrets and variables → Actions → Variables) set to its runner label. The image job needs Docker on that runner |
| **Coding agent** (module 02 on) | `AGENTS.md` is agent-neutral; module 02's steps use Claude Code | Another agent reads the same `AGENTS.md`; the steps for it go in the edition's module notes (below) |
| **Site branding and language** | `curriculum.yaml` (`title`, `tagline`, `repo_url`), the site's theme in `docs/assets/`, `lang="en"` | `edition/site.yaml` and `edition/theme.css`, built with `make edition-site` (below) |
| **Module notes** | Each module's `README.md` | `edition/modules/NN/*.md`: an "In your organisation" box at the end of module NN's page (below) |
| **Red-team cases** (module 15) | The lab's `golden/redteam.yaml` | `REDTEAM_CASES`: one YAML file, or a folder of them, run after the course's own cases |

## Suggested layout

Keep the course untouched in one folder and everything of the organisation in another:

```text
acme-ai-training/               the organisation's private repository
├── ai-open-training/           this course, as a git submodule: never edited
└── edition/
    ├── README.md               what is different here, and who to ask
    ├── env/                    one .env per lab (gateway URL, model names)
    ├── certs/                  the company root CA
    ├── compose.override.yaml   CA mounts, proxy, company identity provider
    ├── k8s/overlays/acme/      a Kustomize overlay on the course's k8s/base
    ├── scenarios/acme_docs/    the organisation's own corpus
    ├── redteam/                extra red-team cases for module 15 (REDTEAM_CASES)
    ├── site.yaml               the site's title, tagline, link, language and logo
    ├── theme.css               colours and fonts, loaded after the course's stylesheet
    └── modules/02/agent.md     notes added to a module's page
```

A short script in the edition copies `env/*` and `compose.override.yaml` into the labs (both are
gitignored there) and sets `RAG_SCENARIOS_DIR`; the learner then follows the course as written.

## Rules for upstream changes

So that the overlay keeps working, changes to this course follow two rules:

1. **A new external dependency gets a setting, not a constant.** URLs, model names, issuers,
   runner labels and file locations come from environment values or config files, with today's
   value as the default.
2. **Organisation-specific content never lands here.** No company names, endpoints or
   certificates: examples use the fictional *Acme Cloud* (see [AGENTS.md](AGENTS.md)).

## The edition's site

The course's own site in `docs/` never changes. An edition builds its own copy, with its branding,
language and notes, into a folder of its own:

```bash
make edition-site EDITION=../edition      # writes ../edition/site/
```

Without `EDITION`, it reads the `AI_OPEN_EDITION` variable, then an `edition/` folder next to the
course (git-ignored here, so it is never committed by mistake). `AI_OPEN_SITE_DIR` chooses another
output folder. Publish that folder the way you publish any static site.

Every file is optional:

| File | What it changes |
|---|---|
| `site.yaml` | `title`, `tagline`, `repo_url` (the GitHub link in the top bar and on the home page), `lang` (the pages' language, `en` by default), `logo` (an image in the edition folder, instead of ◆) and `notes_title` (the notes box's heading, "In your organisation" by default) |
| `theme.css` | Loaded after the course's stylesheet, so it can change any colour: for example `:root { --accent: #b3261e; }` |
| `modules/NN/*.md` | Markdown shown in a clearly marked box at the end of module `NN`'s page (`NN` is the module number, such as `02`), one file after another in name order. Links work as in the module's README |

Links to the course's files (labs, scripts) keep pointing at this repository, since that is where
they live. A test builds the site with a small example edition: see
[`tests/fixtures/edition/`](tests/fixtures/edition/).

## Not an overlay

The module text itself stays in English and in this repository. An edition adds notes next to it,
and never replaces it: a translated or rewritten module is a fork, and it stops receiving updates.
