# AI Open Training — repo-level tasks. Each lab has its own Makefile (`make -C modules/NN-x/lab help`).
.DEFAULT_GOAL := help
LABS := $(sort $(dir $(wildcard modules/*/lab/Makefile)))

.PHONY: help setup site site-check lint data-check test-labs check serve clean

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Install the repo's dev tools (uv) and the pre-commit hooks
	@uv sync -q
	@uv run pre-commit install >/dev/null
	@echo "✓ setup complete"

site: ## Regenerate docs/ (HTML site) and the README module table from curriculum.yaml + module READMEs
	@uv run python scripts/build_site.py

site-check: ## Fail if docs/ or the README table is out of date
	@uv run python scripts/build_site.py --check

lint: ## Ruff over the repo's own scripts and every lab
	@uv run ruff check . && uv run ruff format --check .

test-labs: ## Run every lab's test suite
	@set -e; for lab in $(LABS); do echo "── $$lab"; $(MAKE) --no-print-directory -C $$lab test; done
	@echo "✓ all labs green"

data-check: ## Verify the committed scenario data matches its generator
	@python3 scenarios/acme_crm/generate.py --check

check: lint data-check test-labs site-check ## Everything CI runs
	@echo "✓ check complete"

serve: ## Serve the site at http://localhost:8000
	@echo "Open http://localhost:8000" && python3 -m http.server 8000 --directory docs

clean: ## Remove caches and lab outputs
	@find . -type d \( -name __pycache__ -o -name .pytest_cache -o -name .ruff_cache -o -name output \) -prune -exec rm -rf {} +
	@echo "✓ clean"
