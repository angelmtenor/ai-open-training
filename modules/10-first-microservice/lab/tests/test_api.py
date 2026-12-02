"""Every endpoint: the happy path, a missing customer and invalid input."""

from fastapi.testclient import TestClient

from crm_api.app import create_app
from crm_api.config import Settings


def test_liveness(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_readiness_when_seeded(client):
    body = client.get("/readyz").json()
    assert body["status"] == "ready"
    assert body["customers"] == 789


def test_not_ready_without_data(tmp_path):
    empty = TestClient(create_app(Settings(db_path=tmp_path / "missing.db")))
    r = empty.get("/readyz")
    assert r.status_code == 503
    assert "seed" in r.json()["reason"]
    assert empty.get("/healthz").status_code == 200  # alive, just not ready


def test_list_customers(client):
    r = client.get("/customers", params={"limit": 5})
    assert r.status_code == 200
    rows = r.json()
    assert len(rows) == 5
    assert rows == sorted(rows, key=lambda c: c["customer_id"])
    assert set(rows[0]) == {"customer_id", "name", "plan", "seats", "mrr_eur", "account_manager"}


def test_limit_is_validated(client):
    assert client.get("/customers", params={"limit": 0}).status_code == 422
    assert client.get("/customers", params={"limit": 501}).status_code == 422


def test_get_customer(client):
    c = client.get("/customers/C0754").json()
    assert c["name"] == "Novabase Analytics"
    assert c["as_of"] == "2026-06-30"
    assert "churned_next_6m" not in c  # the label never leaves the lab


def test_unknown_customer_is_404(client):
    r = client.get("/customers/C9999")
    assert r.status_code == 404
    assert r.json() == {"detail": "customer C9999 not found"}


def test_malformed_id_is_422(client):
    r = client.get("/customers/novabase")
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["path", "customer_id"]


def test_health_score(client):
    h = client.get("/customers/C0754/health").json()
    assert h["method"] == "rules"
    assert 0 <= h["score"] <= 100
    assert h["risk"] in {"high", "medium", "low"}
    assert set(h["inputs"]) == {"monthly_active_ratio", "support_tickets_90d", "days_since_last_contact", "nps"}
    assert client.get("/customers/C9999/health").status_code == 404


def test_create_and_list_tasks(client):
    new = {"customer_id": "C0754", "title": "Call to discuss the renewal", "due_date": "2026-07-15"}
    r = client.post("/tasks", json=new)
    assert r.status_code == 201
    task = r.json()
    assert task["id"] >= 1
    assert task["due_date"] == "2026-07-15"
    listed = client.get("/tasks", params={"customer_id": "C0754"}).json()
    assert task in listed


def test_task_validation(client):
    bad_date = {"customer_id": "C0754", "title": "Call them", "due_date": "next friday"}
    assert client.post("/tasks", json=bad_date).status_code == 422
    short_title = {"customer_id": "C0754", "title": "x", "due_date": "2026-07-15"}
    assert client.post("/tasks", json=short_title).status_code == 422
    unknown = {"customer_id": "C9999", "title": "Call them", "due_date": "2026-07-15"}
    assert client.post("/tasks", json=unknown).status_code == 404
    assert client.get("/tasks").status_code == 422  # customer_id is required


def test_request_id_is_echoed(client):
    assert client.get("/healthz", headers={"X-Request-ID": "abc123"}).headers["x-request-id"] == "abc123"
    assert len(client.get("/healthz").headers["x-request-id"]) == 12
