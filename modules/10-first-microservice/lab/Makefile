# Module 10 lab — crm-api, the first microservice.
.DEFAULT_GOAL := help
IMAGE ?= crm-api:dev
PORT ?= 8100
ROOT := $(abspath ../../..)
.PHONY: help setup seed run smoke openapi lint format typecheck test check docker-build docker-run docker-logs docker-stop clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-13s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv and install dependencies
	@uv sync -q && echo "✓ setup complete — next: make seed"

seed: ## The seed job: load the latest module 03 gold snapshot into output/crm.db
	@uv run crm-api seed

run: ## Run the service on http://127.0.0.1:8100 (docs at /docs); Ctrl+C to stop
	@uv run crm-api serve

smoke: ## Call every endpoint of a running service with curl
	@for p in healthz readyz "customers?limit=3" customers/C0754 customers/C0754/health; do \
		echo "── GET /$$p"; curl -s localhost:$(PORT)/$$p; echo; done

openapi: ## Regenerate openapi.json, the committed contract (review its diff!)
	@uv run crm-api openapi > openapi.json && echo "✓ openapi.json updated"

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests: every endpoint, the seed job and the OpenAPI contract
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"

# The build context is the repo root: the image also needs modules 01 and 03 and the scenario data.
docker-build: ## Build the container image
	@docker build -f Dockerfile -t $(IMAGE) $(ROOT)

docker-run: docker-build ## Seed a volume, then run the container on port 8100
	@docker rm -f crm-api >/dev/null 2>&1 || true
	@docker run --rm -v crm-api-data:/data $(IMAGE) crm-api seed
	@docker run -d --name crm-api -p $(PORT):8100 -v crm-api-data:/data $(IMAGE) >/dev/null
	@echo "✓ crm-api running on http://127.0.0.1:$(PORT)/docs — make docker-logs, make docker-stop"

docker-logs: ## Follow the container's logs
	@docker logs -f crm-api

docker-stop: ## Stop the container (the data volume stays)
	@docker rm -f crm-api >/dev/null && echo "✓ stopped"

clean: ## Remove outputs and caches
	@rm -rf output .venv .pytest_cache .ruff_cache .coverage
