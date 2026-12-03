"""One request id across every service, and in every log line.

The first service a request reaches takes the caller's `X-Request-ID` header, or makes a new id.
It keeps the id in a context variable, so that:

- every log line written while serving that request carries it (`RequestIdFilter`), and
- every call to another service sends it on (`servicekit.http.ServiceClient`).

Then `grep <id> output/logs/*.log` shows one request's whole path through the system.

Module 14 adds OpenTelemetry: when a trace is active, each line also carries its `trace_id`, the
link from a log line to the request's trace in Grafana.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

from opentelemetry import trace
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID: ContextVar[str] = ContextVar("request_id", default="-")
# Ids come from outside: accept only short, plain ones, so nobody can inject text into our logs.
VALID_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
TEXT_FORMAT = "%(asctime)s %(levelname)-7s %(service)s [%(request_id)s] %(name)s: %(message)s"

access = logging.getLogger("servicekit.access")


class RequestIdFilter(logging.Filter):
    """Add the service name and the current request id to every log record."""

    def __init__(self, service: str) -> None:
        """Remember which service this process is."""
        super().__init__()
        self.service = service

    def filter(self, record: logging.LogRecord) -> bool:
        """Tag the record; never drop it."""
        record.service = self.service
        record.request_id = REQUEST_ID.get()
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line: easy to grep today, easy to ship to a log store in module 14."""

    def format(self, record: logging.LogRecord) -> str:
        """Serialise the record, its tags and the `fields` a log call passes in `extra`."""
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "service": getattr(record, "service", "-"),
            "request_id": getattr(record, "request_id", "-"),
            "logger": record.name,
            "msg": record.getMessage(),
        }
        span = trace.get_current_span().get_span_context()
        if span.is_valid:  # only when the service runs with OpenTelemetry (module 14)
            payload["trace_id"] = format(span.trace_id, "032x")
        payload.update(getattr(record, "fields", {}))
        if record.exc_info:
            payload["error"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def setup_logging(service: str, level: str = "INFO", fmt: str = "json") -> None:
    """Configure the root logger once, at startup."""
    handler = logging.StreamHandler(sys.stderr)
    handler.addFilter(RequestIdFilter(service))
    handler.setFormatter(JsonFormatter() if fmt == "json" else logging.Formatter(TEXT_FORMAT))
    root = logging.getLogger()
    # Keep OpenTelemetry's handler if `opentelemetry-instrument` installed one: it ships the same
    # records to the log store (module 14). It gets the same tags as ours.
    otel = [h for h in root.handlers if type(h).__module__.startswith("opentelemetry")]
    for h in otel:
        h.addFilter(RequestIdFilter(service))
    root.handlers[:] = [handler, *otel]
    root.setLevel(level)
    for noisy in ("httpx", "httpcore"):  # they log every request at INFO; we log our own calls
        logging.getLogger(noisy).setLevel(logging.WARNING)


class RequestIdMiddleware:
    """ASGI middleware: give the request an id, expose it to logs and calls, echo it, log one line.

    It rewrites the incoming `X-Request-ID` header too, so any code further in (like module 10's
    own logging middleware in crm-api) sees the same id.
    """

    def __init__(self, app: ASGIApp, access_log: bool = True) -> None:
        """Wrap `app`. Turn `access_log` off when the app already logs each request itself."""
        self.app = app
        self.access_log = access_log

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Handle one HTTP request (other ASGI events pass straight through)."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        sent = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        request_id = sent if VALID_ID.match(sent) else uuid.uuid4().hex[:12]
        headers = [(k, v) for k, v in scope["headers"] if k != b"x-request-id"]
        scope = {**scope, "headers": [*headers, (b"x-request-id", request_id.encode())]}
        token = REQUEST_ID.set(request_id)
        start, status = time.perf_counter(), 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            if self.access_log:
                fields = {
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status,
                    "ms": round((time.perf_counter() - start) * 1000, 1),
                }
                access.info("%s %s %s", scope["method"], scope["path"], status, extra={"fields": fields})
            REQUEST_ID.reset(token)
