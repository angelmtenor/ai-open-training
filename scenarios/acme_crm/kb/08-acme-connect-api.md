# Acme Connect: API and integrations

Acme Connect provides a REST API, webhooks and ready-made integrations (calendar, chat, storage,
identity providers and the main CRM and ticketing tools).

## Rate limits

| Plan | Requests per minute | Webhooks |
|---|---|---|
| Starter (with add-on) | 120 | 5 endpoints |
| Business | 600 | 25 endpoints |
| Enterprise | 3,000 (can be raised on request) | unlimited |

Requests over the limit receive HTTP **429** with a `Retry-After` header. Clients should retry with
exponential back-off.

## Authentication

API tokens are created by workspace admins and can be scoped read-only or read-write. Tokens never
expire automatically but can be revoked at any time; Acme recommends rotating them every 90 days.
