"""One concept figure per module, drawn with the kit in figures.py.

Each function returns an SVG. build_site.py writes them to docs/img/figures/<module slug>.svg, and
each module README embeds its own. Module 09's figure is generated from its architecture.yaml
(figures.architecture); the others are drawn here, from what each README explains.
"""

from __future__ import annotations

from figures import (
    BRONZE,
    CYAN,
    EDGE,
    GOLD,
    GREEN,
    MONO,
    MUTED,
    ORANGE,
    PINK,
    RED,
    SILVER,
    TEXT,
    VIOLET,
    Fig,
)

NEUTRAL = "#94a3b8"
BLUE_K8S = "#4f8cff"


def m00() -> str:
    f = Fig(
        1160,
        470,
        "Your development environment",
        "Your computer runs the editor and the browser. Everything else runs in Linux.",
    )
    f.band(40, 110, 320, 330, "Your computer", CYAN, "Windows or macOS")
    vs = f.box(60, 156, 280, 78, "VS Code", ["the editor, on your computer", "+ the WSL or Remote-SSH extension"], CYAN)
    br = f.box(60, 254, 280, 70, "Browser", ["the labs' web apps on localhost"], CYAN)
    ps = f.box(60, 344, 280, 70, "PowerShell, once", ["wsl --install -d Ubuntu-26.04"], CYAN, dashed=True)
    f.band(480, 110, 640, 330, "Linux", GREEN, "Ubuntu 26.04 · in WSL, in a VM, or native")
    items = [
        ("~/ai-open-training", ["the course, in your Linux home", "(not /mnt/c: 5–10× slower)"], True),
        ("uv + Python 3.14", ["projects and packages: uv run"], False),
        ("Docker Engine + Compose", ["containers, from module 10 on"], False),
        ("Claude Code", ["the coding agent (module 02)"], False),
        ("git · make · Node.js LTS", ["the everyday tools"], False),
        ("check_env.sh", ["one script checks it all ✓"], True),
    ]
    boxes = []
    for i, (title, sub, mono) in enumerate(items):
        col, row = i % 2, i // 2
        color = GOLD if title == "check_env.sh" else GREEN
        boxes.append(f.box(504 + col * 308, 152 + row * 94, 290, 76, title, sub, color, mono=mono))
    f.arrow(vs.right, boxes[0].pt("left", 0.45), CYAN, label="connects into Linux")
    f.arrow(boxes[2].left, br.right, CYAN, label="ports forwarded")
    f.arrow(ps.right, (480, ps.cy), CYAN, dashed=True, label="enables WSL")
    return f.svg()


def m01() -> str:
    f = Fig(
        1160,
        520,
        "Python projects done right",
        "One library does the work. Thin shells call it. One command proves it works.",
    )
    csv = f.store(40, 186, 170, 84, "customers", "sample CSV", ORANGE)
    f.band(250, 112, 530, 244, "src/acme_crm", GREEN, "the library: importable, testable")
    models = f.box(274, 158, 230, 76, "models.py", ["Customer: validated", "at the boundary"], GREEN, mono=True)
    health = f.box(526, 158, 230, 76, "health.py", ["the score: pure logic,", "no I/O inside"], GREEN, mono=True)
    f.box(274, 258, 230, 76, "config.py", ["typed settings", "read from .env"], GREEN, mono=True)
    f.box(526, 258, 230, 76, "logging.py", ["text or JSON logs,", "never print()"], GREEN, mono=True)
    f.band(820, 112, 300, 244, "Shells", VIOLET, "thin, no logic")
    cli = f.box(844, 158, 252, 76, "cli.py", ["parses arguments, prints:", "acme-crm score …"], VIOLET, mono=True)
    web = f.box(844, 258, 252, 76, "crm-api", ["module 10: the same", "library, over HTTP"], VIOLET, dashed=True)
    f.arrow(csv.right, models.left, ORANGE, label="rows")
    f.arrow(models.right, health.left, GREEN)
    f.arrow(cli.left, health.pt("right", 0.5), VIOLET, label="calls")
    f.arrow(web.left, health.pt("right", 0.85), VIOLET, dashed=True)
    f.band(40, 384, 1080, 110, "make check", CYAN, "the gate: the same for you, your coding agent and CI")
    x, prev = 64, None
    for label, solid in [
        ("ruff · lint + format", False),
        ("pyrefly · types", False),
        ("pytest + coverage", False),
        ("✓ ready to commit", True),
    ]:
        node = f.pill(x, 436, label, GOLD if solid else CYAN, solid=solid, size=13.5)
        if prev:
            f.arrow(prev.right, node.left, CYAN)
        prev, x = node, node.x + node.w + 46
    f.lines(x + 10, 446, ["pre-commit + gitleaks", "run on every git commit"], 13, MUTED)
    return f.svg()


def m02() -> str:
    f = Fig(1160, 560, "Working with a coding agent", "The agent runs a loop. You run the workflow around it.")
    f.band(40, 110, 600, 420, "The agent loop", PINK)
    ctx = f.box(
        64,
        152,
        552,
        80,
        "Context",
        [
            "your prompt + AGENTS.md / CLAUDE.md + every file and result it read",
            "finite: one task per session, /clear between tasks",
        ],
        CYAN,
    )
    model = f.box(64, 290, 240, 76, "Model", ["decides the next step"], PINK)
    tool = f.box(376, 290, 240, 76, "Tool call", ["read · search · edit · run"], GREEN)
    f.arrow(ctx.pt("bottom", (model.cx - ctx.x) / ctx.w), model.top, CYAN)
    f.arrow(model.right, tool.left, PINK, label="asks")
    f.arrow(tool.top, ctx.pt("bottom", (tool.cx - ctx.x) / ctx.w), GREEN, label="result goes back")
    done = f.box(64, 420, 240, 76, "Done, or asks you", ["it stops when it decides to"], GOLD)
    f.arrow(model.bottom, done.top, GOLD)
    f.text(376, 418, "PERMISSIONS", 12.5, MUTED, 800, letter_spacing="1.5")
    for k, (label, color) in enumerate(
        [
            ("allow: make check, tests", GREEN),
            ("ask: add a dependency, commit", GOLD),
            ("deny: read .env, push, rm -rf", RED),
        ]
    ):
        f.pill(376, 430 + k * 32, label, color, w=240)
    f.band(680, 110, 440, 420, "The workflow", VIOLET, "you direct, it executes")
    steps = [
        ("Explore", "it reads and explains, no edits yet"),
        ("Plan", "you push back: the cheapest fix"),
        ("Implement", "test first, then code; Esc if it drifts"),
        ("Verify", "make check: read the output yourself"),
        ("Review", "git diff + a critical second review"),
        ("Commit", "you decide what goes in"),
    ]
    f.edges.append(f'<path d="M716,176 V470" stroke="{VIOLET}" stroke-opacity="0.5" stroke-width="2"/>')
    for i, (title, sub) in enumerate(steps):
        y = 148 + i * 60
        f.box(744, y, 352, 54, title, sub, GOLD if title == "Plan" else VIOLET, glow=title == "Plan")
        f.badge(716, y + 27, i + 1, GOLD if title == "Plan" else VIOLET)
    return f.svg()


