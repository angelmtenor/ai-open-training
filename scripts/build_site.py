"""Build the static course site in docs/ and the module table in README.md.

Sources (edit these, never the output):
  curriculum.yaml            course map
  README.md                  home "about" content
  modules/*/README.md        one page per module
  assessment/questions.yaml  quiz bank (also -> assessment/quiz.md)
  modules/*/README.md        "Done when…" lists (also -> .github/ISSUE_TEMPLATE/progress.md)
  scripts/site/*             CSS and JS assets
  scripts/figures.py         SVG figures (-> docs/img/figures/): course map, module 09's design, drawing kit
  scripts/module_figures.py  one concept figure per module, drawn with that kit

Usage:
  uv run python scripts/build_site.py           # write docs/ and update README.md
  uv run python scripts/build_site.py --check   # exit 1 if anything is out of date
"""

from __future__ import annotations

import argparse
import html
import json
import random
import re
import sys
import unicodedata
from pathlib import Path, PurePosixPath

import markdown
import yaml
from figures import architecture, course_map
from module_figures import MODULE_FIGURES
from pygments.formatters import HtmlFormatter

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ASSETS_SRC = ROOT / "scripts" / "site"
FIGURES = DOCS / "img" / "figures"
TABLE_BEGIN = "<!-- BEGIN MODULE TABLE"
TABLE_END = "<!-- END MODULE TABLE -->"
RUNG_NUM = {"scripts": 1, "services": 2, "compose": 3, "k8s": 4}
STATUS = {"ready": ("✅", "ready"), "outline": ("📝", "outline"), "planned": ("⏳", "planned")}


# ── Helpers ──────────────────────────────────────────────────────────────────


def github_slug(value: str, separator: str = "-") -> str:
    """Heading anchors compatible with GitHub, so README links work on both."""
    value = unicodedata.normalize("NFKC", value).strip().lower()
    value = re.sub(r"<[^>]+>", "", value)
    value = re.sub(r"[^\w\- ]", "", value)
    return value.replace(" ", separator)


def compress_skills(skills: list[str]) -> str:
    """["3.1","3.2","3.3"] -> "3.1–3.3" (consecutive skills in the same area)."""
    out, run = [], []
    for s in skills:
        if run and s.split(".")[0] == run[-1].split(".")[0] and int(s.split(".")[1]) == int(run[-1].split(".")[1]) + 1:
            run.append(s)
            continue
        if run:
            out.append(run)
        run = [s]
    if run:
        out.append(run)
    return ", ".join(r[0] if len(r) < 3 else f"{r[0]}–{r[-1]}" for r in out)


def rung_label(runtimes: list[str]) -> str:
    nums = sorted(RUNG_NUM[r] for r in runtimes)
    if not nums:
        return "—"
    if len(nums) > 1 and nums == list(range(nums[0], nums[-1] + 1)):
        return f"{nums[0]}–{nums[-1]}"
    return ", ".join(map(str, nums))


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def inline_md(text: str) -> str:
    """Tiny inline markdown for YAML strings: `code`, **bold**, [link](url)."""
    t = esc(text)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)


# ── Loading ──────────────────────────────────────────────────────────────────


def load() -> tuple[dict, list[dict]]:
    cur = yaml.safe_load((ROOT / "curriculum.yaml").read_text(encoding="utf-8"))
    questions = yaml.safe_load((ROOT / "assessment" / "questions.yaml").read_text(encoding="utf-8"))
    ids = {m["id"] for m in cur["modules"]}
    for i, q in enumerate(questions):
        if q["module"] not in ids:
            sys.exit(f"questions.yaml #{i}: unknown module {q['module']}")
        if not 0 <= q["answer"] < len(q["options"]):
            sys.exit(f"questions.yaml #{i}: answer index out of range")
    for m in cur["modules"]:
        if not (ROOT / "modules" / m["slug"] / "README.md").exists():
            sys.exit(f"missing modules/{m['slug']}/README.md")
    return cur, questions


