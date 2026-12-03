"""A seeded database, and fake prediction / llm-gateway services on an in-memory network."""

import json
from pathlib import Path

import httpx
import pytest
from crm_api.seed import seed
from servicekit import ServiceClient

SCENARIO = Path(__file__).resolve().parents[6] / "scenarios" / "acme_crm"

PREDICTION = {
    "customer_id": "C0754",
    "churn_probability": 0.83,
    "level": "high",
    "threshold": 0.41,
    "reasons": [{"feature": "active_ratio_3m", "value": 0.333, "impact": 0.92}],
    "model_version": "abc123def456",
}


class FakeService:
    """Answers every request with `answer` (a JSON body, a status code or an exception); records requests."""

    def __init__(self, answer):
        self.answer, self.requests = answer, []

    def __call__(self, request):
        self.requests.append(request)
        if isinstance(self.answer, Exception):
            raise self.answer
        if isinstance(self.answer, int):
            return httpx.Response(self.answer, json={"detail": "nope"})
        return httpx.Response(200, json=self.answer)

    def client(self, name, **kw):
        return ServiceClient(name, f"http://{name}", 1, backoff=0, transport=httpx.MockTransport(self), **kw)

    def sent(self, n=0):
        return json.loads(self.requests[n].content)


def llm_reply(text):
    return {"content": [{"type": "text", "text": text}], "usage": {"input_tokens": 10, "output_tokens": 5}}


@pytest.fixture(scope="session")
def seeded_db(tmp_path_factory):
    db = tmp_path_factory.mktemp("crm") / "crm.db"
    seed(SCENARIO, db)
    return db
