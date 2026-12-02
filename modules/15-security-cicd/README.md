# 15 — Security, reliability and CI/CD

> 📝 **Outline.** This module's objectives, lab plan and checklist are final. The full
> walkthrough and reference code are in progress.

> **Goal:** make CRM Copilot secure and reliable by default, and ship every change through an automated pipeline.
>
> **Level 3 (Production) · Rung 3 (Docker Compose) · ~4 h · Skills Map 2.4, 2.5, 3.3**

## Why this matters

AI systems handle customer data, call paid APIs and can take actions. One leaked key, one unauthenticated endpoint or one untested change can be very expensive. Security and reliability are cheapest when they are automated and run on every commit.

## Concepts

- Authentication and authorisation: tokens (OIDC/JWT) with an identity provider (Keycloak), and per-service checks
- Secrets: `.env` locally, secret stores in deployment, never in images or git
- Supply chain: lockfiles, `uv audit`, Dependabot, image scanning (Trivy), SBOMs
- LLM-specific risks: prompt injection, data exfiltration through tools, excessive agency (OWASP LLM Top 10)
- Testing strategy: unit, contract, integration, end-to-end, evals
- CI/CD with GitHub Actions: lint → test → eval → build → scan → publish
- Reliability: timeouts, retries, graceful degradation, backups

## Lab plan

1. Add Keycloak to the stack; protect crm-api and the UI with sign-in
2. Move secrets out of compose files; scan the repo with gitleaks
3. A GitHub Actions pipeline: `make check`, `make eval`, build images, Trivy scan, publish to GHCR
4. Red-team the agent with a prompt injection hidden in a customer note, then add a defence
5. Branch protection: no merge unless the pipeline is green

## Challenges

1. Role-based access: an analyst can read, a manager can update
2. Nightly backup and a tested restore
3. Fail the pipeline on any HIGH image vulnerability

## Done when…

- [ ] Every endpoint requires a valid token
- [ ] A pull request runs tests, evals and scans automatically
- [ ] The prompt-injection test is part of the eval suite

## Going further

- [OWASP Top 10 for LLM Applications](https://genai.owasp.org/)
- [GitHub Actions](https://docs.github.com/actions)
- [Trivy](https://trivy.dev/)
