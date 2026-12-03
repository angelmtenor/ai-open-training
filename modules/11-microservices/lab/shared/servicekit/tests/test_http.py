"""The client's retry rules, the circuit breaker and request-id propagation, on a fake network."""

import httpx
import pytest
from servicekit import REQUEST_ID, CallFailed, CircuitBreaker, ServiceClient


def client(handler, **kwargs) -> ServiceClient:
    kwargs.setdefault("backoff", 0)
    return ServiceClient("dep", "http://dep", timeout=1, transport=httpx.MockTransport(handler), **kwargs)


class Counter:
    """A fake service that answers from a script, one answer per call, and remembers the requests."""

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(answer, json={"ok": answer < 400})


def test_success_returns_json():
    fake = Counter(200)
    assert client(fake).post("/x", {"a": 1}) == {"ok": True}
    assert len(fake.requests) == 1


def test_connection_refused_is_retried_even_when_not_idempotent():
    fake = Counter(httpx.ConnectError("refused"), 200)
    assert client(fake, retries=1).post("/x", {}, idempotent=False) == {"ok": True}
    assert len(fake.requests) == 2


def test_gives_up_after_the_retries():
    fake = Counter(httpx.ConnectError("refused"))
    with pytest.raises(CallFailed) as err:
        client(fake, retries=2).post("/x", {})
    assert len(fake.requests) == 3
    assert err.value.reason == "connection refused"
    assert err.value.service == "dep"


def test_503_retried_only_when_idempotent():
    fake = Counter(503, 200)
    assert client(fake).post("/x", {}) == {"ok": True}
    fake = Counter(503, 200)
    with pytest.raises(CallFailed) as err:
        client(fake).post("/x", {}, idempotent=False)
    assert err.value.status == 503
    assert len(fake.requests) == 1


def test_timeout_retried_only_when_idempotent():
    fake = Counter(httpx.ReadTimeout("slow"), 200)
    assert client(fake).get("/x") == {"ok": True}
    fake = Counter(httpx.ReadTimeout("slow"))
    with pytest.raises(CallFailed, match="no answer within 1"):
        client(fake).post("/x", {}, idempotent=False)
    assert len(fake.requests) == 1


def test_other_transport_errors():
    fake = Counter(httpx.RemoteProtocolError("bye"))
    with pytest.raises(CallFailed, match="RemoteProtocolError"):
        client(fake, retries=0).get("/x")


def test_client_errors_are_not_retried_and_do_not_open_the_breaker():
    fake = Counter(422)
    breaker = CircuitBreaker(threshold=1)
    c = client(fake, retries=3, breaker=breaker)
    with pytest.raises(CallFailed) as err:
        c.post("/x", {})
    assert err.value.status == 422
    assert len(fake.requests) == 1
    assert breaker.state == "closed"


def test_breaker_opens_then_half_opens():
    now = [0.0]
    breaker = CircuitBreaker(threshold=2, cooldown=10, clock=lambda: now[0])
    fake = Counter(httpx.ConnectError("refused"))
    c = client(fake, retries=0, breaker=breaker)
    for _ in range(2):
        with pytest.raises(CallFailed):
            c.get("/x")
    assert breaker.state == "open"
    with pytest.raises(CallFailed, match="circuit open"):
        c.get("/x")
    assert len(fake.requests) == 2  # the third call never reached the network
    now[0] = 11
    assert breaker.state == "half-open"
    fake.answers = [200]
    assert c.get("/x") == {"ok": True}
    assert breaker.state == "closed"


def test_failed_half_open_trial_reopens():
    now = [0.0]
    breaker = CircuitBreaker(threshold=1, cooldown=5, clock=lambda: now[0])
    breaker.record(ok=False)
    now[0] = 6
    assert breaker.allow()
    breaker.record(ok=False)
    assert breaker.state == "open"


def test_request_id_and_caller_are_sent():
    fake = Counter(200)
    token = REQUEST_ID.set("req-1")
    try:
        client(fake, caller="crm-api").get("/x")
    finally:
        REQUEST_ID.reset(token)
    assert fake.requests[0].headers["x-request-id"] == "req-1"
    assert fake.requests[0].headers["x-client-id"] == "crm-api"


def test_no_request_id_outside_a_request():
    fake = Counter(200)
    client(fake).get("/x")
    assert "x-request-id" not in fake.requests[0].headers