def m03() -> str:
    f = Fig(
        1160,
        560,
        "Data with scripts",
        "Bronze keeps what arrived, silver keeps what passed the contract, gold answers the questions.",
    )
    raw = f.box(40, 140, 180, 104, "raw CSV", ["5 files from the CRM,", "as exported"], NEUTRAL)
    bronze = f.box(
        262, 140, 190, 104, "bronze", ["as received + manifest", "rows · checksum", "never modified"], BRONZE
    )
    contract = f.box(494, 152, 160, 80, "contract", ["a Pydantic model", "per table"], CYAN, center=True)
    silver = f.box(700, 112, 200, 80, "silver", ["valid, typed rows", "Parquet, same grain"], SILVER)
    quar = f.box(700, 212, 200, 80, "quarantine", ["failed rows + reason", "visible and fixable"], RED)
    gold = f.box(944, 140, 176, 104, "gold", ["customer_360", "customer × snapshot", "SQL in DuckDB"], GOLD, glow=True)
    f.arrow(raw.right, bronze.left, NEUTRAL)
    f.arrow(bronze.right, contract.left, BRONZE)
    f.arrow(contract.right, silver.left, GREEN, label="pass")
    f.arrow(contract.right, quar.left, RED, label="fail")
    f.arrow(silver.right, gold.pt("left", 0.35), SILVER)
    f.text(1032, 272, "→ module 04 trains on it", 12.5, GOLD, 600, text_anchor="middle")
    f.band(40, 324, 1080, 210, "The data", ORANGE, "five tables · first know the grain: what one row means")
    customers = f.box(420, 404, 200, 70, "customers", ["who they are"], ORANGE, center=True)
    subs = f.box(64, 404, 250, 70, "subscriptions", ["plan, seats, MRR, status"], ORANGE)
    f.arrow(subs.right, customers.left, ORANGE, head=False, label="1 : 1")
    for k, (name, grain) in enumerate(
        [
            ("monthly_usage", "customer × month"),
            ("interactions", "one row per note"),
            ("nps_responses", "one row per survey answer"),
        ]
    ):
        y = 366 + k * 54
        node = f.box(740, y, 356, 44, name, color=ORANGE, mono=True)
        f.text(1084, y + 27, grain, 12.5, MUTED, text_anchor="end")
        f.arrow(customers.right, node.left, ORANGE, head=False, label="1 : N" if k == 1 else "")
    return f.svg()


