# Module 06 lab — RAG with scripts.
.DEFAULT_GOAL := help
S ?= acme_crm
.PHONY: help setup index search ask compare lint format typecheck test check clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv, install dependencies, create .env from the example
	@uv sync -q && ([ -f .env ] || cp .env.example .env) && echo "✓ setup complete — next: make index"

index: ## Chunk and embed a scenario's documents (S=acme_crm or S=course_docs)
	@uv run crm-rag index --scenario $(S)

search: ## Show the retrieved chunks for a question, no LLM (Q="…")
	@uv run crm-rag search --scenario $(S) "$(or $(Q),How do I get my money back?)"

ask: ## Answer a question with citations (Q="…")
	@uv run crm-rag ask --scenario $(S) "$(or $(Q),How do I get my money back?)"

compare: ## Retrieval hit rate: keyword vs vector vs hybrid, on the golden questions
	@uv run crm-rag compare --scenario $(S)

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests with coverage (no API key, no model download)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"

clean: ## Remove indexes and caches
	@rm -rf output .cache .venv .pytest_cache .ruff_cache .coverage
