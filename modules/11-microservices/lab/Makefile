# Module 11 lab — crm-api, prediction, llm-gateway and rag, talking to each other.
.DEFAULT_GOAL := help
ID ?= C0754
.PHONY: help setup train index seed prepare run-all stop-all status start stop logs trace insight ask lint format typecheck test check clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv (all four services) and the gateway's .env
	@uv sync -q
	@[ -f services/llm-gateway/.env ] || cp services/llm-gateway/.env.example services/llm-gateway/.env
	@echo "✓ setup complete — next: make prepare"

# ── The jobs: run once before the services start ──────────────────────────────
train: ## Job: build the gold table (module 03), then train the churn model (module 04) into prediction's store
	@uv run prediction-service train --trials 10

index: ## Job: chunk and embed both scenarios (rag's store; downloads a ~65 MB model once)
	@uv run rag-service index --scenario acme_crm
	@uv run rag-service index --scenario course_docs

seed: ## Job: load the module 03 gold snapshot into crm-api's database
	@uv run crm-insight seed

prepare: train index seed ## All three jobs
	@echo "✓ ready — next: make run-all"

# ── The services ──────────────────────────────────────────────────────────────
run-all: ## Start the four services in the background (logs in output/logs)
	@./services.sh start
	@./services.sh status

stop-all: ## Stop every service
	@./services.sh stop

status: ## Is each service alive and ready?
	@./services.sh status

start: ## Start one service (S=prediction)
	@./services.sh start $(S)

stop: ## Stop one service (S=prediction)
	@./services.sh stop $(S)

logs: ## Follow every service's log
	@tail -n 5 -f output/logs/*.log

trace: ## One request's path through every service (ID=<request id>)
	@grep -h '"request_id": "$(ID)"' output/logs/*.log | sort

insight: ## The insight for one customer (ID=C0754), with its request id
	@curl -s -D output/last-headers.txt localhost:8100/customers/$(ID)/insight | python3 -m json.tool --no-ensure-ascii
	@grep -i x-request-id output/last-headers.txt

ask: ## A cited answer from rag (Q="…")
	@curl -s localhost:8102/ask -H 'content-type: application/json' \
		-d '{"question": "$(or $(Q),How do I get my money back?)"}' | python3 -m json.tool --no-ensure-ascii

# ── Quality ───────────────────────────────────────────────────────────────────
lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests: every service, the fallbacks and the contracts (no model, no key, no network)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"

clean: stop-all ## Stop the services; remove outputs and caches
	@rm -rf output .venv .pytest_cache .ruff_cache .coverage
