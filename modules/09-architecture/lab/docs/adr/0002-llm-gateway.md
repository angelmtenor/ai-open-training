# 0002 — One gateway is the only door to LLMs

**Status:** accepted · **Date:** 2026-12-02

## Context

Four parts need an LLM: `crm-api` (summaries and emails), `rag` (answers), the chat app (the
agent) and the evals in CI. Each call costs money and needs a provider key. We want to switch
between Claude and a local model, cap spending, and see every call in one log.

## Options

1. **Each service calls the provider directly.** Nothing to build. Keys copied into four places,
   no shared budget, four places to change when the provider changes.
2. **An off-the-shelf LLM proxy.** Many features ready, such as routing and budgets. One more
   product to learn, configure and keep patched.
3. **A small gateway of our own.** About a hundred lines on top of module 05's client. Only the
   features we need.

## Decision

Option 3: `llm-gateway`. It is the only service that holds provider keys and the only one that
calls the provider (`make design` checks this). It speaks the Messages API, the same API the labs
already use: module 05's client works unchanged by pointing its base URL at the gateway, as it
did for Ollama. It adds an OpenAI-compatible route for chat apps that only speak that API.

## Consequences

- One place for keys, model routing, a token budget per client, and a log of tokens and cost
  per call (module 14 turns it into a dashboard).
- The gateway is on every LLM path, so it must be simple, fast and watched: a health check, and
  callers with timeouts and fallbacks when it is down.
- Revisit if we need features that an off-the-shelf proxy already has, such as many providers
  or caching. Then the decision becomes "buy", and this ADR is superseded.
