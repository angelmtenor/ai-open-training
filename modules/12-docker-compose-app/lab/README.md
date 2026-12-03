# CRM Copilot with Docker Compose (module 12 lab)

The whole CRM Copilot in containers: Postgres, Qdrant, the four services of module 11, a web app,
the two MCP servers of module 07, Open WebUI and a Caddy proxy. See the [module README](../README.md).

```bash
make setup         # .venv for the tests, .env with random secrets
make build         # six images from one Dockerfile
make up            # core: postgres, crm-api, prediction, web, proxy  → http://localhost:8080
make up-ai         # + llm-gateway, qdrant, rag, crm-mcp, course-mcp
make up-all        # + the chat app                                → http://chat.localhost:8080
make ps            # state and health; make logs S=crm-api; make stats
make smoke         # call the stack through the proxy
make down          # stop (data stays); make clean deletes the volumes
make check         # tests on compose.yaml, the web app and the MCP tools (no Docker needed)
```

| File or folder | What |
|---|---|
| `compose.yaml` | Every container, its health check, memory limit, profile and dependencies |
| `Dockerfile` | One image recipe for every Python service (`LAB` and `PACKAGE` build arguments) |
| `Caddyfile` | The proxy: `localhost` → web, `chat.localhost` → chat, `api.localhost` → crm-api |
| `.env.example` | The settings `make setup` copies to `.env` (with fresh secrets) |
| `services/web` | The customer pages: risk, summary, tasks and the knowledge base |
| `services/mcp` | `crm-mcp` and `course-mcp`: module 07's tools over HTTP, calling crm-api and rag |
| `tests/test_compose.py` | The rules of the stack, checked on `compose.yaml` |
