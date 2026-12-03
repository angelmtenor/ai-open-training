# Module 13 lab — a small data platform on top of module 12's stack.
.DEFAULT_GOAL := help
DC := docker compose
RUN := $(DC) run --rm --no-deps platform crm-platform
D ?= 2026-07-01
.PHONY: help setup build up land run status ls cat score retrain ps logs stats down clean lint format typecheck test check

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv (for the tests), this lab's .env and module 12's .env, with random secrets
	@uv sync -q
	@$(MAKE) -s -C ../../12-docker-compose-app/lab setup
	@[ -f .env ] || sed -e "s/^LAKE_SECRET_KEY=$$/LAKE_SECRET_KEY=$$(openssl rand -hex 16)/" .env.example > .env
	@echo "✓ setup complete — next: make build"

build: ## Build the images (module 12's and the platform's)
	@$(DC) --profile tools build

up: ## Module 12's core + the lake, the stream, the registry, the scheduler and the scorer
	@$(DC) up -d --wait
	@echo "✓ http://localhost:8080 · MLflow: http://mlflow.localhost:$(or $(PROXY_PORT),8080)"

land: ## The CRM drops its nightly extract: make land D=2026-07-02 [BAD=1]
	@$(RUN) export --date $(D) $(if $(BAD),--bad)

run: ## Run the pipeline for one landed date now (re-runs a blocked one): make run D=2026-07-02
	@$(RUN) run --date $(D)

status: ## What landed, how each run ended, what is published, how many scores
	@$(RUN) status

ls: ## The lake's keys: make ls P=runs/2026-07-02/
	@$(RUN) ls $(P)

cat: ## One object of the lake: make cat K=published/current.json
	@$(RUN) cat $(K)

score: ## The latest score of a customer: make score C=C0754
	@$(RUN) cat serving/risk_scores/$(or $(C),C0754).json

retrain: ## Train on the published gold, register in MLflow, promote if better
	@$(RUN) retrain

ps: ## Containers, their state and health
	@$(DC) --profile tools ps -a --format 'table {{.Service}}\t{{.State}}\t{{.Status}}'

logs: ## Follow the logs (S=scheduler for one service)
	@$(DC) logs -f --tail 20 $(S)

stats: ## Memory and CPU per container, right now
	@docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' $$($(DC) ps -q)

down: ## Stop and remove the containers (the volumes, and so the data, stay)
	@$(DC) --profile tools down

clean: ## Remove containers AND volumes (the lake, the stream, the registry and module 12's data), the venv
	@$(DC) --profile tools down -v
	@rm -rf .venv .pytest_cache .ruff_cache .coverage output

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests: the pipeline, the gate, the scheduler, the scorer, retraining, the compose rules (no Docker)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"
