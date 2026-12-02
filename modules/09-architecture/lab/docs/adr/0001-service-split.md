# 0001 — Split the CRM Copilot into services along data ownership

**Status:** accepted · **Date:** 2026-12-02

## Context

Modules 03–08 built the Copilot as scripts: a data pipeline, a churn model, an LLM client, RAG, MCP
tools and evals. Now several clients need them at once: a web app, a chat app, agents. The pieces
differ a lot: the churn model needs LightGBM and changes when it is retrained; RAG holds an
embedding model in memory; the LLM client holds paid API keys.

## Options

1. **One application (a modular monolith).** One process, one deploy, function calls instead of
   network calls. Simplest to run and debug. Everything scales, fails and deploys together.
2. **A service per capability, split where the data and the rate of change differ.** Each piece
   deploys, scales and fails on its own. Every call can now be slow or fail.
3. **A service per script.** Many tiny services with no clear owner of the data. All the costs
   of option 2, few of its benefits.

## Decision

Option 2, with six services of our own:

| Service | Why it is separate |
|---|---|
| `crm-api` | Owns the CRM data and its rules. Every other part reads customers through it. |
| `prediction` | Different dependencies (LightGBM) and a different rhythm: it changes when the model is retrained. |
| `rag` | Owns the vectors and a 65 MB embedding model in memory. |
| `llm-gateway` | Owns the provider keys and the token budget (ADR 0002). |
| `crm-mcp`, `course-mcp` | Doors for agents: they translate MCP tool calls into API calls, and own nothing. |
| `web` | The pages people use. |

The chat app (Open WebUI or LibreChat) and the proxy (Caddy) are off-the-shelf products.

## Consequences

- Each service can be built, tested and deployed alone, by modules 10–12.
- Every call crosses the network: each one needs a timeout, and the important ones a fallback.
  `make design` checks the timeouts; module 11 builds the fallbacks.
- Running it costs more memory and more moving parts than one process.
- **Honest note:** for a small team shipping one product, option 1 is often the better choice.
  This course splits early because learning the service habits is the point. Revisit this if
  the services are always deployed together.