# ── Markdown rendering with link rewriting ───────────────────────────────────


IMAGES: dict[Path, Path] = {}  # docs/img/... -> source image, filled while rendering pages
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp")


def make_link_rewriter(cur: dict, source_dir: PurePosixPath, page_depth: int):
    """Return a function mapping a README-relative href to a site href."""
    repo = cur["repo_url"].rstrip("/")
    up = "../" * page_depth  # from the page back to docs/

    def rewrite(href: str) -> str:
        if re.match(r"^(https?:|mailto:|#)", href):
            return href
        path, _, anchor = href.partition("#")
        frag = f"#{anchor}" if anchor else ""
        parts: list[str] = []
        for p in (source_dir / path).parts:
            if p == "..":
                if parts:
                    parts.pop()
            elif p != ".":
                parts.append(p)
        target = "/".join(parts)
        if m := re.fullmatch(r"modules/([^/]+)/README\.md", target):
            return f"{up}modules/{m.group(1)}.html{frag}"
        if target == "README.md":
            return f"{up}index.html{frag}"
        if target.startswith("docs/"):
            return f"{up}{target[5:]}{frag}"
        if target.lower().endswith(IMAGE_EXT) and (ROOT / target).is_file():
            # Images are copied into the site, so pages work offline and on GitHub Pages.
            IMAGES[DOCS / "img" / target] = ROOT / target
            return f"{up}img/{target}"
        kind = "tree" if (ROOT / target).is_dir() else "blob"
        return f"{repo}/{kind}/main/{target}{frag}"

    return rewrite


MERMAID_BLOCK = re.compile(r"^```mermaid\n(.*?)^```$", re.S | re.M)
MERMAID_JS = (
    '<script type="module">import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";'
    'mermaid.initialize({startOnLoad: true, theme: "default"});</script>'
)


def render_md(text: str, rewrite, task_prefix: str = "") -> str:
    # Mermaid blocks become <pre class="mermaid">, drawn in the browser by mermaid.js.
    text = MERMAID_BLOCK.sub(lambda m: f'<pre class="mermaid">{esc(m.group(1))}</pre>', text)
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "codehilite", "toc", "sane_lists", "md_in_html"],
        extension_configs={
            "codehilite": {"guess_lang": False, "css_class": "highlight"},
            "toc": {"slugify": github_slug, "permalink": False},
        },
    )
    body = md.convert(text)
    body = re.sub(r'href="([^"]+)"', lambda m: f'href="{esc(rewrite(html.unescape(m.group(1))))}"', body)
    body = re.sub(r'src="([^"]+)"', lambda m: f'src="{esc(rewrite(html.unescape(m.group(1))))}"', body)
    counter = iter(range(10_000))

    def task(m: re.Match) -> str:
        checked = " checked" if m.group(1).lower() == "x" else ""
        key = f"{task_prefix}:{next(counter)}"
        return f'<li class="task"><label><input type="checkbox" data-key="{key}"{checked}> '

    body = re.sub(r"<li>\s*\[([ xX])\]\s*", task, body)
    # Add the closing </label> before </li> for task items (simple, since items are one line).
    body = re.sub(r'(<li class="task"><label>.*?)(</li>)', r"\1</label>\2", body, flags=re.S)
    return body


# ── Page shell ───────────────────────────────────────────────────────────────


def page(cur: dict, title: str, body: str, depth: int, active: str = "", extra_js: str = "") -> str:
    up = "../" * depth
    nav = [
        ("index.html", "Home", "home"),
        ("modules/00-environment.html", "Modules", "modules"),
        ("assessment.html", "Self-assessment", "assessment"),
    ]
    links = "".join(
        f'<a href="{up}{href}"{" aria-current=page" if key == active else ""}>{label}</a>' for href, label, key in nav
    )
    scripts = f'<script src="{up}assets/app.js"></script>' + extra_js
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · {esc(cur["title"])}</title>
<meta name="description" content="{esc(cur["tagline"])} {esc(cur["family"]["tagline"])}">
<link rel="stylesheet" href="{up}assets/style.css">
</head>
<body>
<header class="topbar">
  <a class="brand" href="{up}index.html"><span class="logo" aria-hidden="true">◆</span> {esc(cur["title"])}</a>
  <nav>{links}<a href="{esc(cur["repo_url"])}">GitHub</a></nav>
