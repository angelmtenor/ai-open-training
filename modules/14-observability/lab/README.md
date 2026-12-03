# CRM Copilot observability (module 14 lab)

Module 12's stack, started under OpenTelemetry, with an all-in-one Grafana stack (collector,
Prometheus, Tempo, Loki): traces across services, RED and LLM metrics, logs with trace ids, model
drift and an alert. See the [module README](../README.md).

```bash
make setup && make build
make up              # module 12's core + ai, under OpenTelemetry, + Grafana
make traffic N=200   # browse customer pages like a user
make drift           # send the model unusual customers
make alerts          # inactive → pending → firing
make check           # tests (no Docker needed)
```

Grafana: <http://grafana.localhost:8080/d/crm-copilot>

| File | What |
|---|---|
| `compose.yaml` | Includes module 12's stack with the override; adds `lgtm` |
| `compose.otel.yaml` | Starts each Python service with `opentelemetry-instrument` and its OTel settings |
| `grafana/crm-copilot.json` | The dashboard: RED per service, LLM tokens, spend and latency, drift, error logs |
| `grafana/alerting.yaml` | The drift alert rule (PSI > 0.25 for 30 s) |
| `grafana/dashboards.yaml` | Tells Grafana where the dashboard file is |
| `scripts/traffic.py`, `scripts/drift.py` | Normal traffic, and unusual customers for the model |

The instrumentation written by hand lives with the services, in module 11: the trace id in
`servicekit/logs.py`, the LLM metrics in `llm_gateway/telemetry.py`, PSI in `prediction_service/drift.py`.
