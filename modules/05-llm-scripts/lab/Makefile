# Module 05 lab — LLMs with scripts.
.DEFAULT_GOAL := help
ID ?= C0754
.PHONY: help setup hello summary email ask cost lint format typecheck test check clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv, install dependencies, create .env from the example
	@uv sync -q && ([ -f .env ] || cp .env.example .env) && echo "✓ setup complete — edit .env, then: make hello"

hello: ## One call: answer, tokens, time and cost
	@uv run crm-llm hello

summary: ## Structured account summary, validated with Pydantic (ID=C0754)
	@uv run crm-llm summary $(ID)

email: ## Draft a follow-up email for an at-risk customer (ID=C0754)
	@uv run crm-llm email $(ID)

ask: ## Ask a question; the model calls CRM tools to answer it (Q="…")
	@uv run crm-llm ask "$(or $(Q),Which Novabase customers do we have and how are they doing?)"

cost: ## Measure one summary, estimate the cost for every active customer
	@uv run crm-llm cost

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests with coverage (no API key needed: they use a fake LLM)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"

clean: ## Remove caches
	@rm -rf .venv .pytest_cache .ruff_cache .coverage
