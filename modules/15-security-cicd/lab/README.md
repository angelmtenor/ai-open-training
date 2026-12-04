# CRM Copilot, secured (module 15 lab)

Module 12's stack with sign-in (Keycloak + oauth2-proxy), token checks in crm-api and web, the LLM
key as a secret file, a prompt-injection red team for module 07's agent, and the scans the
pipeline runs. See the [module README](../README.md).

```bash
make setup && make build
make up              # module 12's core + ai, secured; open http://localhost:8080 and sign in
make smoke           # sign in as alex from a script and open a customer page
TOKEN=$(make -s token)   # a token for curl (crm-cli, reader role)
make eval            # the red-team suite and its gate (what CI runs; no key, no Docker)
make secrets-scan    # gitleaks over the git history
make audit           # uv audit: known vulnerabilities in the Python dependencies
make scan            # Trivy: HIGH/CRITICAL vulnerabilities with a fix, per image
make check           # tests (no Docker needed)
```

| File | What |
|---|---|
| `compose.yaml` | Includes module 12's stack with the override; adds `keycloak` and `signin` (oauth2-proxy) |
| `compose.security.yaml` | Token settings for crm-api, web and crm-mcp; the LLM key as a secret; this lab's Caddyfile |
| `Caddyfile` | The edge: `auth.localhost` → Keycloak, everything else → sign-in → web |
| `keycloak/acme-realm.json` | The realm: roles, users (alex, morgan), clients (crm-web, crm-mcp, crm-cli) |
| `.env.example` | The secrets `make setup` fills with random values (`.env` is git-ignored) |
| `src/crm_redteam/` | The gullible fake model, the defences, the suite and its CLI |
| `golden/redteam.yaml` | The attacks and the benign tasks |
| `scripts/signin.py` | Sign in like a browser (`make smoke`) |

The token checks live with the services, in module 11: `servicekit/auth.py`. The pipeline is
`.github/workflows/crm-copilot.yml` at the repo root.
