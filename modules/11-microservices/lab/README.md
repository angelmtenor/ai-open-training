# CRM Copilot services (module 11 lab)

Four services that call each other — `crm-api` (8100), `prediction` (8101), `rag` (8102) and
`llm-gateway` (8103) — with timeouts, retries, fallbacks and one request id across all of them.
See the [module README](../README.md).

```bash
make setup
make prepare       # the jobs: train the model, index the documents, seed the database
make run-all       # start the four services; make status, make stop-all
make insight       # GET /customers/C0754/insight
make stop S=prediction && make insight   # the fallback
make check
```

| Folder | What |
|---|---|
| `shared/servicekit` | JSON logs with the request id; the HTTP client with timeouts, retries and a circuit breaker |
| `services/crm-api` | crm-api v2: module 10's app plus the insight endpoint |
| `services/prediction` | Churn risk with SHAP reasons (module 04's model) |
| `services/rag` | Search and cited answers (module 06's retrieval) |
| `services/llm-gateway` | The only service with an LLM key: routing, budgets, logs |
| `services.sh` | Starts and stops the services as background processes |