</header>
{body}
<footer class="footer">
  <p>{esc(cur["title"])} · MIT licence · Mapped to DeepLearning.AI's
  <a href="{esc(cur["skills_map"]["source"])}">AI Engineering Skills Map</a> ·
  <a href="{esc(cur["repo_url"])}">Source on GitHub</a></p>
  <p>The AI Open family: {family_links(cur)}</p>
  <p>{esc(cur["family"]["note"])}</p>
</footer>
{scripts}
</body>
</html>
"""


def family_links(cur: dict) -> str:
    """The four AI Open repositories, each linked with its role, for the footer."""
    return " · ".join(
        f'<a href="{esc(m["url"])}">{esc(m["name"])}</a> ({esc(m["role"])})' for m in cur["family"]["members"]
    )


def status_badge(status: str) -> str:
    _, label = STATUS[status]
    return f'<span class="badge badge-{status}">{label}</span>'


def module_meta(m: dict, cur: dict) -> str:
    skills_names = {k: v for a in cur["skills_map"]["areas"] for k, v in a["skills"].items()}
    chips = "".join(f'<span class="chip" title="{esc(skills_names[s])}">{s}</span>' for s in m["skills"])
    return (
        f'<div class="meta">{status_badge(m["status"])}'
        f'<span class="pill">Level {m["level"]}</span><span class="pill">Rung {rung_label(m["runtimes"])}</span>'
        f'<span class="pill">~{m["hours"]} h</span>{chips}</div>'
    )


# ── Pages ────────────────────────────────────────────────────────────────────


def build_module_pages(cur: dict) -> dict[Path, str]:
    out = {}
    mods = cur["modules"]
    levels = {lv["id"]: lv for lv in cur["levels"]}
    for i, m in enumerate(mods):
        src = ROOT / "modules" / m["slug"] / "README.md"
        rewrite = make_link_rewriter(cur, PurePosixPath("modules", m["slug"]), page_depth=1)
        body = render_md(src.read_text(encoding="utf-8"), rewrite, task_prefix=m["slug"])
        # Insert the meta row right after the H1.
        body = re.sub(r"(</h1>)", r"\1" + module_meta(m, cur).replace("\\", "\\\\"), body, count=1)

        side = []
        for lv in cur["levels"]:
            items = "".join(
                f'<li><a href="{x["slug"]}.html"{" aria-current=page" if x is m else ""}>'
                f'<span class="num">{x["id"]}</span> {esc(x["title"])}'
                f"{'' if x['status'] == 'ready' else ' <span class=tag>outline</span>'}</a></li>"
                for x in mods
                if x["level"] == lv["id"]
            )
            side.append(f'<p class="side-level">Level {lv["id"]} · {esc(lv["name"])}</p><ul>{items}</ul>')
        prev_link = (
            f'<a class="prev" href="{mods[i - 1]["slug"]}.html">← {mods[i - 1]["id"]} {esc(mods[i - 1]["title"])}</a>'
            if i
            else "<span></span>"
        )
        next_link = (
            f'<a class="next" href="{mods[i + 1]["slug"]}.html">{mods[i + 1]["id"]} {esc(mods[i + 1]["title"])} →</a>'
            if i + 1 < len(mods)
            else "<span></span>"
        )
        content = f"""<div class="layout">
