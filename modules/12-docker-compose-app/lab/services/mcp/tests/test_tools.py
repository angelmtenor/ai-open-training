"""The MCP tools call crm-api and rag correctly, and turn failures into readable errors."""

import json

import httpx
from servicekit import ServiceClient

from copilot_mcp import course, crm
from copilot_mcp.config import Settings
from copilot_mcp.course import CourseTools
from copilot_mcp.crm import CrmTools


class Fake:
    def __init__(self, routes):
        self.routes, self.requests = routes, []

    def __call__(self, request):
        self.requests.append(request)
        answer = self.routes.get(f"{request.method} {request.url.path}", 404)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, int):
            return httpx.Response(answer, json={"detail": "nope"})
        return httpx.Response(200, json=answer)

    def client(self):
        return ServiceClient("svc", "http://svc", 1, retries=0, backoff=0, transport=httpx.MockTransport(self))


HITS = {"hits": [{"rank": 1, "source": "kb/03.md", "section": "Refunds", "text": "Within 30 days."}]}
DOWN = httpx.ConnectError("refused")


def test_crm_tools():
    api = Fake(
        {
            "GET /customers": [{"customer_id": "C0754", "name": "Novabase Analytics", "plan": "business"}],
            "GET /customers/C0754": {"customer_id": "C0754", "name": "Novabase Analytics"},
            "GET /customers/C0754/insight": {"risk": {"level": "high"}, "degraded": []},
            "GET /tasks": [],
            "POST /tasks": {"id": 3},
        }
    )
    tools = CrmTools(api.client(), Fake({"POST /search": HITS}).client())
    assert json.loads(tools.search_customers("nova"))[0]["customer_id"] == "C0754"
    assert json.loads(tools.search_customers("zzz")) == []
    account = json.loads(tools.get_account("C0754"))
    assert account["churn_risk"] == {"level": "high"}
    insight_call = next(r for r in api.requests if r.url.path.endswith("/insight"))
    assert insight_call.url.params["summary"] == "false"  # no second LLM call from inside a chat
    assert json.loads(tools.list_tasks("C0754")) == []
    assert tools.create_task("C0754", "Call", "2026-07-15") == "Created task 3 for C0754: Call (due 2026-07-15)"
    assert tools.create_task("C0754", "Call", "tomorrow").startswith("Error: due_date")
    assert json.loads(tools.search_knowledge_base("refund"))[0]["source"] == "kb/03.md"


def test_crm_tools_report_errors():
    tools = CrmTools(Fake({"GET /customers": DOWN, "POST /tasks": 422}).client(), Fake({"POST /search": DOWN}).client())
    assert tools.search_customers("x").startswith("Error: svc: connection refused")
    assert tools.get_account("C9999").startswith("Error: svc: HTTP 404")
    assert tools.list_tasks("C9999").startswith("Error")
    assert tools.create_task("C0754", "Call", "2026-07-15").startswith("Error: svc: HTTP 422")
    assert tools.search_knowledge_base("x").startswith("Error")


def test_course_tools(tmp_path):
    (tmp_path / "modules" / "04-ml-scripts").mkdir(parents=True)
    (tmp_path / "modules" / "04-ml-scripts" / "README.md").write_text("# 04 — ML")
    rag = Fake({"POST /search": HITS})
    tools = CourseTools(rag.client(), Settings(course_dir=tmp_path))
    assert json.loads(tools.search_course("refund", k=50))[0]["section"] == "Refunds"
    assert json.loads(rag.requests[0].content) == {"scenario": "course_docs", "query": "refund", "k": 10}
    assert tools.read_module("04") == "# 04 — ML"
    assert tools.read_module("99").startswith("Error")
    assert tools.read_module("../etc").startswith("Error")
    assert CourseTools(Fake({"POST /search": DOWN}).client(), Settings()).search_course("x").startswith("Error")


def test_servers_register_their_tools():
    import asyncio

    crm_server = crm.build_server(Settings(), Fake({}).client(), Fake({}).client())
    names = {t.name for t in asyncio.run(crm_server.list_tools())}
    assert names == {"search_customers", "get_account", "list_tasks", "create_task", "search_knowledge_base"}
    course_server = course.build_server(Settings(), Fake({}).client())
    assert {t.name for t in asyncio.run(course_server.list_tools())} == {"search_course", "read_module"}


def test_main_runs_streamable_http(monkeypatch):
    runs = []
    monkeypatch.setattr(
        "mcp.server.mcpserver.MCPServer.run", lambda self, transport, **kw: runs.append((transport, kw))
    )
    monkeypatch.setattr(crm, "setup_logging", lambda *a: None)
    monkeypatch.setattr(course, "setup_logging", lambda *a: None)
    crm.main()
    course.main()
    assert runs == [
        ("streamable-http", {"host": "127.0.0.1", "port": 8001}),
        ("streamable-http", {"host": "127.0.0.1", "port": 8002}),
    ]


def test_with_a_token_url_crm_api_calls_carry_the_servers_own_token():
    # Module 15: the MCP server asks the identity provider for a token (client credentials), once.
    fake = Fake({"POST /token": {"access_token": "t1", "expires_in": 300}, "GET /customers": []})
    client = crm.crm_api_client(Settings(token_url="http://kc/token", client_secret="s"), httpx.MockTransport(fake))
    client.get("/customers")
    client.get("/customers")
    assert [r.url.path for r in fake.requests] == ["/token", "/customers", "/customers"]
    assert fake.requests[1].headers["authorization"] == "Bearer t1"


def test_without_a_token_url_no_token_is_sent():
    fake = Fake({"GET /customers": []})
    crm.crm_api_client(Settings(), httpx.MockTransport(fake)).get("/customers")
    assert "authorization" not in fake.requests[0].headers
