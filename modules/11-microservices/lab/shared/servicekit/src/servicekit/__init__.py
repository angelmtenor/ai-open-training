"""servicekit — the few things every CRM Copilot service does the same way (module 11).

- `logs`: one JSON line per event, tagged with the service name and the request id.
- `http`: calls to another service with a timeout, retries, a circuit breaker and the request id.
- `auth`: bearer tokens from an identity provider, checked and passed on (module 15; off by default).

Small on purpose. Shared code couples services: share plumbing, never business models.
"""

from servicekit.auth import ACCESS_TOKEN, ClientCredentials, InvalidToken, TokenAuthMiddleware, TokenVerifier
from servicekit.http import CallFailed, CircuitBreaker, ServiceClient
from servicekit.logs import REQUEST_ID, RequestIdMiddleware, setup_logging

__all__ = [
    "ACCESS_TOKEN",
    "REQUEST_ID",
    "CallFailed",
    "CircuitBreaker",
    "ClientCredentials",
    "InvalidToken",
    "RequestIdMiddleware",
    "ServiceClient",
    "TokenAuthMiddleware",
    "TokenVerifier",
    "setup_logging",
]
