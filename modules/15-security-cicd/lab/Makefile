# Module 15 lab — module 12's CRM Copilot, secured; the red-team suite; the scans.
.DEFAULT_GOAL := help
DC := docker compose --profile ai
URL := http://localhost:$(or $(PROXY_PORT),8080)
AUTH := http://auth.localhost:$(or $(PROXY_PORT),8080)/realms/acme/protocol/openid-connect
TRIVY := aquasec/trivy:0.77.0@sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36
GITLEAKS := ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f
IMAGES := crm-api prediction llm-gateway rag web mcp
REPO := $(abspath ../../..)
SEVERITY ?= HIGH,CRITICAL
.PHONY: help setup build up smoke token ps logs stats down clean eval redteam secrets-scan audit scan sbom lint format typecheck test check

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS=":.*?## "}; {printf "  \033[36m%-13s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv, module 12's .env, this lab's .env (random secrets) and the empty key file
	@uv sync -q
	@$(MAKE) -s -C ../../12-docker-compose-app/lab setup
	@if [ ! -f .env ]; then cp .env.example .env; \
		for k in KC_ADMIN_PASSWORD DEMO_PASSWORD WEB_CLIENT_SECRET MCP_CLIENT_SECRET CLI_CLIENT_SECRET COOKIE_SECRET; do \
			sed -i.bak "s/^$$k=$$/$$k=$$(openssl rand -hex 16)/" .env; done; rm -f .env.bak; fi
	@mkdir -p secrets && [ -f secrets/anthropic_api_key ] || { : > secrets/anthropic_api_key; }
	@chmod 644 secrets/anthropic_api_key  # a bind mount: the container's user (uid 10001) must read it
	@echo "✓ setup complete — sign in as alex or morgan, password: $$(grep ^DEMO_PASSWORD= .env | cut -d= -f2)"

build: ## Build module 12's images (they now check tokens)
	@$(DC) build

up: ## Module 12's core + ai, with Keycloak, sign-in and tokens
	@$(DC) up -d --wait
	@echo "✓ $(URL) (sign-in first) · Keycloak admin: http://auth.localhost:$(or $(PROXY_PORT),8080)/admin"

smoke: ## Sign in as alex in a script, like a browser, and open a customer page
	@python3 scripts/signin.py alex $$(grep ^DEMO_PASSWORD= .env | cut -d= -f2) $(URL)

token: ## Print a token for curl (the crm-cli client: reader role only)
	@curl -s -u crm-cli:$$(grep ^CLI_CLIENT_SECRET= .env | cut -d= -f2) -d grant_type=client_credentials \
		$(AUTH)/token | python3 -c "import json, sys; print(json.load(sys.stdin)['access_token'])"

ps: ## Containers, their state and health
	@$(DC) ps -a --format 'table {{.Service}}\t{{.State}}\t{{.Status}}'

logs: ## Follow the logs (S=crm-api for one service)
	@$(DC) logs -f --tail 20 $(S)

stats: ## Memory and CPU per container, right now
	@docker stats --no-stream --format 'table {{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' $$($(DC) ps -q)

down: ## Stop and remove the containers (the volumes stay)
	@$(DC) down

clean: ## Remove containers AND volumes, the venv and the outputs (keeps .env and secrets/)
	@$(DC) down -v
	@rm -rf .venv .pytest_cache .ruff_cache .coverage output

eval: ## The prompt-injection suite with the fake model, and its gate (what CI runs)
	@uv run crm-redteam

redteam: ## The suite with options (ARGS="--layers policy" or ARGS="--model claude")
	@uv run crm-redteam $(ARGS)

secrets-scan: ## gitleaks over the whole git history of the repo
	@docker run --rm -v $(REPO):/repo:ro $(GITLEAKS) git /repo --no-banner --no-color --redact

audit: ## Known vulnerabilities in the Python dependencies (module 11's lock file)
	@cd ../../11-microservices/lab && uv audit --preview-features audit-command

scan: ## Trivy: HIGH and CRITICAL vulnerabilities with a fix, per image (SEVERITY=CRITICAL like CI)
	@for i in $(IMAGES); do printf '%-12s ' $$i; \
		docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v trivy-cache:/root/.cache/trivy $(TRIVY) \
			image --quiet --scanners vuln --ignore-unfixed --severity $(SEVERITY) \
			--format template --template '{{range .}}{{range .Vulnerabilities}}{{.Severity}} {{end}}{{end}}' \
			crm-copilot/$$i:dev | tr ' ' '\n' | sort | uniq -c | tr '\n' ' '; echo; done

sbom: ## A CycloneDX SBOM of one image (I=crm-api) in output/
	@mkdir -p output
	@docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v trivy-cache:/root/.cache/trivy -v $(CURDIR)/output:/out \
		$(TRIVY) image --quiet --format cyclonedx --output /out/sbom-$(or $(I),crm-api).cdx.json crm-copilot/$(or $(I),crm-api):dev
	@python3 -c "import json; d = json.load(open('output/sbom-$(or $(I),crm-api).cdx.json')); print(len(d['components']), 'components → output/sbom-$(or $(I),crm-api).cdx.json')"

lint: ## Style and bug checks
	@uv run ruff check . && uv run ruff format --check .

format: ## Auto-fix style
	@uv run ruff check --fix . && uv run ruff format .

typecheck: ## Static types
	@uv run pyrefly check

test: ## Tests: the red-team suite, the defences, the stack's files, the pipeline (no Docker needed)
	@uv run pytest

check: lint typecheck test ## Everything CI runs
	@echo "✓ check complete"
