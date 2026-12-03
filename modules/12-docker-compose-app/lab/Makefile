# Module 12 lab — the whole CRM Copilot with Docker Compose.
.DEFAULT_GOAL := help
DC := docker compose
URL := http://localhost:$(or $(PROXY_PORT),8080)
.PHONY: help setup build up up-ai up-all ps logs stats smoke down clean lint format typecheck test check

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv (for the tests) and .env with fresh random secrets
	@uv sync -q
	@[ -f .env ] || sed -e "s/^POSTGRES_PASSWORD=$$/POSTGRES_PASSWORD=$$(openssl rand -hex 16)/" \
		-e "s/^WEBUI_SECRET_KEY=$$/WEBUI_SECRET_KEY=$$(openssl rand -hex 32)/" .env.example > .env
	@echo "✓ setup complete — next: make build"

build: ## Build the six images (first time: a few minutes)
	@$(DC) --profile chat build

up: ## Core: postgres, crm-api, prediction, web, proxy (+ seed and train jobs)
	@$(DC) up -d --wait
	@echo "✓ $(URL)"

up-ai: ## Core + ai: llm-gateway, qdrant, rag, MCP servers (+ index job)
	@$(DC) --profile ai up -d --wait
	@echo "✓ $(URL)"

up-all: ## Everything, with the chat app (needs ~16 GB)
	@$(DC) --profile chat up -d --wait
	@echo "✓ $(URL) and http://chat.localhost:$(or $(PROXY_PORT),8080)"

ps: ## Containers, their state and health
	@$(DC) --profile chat ps -a --format 'table {{.Service}}\t{{.State}}\t{{.Status}}'

logs: ## Follow the logs (S=crm-api for one service)
	@$(DC) --profile chat logs -f --tail 20 $(S)

stats: ## Memory and CPU per container, right now
	@docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' $$($(DC) --profile chat ps -q)

smoke: ## Call the stack through the proxy
	@curl -sf $(URL)/healthz >/dev/null && echo "✓ web"
	@curl -sf http://api.localhost:$(or $(PROXY_PORT),8080)/readyz && echo
	@curl -s "http://api.localhost:$(or $(PROXY_PORT),8080)/customers/C0754/insight" | python3 -m json.tool --no-ensure-ascii

down: ## Stop and remove the containers (the volumes, and so the data, stay)
	@$(DC) --profile chat down

clean: ## Remove containers AND volumes (all data), the venv and caches
	@$(DC) --profile chat down -v
	@rm -rf .venv .pytest_cache .ruff_cache .coverage

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests: web, the MCP tools and the compose rules (no Docker needed)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"
