# 16 — Infrastructure with Kubernetes

> 📝 **Outline.** This module's objectives, lab plan and checklist are final. The full
> walkthrough and reference code are in progress.

> **Goal:** run the same CRM Copilot images on Kubernetes: a local k3d cluster first, then k3s on a VM, in a lite profile with optional observability.
>
> **Level 3 (Production) · Rung 4 (Kubernetes) · ~5 h · Skills Map 2.5, 2.3**

## Why this matters

Kubernetes is the standard way to run many services reliably: self-healing, scaling, rolling updates and declarative configuration. Learning it on your own small cluster, with services you already understand, removes most of the mystery.

## Concepts

- Cluster, node, pod, deployment, service, ingress, namespace
- ConfigMaps and Secrets; mapping the compose environment to Kubernetes
- Probes (liveness, readiness), resource requests and limits
- Kustomize: a base + overlays (lite, full, obs)
- Jobs and CronJobs for seeding, indexing and re-training
- Scaling and rolling updates; what happens when a pod dies
- k3d (k3s in Docker) on a laptop vs k3s on a VM; GPUs as an optional node

## Lab plan

1. `k3d cluster create` with an ingress; import the module 12 images
2. Manifests for each service with probes and limits; a Kustomize base
3. Overlays: `lite` (core + LLM gateway + one agent/MCP server) and `full`; `obs` adds the observability bundle
4. Seed and index as Jobs; nightly re-training as a CronJob
5. Delete a pod, scale a deployment, roll out a new version, roll it back
6. Optional: the same overlays on a k3s VM

## Challenges

1. A HorizontalPodAutoscaler on crm-api under load
2. Network policies so only the gateway reaches the LLM provider
3. Run a local model on a GPU node

## Done when…

- [ ] `make k8s-up` brings up the lite profile from scratch
- [ ] A deleted pod comes back without you doing anything
- [ ] The observability bundle shows traces from inside the cluster

## Going further

- [Kubernetes basics](https://kubernetes.io/docs/tutorials/kubernetes-basics/)
- [k3d](https://k3d.io/)
- [k3s](https://docs.k3s.io/)
- [Kustomize](https://kustomize.io/)
