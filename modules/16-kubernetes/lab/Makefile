# Module 16 lab — the CRM Copilot on Kubernetes (k3d: k3s in Docker, on your laptop).
.DEFAULT_GOAL := help
CLUSTER := crm-copilot
NS := crm-copilot
PROFILE ?= lite
PORT ?= 8090
K := kubectl --context k3d-$(CLUSTER) -n $(NS)
IMAGES := crm-api prediction llm-gateway rag web mcp
KEY_FILE := ../../15-security-cicd/lab/secrets/anthropic_api_key
# Module 14's dashboard lives outside this lab: let Kustomize read it (see components/obs).
BUILD := kubectl kustomize --load-restrictor LoadRestrictionsNone
.PHONY: help setup cluster images secrets apply wait k8s-up urls pods top load chaos scale rollout rollback retrain-now logs k8s-down lint format typecheck test check

help: ## Show this help
	@grep -hE '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv (for the tests) and build module 12's images if they are missing
	@uv sync -q
	@for i in $(IMAGES); do docker image inspect crm-copilot/$$i:dev >/dev/null 2>&1 || missing=1; done; \
		if [ -n "$$missing" ]; then $(MAKE) -s -C ../../12-docker-compose-app/lab setup build; fi
	@echo "✓ setup complete — next: make k8s-up"

cluster: ## Create the k3d cluster (one node, 6 GB at most; http://localhost:8090 → its ingress)
	@k3d cluster list $(CLUSTER) >/dev/null 2>&1 || k3d cluster create $(CLUSTER) \
		--port "$(PORT):80@loadbalancer" --servers-memory 6g --wait --timeout 180s
	@echo "✓ cluster $(CLUSTER) (kubectl context k3d-$(CLUSTER))"

images: ## Copy module 12's images into the cluster (no registry needed)
	@k3d image import $(foreach i,$(IMAGES),crm-copilot/$(i):dev) -c $(CLUSTER) 2>&1 | grep -E "Successfully|ERRO" || true

secrets: ## Create the Secrets once: a random database password, and the LLM key (module 15's file)
	@kubectl --context k3d-$(CLUSTER) apply -f k8s/base/namespace.yaml >/dev/null
	@$(K) get secret crm-secrets >/dev/null 2>&1 || \
		$(K) create secret generic crm-secrets --from-literal=postgres-password=$$(openssl rand -hex 16)
	@$(K) get secret llm-key >/dev/null 2>&1 || \
		if [ -s $(KEY_FILE) ]; then $(K) create secret generic llm-key --from-file=anthropic_api_key=$(KEY_FILE); \
		else $(K) create secret generic llm-key --from-literal=anthropic_api_key=; fi

apply: ## Apply a profile (PROFILE=lite|full|obs)
	@$(BUILD) k8s/overlays/$(PROFILE) | $(K) apply -f -

wait: ## Wait until the seed job is done and every deployment is ready
	@$(K) wait --for=condition=complete job/seed --timeout=300s
	@for d in $$($(K) get deploy -o name); do $(K) rollout status $$d --timeout=600s; done

k8s-up: cluster images secrets apply wait urls ## Everything, from nothing (PROFILE=lite by default)

urls: ## Where to open things
	@echo "✓ http://localhost:$(PORT) · http://api.localhost:$(PORT)/docs$$([ $(PROFILE) = obs ] && echo ' · http://grafana.localhost:$(PORT)/d/crm-copilot')"

pods: ## Pods, their state and restarts
	@$(K) get pods

top: ## Memory and CPU per pod, right now
	@$(K) top pods

load: ## N customer pages (web → crm-api → prediction), one every 0.1 s: how were they answered? (N=100)
	@for i in $$(seq 1 $(or $(N),100)); do \
		curl -s -o /dev/null -m 5 -w "%{http_code}\n" http://localhost:$(PORT)/customers/C0754; sleep 0.1; done | sort | uniq -c

chaos: ## Delete one crm-api pod (ALL=1: both) while `make load` runs, then show the pods
	@( sleep 2; $(K) delete pod $(if $(ALL),-l app=crm-api,$$($(K) get pods -l app=crm-api -o jsonpath='{.items[0].metadata.name}')) \
		--wait=false >&2 ) & $(MAKE) -s load N=100; wait
	@$(K) get pods -l app=crm-api

scale: ## Scale a deployment (D=web N=3)
	@$(K) scale deployment/$(or $(D),web) --replicas=$(or $(N),3) && $(K) rollout status deployment/$(or $(D),web)

rollout: ## A new version of web (a changed setting), rolled out pod by pod
	@$(K) set env deployment/web WEB_RAG_TIMEOUT=30 && \
		$(K) annotate deployment/web kubernetes.io/change-cause="rag timeout 60 s -> 30 s" --overwrite >/dev/null && \
		$(K) rollout status deployment/web
	@$(K) rollout history deployment/web

rollback: ## Back to the previous version of web
	@$(K) rollout undo deployment/web && $(K) rollout status deployment/web

retrain-now: ## Run the nightly retraining now (a Job made from the CronJob) and follow it
	@job=retrain-$$(date +%H%M%S); $(K) create job --from=cronjob/retrain $$job && \
		$(K) wait --for=condition=complete job/$$job --timeout=600s && \
		$(K) logs job/$$job -c train --tail 1 && $(K) logs job/$$job -c restart && \
		$(K) rollout status deployment/prediction

logs: ## Follow one deployment's logs (D=crm-api)
	@$(K) logs -f deployment/$(or $(D),crm-api) --tail 20

k8s-down: ## Remove the cluster, with everything in it (volumes too)
	@k3d cluster delete $(CLUSTER)

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests: the manifests, the profiles and their match with module 12 (no cluster needed)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"