def m04() -> str:
    f = Fig(
        1160,
        640,
        "Machine learning with scripts",
        "Train on the past, test on a later period, beat a baseline, explain every score.",
    )
    f.text(40, 132, "SPLIT BY TIME", 13, VIOLET, 800, letter_spacing="1.5")
    x0, x1 = 300, 1110
    ppm = (x1 - x0) / 24

    def X(year: int, month: int) -> float:
        return x0 + ((year - 2025) * 12 + month) * ppm

    snaps = [((2025, 6), "train"), ((2025, 9), "train"), ((2025, 12), "train"), ((2026, 6), "test")]
    for i, ((year, month), role) in enumerate(snaps):
        y = 154 + i * 40
        color = VIOLET if role == "train" else PINK
        f.text(40, y + 12, f"{year}-{month:02d}-{30 if month in (6, 9) else 31}", 14, TEXT, 700, font_family=MONO)
        f.text(170, y + 12, role, 13, color, 700)
        sx = X(year, month)
        f.nodes.append(
            f'<rect x="{x0}" y="{y}" width="{sx - x0:.1f}" height="16" rx="4" fill="{color}" fill-opacity="0.16"/>'
        )
        f.nodes.append(f'<rect x="{sx:.1f}" y="{y}" width="{6 * ppm:.1f}" height="16" rx="4" fill="{color}"/>')
        f.text(sx + 3 * ppm, y + 12, "churn in the next 6 months?", 11, "#0b1020", 700, text_anchor="middle")
        f.nodes.append(f'<circle cx="{sx:.1f}" cy="{y + 8}" r="5" fill="{TEXT}"/>')
    ay = 154 + 4 * 40 + 6
    f.edges.append(f'<path d="M{x0},{ay} H{x1}" stroke="{EDGE}" stroke-width="1.2"/>')
    for m in range(0, 25, 3):
        x = x0 + m * ppm
        big = m % 12 == 0
        f.edges.append(f'<path d="M{x:.1f},{ay} v{8 if big else 5}" stroke="{EDGE}" stroke-width="1.2"/>')
        if big:
            f.text(x, ay + 24, 2025 + m // 12, 13, MUTED, 700, text_anchor="middle")
    f.lines(
        40,
        372,
        [
            "Features use data up to the snapshot only (pale bar). The label looks at the six months after it.",
            "Training stacks 3 snapshots (~2,300 rows); the test is a later period, 789 customers.",
        ],
        13.5,
        MUTED,
        20,
    )
    f.band(40, 420, 1080, 196, "From the gold table to an explained score", PINK)
    gold = f.box(64, 488, 176, 76, "customer_360", ["gold, from module 03"], GOLD, mono=True)
    base = f.box(290, 462, 250, 62, "Baselines", ["base rate · the rule from module 01"], SILVER)
    lgbm = f.box(290, 538, 250, 66, "LightGBM + Optuna", ["5-fold CV, grouped by customer"], PINK)
    ev = f.box(
        600,
        488,
        270,
        76,
        "Test snapshot",
        ["precision@k · PR-AUC · Brier", "the model must beat the baselines"],
        VIOLET,
    )
    shap = f.box(920, 488, 176, 76, "SHAP", ["why this customer?"], CYAN, glow=True)
    f.arrow(gold.right, base.left, GOLD)
    f.arrow(gold.right, lgbm.left, GOLD)
    f.arrow(base.right, ev.pt("left", 0.3), SILVER)
    f.arrow(lgbm.right, ev.pt("left", 0.7), PINK)
    f.arrow(ev.right, shap.left, VIOLET)
    return f.svg()


def m05() -> str:
    f = Fig(
        1160,
        600,
        "LLM foundations with scripts",
        "The model has no memory and cannot run anything: your code sends everything and runs every tool.",
    )
    code = f.box(90, 112, 220, 58, "your code", ["anthropic SDK"], GREEN, center=True)
    model = f.box(520, 112, 240, 58, "the model", ["Claude API, or Ollama locally"], PINK, center=True)
    for node, color in [(code, GREEN), (model, PINK)]:
        f.edges.append(
            f'<path d="M{node.cx:.1f},{node.y + node.h:.1f} V566" stroke="{color}" stroke-opacity="0.45" '
            f'stroke-width="1.5" stroke-dasharray="4 5"/>'
        )
    a, b = code.cx, model.cx

    def msg(num: int, y: float, left_to_right: bool, label: str, color: str) -> None:
        start, end = (a, b) if left_to_right else (b, a)
        f.arrow((start, y), (end, y), color, bend="line", width=2)
        f.text((a + b) / 2, y - 9, label, 12.5, TEXT, 600, text_anchor="middle", font_family=MONO)
        f.badge(start + (16 if left_to_right else -16), y, num, color)

    msg(1, 214, True, "create(model, system, messages, tools)", GREEN)
    msg(2, 270, False, "stop_reason: tool_use · get_account(C0754)", PINK)
    run = f.box(a - 120, 300, 240, 56, "runs the tool", ["your code decides what it does"], GOLD, center=True)
    msg(3, 396, True, "messages so far + the tool_result", GREEN)
    msg(4, 452, False, "stop_reason: end_turn · text + usage", PINK)
    f.box(
        a - 120,
        482,
        240,
        76,
        "validates the JSON",
        ["Pydantic; on error, send it", "back and retry once"],
        GOLD,
        center=True,
    )
    f.text(b, 520, "every reply: input + output tokens", 12.5, MUTED, text_anchor="middle")
    f.text(b, 538, "print them, and the cost", 12.5, MUTED, text_anchor="middle")
    del run
    f.band(820, 104, 300, 466, "One client, any provider", CYAN)
    f.box(844, 146, 252, 92, "Claude", ["anthropic.Anthropic()", "reads ANTHROPIC_API_KEY"], PINK)
    f.box(
        844,
        254,
        252,
        92,
        "Ollama, on your laptop",
        ["base_url = localhost:11434", 'api_key = "ollama"'],
        PINK,
        dashed=True,
    )
    f.text(970, 370, "only .env changes", 12.5, CYAN, 700, text_anchor="middle")
    f.box(
        844,
        392,
        252,
        152,
        "Cost is tokens × price",
        ["1,000 input × $4 / M", "+ 200 output × $20 / M", "= $0.008 per call on Opus", "× 10,000 customers a day"],
        GOLD,
    )
    return f.svg()


def m06() -> str:
    f = Fig(
        1160,
        520,
        "RAG with scripts",
        "Index the documents once. For every question, retrieve a few chunks and let the model answer from them only.",
    )
    f.band(40, 108, 1080, 160, "Index", VIOLET, "once per scenario")
    docs = f.box(64, 156, 190, 80, "Markdown files", ["kb/*.md, or this course"], VIOLET)
    chunk = f.box(300, 156, 230, 80, "Chunk by heading", ["≤ 250 words, keeps its", "source and section title"], VIOLET)
    embed = f.box(576, 156, 220, 80, "Embed", ["bge-small: 384 numbers", "per chunk, on the CPU"], VIOLET)
    store = f.store(856, 148, 236, 96, "output/<scenario>/", "chunks · BM25 · vectors", ORANGE)
    f.arrow(docs.right, chunk.left, VIOLET)
    f.arrow(chunk.right, embed.left, VIOLET)
    f.arrow(embed.right, store.left, VIOLET)
    f.band(40, 296, 1080, 196, "Ask", PINK, "every question")
    q = f.box(64, 360, 190, 84, "Question", ["“Can I get a refund", "after 20 days?”"], PINK)
    ret = f.box(300, 360, 230, 84, "Retrieve the top 4", ["keyword · vector · hybrid"], PINK)
    prompt = f.box(576, 360, 220, 84, "Prompt", ["numbered sources + rules:", "only these, cite, or refuse"], PINK)
    llm = f.box(836, 360, 96, 84, "LLM", color=PINK, center=True)
    ans = f.box(962, 360, 134, 84, "Answer", ["with [1] [2], or", "“I don't know…”"], GOLD, glow=True)
    f.arrow(store.bottom, ret.top, ORANGE, via=[(store.cx, 282), (ret.cx, 282)], label="search")
    for x, y, c in [(q, ret, PINK), (ret, prompt, PINK), (prompt, llm, PINK), (llm, ans, GOLD)]:
        f.arrow(x.right, y.left, c)
    return f.svg()


def m07() -> str:
    f = Fig(
        1160,
        540,
        "Agents and MCP with scripts",
        "The model picks the next step. Code decides what may happen. MCP lets any client use the same tools.",
    )
    f.band(40, 108, 580, 410, "The agent", PINK, "a loop with limits")
    task = f.box(64, 152, 150, 46, "Task", color=NEUTRAL, center=True)
    ans = f.box(64, 214, 150, 46, "Answer", color=GOLD, center=True)
    model = f.box(260, 152, 180, 108, "Model", ["picks the next step:", "a tool, or the answer"], PINK, center=True)
    f.arrow(task.right, model.pt("left", 0.2), NEUTRAL)
    f.arrow(model.pt("left", 0.8), ans.right, GOLD)
    f.band(64, 292, 532, 120, "Guardrails, in code", GOLD)
    for k, label in enumerate(
        [
            "allow-list: only MCP tools",
            "every write: human y / n",
            "at most 8 model calls",
            "audit.jsonl: every decision",
        ]
    ):
        f.pill(84 + (k % 2) * 252, 330 + (k // 2) * 36, label, GOLD, w=236)
    run = f.box(
        64,
        440,
        532,
        56,
        "Run the tool through MCP",
        ["declined or blocked: the model is told, and it is logged"],
        GREEN,
        center=True,
    )
    f.arrow(model.bottom, (model.cx, 292), PINK, label="tool request")
    f.arrow((model.cx, 412), run.top, GOLD, label="allowed")
    f.arrow(
        run.right, model.pt("right", 0.6), GREEN, via=[(606, run.cy), (606, model.y + model.h * 0.6)], label="result"
    )
    f.band(660, 108, 460, 410, "MCP", CYAN, "one server, many clients")
    tools = f.box(
        684,
        150,
        190,
        128,
        "crm_tools.py",
        ["search_customers", "get_account", "list_tasks", "create_task ✎", "add_note ✎"],
        CYAN,
        mono=True,
    )
    server = f.box(684, 330, 190, 66, "crm-mcp", ["read-only marks on tools"], CYAN, glow=True, mono=True)
    f.arrow(tools.bottom, server.top, CYAN, label="docstrings → schemas")
    for k, (name, how) in enumerate(
        [("Claude Code", "stdio"), ("your agent", "in-process"), ("Open WebUI", "HTTP · /mcp")]
    ):
        client = f.box(924, 150 + k * 100, 172, 66, name, [how], VIOLET)
        f.arrow(server.right, client.left, CYAN)
    f.lines(684, 448, ["course-mcp does the same for this course:", "search_course, read_module"], 12.5, MUTED)
    return f.svg()


def m08() -> str:
    f = Fig(
        1160,
        520,
        "Evals with scripts",
        "Golden sets run through the real code. Checks score it. A gate refuses changes that make it worse.",
    )
    golden = [
        ("rag.yaml", ["12 questions, 2 to refuse"]),
        ("summaries.yaml", ["6 accounts, high to low risk"]),
        ("agent.yaml", ["4 tasks: one declined,", "one forbidden"]),
    ]
    suites = [
        ("rag", ["module 06's answer()"]),
        ("summaries", ["module 05's summarise()"]),
        ("agent", ["module 07's agent"]),
    ]
    f.text(40, 132, "GOLDEN SETS", 13, GOLD, 800, letter_spacing="1.5")
    f.text(300, 132, "SUITES: THE REAL CODE", 13, PINK, 800, letter_spacing="1.5")
    for k, ((g, gs), (su, ss)) in enumerate(zip(golden, suites, strict=True)):
        y = 152 + k * 104
        gn = f.box(40, y, 216, 80, g, gs, GOLD, mono=True)
        sn = f.box(300, y, 216, 80, su, ss, PINK, mono=True)
        f.arrow(gn.right, sn.left, GOLD)
        f.arrow(sn.right, (568, sn.cy), PINK)
    f.band(568, 108, 260, 380, "Checks", GREEN, "cheapest first")
    f.box(588, 152, 220, 80, "Code", ["facts, citations, refusals,", "valid JSON: free, exact"], GREEN)
    f.box(588, 256, 220, 80, "LLM as judge", ["faithful to the sources?", "one call per case"], VIOLET)
    f.box(588, 360, 220, 80, "Human", ["label a sample once,", "to trust the judge"], NEUTRAL, dashed=True)
    scores = f.box(872, 152, 248, 80, "Scores + cost", ["calls · tokens · $ per run", "appended to results.md"], CYAN)
    th = f.box(872, 268, 248, 70, "thresholds.yaml", ["a minimum per score"], GOLD, mono=True)
    f.arrow((828, scores.cy), scores.left, GREEN)
    f.arrow(scores.bottom, th.top, CYAN)
    ok = f.pill(872, 380, "✓ pass", GREEN, solid=True, w=100)
    bad = f.pill(990, 380, "✗ fail", RED, solid=True, w=130)
    f.arrow(th.pt("bottom", 0.2), ok.top, GREEN)
    f.arrow(th.pt("bottom", 0.75), bad.top, RED)
    f.lines(872, 438, ["make eval exits with an error;", "in CI (module 15) it blocks the PR"], 12.5, MUTED)
    return f.svg()


def m10() -> str:
    f = Fig(
        1160,
        470,
        "Your first microservice",
        "A thin HTTP shell around the library: FastAPI checks what comes in and what goes out.",
    )
    client = f.box(40, 160, 170, 96, "Client", ["GET /customers/", "C0754/health"], NEUTRAL)
    f.band(240, 110, 650, 230, "crm-api", GREEN, "FastAPI · the function signature is the contract")
    stages = [
        ("Validate", ["types and ranges", "bad id → 422"], CYAN),
        ("Dependency", ["one DB connection", "per request"], CYAN),
        ("Your function", ["the library from", "modules 01 and 03"], GREEN),
        ("Response", ["only declared", "fields → 200"], CYAN),
    ]
    prev = client
    nodes = []
    for k, (title, sub, color) in enumerate(stages):
        node = f.box(256 + k * 156, 160, 146, 96, title, sub, color, glow=title == "Your function")
        f.arrow(prev.right, node.left, color if k else NEUTRAL)
        prev = node
        nodes.append(node)
    f.lines(
        256,
        290,
        ["The OpenAPI contract is committed as openapi.json:", "a test fails if the code drifts from it."],
        12.5,
        MUTED,
    )
    f.lines(600, 290, ["One JSON log line per request,", "with its X-Request-ID."], 12.5, MUTED)
    f.band(920, 110, 200, 230, "Runtime", ORANGE, "asks")
    live = f.box(936, 156, 168, 76, "/healthz", ["alive? no: restart"], ORANGE, mono=True)
    ready = f.box(936, 248, 168, 76, "/readyz", ["customers loaded?", "no: no traffic"], ORANGE, mono=True)
    del live, ready
    seed = f.box(
        40,
        364,
        300,
        80,
        "crm-api seed",
        ["a job: module 03's pipeline,", "idempotent, then it exits"],
        GOLD,
        dashed=True,
        mono=True,
    )
    db = f.store(nodes[1].cx - 85, 360, 170, 88, "crm-db", "SQLite or Postgres", ORANGE)
    f.arrow(seed.right, db.left, GOLD, label="loads")
    f.arrow(nodes[1].bottom, (db.cx, db.y), CYAN, bend="line")
    f.lines(
        640,
        396,
        [
            "Same image everywhere: only the environment changes.",
            "CRM_API_DB_URL switches SQLite to Postgres (module 12).",
        ],
        12.5,
        MUTED,
    )
    return f.svg()


def m11() -> str:
    f = Fig(
        1160,
        600,
        "Microservices that talk to each other",
        "Every arrow has a timeout and a fallback. A failed call is not a failed page.",
    )
    f.pill(232, 108, "GET /customers/C0754/insight", GOLD, w=236)
    api = f.box(250, 160, 200, 72, "crm-api", [":8100 · builds the insight"], GREEN, mono=True)
    db = f.store(540, 156, 170, 80, "crm-db", "owned by crm-api", ORANGE)
    pred = f.box(
        40, 330, 220, 96, "prediction", [":8101 · churn risk + SHAP", "fallback: the rule score"], PINK, mono=True
    )
    gw = f.box(
        320, 330, 220, 96, "llm-gateway", [":8103 · holds the only key", "fallback: no summary"], PINK, mono=True
    )
    rag = f.box(590, 330, 190, 96, "rag", [":8102 · search, ask", "fallback: chunks only"], PINK, mono=True)
    prov = f.box(320, 490, 220, 70, "Claude · Ollama · fake", ["fake is the default: no key"], NEUTRAL, dashed=True)
    f.arrow((350, 134), api.top, GOLD)
    f.arrow(api.right, db.left, ORANGE, label="reads")
    f.arrow(api.pt("bottom", 0.3), pred.top, PINK, label="2 s · retried")
    f.arrow(api.pt("bottom", 0.7), gw.top, PINK, label="90 s · not retried")
    f.arrow(rag.left, gw.right, PINK, label="50 s")
    f.arrow(gw.bottom, prov.top, NEUTRAL, label="45 s")
    f.lines(40, 470, ["X-Request-ID follows the", "request through every", "service's log lines."], 12.5, MUTED)
    f.band(820, 104, 300, 470, "Circuit breaker", GOLD, "per dependency")
    closed = f.box(850, 150, 240, 64, "closed", ["calls go through"], GREEN, center=True)
    opened = f.box(850, 300, 240, 64, "open", ["fail at once: use the fallback"], RED, center=True)
    half = f.box(850, 450, 240, 64, "half-open", ["let one call through"], GOLD, center=True)
    f.arrow(closed.bottom, opened.top, RED, label="3 failures in a row")
    f.arrow(opened.bottom, half.top, GOLD, label="after 15 s")
    f.arrow(
        half.right, closed.right, GREEN, via=[(1106, half.cy), (1106, closed.cy)], label="success", label_at=(1092, 257)
    )
    f.text(970, 540, "a failure opens it again", 12, MUTED, text_anchor="middle")
    return f.svg()


def m12() -> str:
    f = Fig(
        1160,
        730,
        "A full app with Docker Compose",
        "Every box of the module 09 design, in its own container. One door in; everything else is private.",
    )
    core, ai, chat = CYAN, PINK, VIOLET
    urls = [
        f.pill(250, 104, "localhost:8080", core),
        f.pill(404, 104, "chat.localhost:8080", chat),
        f.pill(594, 104, "api.localhost:8080", core),
    ]
    proxy = f.box(382, 156, 260, 58, "proxy", ["Caddy · the only published port"], core, center=True)
    for u in urls:
        f.arrow(u.bottom, proxy.pt("top", 0.2 + 0.3 * urls.index(u)), EDGE)
    for k, (label, color) in enumerate(
        [("core · make up · ~450 MB", core), ("ai · make up-ai · +700 MB", ai), ("chat · make up-all · +900 MB", chat)]
    ):
        f.pill(860, 104 + k * 34, label, color, w=250)
    f.band(
        40,
        236,
        1080,
        470,
        "The stack's private network",
        NEUTRAL,
        "services call each other by name",
        right=True,
    )

    def col(c: float) -> float:
        return 150 + c * 215 - 90

    def card(c: float, y: float, name: str, sub: str, color: str, dashed: bool = False):
        return f.box(col(c), y, 180, 58, name, [sub], color, mono=True, dashed=dashed)

    web = card(0, 280, "web", "the pages", core)
    chatn = card(2, 280, "open-webui", "the chat app", chat)
    mcp = card(3, 280, "crm-mcp", "CRM tools", ai)
    cmcp = card(4, 280, "course-mcp", "course tools", ai)
    api = card(1, 380, "crm-api", "Postgres now", core)
    pred = card(0, 480, "prediction", "LightGBM", core)
    gw = card(2, 480, "llm-gateway", "the only key", ai)
    rag = card(3.5, 480, "rag", "Qdrant now", ai)
    pg = f.store(col(1), 590, 180, 64, "postgres", "pg-data volume", core)
    models = f.store(col(0), 590, 180, 64, "models", "volume", core)
    qd = f.store(col(3.5), 590, 180, 64, "qdrant", "qdrant-data volume", ai)
    prov = f.box(col(2), 594, 180, 58, "Claude / Ollama / fake", color=NEUTRAL, dashed=True, size=13.5, center=True)
    for a, b in [
        (proxy, web),
        (proxy, chatn),
        (proxy, api),
        (web, api),
        (chatn, gw),
        (mcp, api),
        (api, pred),
        (api, gw),
        (mcp, rag),
        (cmcp, rag),
        (gw, prov),
    ]:
        f.arrow(a.bottom, b.top, EDGE)
    f.arrow(chatn.right, mcp.left, EDGE)
    f.arrow(rag.left, gw.right, EDGE)
    for owner, st in [(api, pg), (pred, models), (rag, qd)]:
        f.arrow(owner.bottom, st.top, EDGE, dashed=True, head=False)
    for st, job in [(models, "train"), (pg, "seed"), (qd, "index")]:
        f.text(st.cx, 680, f"job: {job} runs first", 12.5, GOLD, 700, text_anchor="middle")
    return f.svg()


def m13() -> str:
    f = Fig(
        1160,
        640,
        "A small data platform",
        "Data lands every night. Only runs that pass the gate are published; only what changed is re-scored.",
    )
    crm = f.box(40, 150, 170, 70, "the CRM", ["a nightly full extract"], NEUTRAL, dashed=True)
    f.band(
        250, 108, 870, 150, "The lake", ORANGE, "SeaweedFS, S3 API · each run writes only under its own runs/<date>/"
    )
    landing = f.box(270, 150, 190, 80, "landing/<date>/", ["the extract, as received"], ORANGE, mono=True)
    runs = f.box(
        482, 150, 210, 80, "runs/<date>/", ["silver, quarantine, gold,", "_run.json: the lineage"], ORANGE, mono=True
    )
    pub = f.box(
        714, 150, 196, 80, "published/", ["current.json: which run", "everyone reads"], GOLD, mono=True, glow=True
    )
    serving = f.box(932, 150, 168, 80, "serving/", ["risk_scores/"], ORANGE, mono=True)
    f.arrow(crm.right, landing.left, NEUTRAL)
    sched = f.box(270, 340, 190, 84, "scheduler", ["a sensor, every 15 s:", "module 03's code"], VIOLET)
    gate = f.box(500, 340, 190, 84, "quality gate", ["all 5 files · ≤ 1% bad", "≤ 5% fewer customers"], GOLD)
    stream = f.box(730, 340, 170, 84, "Redpanda", ["customer.updated:", "only what changed"], CYAN)
    scorer = f.box(940, 340, 160, 84, "scorer", ["a consumer group,", "at least once"], PINK)
    pred = f.box(940, 480, 160, 60, "prediction", color=PINK, center=True, mono=True)
    f.arrow(landing.bottom, sched.top, ORANGE, label="new date")
    f.arrow(sched.right, gate.left, VIOLET)
    f.arrow(gate.top, runs.bottom, ORANGE, label="writes")
    f.arrow(gate.pt("top", 0.85), pub.bottom, GOLD, label="pass: move the pointer")
    f.arrow(gate.right, stream.left, CYAN)
    f.arrow(stream.right, scorer.left, CYAN)
    f.arrow(scorer.bottom, pred.top, PINK, label="score")
    f.arrow(scorer.top, serving.bottom, PINK, label="writes")
    alert = f.pill(500, 470, "blocked: ALERT, publish nothing", RED, w=250)
    f.arrow(gate.bottom, (gate.cx, alert.y), RED)
    retrain = f.box(40, 340, 190, 84, "retrain", ["module 04's code, on", "published gold only"], PINK)
    reg = f.box(40, 480, 190, 84, "MLflow registry", ["champion only if at", "least as good"], VIOLET)
    f.arrow(retrain.top, pub.bottom, GOLD, via=[(retrain.cx, 270), (pub.cx - 40, 270), (pub.cx - 40, pub.y + pub.h)])
    f.arrow(retrain.bottom, reg.top, PINK)
    f.lines(
        270,
        600,
        [
            "Readers never see half a run: the new files are written first, then the small pointer is moved.",
            "Stale but right beats fresh but wrong.",
        ],
        12.5,
        MUTED,
    )
    return f.svg()


def m14() -> str:
    f = Fig(
        1160,
        640,
        "Observability",
        "Instrument once with OpenTelemetry. Logs, metrics and traces land in one place, joined by the trace id.",
    )
    f.band(40, 108, 240, 310, "Services", GREEN, "zero code")
    svcs = []
    for k, name in enumerate(["web", "crm-api", "prediction", "llm-gateway", "rag"]):
        svcs.append(f.box(60, 146 + k * 52, 200, 42, name, color=GREEN, mono=True, size=14, chip="OTel"))
    f.lines(60, 410, ["under opentelemetry-instrument"], 12, MUTED)
    f.band(330, 108, 420, 310, "lgtm", CYAN, "grafana/otel-lgtm, one container")
    col = f.box(350, 156, 170, 70, "Collector", ["receives OTLP"], CYAN)
    stores = []
    for k, name in enumerate(["Tempo: traces", "Prometheus: metrics", "Loki: logs"]):
        stores.append(f.box(556, 146 + k * 58, 180, 46, name, color=CYAN, size=13.5))
    graf = f.box(350, 324, 380, 70, "Grafana", ["dashboard · alert: PSI > 0.25 for 30 s"], GOLD, glow=True)
    f.arrow((280, 250), col.left, GREEN, label="OTLP")
    for st in stores:
        f.arrow(col.right, st.left, CYAN)
    f.arrow(stores[-1].bottom, (stores[-1].cx, graf.y), CYAN)
    f.band(790, 108, 330, 310, "Three signals", VIOLET, "one join key")
    for k, (name, what) in enumerate(
        [
            ("Logs", "what happened, in words"),
            ("Metrics", "how much, how fast, over time"),
            ("Traces", "where this one request went"),
        ]
    ):
        f.box(810, 146 + k * 72, 290, 60, name, [what], VIOLET)
    f.pill(810, 372, "joined by trace_id", GOLD, solid=True, w=290)
    f.band(40, 444, 1080, 172, "One trace: one page view", PINK, "each bar is a span")
    spans = [
        ("web", "GET /customers/C0754", 0.0, 1.0),
        ("crm-api", "GET /insight", 0.03, 0.97),
        ("prediction", "POST /predict", 0.05, 0.12),
        ("llm-gateway", "POST /v1/messages", 0.14, 0.95),
    ]
    x0, x1 = 400, 1090
    for k, (svc, op, a, b) in enumerate(spans):
        y = 488 + k * 30
        f.text(60, y + 13, svc, 13, TEXT, 700, font_family=MONO)
        f.text(180, y + 13, op, 12.5, MUTED, font_family=MONO)
        color = GOLD if svc == "llm-gateway" else PINK
        f.nodes.append(
            f'<rect x="{x0 + a * (x1 - x0):.1f}" y="{y}" width="{(b - a) * (x1 - x0):.1f}" height="18" rx="4" '
            f'fill="{color}" fill-opacity="0.85"/>'
        )
    f.text(
        x0 + 0.55 * (x1 - x0),
        591,
        "gen_ai: model, input and output tokens, cost",
        12,
        "#0b1020",
        700,
        text_anchor="middle",
    )
    return f.svg()


def m15() -> str:
    f = Fig(
        1160,
        680,
        "Security, reliability and CI/CD",
        "Know who is calling, keep secrets out of reach, distrust what the agent reads, and test every change.",
    )
    f.band(40, 108, 1080, 262, "Who is calling?", GREEN, "tokens from one identity provider")
    f.person(90, 152, "a person")
    signin = f.box(170, 150, 190, 70, "signin", ["oauth2-proxy"], VIOLET, mono=True)
    kc = f.box(170, 270, 190, 76, "Keycloak", ["users and roles;", "signs the tokens"], VIOLET)
    web = f.box(430, 150, 180, 70, "web", ["passes the token on"], CYAN, mono=True)
    api = f.box(
        690, 140, 210, 92, "crm-api ✔", ["checks the signature,", "exp, iss, aud and role"], GREEN, glow=True, mono=True
    )
    mcp = f.box(950, 150, 150, 70, "crm-mcp", ["its own token"], PINK, mono=True)
    f.arrow((112, 185), signin.left, TEXT)
    f.arrow(signin.bottom, kc.top, VIOLET, both=True, label="log in · token")
    f.arrow(signin.right, web.left, VIOLET)
    f.arrow(web.right, api.pt("left", 0.45), CYAN, label="user's token")
    f.arrow(mcp.left, api.pt("right", 0.45), PINK)
    f.pill(690, 276, "no token: 401 · no role: 403", RED, w=210)
    f.lines(430, 290, ["A valid token says who you are;", "the role says what you may do."], 12.5, MUTED)
    f.lines(950, 266, ["client", "credentials"], 12.5, MUTED)
    f.band(40, 394, 520, 196, "Prompt injection: layers", GOLD, "none is enough alone")
    layers = [
        ("Spotlighting", "tool output marked as data", NEUTRAL),
        ("Detection", "instruction-like lines removed", CYAN),
        ("Policy", "code checks every write", GREEN),
        ("Human approval", "a person says y / n", GOLD),
    ]
    for k, (name, what, color) in enumerate(layers):
        f.box(60, 432 + k * 38, 480, 32, name, color=color, size=13.5)
        f.text(526, 432 + k * 38 + 21, what, 12.5, MUTED, text_anchor="end")
    f.band(600, 394, 520, 196, "Secrets: where they live", ORANGE)
    homes = [
        ("code or compose file", "never", RED),
        (".env, git-ignored", "your laptop", GOLD),
        ("/run/secrets/ file", "containers: the LLM key", GREEN),
        ("a secret store", "production", CYAN),
    ]
    for k, (where, ok, color) in enumerate(homes):
        f.box(620, 432 + k * 38, 480, 32, where, color=color, size=13.5, mono=True)
        f.text(1086, 432 + k * 38 + 21, ok, 12.5, MUTED, text_anchor="end")
    f.band(40, 614, 1080, 50, "", CYAN)
    f.text(60, 644, "EVERY PR", 13, CYAN, 800, letter_spacing="1.5")
    x, prev = 150, None
    for label in ["make check", "gitleaks", "red-team eval", "build image", "scan", "SBOM", "publish (main only)"]:
        node = f.pill(x, 626, label, GOLD if label.startswith("publish") else CYAN, solid=label.startswith("publish"))
        if prev:
            f.arrow(prev.right, node.left, CYAN)
        prev, x = node, node.x + node.w + 30
    return f.svg()


def m16() -> str:
    f = Fig(
        1160,
        660,
        "Infrastructure with Kubernetes",
        "You describe what should run. Controllers keep it that way: a deleted pod comes back on its own.",
    )
    url = f.pill(40, 118, "localhost:8090", CYAN)
    lb = f.box(230, 106, 180, 50, "k3d load balancer", color=NEUTRAL, size=13.5, center=True)
    ing = f.box(460, 106, 200, 50, "Traefik · Ingress", color=CYAN, size=13.5, center=True)
    f.arrow(url.right, lb.left, CYAN)
    f.arrow(lb.right, ing.left, CYAN)
    f.band(40, 186, 740, 450, "Namespace crm-copilot", BLUE_K8S, "k3s, in Docker", right=True)

    def pods(x: float, y: float, name: str, sub: str, n: int = 1, color: str = GREEN, dashed: bool = False):
        for k in range(n - 1, 0, -1):
            f.nodes.append(
                f'<rect x="{x + 7 * k}" y="{y - 7 * k}" width="200" height="64" rx="10" fill="#131b33" '
                f'stroke="{color}" stroke-opacity="0.5"/>'
            )
        return f.box(x, y, 200, 64, name, [sub], color, mono=True, dashed=dashed, chip=f"×{n}" if n > 1 else "")

    web = pods(64, 244, "web", "Deployment", 2)
    api = pods(304, 244, "crm-api", "Deployment · /readyz", 2)
    pods(544, 244, "prediction", "init container: train", 1, PINK)
    pods(64, 352, "llm-gateway", "key mounted as a file", 1, PINK)
    pods(304, 352, "crm-mcp", "Deployment", 1, PINK)
    pods(544, 352, "rag · course-mcp", "overlay full", 1, PINK, dashed=True)
    f.store(64, 452, 200, 70, "postgres", "StatefulSet + PVC", ORANGE)
    pods(304, 456, "seed", "Job: retries until ready", 1, GOLD, dashed=True)
    pods(544, 456, "retrain", "CronJob, 03:00", 1, GOLD, dashed=True)
    f.arrow(ing.bottom, web.top, CYAN, label="localhost")
    f.arrow(ing.bottom, api.top, CYAN, label="api.localhost")
    for k, label in enumerate(["Secret crm-secrets", "Secret llm-key", "ConfigMap llm-settings"]):
        f.pill(64 + k * 238, 560, label, VIOLET, w=222)
    f.lines(64, 612, ["Readiness probes and init containers replace depends_on."], 12.5, MUTED)
    f.band(820, 106, 300, 530, "Kustomize", VIOLET, "one base, profiles")
    base = f.box(840, 150, 260, 66, "base", ["crm-api, web, postgres, seed…"], CYAN, mono=True)
    comps = [f.pill(840 + k * 90, 250, name, PINK, w=80, size=12) for k, name in enumerate(["assistant", "rag", "obs"])]
    f.text(840, 242, "components", 12, MUTED, 700)
    f.arrow(base.bottom, (base.cx, 250), EDGE)
    overlays = [
        ("overlays/lite", "base + assistant · ~1.9 GB"),
        ("overlays/full", "+ rag"),
        ("overlays/obs", "+ rag + obs · ~3.5 GB"),
    ]
    for k, (name, what) in enumerate(overlays):
        f.box(840, 320 + k * 78, 260, 62, name, [what], VIOLET, mono=True)
    del comps
    f.arrow((970, 276), (970, 320), EDGE)
    f.text(970, 572, "kubectl apply -k k8s/overlays/lite", 12, CYAN, 700, text_anchor="middle", font_family=MONO)
    return f.svg()


def m17() -> str:
    f = Fig(
        1160,
        560,
        "Capstone: shape and ship",
        "Problem first. Small batches, each shown to one real user. Climb a rung only for a real need.",
    )
    f.band(40, 108, 650, 420, "The build loop", PINK, "batches of a week or less")
    one = f.box(64, 150, 220, 84, "One-pager", ["problem · metric · scope", "(in and OUT) · rung · risks"], GOLD)
    batch = f.box(360, 150, 220, 76, "A batch", ["≤ 1 week, ends in", "something to show"], PINK)
    demo = f.box(450, 290, 216, 76, "Demo", ["to the same real user"], GOLD, glow=True)
    log = f.box(360, 420, 220, 76, "Build log", ["their feedback, written", "down the same day"], VIOLET)
    f.arrow(one.right, batch.left, GOLD)
    f.arrow(batch.pt("bottom", 0.8), demo.top, PINK)
    f.arrow(demo.bottom, log.pt("top", 0.8), GOLD)
    f.arrow(log.pt("top", 0.2), batch.pt("bottom", 0.2), VIOLET, bend="line", label="next batch")
    f.lines(
        64,
        290,
        [
            "Batch 1: a script, real data",
            "and a baseline.",
            "",
            "Final demo, 10 minutes:",
            "problem, live path, metric",
            "vs baseline, one architecture",
            "picture, honest limits.",
        ],
        12.5,
        MUTED,
    )
    f.band(720, 108, 400, 420, "Choose the rung", CYAN, "the lowest that fits")
    rungs = [
        ("1 · Scripts", "one user, data in files"),
        ("2 · Local services", "another program must call it"),
        ("3 · Docker Compose", "a team, several services"),
        ("4 · Kubernetes", "many users, uptime matters"),
    ]
    for i, (name, when) in enumerate(rungs):
        f.box(740 + i * 40, 430 - i * 90, 250, 66, name, [when], CYAN, glow=i == 0)
    f.arrow((760, 420), (760, 170), CYAN, bend="line")
    return f.svg()


def m18() -> str:
    f = Fig(
        1160,
        540,
        "Document intelligence with scripts",
        "A page becomes a record. Checks and a confidence per field decide what a person must look at.",
    )
    typed = f.box(40, 130, 180, 70, "Typed PDF", ["has a text layer"], CYAN)
    scan = f.box(40, 222, 180, 70, "Scanned PDF", ["a picture only"], ORANGE)
    layer = f.box(270, 130, 190, 70, "Text layer", ["exact · confidence 1.0"], CYAN)
    ocr = f.box(270, 222, 190, 70, "OCR", ["RapidOCR · a score per line"], ORANGE)
    f.arrow(typed.right, layer.left, CYAN)
    f.arrow(scan.right, ocr.left, ORANGE)
    extract = f.box(
        510,
        160,
        200,
        100,
        "Extract",
        ["rules, or an LLM", "filling a Pydantic schema", "(module 05's ask_json)"],
        VIOLET,
    )
    f.arrow(layer.right, extract.pt("left", 0.3), CYAN)
    f.arrow(ocr.right, extract.pt("left", 0.7), ORANGE)
    checks = f.box(760, 160, 170, 100, "Validate", ["totals add up", "dates make sense", "customer in the CRM"], GREEN)
    f.arrow(extract.right, checks.left, VIOLET)
    conf = f.box(980, 160, 140, 100, "Confidence", ["per field:", "where it was read,", "did it pass?"], GOLD)
    f.arrow(checks.right, conf.left, GREEN)
    crm = f.store(980, 330, 140, 70, "CRM", "straight through", GREEN)
    f.arrow(conf.bottom, crm.top, GREEN, label="≥ 0.95", label_at=(1060, 304))
    person = f.person(800, 330, "A person", GOLD)
    f.arrow(
        conf.pt("bottom", 0.15),
        (person.cx + 24, person.y + 18),
        GOLD,
        via=[(1001, 300), (850, 300)],
        label="< 0.95",
        label_at=(925, 292),
    )
    f.arrow((person.cx + 26, person.y + 34), crm.left, GOLD, label="confirms or fixes")
    golden = f.box(510, 330, 200, 70, "documents.yaml", ["labelled: what is printed"], GOLD, mono=True)
    f.arrow((person.cx - 26, person.y + 30), golden.right, GOLD, dashed=True, label="corrections")
    f.band(40, 430, 1080, 84, "Eval", PINK, "make eval")
    f.lines(
        60,
        482,
        [
            "Per-field accuracy, exact after normalising  ·  calibration: are the trusted fields right, "
            "and do the wrong ones reach a person?  ·  a gate in thresholds.yaml"
        ],
        13,
        MUTED,
    )
    f.arrow(golden.bottom, (golden.cx, 430), PINK)
    return f.svg()


MODULE_FIGURES = {
    "00-environment": m00,
    "01-python-tooling": m01,
    "02-coding-agents": m02,
    "03-data-scripts": m03,
    "04-ml-scripts": m04,
    "05-llm-scripts": m05,
    "06-rag-scripts": m06,
    "07-agents-mcp-scripts": m07,
    "08-evals-scripts": m08,
    "10-first-microservice": m10,
    "11-microservices": m11,
    "12-docker-compose-app": m12,
    "13-data-platform": m13,
    "14-observability": m14,
    "15-security-cicd": m15,
    "16-kubernetes": m16,
    "17-capstone": m17,
    "18-document-intelligence": m18,
}
