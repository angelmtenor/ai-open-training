# Module 17 lab — the capstone kit.
.DEFAULT_GOAL := help
.PHONY: help setup new check-brief example dev-extract dev-report lint format typecheck test check clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv
	@uv sync -q
	@echo "✓ setup complete — next: make new NAME=my-product"

new: ## A project folder with the four templates (NAME=my-product)
	@uv run capstone new $(or $(NAME),my-product)

check-brief: ## Check a brief (BRIEF=projects/my-product/brief.md)
	@uv run capstone check-brief $(or $(BRIEF),projects/$(or $(NAME),my-product)/brief.md)

example: ## Check the Dev Copilot example brief
	@uv run capstone check-brief examples/dev-copilot/brief.md

dev-extract: ## Dev Copilot: a git history as a dataset (REPO=path/to/repo WINDOW=30)
	@uv run capstone dev-extract --repo $(or $(REPO),../../..) --window-days $(or $(WINDOW),30)

dev-report: ## Dev Copilot: the dataset's numbers and the rule baseline to beat
	@uv run capstone dev-report

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests (a tiny git repository is made for them)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"

clean: ## Remove outputs and caches (keeps projects/)
	@rm -rf output .pytest_cache .ruff_cache .coverage
