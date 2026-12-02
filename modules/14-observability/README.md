# 14 — Observability

> 📝 **Outline.** This module's objectives, lab plan and checklist are final. The full
> walkthrough and reference code are in progress.

> **Goal:** see inside the running CRM Copilot: logs, metrics, traces and dashboards, plus the AI-specific signals (LLM latency, tokens, cost and model drift).
>
> **Level 3 (Production) · Rung 3 (Docker Compose), 4 (Kubernetes) · ~4 h · Skills Map 1.5, 2.5**

## Why this matters

In production you cannot attach a debugger. Observability is how you know the system works, find out why it does not, and prove what an AI component did. AI adds signals of its own: token spend, time to first token, judge scores and drift.

## Concepts

- The three signals: logs (events), metrics (numbers over time), traces (one request across services)
- OpenTelemetry: one standard for instrumenting every service; the collector
- Structured JSON logs carrying the trace id
- Prometheus-style metrics: RED (rate, errors, duration) per service
- GenAI semantic conventions: tokens, cost, model, latency, time to first token
- Model drift with the Population Stability Index (PSI)
- Dashboards and alerts that someone will actually act on
- Privacy: no prompts or personal data in telemetry

## Lab plan

1. Add the `obs` profile: an all-in-one Grafana + OpenTelemetry stack (Grafana LGTM image)
2. Instrument FastAPI and httpx in every service; see one request as a trace across services
3. LLM gateway metrics: tokens, cost, latency, errors per model; a dashboard
4. A drift metric in `prediction`, and an alert when it crosses 0.25
5. Optional: LLM traces with Langfuse, joined to the request trace id

## Challenges

1. An alert for LLM spend per hour
2. Find a slow request from a dashboard down to the log line
3. Run the same bundle on the module 16 cluster

## Done when…

- [ ] One user action is visible as a single trace across services
- [ ] A dashboard shows LLM tokens, cost and latency
- [ ] A drift alert fires when you feed unusual data

## Going further

- [OpenTelemetry Python](https://opentelemetry.io/docs/languages/python/)
- [Grafana docker-otel-lgtm](https://github.com/grafana/docker-otel-lgtm)
- [Langfuse](https://langfuse.com/docs)