<aside class="sidebar"><p class="side-title">{esc(levels[m["level"]]["name"])}</p>{"".join(side)}</aside>
<main class="content prose" data-module="{m["slug"]}">
{body}
<nav class="pager">{prev_link}{next_link}</nav>
</main>
</div>"""
        extra = MERMAID_JS if 'class="mermaid"' in body else ""
        out[DOCS / "modules" / f"{m['slug']}.html"] = page(
            cur, f"{m['id']} {m['title']}", content, 1, "modules", extra_js=extra
        )
    return out


def build_index(cur: dict) -> str:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    about_md = readme[readme.index("## About this course") : readme.index("## Who it is for")]
    rewrite = make_link_rewriter(cur, PurePosixPath("."), page_depth=0)
    about_html = render_md(about_md, rewrite)
    mods = cur["modules"]
    skills_names = {k: v for a in cur["skills_map"]["areas"] for k, v in a["skills"].items()}

    rungs = "".join(
        f'<div class="card rung"><p class="rung-name">{esc(r["name"])}</p><p>{inline_md(r["how"])}</p>'
        f'<p class="muted small">{esc(r["needs"])}</p></div>'
        for r in cur["runtimes"]
    )
    scenarios = "".join(
        f'<div class="card"><p class="card-title"><code>{esc(s["id"])}</code> {esc(s["name"])}</p>'
        f'<p>{inline_md(s["summary"])}</p><p class="muted small">Uses: {", ".join(s["uses"])}</p></div>'
        for s in cur["scenarios"]
    )
    levels_html = []
    for lv in cur["levels"]:
        cards = "".join(
            f'<a class="card module-card" href="modules/{m["slug"]}.html">'
            f'<p class="card-top"><span class="num">{m["id"]}</span>{status_badge(m["status"])}</p>'
            f'<p class="card-title">{esc(m["title"])}</p><p class="small">{inline_md(m["summary"])}</p>'
            f'<p class="muted small">Rung {rung_label(m["runtimes"])} · ~{m["hours"]} h · '
            f"Skills {esc(compress_skills(m['skills']))}</p></a>"
            for m in mods
            if m["level"] == lv["id"]
        )
        hours = sum(m["hours"] for m in mods if m["level"] == lv["id"])
        levels_html.append(
            f'<section class="level"><h3>Level {lv["id"]} — {esc(lv["name"])} '
            f'<span class="muted small">~{hours} h</span></h3>'
            f'<p class="muted">{esc(lv["summary"])}</p><div class="grid">{cards}</div></section>'
        )
    coverage = []
    for area in cur["skills_map"]["areas"]:
        rows = "".join(
            f"<tr><td><span class=chip>{sid}</span> {esc(name)}</td><td>"
            + " ".join(
                f'<a class="mod-link" href="modules/{m["slug"]}.html">{m["id"]}</a>' for m in mods if sid in m["skills"]
            )
            + "</td></tr>"
            for sid, name in area["skills"].items()
        )
        coverage.append(
            f'<div class="card"><p class="card-title">{area["id"]}. {esc(area["name"])}</p><table class="cov">{rows}</table></div>'
        )
    total = sum(m["hours"] for m in mods)
    ready = sum(m["status"] == "ready" for m in mods)
    progress = "every module ready" if ready == len(mods) else f"{ready} ready, more in progress"
    del skills_names
    body = f"""<main>
<section class="hero">
  <p class="eyebrow">Open course · {len(mods)} modules · ~{total} hours · {progress}</p>
  <h1>{esc(cur["title"])}</h1>
  <p class="eyebrow">{esc(cur["family"]["tagline"])}</p>
  <p class="lead">{esc(cur["tagline"])} From plain Python scripts to microservices, Docker Compose and Kubernetes,
  with data, ML, LLMs, RAG, agents, evals, observability and security, built on one realistic case study.</p>
  <p class="cta"><a class="btn primary" href="modules/00-environment.html">Start with module 00</a>
  <a class="btn" href="assessment.html">Take the self-assessment</a>
  <a class="btn" href="{esc(cur["repo_url"])}">View on GitHub</a></p>
