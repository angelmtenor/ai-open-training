# Module 18 lab — document intelligence with scripts.
.DEFAULT_GOAL := help
DOC ?= D01
EXTRACTOR ?= rules
.PHONY: help setup documents read compare extract review eval lint format typecheck test check clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv, install dependencies, create .env from the example
	@uv sync -q && ([ -f .env ] || cp .env.example .env) && echo "✓ setup complete — next: make documents"

documents: ## Write the synthetic order forms and invoices (typed and scanned) to output/documents/
	@uv run crm-docs generate

read: ## Text and layout of one document, with each line's confidence (DOC=D01)
	@uv run crm-docs read $(DOC)

compare: ## One page read two ways: its text layer, and OCR on a picture of it (DOC=D01)
	@uv run crm-docs compare $(DOC)

extract: ## Extract, validate and score one document (DOC=D01, EXTRACTOR=rules|llm)
	@uv run crm-docs extract $(DOC) --extractor $(EXTRACTOR)

review: ## Confirm or fix every low-confidence field, then save the reviewed records
	@uv run crm-docs review --extractor $(EXTRACTOR)

eval: ## Per-field accuracy, calibration and the quality gate over every document (EXTRACTOR=rules|llm)
	@uv run crm-docs eval --extractor $(EXTRACTOR)

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests with coverage (no API key, no network: rules, a fake LLM and the bundled OCR model)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"

clean: ## Remove caches and outputs
	@rm -rf .venv .pytest_cache .ruff_cache .coverage output
