# Module 14 lab — observability for module 12's CRM Copilot.
.DEFAULT_GOAL := help
DC := docker compose --profile ai
GRAFANA := http://grafana.localhost:$(or $(PROXY_PORT),8080)
.PHONY: help setup build up traffic drift drift-status alerts ps logs stats down clean lint format typecheck test check

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv (for the tests) and module 12's .env
	@uv sync -q
	@$(MAKE) -s -C ../../12-docker-compose-app/lab setup
	@echo "✓ setup complete — next: make build"

build: ## Build module 12's images (they now include OpenTelemetry)
	@$(DC) build

up: ## Module 12's core + ai profiles under OpenTelemetry, and the Grafana stack
	@$(DC) up -d --wait
	@echo "✓ http://localhost:8080 · Grafana: $(GRAFANA)/d/crm-copilot"

traffic: ## Browse customer pages like a user (N=60)
	@python3 scripts/traffic.py $(or $(N),60)

drift: ## Send the model 150 unusual customers and print its drift report
	@$(DC) exec -T prediction python - < scripts/drift.py

drift-status: ## The model's drift report right now
	@$(DC) exec prediction python -c "import json, urllib.request; print(json.dumps(json.load(urllib.request.urlopen('http://127.0.0.1:8101/drift')), indent=2))"

alerts: ## The state of the alert rules (inactive, pending, firing)
	@curl -s $(GRAFANA)/api/prometheus/grafana/api/v1/rules | python3 -c "import json, sys; \
	[print(r['name'], '→', r['state'], sorted({a['labels'].get('feature', '') for a in r.get('alerts', []) if a['state'] == 'Alerting'})) \
	 for g in json.load(sys.stdin)['data']['groups'] for r in g['rules']]"

ps: ## Containers, their state and health
	@$(DC) ps -a --format 'table {{.Service}}\t{{.State}}\t{{.Status}}'

logs: ## Follow the logs (S=web for one service)
	@$(DC) logs -f --tail 20 $(S)

stats: ## Memory and CPU per container, right now
	@docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' $$($(DC) ps -q)

down: ## Stop and remove the containers (the volumes stay)
	@$(DC) down

clean: ## Remove containers AND volumes (module 12's data and the telemetry), the venv
	@$(DC) down -v
	@rm -rf .venv .pytest_cache .ruff_cache

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests: the override, the dashboard, the alert rule, the scripts (no Docker needed)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"