</section>

<section class="wrap"><h2>The path</h2>
<figure class="figure"><img src="img/figures/course-map.svg" alt="Course map: 18 modules in four levels"></figure>
{"".join(levels_html)}</section>

<section class="wrap"><h2>The runtime ladder</h2>
<p class="muted">The same code climbs four rungs. Every AI idea is learned first at the lowest one.</p>
<div class="grid four">{rungs}</div></section>

<section class="wrap"><h2>Case study: {esc(cur["case_study"]["name"])}</h2>
<p>{esc(cur["case_study"]["summary"])}</p><div class="grid three">{scenarios}</div></section>

<section class="wrap"><h2>Skills Map coverage</h2>
<p class="muted">Every sub-skill of DeepLearning.AI's <a href="{esc(cur["skills_map"]["source"])}">AI Engineering Skills Map</a>,
and the modules that train it.</p><div class="grid two">{"".join(coverage)}</div></section>

<section class="wrap prose about">{about_html}</section>
</main>"""
    return page(cur, "Home", body, 0, "home")


def build_assessment(cur: dict, questions: list[dict]) -> str:
    mod_by_id = {m["id"]: m for m in cur["modules"]}
    data = {
        "questions": [
            {
                "module": q["module"],
                "level": mod_by_id[q["module"]]["level"],
                "area": mod_by_id[q["module"]]["skills"][0].split(".")[0],
                "q": q["q"],
                "options": q["options"],
                "answer": q["answer"],
                "explain": q["explain"],
            }
            for q in questions
        ],
        "modules": {m["id"]: {"title": m["title"], "slug": m["slug"], "level": m["level"]} for m in cur["modules"]},
        "levels": {str(lv["id"]): lv["name"] for lv in cur["levels"]},
        "areas": {a["id"]: a["name"] for a in cur["skills_map"]["areas"]},
    }
    options = "".join(
        f'<option value="{lv["id"]}">Level {lv["id"]} — {esc(lv["name"])}</option>' for lv in cur["levels"]
    )
    body = f"""<main class="wrap narrow">
<h1>Self-assessment</h1>
<p class="lead">{len(questions)} questions, about judgement rather than memory. Use it to find where to start, or to
check a level before moving on. It runs entirely in your browser and sends nothing anywhere.</p>
<div class="card controls">
  <label>Questions <select id="scope"><option value="all">All levels (placement)</option>{options}</select></label>
  <button class="btn primary" id="start">Start</button>
