"""Call another service carefully: a timeout, a few retries, a circuit breaker and the request id.

Every network call can be slow or fail. The caller decides, per dependency, how long it waits
(module 09's `timeout`) and what it does instead (the `fallback`). This client handles the first
part and raises `CallFailed` when it gives up, so the caller can do the second.

Which failures are retried?

| Failure                       | Retried?            | Why |
|-------------------------------|---------------------|-----|
| Connection refused            | always              | the request never reached the service |
| Timeout                       | only if idempotent  | the service may have done the work already |
| 502 / 503 / 504               | only if idempotent  | same |
| Any other 4xx / 5xx           | never               | asking again gets the same answer |
"""

from __future__ import annotations

import logging
import random
import threading
import time
from collections.abc import Callable
from typing import Any

import httpx

from servicekit.logs import REQUEST_ID

logger = logging.getLogger(__name__)
RETRYABLE_STATUS = {502, 503, 504}


class CallFailed(Exception):
    """The call gave up. `reason` is short and safe to show or log."""

    def __init__(self, service: str, reason: str, status: int | None = None) -> None:
        """Say which service failed and why."""
        super().__init__(f"{service}: {reason}")
        self.service, self.reason, self.status = service, reason, status


class CircuitBreaker:
    """Stop calling a service that keeps failing, and try again after a pause.

    closed (normal) --`threshold` failures in a row--> open (fail at once, no network call)
    open --after `cooldown` seconds--> half-open (let one call through: success closes, failure reopens)

    Why: when a dependency hangs, every request would wait for the full timeout. Open, the caller
    gets its fallback in microseconds, and the struggling service gets room to recover.
    """

    def __init__(self, threshold: int = 3, cooldown: float = 15.0, clock: Callable[[], float] = time.monotonic) -> None:
        """Open after `threshold` failures in a row; stay open for `cooldown` seconds."""
        self.threshold, self.cooldown, self.clock = threshold, cooldown, clock
        self.failures = 0
        self.opened_at: float | None = None
        self._lock = threading.Lock()  # requests run in a thread pool: update the counters atomically

    @property
    def state(self) -> str:
        """closed, open or half-open."""
        if self.opened_at is None:
            return "closed"
        return "half-open" if self.clock() - self.opened_at >= self.cooldown else "open"

    def allow(self) -> bool:
        """May a call go out now?"""
        return self.state != "open"

    def record(self, ok: bool) -> None:
        """Count a success (resets everything) or a failure (may open the circuit)."""
        with self._lock:
            if ok:
                self.failures, self.opened_at = 0, None
                return
            self.failures += 1
            if self.failures >= self.threshold:
                self.opened_at = self.clock()  # open, or reopen after a failed half-open trial


class ServiceClient:
    """One dependency: its base URL, how long to wait, how often to retry.

    Create one per dependency and reuse it: it keeps connections open between calls (no new TCP
    handshake for every request).
    """

    def __init__(
        self,
        service: str,
        base_url: str,
        timeout: float,
        retries: int = 1,
        backoff: float = 0.2,
        caller: str = "",
        breaker: CircuitBreaker | None = None,
        transport: httpx.BaseTransport | None = None,
        auth: Callable[[], str | None] | None = None,
    ) -> None:
        """`caller` goes out as `X-Client-ID`, so the other side knows who is asking.

        `auth` returns the bearer token to send, if any (module 15): `servicekit.auth.forward_token`
        passes the user's token on, a `servicekit.auth.ClientCredentials` gets the service's own.
        """
        self.service, self.retries, self.backoff, self.auth = service, retries, backoff, auth
        self.breaker = breaker or CircuitBreaker()
        headers = {"X-Client-ID": caller} if caller else {}
        self.http = httpx.Client(base_url=base_url, timeout=timeout, headers=headers, transport=transport)

    def post(self, path: str, body: dict[str, Any], *, idempotent: bool = True) -> Any:  # noqa: ANN401 - JSON
        """POST JSON, return the JSON answer, or raise CallFailed."""
        return self.request("POST", path, json=body, idempotent=idempotent)

    def get(self, path: str) -> Any:  # noqa: ANN401 - JSON
        """GET (always idempotent), return the JSON answer, or raise CallFailed."""
        return self.request("GET", path)

    def request(self, method: str, path: str, *, idempotent: bool = True, **kwargs: Any) -> Any:  # noqa: ANN401
        """Send with retries and the breaker. Every attempt carries the current request id."""
        if not self.breaker.allow():
            raise CallFailed(self.service, "circuit open (too many recent failures)")
        attempts = 1 + self.retries
        response, reason = None, "not sent"
        for attempt in range(1, attempts + 1):
            response, reason, retry = self._attempt(method, path, idempotent, kwargs)
            if response is not None and response.is_success:
                self.breaker.record(ok=True)
                return response.json()
            if not retry or attempt == attempts:
                break
            pause = self.backoff * 2 ** (attempt - 1) * random.uniform(0.5, 1.0)  # noqa: S311 - jitter, not crypto
            logger.warning(
                "%s %s %s: attempt %d/%d failed (%s), retrying in %.2f s",
                *(self.service, method, path, attempt, attempts, reason, pause),
            )
            time.sleep(pause)
        status = response.status_code if response is not None else None
        # A 4xx means "you asked wrong", not "I am broken": it does not count against the breaker.
        self.breaker.record(ok=status is not None and 400 <= status < 500)
        logger.warning("%s %s %s: gave up (%s)", self.service, method, path, reason)
        raise CallFailed(self.service, reason, status)

    def _attempt(
        self, method: str, path: str, idempotent: bool, kwargs: dict[str, Any]
    ) -> tuple[httpx.Response | None, str, bool]:
        """One try. Returns (the response if any, the failure reason, may we retry?)."""
        try:
            request_id = REQUEST_ID.get()
            # Outside a request (a job, an MCP tool call) there is no id: let the other side make one.
            headers = {"X-Request-ID": request_id} if request_id != "-" else {}
            token = self.auth() if self.auth else None
            if token:
                headers["Authorization"] = f"Bearer {token}"
            response = self.http.request(method, path, headers=headers, **kwargs)
        except httpx.ConnectError:
            return None, "connection refused", True
        except httpx.TimeoutException:
            return None, f"no answer within {self.http.timeout.read} s", idempotent
        except httpx.HTTPError as err:
            return None, type(err).__name__, idempotent
        retry = idempotent and response.status_code in RETRYABLE_STATUS
        return response, f"HTTP {response.status_code}", retry

    def close(self) -> None:
        """Close the pooled connections (at shutdown)."""
        self.http.close()
