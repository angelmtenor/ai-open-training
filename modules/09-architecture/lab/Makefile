# Module 09 lab — architecture as code.
.DEFAULT_GOAL := help
F ?= insight
.PHONY: help setup show design diagram walk lint format typecheck test check clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv and install dependencies
	@uv sync -q && echo "✓ setup complete — next: make design"

show: ## List the services: layer, state, calls
	@uv run crm-arch show

design: ## Check architecture.yaml against the rules
	@uv run crm-arch check

diagram: ## Generate docs/architecture.md (and the module README diagram) from architecture.yaml
	@uv run crm-arch diagram

walk: ## Follow one request through the design (F=insight | follow-up | course-question)
	@uv run crm-arch walk $(F)

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests: the rules, the walk, and that the docs match the design
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"

clean: ## Remove caches
	@rm -rf .venv .pytest_cache .ruff_cache .coverage