</div>
<form id="quiz" hidden></form>
<div id="result" hidden></div>
<p class="muted small">Grading rubrics for labs and the capstone: <a href="{esc(cur["repo_url"])}/blob/main/assessment/README.md">assessment/README.md</a>.</p>
</main>
<script id="quiz-data" type="application/json">{json.dumps(data, ensure_ascii=False).replace("</", "<\\/")}</script>"""
    return page(cur, "Self-assessment", body, 0, "assessment", '<script src="assets/assessment.js"></script>')


def build_readme_table(cur: dict) -> str:
    rows = []
    for lv in cur["levels"]:
        rows += [f"### Level {lv['id']} — {lv['name']}", "", f"*{lv['summary']}*", ""]
        rows += ["| # | Module | Rung | Hours | Skills Map | Status |", "|---|---|---|---|---|---|"]
        for m in (m for m in cur["modules"] if m["level"] == lv["id"]):
            icon, label = STATUS[m["status"]]
            rows.append(
                f"| {m['id']} | [{m['title']}](modules/{m['slug']}/README.md) | {rung_label(m['runtimes'])} "
                f"| {m['hours']} | {compress_skills(m['skills'])} | {icon} {label} |"
            )
        rows.append("")
    return "\n".join(rows).rstrip() + "\n"


def updated_readme(cur: dict) -> str:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    start = text.index(TABLE_BEGIN)
    start = text.index("\n", start) + 1
    end = text.index(TABLE_END)
    return text[:start] + build_readme_table(cur) + text[end:]


# ── GitHub-native assessment: quiz.md and the progress issue template ───────

LETTERS = "ABCDEFGH"


def md_text(text: str) -> str:
    """Escape angle brackets so GitHub does not treat `<you>` as an HTML tag."""
    return str(text).replace("<", "&lt;").replace(">", "&gt;")


def shuffled_options(q: dict, n: int) -> tuple[list[str], str]:
    """Options in a stable pseudo-random order (seeded per question), and the correct letter."""
    order = list(range(len(q["options"])))
    random.Random(f"{q['module']}-{n}").shuffle(order)
    return [q["options"][k] for k in order], LETTERS[order.index(q["answer"])]


def build_quiz_md(cur: dict, questions: list[dict]) -> str:
    mods = {m["id"]: m for m in cur["modules"]}
    lines = [
        "# Self-assessment quiz",
        "",
        "<!-- Generated by `make site` from assessment/questions.yaml — do not edit by hand. -->",
        "",
        "Answer each question on paper (or in your head) **before** opening its answer. Count your correct",
        "answers per level and use the table at the end to decide where to start.",
        "",
        "> Prefer clicking? The interactive version (shuffled options, automatic scoring) is",
        "> [`docs/assessment.html`](../docs/assessment.html): open it from a local clone in any browser.",
        "",
    ]
    n = 0
    for lv in cur["levels"]:
        qs = [q for q in questions if mods[q["module"]]["level"] == lv["id"]]
        lines += [f"## Level {lv['id']} — {lv['name']} ({len(qs)} questions)", ""]
        for q in qs:
            n += 1
            m = mods[q["module"]]
            options, letter = shuffled_options(q, n)
            lines += [f"**{n}. {md_text(q['q'])}** <sub>module {m['id']}</sub>", ""]
            lines += [f"- **{LETTERS[i]})** {md_text(opt)}" for i, opt in enumerate(options)]
            lines += [
                "",
                "<details><summary>Show answer</summary>",
                "",
                f"**{letter}.** {md_text(q['explain'])} → [Module {m['id']}: {m['title']}](../modules/{m['slug']}/README.md)",
                "",
                "</details>",
                "",
            ]
    lines += [
        "## Your score",
        "",
        "| Level | Questions | Your correct answers | 70% means |",
        "|---|---|---|---|",
    ]
    for lv in cur["levels"]:
        total = sum(mods[q["module"]]["level"] == lv["id"] for q in questions)
        lines.append(f"| {lv['id']} — {lv['name']} | {total} | | {-(-total * 7 // 10)} or more |")
    lines += [
        "",
        "**Where to start:** take the lowest level where you scored under 70%, and start at the module of the",
        "first question you missed in that level. If you are above 70% everywhere, go to the capstone",
        "(module 17) and use the other modules to fill gaps.",
        "",
        "Record your scores in your **progress issue** (see [How to track your progress](README.md#track-your-progress)).",
        "",
    ]
    return "\n".join(lines)


def done_when(slug: str) -> list[str]:
    """The checklist items of a module's "Done when…" section, without the "- [ ] " prefix."""
    text = (ROOT / "modules" / slug / "README.md").read_text(encoding="utf-8")
    m = re.search(r"^## Done when…\s*\n(.*?)(?=^## |\Z)", text, flags=re.S | re.M)
    if not m:
        sys.exit(f"modules/{slug}/README.md has no '## Done when…' section")
    return re.findall(r"^- \[[ xX]\] (.+)$", m.group(1), flags=re.M)


