# AI Open Training

> **About the name.** Part of the AI Open family: Platform, Training, Toolkit and Starter.
> The family was first called AI Circus, a nod to Monty Python's Flying Circus, so the
> repository paths and the `ai-circus` package keep that name.

**Part of AI Open: open, governed AI, written for humans and agents.**

**A hands-on path from an empty laptop to production AI systems.**

<p align="center">
  <a href="https://angelmtenor.github.io/ai-open-training/"><b>📖 Read the course as a website → angelmtenor.github.io/ai-open-training</b></a>
</p>

Eighteen practical modules in four levels, built around one small product. You start with a Linux
development environment and plain Python scripts. You finish by running the same product as
microservices on Docker Compose and Kubernetes, with observability, evals and CI/CD. Every module
is a short read plus a lab you build and run yourself.

The course covers the four areas of DeepLearning.AI's
[AI Engineering Skills Map](https://www.deeplearning.ai/resources/ai-engineering-skills), plus the
architecture, data, infrastructure and observability foundations that production AI systems need.

<p align="center">
  <a href="https://angelmtenor.github.io/ai-open-training/"><img src="docs/img/figures/course-map.svg" alt="Course map: 18 modules in four levels plus an optional one, from your development environment to a capstone on Kubernetes" width="100%"></a>
</p>

> 🌐 **Browse it as a website:** [angelmtenor.github.io/ai-open-training](https://angelmtenor.github.io/ai-open-training/),
> with every module, a sidebar and an interactive self-assessment. Offline, run `make serve` in your
> clone (or open `docs/index.html`).
>
> 🧭 **Not sure where to start?** Take the [self-assessment quiz](assessment/quiz.md). It tells you
> which module to begin with.
>
> ✅ **Track your progress** with a checklist issue in your own copy of the course
> ([how](assessment/README.md#track-your-progress)).

## About this course

The course rests on two sources.

**1. DeepLearning.AI's [AI Engineering Skills Map](https://www.deeplearning.ai/resources/ai-engineering-skills).**
Andrew Ng and DeepLearning.AI published it in 2026. It splits AI engineering into four areas:
building and deploying AI applications, software engineering fundamentals, using coding agents, and
shaping the build. Every module is tagged with the sub-skills it trains, and together the modules
cover all 20 of them.

**2. Many years of solving real problems with AI.** The Skills Map says *what* to learn. The author's
experience decides *how*. See the principles below.

### Principles

1. **Foundations first, then acceleration.** Coding agents multiply whatever they are given. On a
   solid base (a clear architecture, a standard project structure, tests, linters, a Makefile and
   written conventions) they produce good work fast. On a messy base they produce mess faster. The
   course builds that base before it relies on AI-assisted development, and it keeps the base
   enforced afterwards.
2. **Structure is a deliverable.** Every lab is a real Python package or service with the same
   layout, tooling and quality gates. Scaffolds and templates are taught as a skill, because they
   are how good practice scales to a team and to its agents.
3. **Start small and runnable.** Each idea first runs as a plain script, and only then moves into
   services, containers and Kubernetes.
4. **One realistic case study.** Concepts stick when they solve the same business problem from
   several angles.
5. **Production is part of the build.** Observability, security and evals are designed in from the
   start, not added at the end.

### About the author

**[Angel Martinez-Tenor](https://profile.angelmtenor.com/)** is a Head of AI and engineer with more
than 20 years of professional experience.

- **Engineering since 2005.** Degrees in industrial electronics and electronics engineering, then
  R&D and process engineering in solar manufacturing and energy optimisation. Data, statistics and
  predictive control came from real production lines.
- **AI since 2011.** He started working with AI in his MSc in Mechatronics and has not stopped since.
  As a robotics researcher he built a practical reinforcement learning method for robot tasks
  ([paper](https://arxiv.org/abs/1702.06329)).
- **Data science, ML and GenAI in industry.** He has led data science, deep learning, MLOps and
  GenAI teams, architectures and products. The use cases span public and private organisations in
  energy, finance, manufacturing, automotive, robotics and electronics, for example forecasting,
  churn, predictive maintenance, quality, recommendation, RAG assistants and agentic platforms.
- **Teaching and standards.** He has trained and mentored data science and engineering teams. For
  many years he has built project scaffolds, Python packages, MLOps templates and coding standards,
  including AI-first ones such as `AGENTS.md`, so that teams and their agents start from a proven
  base.
- **Open source.** He is the author of the rest of the AI Open family:
  [AI Open Platform](https://github.com/angelmtenor/ai-circus-framework) (a multi-tenant platform
  for ML, RAG and agentic GenAI with governance built in),
  [AI Open Starter](https://github.com/angelmtenor/ai-circus-template) (the project template) and
  [AI Open Toolkit](https://github.com/angelmtenor/ai-circus) (a compact reference backend and the
  tool landscape).

This course turns that experience into a learning path. When you finish it, AI Open Platform is
the natural next step: the same ideas at full scale, multi-tenant and governed, with dozens of
scenarios.

## Who it is for

- **Beginners** who can write a little code and want the whole picture, not just one framework.
  Start at module 00.
- **Developers** who know software but not ML or LLMs. Skim Level 0, then do Level 1.
- **Data scientists** who know models but not services, containers or production. Skim Level 1,
  then do Level 2.
- **Trainers** who want a ready-made open curriculum. Each module is about one session.

## The case study: CRM Copilot

Every lab builds on the same product: a sales and customer-success copilot for **Acme Cloud**, a
fictional B2B software company. Synthetic customers, subscriptions, usage, support interactions and
a small knowledge base are committed to the repo, so nothing needs to be downloaded.

| Capability | What it does in CRM Copilot |
|---|---|
| Data | Customers, subscriptions and usage are loaded, validated, joined and layered as bronze, silver and gold |
| ML | Predicts which customers are likely to churn and explains why |
| LLM | Summarises an account and drafts a follow-up email with structured output |
| RAG | Answers questions about products and policies, citing its sources |
| Agent + MCP | Looks up, creates and updates CRM records through tools |
| Evals | Scores every change against a golden set |

The code is scenario-agnostic: a scenario is a folder with a `scenario.yaml`. Two scenarios ship
with the course, and a third is the capstone:

| Scenario | Uses | What it is |
|---|---|---|
| `acme_crm` | everything | The main case above |
| `course_docs` | RAG, agent, evals | **Ask the course.** RAG and an MCP server over this repository's own modules |
| `dev_copilot` | everything | Capstone option: commit/PR risk prediction from git history, diff summaries, RAG over a codebase |

## The runtime ladder

The same code climbs four rungs. You learn each AI idea at the lowest rung first, with nothing
else in the way. Then you move it up the ladder.

| Rung | How it runs | You need |
|---|---|---|
| **1. Scripts** | `uv run python script.py`: files, SQLite/DuckDB, no servers | Any laptop with 8 GB RAM |
| **2. Local microservices** | FastAPI services on localhost, started with `make run` | Same |
| **3. Docker Compose** | `docker compose up`. Add `--profile obs` for observability | Docker, 16 GB RAM recommended |
| **4. Kubernetes** | The same images on k3d (laptop) or k3s (VM), in a lite profile plus an optional observability bundle | Docker + k3d, 16 GB RAM, GPU optional |

For the LLM modules, use either a Claude API key or a local model served by Ollama. Every lab
works with either one.

## The path

<!-- BEGIN MODULE TABLE (generated by `make site` from curriculum.yaml — do not edit by hand) -->
### Level 0 — Foundations

*A working Linux dev environment, Python tooling and a coding agent you can direct.*

| # | Module | Rung | Hours | Skills Map | Status |
|---|---|---|---|---|---|
| 00 | [Your development environment](modules/00-environment/README.md) | — | 2 | 2.5, 3.5 | ✅ ready |
| 01 | [Python projects done right](modules/01-python-tooling/README.md) | 1 | 4 | 2.3–2.5 | ✅ ready |
| 02 | [Working with a coding agent](modules/02-coding-agents/README.md) | 1 | 3 | 3.1–3.5 | ✅ ready |

### Level 1 — AI with scripts

*Data, ML, LLMs, RAG, agents and evals as plain scripts — every AI idea with nothing else in the way.*

| # | Module | Rung | Hours | Skills Map | Status |
|---|---|---|---|---|---|
| 03 | [Data with scripts](modules/03-data-scripts/README.md) | 1 | 3 | 2.2 | ✅ ready |
| 04 | [Machine learning with scripts](modules/04-ml-scripts/README.md) | 1 | 3 | 1.6 | ✅ ready |
| 05 | [LLM foundations with scripts](modules/05-llm-scripts/README.md) | 1 | 3 | 1.1 | ✅ ready |
| 06 | [RAG with scripts](modules/06-rag-scripts/README.md) | 1 | 3 | 1.2 | ✅ ready |
| 07 | [Agents and MCP with scripts](modules/07-agents-mcp-scripts/README.md) | 1 | 4 | 1.3, 3.4 | ✅ ready |
| 08 | [Evals with scripts](modules/08-evals-scripts/README.md) | 1 | 3 | 1.4, 3.3 | ✅ ready |
| 18 | [Document intelligence with scripts](modules/18-document-intelligence/README.md) | 1 | 4 | 1.2, 1.4, 2.2 | ✅ ready |

### Level 2 — Services and architecture

*Turn the scripts into a system — microservices, a Docker Compose app and a small data platform.*

| # | Module | Rung | Hours | Skills Map | Status |
|---|---|---|---|---|---|
| 09 | [Architecture: from scripts to a system](modules/09-architecture/README.md) | 1–4 | 3 | 2.3, 4.3 | ✅ ready |
| 10 | [Your first microservice](modules/10-first-microservice/README.md) | 2 | 3 | 2.1, 2.4 | ✅ ready |
| 11 | [Microservices that talk to each other](modules/11-microservices/README.md) | 2 | 3 | 2.3 | ✅ ready |
| 12 | [A full app with Docker Compose](modules/12-docker-compose-app/README.md) | 3 | 4 | 2.1–2.3, 2.5 | ✅ ready |
| 13 | [A small data platform](modules/13-data-platform/README.md) | 3 | 4 | 2.2, 1.5 | ✅ ready |

### Level 3 — Production

*Observability, security and CI/CD, Kubernetes, and shipping a product end to end.*

| # | Module | Rung | Hours | Skills Map | Status |
|---|---|---|---|---|---|
| 14 | [Observability](modules/14-observability/README.md) | 3–4 | 4 | 1.5, 2.5 | ✅ ready |
| 15 | [Security, reliability and CI/CD](modules/15-security-cicd/README.md) | 3 | 4 | 2.4, 3.3 | ✅ ready |
| 16 | [Infrastructure with Kubernetes](modules/16-kubernetes/README.md) | 4 | 5 | 2.5, 2.3 | ✅ ready |
| 17 | [Capstone: shape and ship](modules/17-capstone/README.md) | 1–4 | 8 | 4.1–4.4 | ✅ ready |
<!-- END MODULE TABLE -->

## Quick start

```bash
git clone https://github.com/angelmtenor/ai-open-training.git
cd ai-open-training
./modules/00-environment/scripts/check_env.sh   # what is missing on this machine?
```

Then follow [module 00](modules/00-environment/README.md) for your platform (Windows + WSL,
Ubuntu native or VM, macOS) until the check is all green. Continue from there in order.

## How each module is organised

```text
modules/NN-topic/
├── README.md      why it matters, concepts, step-by-step lab, challenges, "Done when…" checklist
└── lab/           the working reference code (its own uv project or compose stack)
```

Each lab folder is a complete working reference. Read it and run it, then rebuild it yourself or
with your coding agent, and compare.

## Assessment and progress

Everything works on GitHub itself, on the course website, or from a local clone.

| What | On GitHub | On the [website](https://angelmtenor.github.io/ai-open-training/) (or `make serve` in a clone) |
|---|---|---|
| **Lessons** | Module READMEs (this repo) | The same content, with a sidebar, previous/next links and copy buttons on code |
| **Self-assessment** | [assessment/quiz.md](assessment/quiz.md), with answers behind "Show answer" toggles | [The interactive quiz](https://angelmtenor.github.io/ai-open-training/assessment.html): automatic scoring and a recommended start |
| **Progress** | A **"My progress" issue** in your own copy: tick boxes, see "12 of 62 tasks" ([how](assessment/README.md#track-your-progress)) | Checklists on the site remember your ticks |
| **Grading** | [Lab and capstone rubrics](assessment/README.md) | — |

The website is `docs/`, published by GitHub Pages from this repository (branch `main`, folder
`/docs`). In your own copy, turn it on in Settings → Pages to get your own site; offline, run
`make serve` (or open `docs/index.html`).

## Repository layout

```text
.
├── curriculum.yaml     course map: modules, levels, rungs, Skills Map tags (single source of truth)
├── modules/            the modules and their labs
├── assessment/         quiz bank, quiz.md, lab rubric, capstone rubric
├── .github/            CI and the "My progress" issue template
├── docs/               the generated HTML site (GitHub Pages)
├── scripts/            site generator and repo checks
├── AGENTS.md           instructions for coding agents working on this repo
├── EDITIONS.md         extension points for an organisation edition (an overlay, not a fork)
└── Makefile            make help
```

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). The course is
deliberately vendor-neutral: examples use open-source components, and any LLM provider can be
swapped for another.

**Teaching it inside your organisation?** [EDITIONS.md](EDITIONS.md) lists what you can change
(LLM gateway, proxy and certificates, sign-in, corpus, CI runner, Kubernetes target) without
forking the course.

## License

[MIT](LICENSE) © Angel Martinez-Tenor
