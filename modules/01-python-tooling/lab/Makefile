# Module 01 lab — every task you will ever run on this project, in one place.
.DEFAULT_GOAL := help

.PHONY: help setup lint format typecheck test check run clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv, install deps, create .env, install git hooks
	@uv sync -q
	@[ -f .env ] || cp .env.example .env
	@if git rev-parse --git-dir >/dev/null 2>&1; then uv run pre-commit install >/dev/null; fi
	@echo "✓ setup complete — try: make run"

lint: ## Check style and common bugs (no changes)
	@uv run ruff check . && uv run ruff format --check .

format: ## Fix what can be fixed automatically
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static type check
	@uv run pyrefly check

test: ## Run the tests with coverage
	@uv run pytest

check: lint typecheck test ## Everything CI would run
	@echo "✓ check complete"

run: ## Score the sample customers
	@uv run acme-crm health data/sample_customers.csv

clean: ## Remove caches and the virtual environment
	@rm -rf .venv .pytest_cache .ruff_cache .coverage htmlcov
	@find . -name __pycache__ -prune -exec rm -rf {} +
