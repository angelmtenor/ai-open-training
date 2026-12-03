# CRM Copilot data platform (module 13 lab)

A small data platform added to module 12's stack: SeaweedFS (the S3 lake), Redpanda (the event
stream), MLflow (the model registry), a scheduler that runs module 03's pipeline behind a quality
gate, and a scorer that re-scores changed customers. See the [module README](../README.md).

```bash
make setup                      # .venv, this lab's .env and module 12's .env
make build && make up           # module 12's core + the platform
make land D=2026-07-01          # the CRM drops its nightly extract; the scheduler runs it
make land D=2026-07-02          # late data for 12 customers → 12 events → 12 new scores
make land D=2026-07-03 BAD=1    # a broken export: blocked by the gate, nothing published
make status                     # landed dates, run outcomes, what is published
make score C=C0754              # a customer's latest score
make retrain                    # train on the published gold, register in MLflow
make check                      # tests (no Docker needed)
```

| File or folder | What |
|---|---|
| `compose.yaml` | Includes module 12's stack and adds seaweedfs, redpanda, mlflow, scheduler, scorer |
| `src/crm_platform/source.py` | The CRM, simulated: a nightly full extract, late data, a broken export |
| `src/crm_platform/lake.py` | The bucket's layout: landing, runs, the published pointer, serving |
| `src/crm_platform/pipeline.py` | One run: land, validate (module 03), gate, gold, events, publish |
| `src/crm_platform/gate.py` | The quality gate |
| `src/crm_platform/scheduler.py` | The loop that runs every newly landed date, with retries |
| `src/crm_platform/events.py` | Kafka producer and consumer (at least once) |
| `src/crm_platform/scorer.py` | Re-scores a customer from a `customer.updated` event |
| `src/crm_platform/retrain.py` | Module 04's training on the lake's gold, registered in MLflow |
