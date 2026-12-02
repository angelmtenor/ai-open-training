# Module 08 lab — evals with scripts.
.DEFAULT_GOAL := help
.PHONY: help setup index eval eval-rag eval-summaries eval-agent failures lint format typecheck test check clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv, install dependencies, create .env from the example
	@uv sync -q && ([ -f .env ] || cp .env.example .env) && echo "✓ setup complete — next: make index && make eval"

index: ## Build module 06's index for acme_crm (needed by the RAG suite)
	@cd ../../06-rag-scripts/lab && uv sync -q && uv run crm-rag index --scenario acme_crm

eval: ## All suites + quality gate (LABEL="what changed")
	@uv run crm-evals run --label "$(or $(LABEL),baseline)"

eval-rag: ## RAG suite only (K=4 MODE=hybrid)
	@uv run crm-evals run --suite rag --k $(or $(K),4) --mode $(or $(MODE),hybrid) --label "$(or $(LABEL),rag k=$(or $(K),4) $(or $(MODE),hybrid))"

eval-summaries: ## Summaries suite only
	@uv run crm-evals run --suite summaries --label "$(or $(LABEL),summaries)"

eval-agent: ## Agent suite only
	@uv run crm-evals run --suite agent --label "$(or $(LABEL),agent)"

failures: ## Show the failed cases of the last run, with the judge's reasons
	@uv run python -c "import json; r=json.load(open('output/last_run.json')); [print(s, json.dumps(x, indent=1)) for s, rows in r.items() for x in rows if not all(x.get(k, True) for k in ('facts','cited','refused','faithful','valid','grounded','success'))]"

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests with coverage (fake LLM, no key)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"

clean: ## Remove outputs and caches (keeps results.md, your history)
	@rm -rf output .venv .pytest_cache .ruff_cache .coverage
