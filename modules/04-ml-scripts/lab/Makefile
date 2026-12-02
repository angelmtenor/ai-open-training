# Module 04 lab — machine learning with scripts.
.DEFAULT_GOAL := help
DATA03 := ../../03-data-scripts/lab
.PHONY: help setup data train train-leaky predict errors lint format typecheck test check clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv and install dependencies
	@uv sync -q && echo "✓ setup complete — next: make data && make train"

data: ## Build the gold table with module 03's pipeline, into ./data
	@cd $(DATA03) && uv sync -q && CRM_OUTPUT_DIR=$(CURDIR)/data uv run crm-data all

train: ## Tune LightGBM with Optuna, compare with the baselines; write output/
	@uv run crm-churn train

train-leaky: ## Train with a leaked feature, to see what leakage looks like
	@uv run crm-churn train --leaky --trials 10

predict: ## Explain one customer's churn risk (ID=C0123)
	@uv run crm-churn predict $(or $(ID),C0005)

errors: ## List the churners the model missed (error analysis)
	@uv run crm-churn errors

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests with coverage
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"

clean: ## Remove data, outputs and caches
	@rm -rf data output .venv .pytest_cache .ruff_cache .coverage
