# Module 03 lab — data with scripts.
.DEFAULT_GOAL := help
.PHONY: help setup data ingest gold report sql lint format typecheck test check clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv and install dependencies
	@uv sync -q && echo "✓ setup complete — try: make data"

data: ## Run the whole pipeline: bronze → silver → gold → quality report
	@uv run crm-data all

ingest: ## Bronze and silver only
	@uv run crm-data ingest

gold: ## Gold tables only (needs silver)
	@uv run crm-data gold

report: ## Data-quality report (output/quality_report.md)
	@uv run crm-data report

sql: ## Example query over the gold layer
	@uv run crm-data sql "SELECT plan, count(*) AS customers, round(avg(churned_next_6m), 3) AS churn_rate FROM gold.customer_360 WHERE snapshot = DATE '2026-06-30' GROUP BY plan ORDER BY churn_rate DESC"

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

clean: ## Remove outputs and caches
	@rm -rf output .venv .pytest_cache .ruff_cache .coverage
