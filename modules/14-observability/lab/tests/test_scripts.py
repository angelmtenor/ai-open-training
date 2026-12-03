import json
import random

import drift
import traffic


def test_traffic_asks_the_knowledge_base_on_every_tenth_page(monkeypatch):
    monkeypatch.setattr(traffic, "api", lambda path: [{"customer_id": f"C{i:04d}"} for i in range(1, 21)])
    urls = traffic.page_urls(20)
    assert len(urls) == 20
    assert urls[0].startswith("http://localhost:8080/customers/C0001?question=")
    assert urls[1] == "http://localhost:8080/customers/C0002"
    assert sum("question=" in u for u in urls) == 2


def test_unusual_customers_are_far_from_normal():
    rng = random.Random(1)
    customers = [drift.unusual(i, rng) for i in range(50)]
    assert all(c["active_ratio_3m"] < 0.05 and c["tickets_3m"] >= 20 for c in customers)
    assert json.dumps(customers[0])  # plain JSON for POST /predict