def build_progress_template(cur: dict) -> str:
    repo = cur["repo_url"].rstrip("/")
    lines = [
        "---",
        "name: My progress",
        "about: Track your progress through the course. Tick boxes as you go; GitHub shows the total.",
        f'title: "My progress — {cur["title"]}"',
        "labels: [progress]",
        "---",
        "",
        '<!-- Generated by `make site` from each module\'s "Done when…" section — do not edit by hand. -->',
        "",
        "Tick a box when it is true. GitHub saves every click and shows the total in the issue list.",
        "Edit the issue to fill in quiz scores and notes.",
        "",
        "## Self-assessment",
        "",
        f"Quiz: [questions with answers]({repo}/blob/main/assessment/quiz.md)",
        "",
        "| When | Level 0 | Level 1 | Level 2 | Level 3 |",
        "|---|---|---|---|---|",
        "| Start of course | | | | |",
        "| End of course | | | | |",
        "",
    ]
    for lv in cur["levels"]:
        lines += [f"## Level {lv['id']} — {lv['name']}", ""]
        for m in (m for m in cur["modules"] if m["level"] == lv["id"]):
            url = f"{repo}/blob/main/modules/{m['slug']}/README.md"
            lines += [f"### [{m['id']} — {m['title']}]({url})", ""]
            lines += [f"- [ ] {item}" for item in done_when(m["slug"])]
            lines += ["", "Notes:", ""]
    lines += [
        "## Capstone",
        "",
        "- [ ] One-page brief shared",
        "- [ ] MVP demo done",
        "- [ ] Graded with the capstone rubric",
        "",
    ]
    return "\n".join(lines)


def pygments_css() -> str:
    """Light code colours only: the site uses the White Tron theme in every colour scheme."""
    return (
        "/* Generated by build_site.py from a Pygments style */\n"
        + HtmlFormatter(style="default").get_style_defs(".highlight")
        + "\n"
    )


# ── Main ─────────────────────────────────────────────────────────────────────


def outputs() -> dict[Path, str | bytes]:
    cur, questions = load()
    files: dict[Path, str | bytes] = dict(build_module_pages(cur))
    files[DOCS / "index.html"] = build_index(cur)
    files[DOCS / "assessment.html"] = build_assessment(cur, questions)
    files[DOCS / "assets" / "pygments.css"] = pygments_css()
    for asset in sorted(ASSETS_SRC.iterdir()):
        files[DOCS / "assets" / asset.name] = asset.read_text(encoding="utf-8")
    files[DOCS / ".nojekyll"] = ""
    files[FIGURES / "course-map.svg"] = course_map(cur)
    design = yaml.safe_load((ROOT / "modules" / "09-architecture" / "lab" / "architecture.yaml").read_text("utf-8"))
    files[FIGURES / "09-architecture.svg"] = architecture(design)
    for slug, draw in MODULE_FIGURES.items():
        files[FIGURES / f"{slug}.svg"] = draw()
    files[ROOT / "README.md"] = updated_readme(cur)
    files[ROOT / "assessment" / "quiz.md"] = build_quiz_md(cur, questions)
    files[ROOT / ".github" / "ISSUE_TEMPLATE" / "progress.md"] = build_progress_template(cur)
    for dest, src in IMAGES.items():
        files[dest] = src.read_bytes()
    return files


def as_bytes(content: str | bytes) -> bytes:
    return content if isinstance(content, bytes) else content.encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="fail if any output is out of date")
    args = parser.parse_args()
    files = outputs()
    stale = [p for p, c in files.items() if not p.exists() or p.read_bytes() != as_bytes(c)]
    expected = set(files)
    orphans = [p for p in DOCS.rglob("*") if p.is_file() and p not in expected]
    if args.check:
        for p in stale + orphans:
            print(f"out of date: {p.relative_to(ROOT)}")
        if stale or orphans:
            print("Run `make site` and commit the result.")
            return 1
        print("✓ site is up to date")
        return 0
    for p in orphans:
        p.unlink()
    for p in stale:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(as_bytes(files[p]))
    print(f"✓ site built: {len(files) - 1} files in docs/ ({len(stale)} updated, {len(orphans)} removed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
