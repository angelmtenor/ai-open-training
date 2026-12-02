# 11 — Microservices that talk to each other

> 📝 **Outline.** This module's objectives, lab plan and checklist are final. The full
> walkthrough and reference code are in progress.

> **Goal:** split CRM Copilot into small services that call each other reliably: crm-api, prediction, llm-gateway and rag.
>
> **Level 2 (Services and architecture) · Rung 2 (local microservices) · ~3 h · Skills Map 2.3, 2.4**

## Why this matters

Separate services can be deployed, scaled and owned independently, but every network call can now be slow or fail. Building the habits for that (contracts, timeouts, retries, graceful degradation) is what makes a distributed system dependable.

## Concepts

- Service contracts: shared Pydantic models vs OpenAPI-generated clients
- HTTP clients with `httpx`: timeouts, retries with back-off, connection reuse
- Failure handling: fallbacks (the rule-based score when prediction is down), circuit-breaker idea
- The LLM gateway pattern: one service owns provider keys, routing, budgets and logging
- Correlation IDs across services
- Running several services locally with one command (`make run-all`)

## Lab plan

1. `prediction` service serving the module 04 model
2. `llm-gateway` service: the Messages API (`/v1/messages`) over Claude or Ollama, with a token budget, as decided in module 09
3. `rag` service: `/ask` over a scenario index
4. `crm-api` calls prediction and the LLM gateway for `/customers/{id}/insight`
5. Kill a service while the others run and observe the fallback; add correlation IDs to logs

## Challenges

1. Contract test that fails when prediction changes its response
2. A cache in crm-api for repeated insights
3. Rate-limit the LLM gateway per client

## Done when…

- [ ] All services start with one command and pass their tests
- [ ] Stopping prediction degrades the insight instead of failing it
- [ ] No service except the gateway holds an LLM API key

## Going further

- [HTTPX](https://www.python-httpx.org/)
- [Microservices patterns](https://microservices.io/patterns/)
