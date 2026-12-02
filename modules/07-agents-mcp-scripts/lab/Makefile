# Module 07 lab — agents and MCP with scripts.
.DEFAULT_GOAL := help
ID ?= C0754
.PHONY: help setup workflow agent tasks audit mcp-http lint format typecheck test check clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv, install dependencies, create .env from the example
	@uv sync -q && ([ -f .env ] || cp .env.example .env) && echo "✓ setup complete — edit .env, then: make workflow"

workflow: ## Fixed steps: summarise, propose one task, ask you (ID=C0754)
	@uv run crm-agent workflow $(ID)

agent: ## The agent decides the steps; writes need your yes (T="…")
	@uv run crm-agent run "$(or $(T),Novabase Analytics looks unhappy. Check the account and create a follow-up task.)"

tasks: ## Tasks created so far
	@uv run crm-agent tasks

audit: ## Every tool call the agent made, with the decision
	@uv run crm-agent audit

mcp-http: ## Serve the CRM tools over HTTP for web clients (HOST=0.0.0.0 for Docker apps)
	@uv run crm-mcp --http --host $(or $(HOST),127.0.0.1)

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

clean: ## Remove tasks, notes, audit log and caches
	@rm -rf output .venv .pytest_cache .ruff_cache .coverage
