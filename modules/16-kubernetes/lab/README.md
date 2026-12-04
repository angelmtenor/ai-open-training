# CRM Copilot on Kubernetes (module 16 lab)

Module 12's images on a local k3d cluster, described with Kustomize: a base and three profiles.
See the [module README](../README.md).

```bash
make setup                  # test venv; builds module 12's images if missing
make k8s-up                 # cluster + images + secrets + the lite profile, from nothing
make apply PROFILE=obs      # or full: more components on the same cluster
make chaos                  # delete a crm-api pod under load
make rollout && make rollback
make retrain-now            # the nightly CronJob, now
make check                  # tests: every profile built and checked (needs kubectl, no cluster)
make k8s-down               # delete the cluster
```

Open <http://localhost:8090> · <http://api.localhost:8090/docs> · <http://grafana.localhost:8090/d/crm-copilot> (obs).

| Folder | What |
|---|---|
| `k8s/base/` | namespace, postgres, the seed Job, crm-api, prediction (+ train init container), the retrain CronJob and its RBAC, web, the Ingress |
| `k8s/components/assistant/` | llm-gateway (key as a Secret file) and crm-mcp, the `llm-settings` ConfigMap |
| `k8s/components/rag/` | qdrant, rag (+ index init container), course-mcp |
| `k8s/components/obs/` | module 14's Grafana stack, and OpenTelemetry patches for every Python service |
| `k8s/overlays/{lite,full,obs}/` | the profiles: which components on top of the base |
