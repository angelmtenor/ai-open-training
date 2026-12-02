"""One JSON line per request: method, path, status, duration and a request id.

Built on module 01's JsonFormatter. The request id comes from the X-Request-ID header when a caller
sends one, so one id follows a request across services (module 11), or a new one is made.
"""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from collections.abc import Awaitable, Callable

from acme_crm.logging import TEXT_FORMAT, JsonFormatter
from fastapi import Request, Response

logger = logging.getLogger("crm_api.access")


class FieldsJsonFormatter(JsonFormatter):
    """Module 01's JSON lines, plus the `fields` a log call passes in `extra`."""

    def format(self, record: logging.LogRecord) -> str:
        """Serialise the record with its extra fields."""
        payload = json.loads(super().format(record))
        payload.update(getattr(record, "fields", {}))
        return json.dumps(payload, ensure_ascii=False)


def setup_logging(level: str, fmt: str) -> None:
    """Configure the root logger once, at startup."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(FieldsJsonFormatter() if fmt == "json" else logging.Formatter(TEXT_FORMAT))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)


async def log_requests(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    """HTTP middleware: time the request, tag it with an id, log one line."""
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    fields = {
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "ms": round((time.perf_counter() - start) * 1000, 1),
    }
    logger.info("%s %s %s", request.method, request.url.path, response.status_code, extra={"fields": fields})
    return response
