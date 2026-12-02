# 13 — A small data platform

> 📝 **Outline.** This module's objectives, lab plan and checklist are final. The full
> walkthrough and reference code are in progress.

> **Goal:** replace the module 03 scripts with a small but real data platform: object storage, scheduled jobs, contracts, quality gates and events.
>
> **Level 2 (Services and architecture) · Rung 3 (Docker Compose) · ~4 h · Skills Map 2.2, 1.5**

## Why this matters

Scripts on a laptop do not scale to a team or to daily data. A data platform makes data arrive on schedule, checks it before anyone uses it, keeps history, and tells you when something breaks. This is the lakehouse idea in miniature, with the same principles as large platforms.

## Concepts

- S3-compatible object storage (SeaweedFS or Garage) as the landing zone and lake
- Bronze/silver/gold on object storage with Parquet (and the idea of table formats such as Iceberg)
- Orchestration: scheduled, retried, observable jobs (a light orchestrator or cron + make)
- Data contracts and quality gates that stop a bad batch
- Events: publish `customer.updated` to a stream (Redpanda or Kafka) and consume it
- Batch vs streaming: when each is worth it
- Lineage and documentation: what produced each table

## Lab plan

1. Add object storage to the compose stack; upload daily CRM exports
2. Turn `ingest` and `build_gold` into scheduled jobs writing to the lake
3. A quality gate that blocks publishing gold when checks fail, with an alert in the logs
4. Publish customer events and update risk scores from a consumer
5. Re-train the churn model from the lake and register it (MLflow)

## Challenges

1. Backfill a month of data idempotently
2. Add a data catalog page generated from the contracts
3. Compare a nightly batch vs event-driven scoring for freshness and cost

## Done when…

- [ ] Data lands, is validated, transformed and published on a schedule
- [ ] A bad batch is stopped before gold
- [ ] Events update scores without a full rebuild

## Going further

- [SeaweedFS](https://github.com/seaweedfs/seaweedfs)
- [Redpanda](https://docs.redpanda.com/)
- [MLflow](https://mlflow.org/docs/latest/)
