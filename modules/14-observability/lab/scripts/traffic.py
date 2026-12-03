"""Browse the CRM Copilot like a user: open customer pages, ask the knowledge base now and then.

Every page view is one trace across web, crm-api, prediction and llm-gateway (and rag for a
question). Standard library only: `python3 scripts/traffic.py [pages]`.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

PORT = os.environ.get("PROXY_PORT", "8080")
WEB = f"http://localhost:{PORT}"
QUESTIONS = ["What can we offer at renewal?", "How do refunds work?", "What does the SLA cover?"]


def get(url: str) -> int:
    """GET a page; return the status code (errors are traffic too)."""
    try:
        with urllib.request.urlopen(url, timeout=60) as r:  # noqa: S310 - our own stack, http on localhost
            r.read()
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def api(path: str) -> list[dict]:
    """GET from crm-api through the proxy. Python does not resolve *.localhost: send the Host header."""
    req = urllib.request.Request(WEB + path, headers={"Host": "api.localhost"})  # noqa: S310
    with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310
        return json.load(r)


def page_urls(pages: int) -> list[str]:
    """Customer pages to open; every 10th one also asks the knowledge base."""
    ids = [c["customer_id"] for c in api(f"/customers?limit={pages}")]
    urls = []
    for i, cid in enumerate(ids):
        url = f"{WEB}/customers/{cid}"
        if i % 10 == 0:
            url += "?" + urllib.parse.urlencode({"question": QUESTIONS[i // 10 % len(QUESTIONS)]})
        urls.append(url)
    return urls


def main(pages: int = 60) -> None:
    """Open the pages one by one and print a summary."""
    codes: dict[int, int] = {}
    start = time.perf_counter()
    for url in page_urls(pages):
        code = get(url)
        codes[code] = codes.get(code, 0) + 1
    print(f"{pages} pages in {time.perf_counter() - start:.1f}s, status codes: {codes}")  # noqa: T201


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
