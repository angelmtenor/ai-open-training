# 12 — A full app with Docker Compose

> 📝 **Outline.** This module's objectives, lab plan and checklist are final. The full
> walkthrough and reference code are in progress.

> **Goal:** run the whole CRM Copilot with one command: databases, services, a web UI and a reverse proxy, in Docker Compose.
>
> **Level 2 (Services and architecture) · Rung 3 (Docker Compose) · ~4 h · Skills Map 2.1, 2.2, 2.3, 2.5**

## Why this matters

Compose is where a set of services becomes an application anyone can start. It is the bridge between your laptop and Kubernetes, and for many internal tools it is all the infrastructure they ever need.

## Concepts

- Compose files: services, networks, volumes, environment and secrets
- Postgres for CRM data and Qdrant as the vector database
- Health checks and `depends_on` conditions; start-up order done right
- A reverse proxy (Traefik or Caddy) as the single entry point
- Profiles: core, `ai` (LLM + RAG), `obs` (observability), so a laptop runs only what it needs
- A minimal web UI: customer list, risk, insight
- A chat front end (Open WebUI or LibreChat) wired to the CRM and course MCP servers from module 07, with the LLM behind it
- Seeding data and migrations as one-shot jobs

## Lab plan

1. `compose.yaml` with postgres, qdrant, crm-api, prediction, llm-gateway, rag, crm-mcp, web, chat and proxy
2. One-shot `seed` and `index` jobs that load module 03 data and module 06 embeddings
3. `docker compose up -d`, then open the UI at `http://localhost`
4. `docker compose --profile ai up` vs core only: compare memory use
5. In the chat app (Open WebUI by default, LibreChat as the alternative), add the MCP servers by service name (`http://crm-mcp:8001/mcp`) and ask about a customer; approve a `create_task`
6. Break a health check and watch dependants wait; read logs with `docker compose logs -f`

## Challenges

1. Add `course_docs` as a second RAG scenario in the UI
2. Persist and back up the Postgres volume
3. Hot-reload one service in development with a compose override file

## Done when…

- [ ] A fresh clone + `docker compose up` gives a working app
- [ ] Profiles let it run on 8 GB (core) and 16 GB (all)
- [ ] No secret is written in `compose.yaml`
- [ ] The chat app answers a CRM question through the MCP server, inside the stack

## Going further

- [Docker Compose docs](https://docs.docker.com/compose/)
- [Qdrant](https://qdrant.tech/documentation/)
- [Open WebUI](https://docs.openwebui.com/) · [LibreChat](https://www.librechat.ai/docs)
