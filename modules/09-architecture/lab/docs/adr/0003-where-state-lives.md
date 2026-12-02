# 0003 — Services are stateless; each store has one owner

**Status:** accepted · **Date:** 2026-12-02

## Context

The same services must run as scripts, local processes, Docker Compose containers and Kubernetes
pods (the runtime ladder). Containers and pods are replaced all the time: anything kept inside
one is lost. Two services writing the same table means nobody owns its rules.

## Options

1. **Each service keeps its data in its own process or local files.** Easy at first. It cannot
   restart or scale without losing or splitting data.
2. **One shared database for everyone.** Easy joins. Any service can break any other's data, and
   no one can change a table safely.
3. **Stateless services, and each store owned by exactly one service.**

## Decision

Option 3. State lives in three stores:

| Store | Owner | Holds | Rung 1 (scripts) | Rung 3 and up |
|---|---|---|---|---|
| `crm-db` | `crm-api` | CRM records, gold features, tasks, notes | Parquet files from module 03 | Postgres |
| `vectors` | `rag` | Chunks and embeddings | `output/<scenario>/` from module 06 | Qdrant |
| `models` | `prediction` | Churn model bundles | `output/churn_model.joblib` from module 04 | Object storage |

The job that fills a store belongs to its owner: `seed` to `crm-api`, `index` to `rag`, `train` to
`prediction`. Everyone else uses the owner's API. Configuration, such as where a store is, comes
from environment variables, so the same code runs on every rung.

## Consequences

- Any service can be restarted or run twice without losing data.
- No shortcuts: the MCP server creates tasks through `crm-api`, not by writing to the database
  (in module 07 it wrote files of its own).
- The chat app keeps its conversations in its own database. It is a product we run, not part of
  our design, so its state stays inside it.
- Revisit if one owner's API becomes a bottleneck for heavy reads (for example analytics): then
  publish a read-only copy (module 13).
