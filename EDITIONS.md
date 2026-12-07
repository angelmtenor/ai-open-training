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
| **Coding agent** (module 02 on) | `AGENTS.md` is agent-neutral; module 02's steps use Claude Code | Another agent reads the same `AGENTS.md`. Module 02's steps for that agent are not an overlay yet (see below) |
| **Branding and language** | `curriculum.yaml` (`title`, `tagline`, `repo_url`), the site's theme in `docs/assets/`, English module text | Not an overlay yet (see below) |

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
    └── scenarios/acme_docs/    the organisation's own corpus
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

## Not an overlay yet

Three points still need a change to the course itself:

- **Site branding and language:** `make site` reads `curriculum.yaml` and the theme from fixed
  paths, and the pages say `lang="en"`.
- **Module text for another coding agent or language:** there is no way to add or replace a
  module's notes from outside.
- **The red-team cases** (module 15) are read from the lab's `golden/redteam.yaml`, a fixed path.

They are tracked in [issue #4](https://github.com/angelmtenor/ai-open-training/issues/4): an optional
`edition/` folder that `make site` and the labs read when it exists.
