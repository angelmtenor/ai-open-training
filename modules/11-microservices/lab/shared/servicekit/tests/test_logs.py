"""The request-id middleware and the JSON log lines."""

import json
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient
from servicekit import REQUEST_ID, RequestIdMiddleware, setup_logging
from servicekit.logs import JsonFormatter, RequestIdFilter


def app(access_log=True) -> TestClient:
    api = FastAPI()
    api.add_middleware(RequestIdMiddleware, access_log=access_log)

    @api.get("/id")
    def seen():  # the id the endpoint sees, from the context variable
        return {"id": REQUEST_ID.get()}

    return TestClient(api)


def test_new_id_when_none_sent():
    r = app().get("/id")
    assert len(r.headers["x-request-id"]) == 12
    assert r.json()["id"] == r.headers["x-request-id"]


def test_callers_id_is_kept():
    r = app().get("/id", headers={"X-Request-ID": "demo-42"})
    assert r.headers["x-request-id"] == "demo-42"
    assert r.json()["id"] == "demo-42"


def test_unsafe_id_is_replaced():
    r = app().get("/id", headers={"X-Request-ID": "bad id\nINFO fake line"})
    assert r.headers["x-request-id"] != "bad id\nINFO fake line"
    assert len(r.headers["x-request-id"]) == 12


def test_access_line(caplog):
    with caplog.at_level(logging.INFO, logger="servicekit.access"):
        app().get("/id", headers={"X-Request-ID": "abc"})
        app(access_log=False).get("/id")
    lines = [r for r in caplog.records if r.name == "servicekit.access"]
    assert len(lines) == 1
    assert lines[0].fields["status"] == 200
    assert lines[0].fields["path"] == "/id"


def test_json_line_has_service_and_request_id():
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "hello %s", ("you",), None)
    record.fields = {"ms": 1.5}
    token = REQUEST_ID.set("req-9")
    try:
        RequestIdFilter("prediction").filter(record)
    finally:
        REQUEST_ID.reset(token)
    line = json.loads(JsonFormatter().format(record))
    assert line["service"] == "prediction"
    assert line["request_id"] == "req-9"
    assert line["msg"] == "hello you"
    assert line["ms"] == 1.5


def test_setup_logging_text_and_json():
    root = logging.getLogger()
    saved = root.handlers[:], root.level
    try:
        setup_logging("rag", "DEBUG", "text")
        assert root.level == logging.DEBUG
        setup_logging("rag", "INFO", "json")
        assert isinstance(root.handlers[0].formatter, JsonFormatter)
        assert logging.getLogger("httpx").level == logging.WARNING
    finally:
        root.handlers[:], _ = saved
        root.setLevel(saved[1])


def test_trace_id_in_the_line_when_a_trace_is_active():
    from opentelemetry.sdk.trace import TracerProvider

    record = logging.LogRecord("x", logging.INFO, __file__, 1, "inside a span", (), None)
    assert "trace_id" not in json.loads(JsonFormatter().format(record))  # no trace, no field
    with TracerProvider().get_tracer("test").start_as_current_span("request") as span:
        line = json.loads(JsonFormatter().format(record))
    assert line["trace_id"] == format(span.get_span_context().trace_id, "032x")


def test_setup_logging_keeps_the_opentelemetry_handler():
    from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler

    root = logging.getLogger()
    saved = root.handlers[:], root.level
    otel = LoggingHandler(logger_provider=LoggerProvider())
    try:
        root.handlers[:] = [logging.StreamHandler(), otel]  # what opentelemetry-instrument leaves
        setup_logging("rag")
        assert root.handlers[1] is otel
        assert any(isinstance(f, RequestIdFilter) for f in otel.filters)
        assert len(root.handlers) == 2
    finally:
        root.handlers[:], _ = saved
        root.setLevel(saved[1])
