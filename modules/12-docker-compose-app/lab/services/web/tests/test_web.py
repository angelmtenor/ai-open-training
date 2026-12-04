"""The pages, with fake crm-api and rag services: happy path, degraded insight, and fallbacks."""

import json

import httpx
from fastapi.testclient import TestClient
from servicekit import ServiceClient

from crm_web import cli
from crm_web.app import create_app
from crm_web.config import Settings

CUSTOMERS = [
    {
        "customer_id": "C0754",
        "name": "Novabase Analytics",
        "plan": "business",
        "seats": 22,
        "mrr_eur": 606.0,
        "account_manager": "Dana Ortiz",
    },
    {
        "customer_id": "C0001",
        "name": "Brightforge Motors",
        "plan": "enterprise",
        "seats": 300,
        "mrr_eur": 9000.0,
        "account_manager": "Sam Lee",
    },
]
INSIGHT = {
    "customer_id": "C0754",
    "name": "Novabase Analytics",
    "as_of": "2026-06-30",
    "risk": {
        "level": "high",
        "method": "model",
        "churn_probability": 0.8,
        "health_score": None,
        "reasons": ["active_ratio_3m = 0.333 (raises the risk, SHAP +1.77)"],
    },
    "summary": "Usage fell by half.",
    "degraded": [],
}


class Fake:
    """Answers by path. A value can be JSON, an int status, or an exception. Records requests."""

    def __init__(self, routes):
        self.routes, self.requests = routes, []

    def __call__(self, request):
        self.requests.append(request)
        key = f"{request.method} {request.url.path}"
        answer = self.routes.get(key, 404)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, int):
            return httpx.Response(answer, json={"detail": "nope"})
        return httpx.Response(200, json=answer)

    def client(self, name):
        return ServiceClient(name, f"http://{name}", 1, retries=0, backoff=0, transport=httpx.MockTransport(self))


def web(crm, rag):
    return TestClient(create_app(Settings(), crm.client("crm-api"), rag.client("rag")))


def crm_ok(**extra):
    return Fake({"GET /customers": CUSTOMERS, "GET /customers/C0754/insight": INSIGHT, "GET /tasks": [], **extra})


def test_customer_list_and_search():
    with web(crm_ok(), Fake({})) as c:
        page = c.get("/").text
        assert "Novabase Analytics" in page and "Brightforge Motors" in page
        filtered = c.get("/", params={"q": "nova"}).text
    assert "Novabase Analytics" in filtered
    assert "Brightforge" not in filtered


def test_customer_page():
    with web(crm_ok(), Fake({})) as c:
        r = c.get("/customers/C0754")
    assert r.status_code == 200
    assert "80% chance of leaving" in r.text
    assert "Usage fell by half." in r.text
    assert "Ask the knowledge base" in r.text


def test_degraded_insight_is_shown():
    degraded = {
        **INSIGHT,
        "summary": None,
        "degraded": ["prediction: connection refused — used the rule-based health score"],
        "risk": {
            **INSIGHT["risk"],
            "method": "rules",
            "health_score": 50,
            "churn_probability": None,
            "level": "medium",
        },
    }
    with web(crm_ok(**{"GET /customers/C0754/insight": degraded}), Fake({})) as c:
        page = c.get("/customers/C0754").text
    assert "Degraded" in page and "Health score 50/100" in page
    assert "the LLM is unavailable" in page


def test_knowledge_base_answer_and_fallback():
    answer = {
        "answer": "Within 30 days [1].",
        "sources": [{"rank": 1, "source": "kb/03.md", "section": "Refunds"}],
        "degraded": None,
    }
    with web(crm_ok(), Fake({"POST /ask": answer})) as c:
        page = c.get("/customers/C0754", params={"question": "refund?"}).text
    assert "Within 30 days [1]." in page and "kb/03.md" in page
    rag_down = Fake({"POST /ask": httpx.ConnectError("refused")})
    with web(crm_ok(), rag_down) as c:
        page = c.get("/customers/C0754", params={"question": "refund?"}).text
        assert "Ask the knowledge base" not in page  # module 09: hide the box
        for q in ("again?", "and again?"):  # the test client's breaker opens after 3 failures
            c.get("/customers/C0754", params={"question": q})
        assert "Ask the knowledge base" not in c.get("/customers/C0754").text  # breaker open: still hidden


def test_add_task_posts_then_redirects():
    crm = crm_ok(**{"POST /tasks": {"id": 7}})
    with web(crm, Fake({})) as c:
        r = c.post(
            "/customers/C0754/tasks", data={"title": "Call them", "due_date": "2026-07-15"}, follow_redirects=False
        )
    assert r.status_code == 303
    assert r.headers["location"] == "/customers/C0754"
    sent = json.loads(next(q for q in crm.requests if q.method == "POST").content)
    assert sent == {"customer_id": "C0754", "title": "Call them", "due_date": "2026-07-15"}


def test_errors():
    with web(Fake({"GET /customers": httpx.ConnectError("refused")}), Fake({})) as c:
        r = c.get("/")
        assert r.status_code == 503 and "Temporarily unavailable" in r.text
        assert c.get("/customers/C9999").status_code == 404
        assert c.get("/customers/novabase").status_code == 422
        assert c.post("/customers/C0754/tasks", data={"title": "Call"}).status_code == 404
        assert c.get("/healthz").json() == {"status": "ok"}


def test_cli(monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "setup_logging", lambda *a: None)
    monkeypatch.setattr("uvicorn.run", lambda app, **kw: calls.append(kw))
    assert cli.main(["serve"]) == 0
    assert calls[0]["port"] == 8104


def test_with_sign_in_on_no_page_without_a_token():
    # Module 15: oauth2-proxy sits in front and passes the user's token. Without it: 401.
    settings = Settings(auth_issuer="http://kc/realms/acme", auth_jwks_url="http://kc/certs")
    crm = crm_ok()
    with TestClient(create_app(settings, crm.client("crm-api"), Fake({}).client("rag"))) as c:
        assert c.get("/healthz").status_code == 200
        assert c.get("/").status_code == 401
        assert c.get("/customers/C0754").status_code == 401
