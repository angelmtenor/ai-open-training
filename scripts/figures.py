"""Course figures as SVG, generated from data so they never drift from it.

Called by build_site.py (`make site`); the SVGs land in docs/img/figures/ and READMEs embed them
from there, so the same file shows on GitHub and on the site.

  course_map(cur)          the modules by level, from curriculum.yaml
  architecture(design)     the CRM Copilot by layer with one flow lit, from module 09's architecture.yaml

Every figure carries its own dark background, so it reads the same in GitHub's light and dark themes.
"""

from __future__ import annotations

import html
import itertools
import textwrap

# ── Theme ────────────────────────────────────────────────────────────────────

FONT = "Inter, 'Segoe UI', system-ui, -apple-system, Roboto, Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', 'SFMono-Regular', Menlo, Consolas, monospace"
BG = "#0b1020"
CARD = "#131b33"
TEXT = "#f1f5ff"
MUTED = "#9aa8c7"
FAINT = "#56648a"
LINE = "#33405f"
HIGHLIGHT = "#facc15"
LEVEL_COLORS = ["#38bdf8", "#a78bfa", "#34d399", "#f472b6"]
LAYER_COLORS = {
    "edge": "#38bdf8",
    "apps": "#a78bfa",
    "domain": "#34d399",
    "ai": "#f472b6",
    "state": "#fb923c",
}
RUNGS = ["scripts", "services", "compose", "k8s"]
RUNG_NAMES = ["Scripts", "Local services", "Docker Compose", "Kubernetes"]


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def text(x: float, y: float, s: object, size: float = 14, fill: str = TEXT, weight: int = 400, **attrs: object) -> str:
    extra = "".join(f' {k.rstrip("_").replace("_", "-")}="{esc(v)}"' for k, v in attrs.items())
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" fill="{fill}"{extra}>{esc(s)}</text>'
    )


def svg(width: int, height: int, label: str, body: list[str], defs: str = "") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'font-family="{esc(FONT)}" role="img" aria-label="{esc(label)}">\n'
        f"<title>{esc(label)}</title>\n<defs>{defs}</defs>\n"
        f'<rect width="{width}" height="{height}" rx="18" fill="{BG}"/>\n' + "\n".join(body) + "\n</svg>\n"
    )


def arrow_marker(mid: str, color: str, size: float = 7) -> str:
    return (
        f'<marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="{size}" markerHeight="{size}" '
        f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{color}"/></marker>'
    )


# ── Course map ───────────────────────────────────────────────────────────────


def course_map(cur: dict) -> str:
    """Four rows (levels) of module cards, each showing its hours and the runtime rungs it uses."""
    mods, levels = cur["modules"], cur["levels"]
    m, gap = 40, 22
    per_row = max(sum(x["level"] == lv["id"] for x in mods) for lv in levels)
    cw = (1120 - 2 * m - 5 * gap) / 6  # six cards fill 1120 px; a longer row widens the map, never the cards
    w = max(1120, round(2 * m + per_row * cw + (per_row - 1) * gap))
    ch = 124
    total = sum(x["hours"] for x in mods)

    defs = [arrow_marker(f"lv{i}", c) for i, c in enumerate(LEVEL_COLORS)]
    defs += [
        f'<linearGradient id="g{i}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{c}" stop-opacity="0.28"/><stop offset="0.6" stop-color="{c}" stop-opacity="0"/>'
        f"</linearGradient>"
        for i, c in enumerate(LEVEL_COLORS)
    ]
    defs.append(
        '<linearGradient id="bar" x1="0" y1="0" x2="1" y2="0">'
        + "".join(
            f'<stop offset="{i / (len(LEVEL_COLORS) - 1):.2f}" stop-color="{c}"/>' for i, c in enumerate(LEVEL_COLORS)
        )
        + "</linearGradient>"
    )

    out = [
        text(m, 58, cur["title"], 30, TEXT, 800, letter_spacing="-0.5"),
        text(
            m,
            86,
            f"{len(mods)} modules · ~{total} hours · four levels · one product, the {cur['case_study']['name']}, "
            "from scripts to Kubernetes",
            15,
            MUTED,
        ),
        f'<rect x="{m}" y="104" width="{w - 2 * m}" height="4" rx="2" fill="url(#bar)"/>',
    ]
    y = 144
    for li, lv in enumerate(levels):
        color = LEVEL_COLORS[li % len(LEVEL_COLORS)]
        row = [x for x in mods if x["level"] == lv["id"]]
        hours = sum(x["hours"] for x in row)
        out.append(
            f'<text x="{m}" y="{y}" font-size="17" font-weight="700" fill="{TEXT}">'
            f'<tspan font-size="13" font-weight="800" fill="{color}" letter-spacing="2">LEVEL {lv["id"]}</tspan>'
            f'<tspan dx="10">{esc(lv["name"])}</tspan>'
            f'<tspan dx="10" font-size="14" font-weight="600" fill="{MUTED}">~{hours} h</tspan></text>'
        )
        out.append(text(m, y + 22, lv["summary"], 13, MUTED))
        top = y + 38
        for i, mod in enumerate(row):
            x = m + i * (cw + gap)
            out.append(f'<rect x="{x:.1f}" y="{top}" width="{cw:.1f}" height="{ch}" rx="12" fill="{CARD}"/>')
            out.append(
                f'<rect x="{x:.1f}" y="{top}" width="{cw:.1f}" height="{ch}" rx="12" fill="url(#g{li})" '
                f'stroke="{color}" stroke-opacity="0.55" stroke-width="1.3"'
                + (' stroke-dasharray="6 4"/>' if mod.get("optional") else "/>")
            )
            out.append(text(x + 14, top + 30, mod["id"], 22, color, 800, font_family=MONO))
            out.append(text(x + cw - 14, top + 27, f"{mod['hours']} h", 12, MUTED, 600, text_anchor="end"))
            for k, line in enumerate(textwrap.wrap(mod["title"], 17)[:3]):
                out.append(text(x + 14, top + 54 + k * 18, line, 14, TEXT, 650))
            for r, rung in enumerate(RUNGS):
                used = rung in mod["runtimes"]
                fill = color if used else "none"
                stroke = color if used else FAINT
                out.append(
                    f'<circle cx="{x + 19 + r * 14:.1f}" cy="{top + ch - 16}" r="4.5" fill="{fill}" stroke="{stroke}"/>'
                )
            if i:
                x0 = x - gap + 4
                out.append(
                    f'<path d="M{x0:.1f},{top + ch / 2} h{gap - 9}" stroke="{color}" stroke-opacity="0.7" '
                    f'stroke-width="1.6" marker-end="url(#lv{li})"/>'
                )
        y = top + ch + 46

    # Legend: what the four dots mean.
    ly = y - 12
    out.append(text(m, ly, "Runtime rungs a module runs on:", 13, MUTED, 600))
    x = m + 262
    for r, name in enumerate(RUNG_NAMES):
        for d in range(4):
            fill = TEXT if d == r else "none"
            stroke = TEXT if d == r else FAINT
            out.append(f'<circle cx="{x + 5 + d * 12}" cy="{ly - 5}" r="4" fill="{fill}" stroke="{stroke}"/>')
        out.append(text(x + 56, ly, f"{r + 1} {name}", 13, TEXT))
        x += 56 + len(name) * 7.6 + 40
    height = ly + 30
    return svg(w, int(height), f"{cur['title']}: course map", out, "".join(defs))


# ── Architecture (module 09) ─────────────────────────────────────────────────

# Column of each node (0–4). Rows come from the layers; only the left-right order is hand-tuned,
# to keep the lit flow free of crossings. A node missing here gets the next free column.
ARCH_COLUMNS = {
    "account-manager": 1,
    "proxy": 1,
    "web": 0,
    "chat": 2,
    "crm-mcp": 3,
    "course-mcp": 4,
    "crm-api": 1,
    "prediction": 0,
    "llm-gateway": 2,
    "rag": 3.5,
    "models": 0,
    "crm-db": 1,
    "llm-provider": 2,
    "vectors": 3.5,
}


def architecture(design: dict, flow: str = "insight") -> str:
    """The design by layer: cards, faint arrows for every call, one flow lit and numbered."""
    w = 1180
    left, label_w = 30, 118
    x0 = left + label_w + 14
    pitch = (w - x0 - 30) / 5
    cw, chh = pitch - 26, 66
    band_h, band_gap = 104, 14

    rows = [*design["layers"], "state"]
    row_y = {r: 196 + i * (band_h + band_gap) for i, r in enumerate(rows)}

    def cx(col: float) -> float:
        return x0 + pitch / 2 + col * pitch

    nodes: dict[str, dict] = {}
    used: dict[str, set] = {r: set() for r in rows}

    def place(name: str, row: str, kind: str, **info: object) -> None:
        col = ARCH_COLUMNS.get(name)
        if col is None:
            col = next(c for c in range(5) if c not in used[row])
        used[row].add(col)
        top = row_y[row] + (band_h - chh) / 2 if row in row_y else 112
        nodes[name] = {"x": cx(col), "top": top, "bottom": top + chh, "row": row, "kind": kind, **info}

    for name, s in design["services"].items():
        place(name, s["layer"], "service", tech=s.get("tech", ""), module=s.get("module"))
    for name, s in design["stores"].items():
        place(name, "state", "store", tech=s.get("tech", ""))
    for name in design.get("external", {}):
        place(name, "state", "external", tech="Claude API or Ollama")
    for name in design.get("people", {}):
        col = ARCH_COLUMNS.get(name, 1)
        nodes[name] = {"x": cx(col), "top": 112, "bottom": 158, "row": "people", "kind": "person"}

    # Edges: every call, each owned store, and the people's entry points.
    edges: list[tuple[str, str, str, str]] = []  # (from, to, style, timeout)
    for name, s in design["services"].items():
        edges += [(name, c["to"], "call", f"{c['timeout']} s") for c in s.get("calls", [])]
        edges += [(name, st, "owns", "") for st in s.get("stores", [])]
    for name, p in design.get("people", {}).items():
        edges += [(name, u, "call", "") for u in p.get("uses", [])]

    steps = []
    for step in design["flows"][flow]["steps"]:
        ((pair, what),) = step.items()
        a, b = (p.strip() for p in pair.split("->"))
        steps.append((a, b, what))
    lit = {(a, b): i + 1 for i, (a, b, _) in enumerate(steps)}

    def path(a: str, b: str) -> tuple[str, tuple[float, float]]:
        na, nb = nodes[a], nodes[b]
        if na["row"] == nb["row"]:
            if abs(na["x"] - nb["x"]) <= pitch * 1.6:  # neighbours: side to side
                sgn = 1 if nb["x"] > na["x"] else -1
                xa, xb, y = na["x"] + sgn * cw / 2, nb["x"] - sgn * cw / 2, na["top"] + chh / 2
                return f"M{xa:.1f},{y:.1f} L{xb:.1f},{y:.1f}", ((xa + xb) / 2, y)
            ya, xa, xb = na["top"], na["x"], nb["x"]  # far apart in one row: an arc over the cards in between
            return (
                f"M{xa:.1f},{ya:.1f} C{xa:.1f},{ya - 34:.1f} {xb:.1f},{ya - 34:.1f} {xb:.1f},{ya:.1f}",
                ((xa + xb) / 2, ya - 26),
            )
        ya, yb = na["bottom"], nb["top"]
        if na["row"] in row_y and nb["row"] in row_y and abs(na["x"] - nb["x"]) > 1:
            skipped = rows.index(nb["row"]) - rows.index(na["row"]) - 1
            if skipped > 0:  # skips a layer: run along the gap under the source band, not behind its cards
                gy, r = row_y[na["row"]] + band_h + band_gap / 2, 8
                sgn = 1 if nb["x"] > na["x"] else -1
                return (
                    f"M{na['x']:.1f},{ya:.1f} V{gy - r:.1f} Q{na['x']:.1f},{gy:.1f} {na['x'] + sgn * r:.1f},{gy:.1f} "
                    f"H{nb['x'] - sgn * r:.1f} Q{nb['x']:.1f},{gy:.1f} {nb['x']:.1f},{gy + r:.1f} V{yb:.1f}",
                    ((na["x"] + nb["x"]) / 2, gy),
                )
        dy = (yb - ya) / 2
        mid = ((na["x"] + nb["x"]) / 2, (ya + yb) / 2)
        return (
            f"M{na['x']:.1f},{ya:.1f} C{na['x']:.1f},{ya + dy:.1f} {nb['x']:.1f},{yb - dy:.1f} {nb['x']:.1f},{yb:.1f}",
            mid,
        )

    height = row_y["state"] + band_h + 60 + 34 + len(steps) * 27 + 20
    defs = arrow_marker("faint", "#7d8bb0") + arrow_marker("lit", HIGHLIGHT, 6)
    out = [
        text(40, 54, f"{design['name']}: the architecture", 28, TEXT, 800, letter_spacing="-0.5"),
        text(
            40,
            82,
            "Generated from modules/09-architecture/lab/architecture.yaml · a call may go down a layer, never up",
            14,
            MUTED,
        ),
    ]
    # Legend, top right.
    lx = w - 360
    out += [
        f'<path d="M{lx},48 h34" stroke="#7d8bb0" stroke-width="1.5" marker-end="url(#faint)"/>',
        text(lx + 44, 52, "call", 13, MUTED),
        f'<path d="M{lx + 90},48 h34" stroke="#7d8bb0" stroke-width="1.5" stroke-dasharray="4 4"/>',
        text(lx + 134, 52, "owns its store", 13, MUTED),
        f'<path d="M{lx},76 h34" stroke="{HIGHLIGHT}" stroke-width="3" marker-end="url(#lit)"/>',
        text(lx + 44, 80, f"the {flow} flow, step by step", 13, HIGHLIGHT, 600),
    ]

    # Bands. In the state row, leave a gap around anything external.
    gaps = [n["x"] for n in nodes.values() if n["kind"] == "external"]
    for r in rows:
        color = LAYER_COLORS.get(r, MUTED)
        y = row_y[r]
        spans, start = [], left
        for gx in sorted(gaps if r == "state" else []):
            spans.append((start, gx - cw / 2 - 12))
            start = gx + cw / 2 + 12
        spans.append((start, w - 30))
        for a, b in spans:
            out.append(
                f'<rect x="{a:.1f}" y="{y}" width="{b - a:.1f}" height="{band_h}" rx="14" fill="{color}" '
                f'fill-opacity="0.06" stroke="{color}" stroke-opacity="0.35"/>'
            )
        out.append(text(left + 18, y + 30, r.upper(), 15, color, 800, letter_spacing="1.5"))
        blurb = design["layers"].get(r, "Owned by exactly one service each")
        for k, line in enumerate(textwrap.wrap(blurb, 16)[:3]):
            out.append(text(left + 18, y + 52 + k * 15, line, 11.5, MUTED))

    # Faint edges first, then the lit ones on top.
    for a, b, style, _ in edges:
        if (a, b) in lit:
            continue
        d, _ = path(a, b)
        if style == "owns":
            out.append(f'<path d="{d}" fill="none" stroke="#7d8bb0" stroke-width="1.4" stroke-dasharray="4 4"/>')
        else:
            out.append(
                f'<path d="{d}" fill="none" stroke="#7d8bb0" stroke-opacity="0.55" stroke-width="1.4" '
                f'marker-end="url(#faint)"/>'
            )

    # Nodes.
    for name, n in nodes.items():
        x, top = n["x"], n["top"]
        color = LAYER_COLORS.get(n["row"], MUTED)
        if n["kind"] == "person":
            out += [
                f'<circle cx="{x:.1f}" cy="{top + 11}" r="10" fill="none" stroke="{TEXT}" stroke-width="2"/>',
                f'<path d="M{x - 18:.1f},{top + 44} a18,16 0 0 1 36,0" fill="none" stroke="{TEXT}" stroke-width="2"/>',
                text(x + 30, top + 26, name.replace("-", " "), 15, TEXT, 700),
            ]
            continue
        lx, ty = x - cw / 2, top
        if n["kind"] == "store":
            out += [
                f'<path d="M{lx:.1f},{ty + 9} v{chh - 18} a{cw / 2:.1f},9 0 0 0 {cw:.1f},0 v-{chh - 18}" '
                f'fill="{CARD}" stroke="{color}" stroke-opacity="0.8" stroke-width="1.4"/>',
                f'<ellipse cx="{x:.1f}" cy="{ty + 9}" rx="{cw / 2:.1f}" ry="9" fill="{CARD}" stroke="{color}" '
                f'stroke-opacity="0.8" stroke-width="1.4"/>',
                text(x, ty + 40, name, 15, TEXT, 700, text_anchor="middle"),
                text(x, ty + 57, n["tech"], 12, MUTED, text_anchor="middle"),
            ]
            continue
        dash = ' stroke-dasharray="5 4"' if n["kind"] == "external" else ""
        stroke = MUTED if n["kind"] == "external" else color
        out.append(
            f'<rect x="{lx:.1f}" y="{ty:.1f}" width="{cw:.1f}" height="{chh}" rx="10" fill="{CARD}" '
            f'stroke="{stroke}" stroke-opacity="0.85" stroke-width="1.4"{dash}/>'
        )
        out.append(text(lx + 14, ty + 27, name, 15, TEXT, 700))
        out.append(text(lx + 14, ty + 47, n["tech"], 12, MUTED))
        if n.get("module"):
            out.append(
                text(lx + cw - 12, ty + 26, f"m{n['module']}", 11, color, 700, text_anchor="end", font_family=MONO)
            )
        if n["kind"] == "external":
            out.append(text(x, ty + chh + 16, "outside the system", 11.5, MUTED, 600, text_anchor="middle"))

    for (a, b), num in lit.items():
        d, (mx, my) = path(a, b)
        dash = ' stroke-dasharray="7 5"' if b in design["stores"] else ""
        out.append(
            f'<path d="{d}" fill="none" stroke="{HIGHLIGHT}" stroke-width="3"{dash} marker-end="url(#lit)" '
            f'stroke-linecap="round"/>'
        )
        out.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="11" fill="{HIGHLIGHT}" stroke="{BG}" stroke-width="2"/>')
        out.append(text(mx, my + 4.5, num, 12.5, BG, 800, text_anchor="middle"))

    # The flow, step by step, with each timeout and what happens if the callee is down.
    calls = {(a, c["to"]): c for a, s in design["services"].items() for c in s.get("calls", [])}
    y = row_y["state"] + band_h + 56
    out.append(
        f'<text x="40" y="{y}" font-size="17" font-weight="800" fill="{HIGHLIGHT}">The {esc(flow)} flow'
        f'<tspan dx="14" font-size="15" font-weight="500" font-style="italic" fill="{TEXT}">'
        f"“{esc(design['flows'][flow]['ask'])}”</tspan></text>"
    )
    for i, (a, b, what) in enumerate(steps):
        sy = y + 34 + i * 27
        call = calls.get((a, b), {})
        out += [
            f'<circle cx="51" cy="{sy - 5}" r="10" fill="{HIGHLIGHT}"/>',
            text(51, sy - 0.5, i + 1, 12, BG, 800, text_anchor="middle"),
            text(72, sy, f"{a} → {b}", 13.5, TEXT, 700, font_family=MONO),
            text(370, sy, f"{call['timeout']} s" if call else "", 13, MUTED, 600, text_anchor="end"),
            text(392, sy, what, 13.5, TEXT),
        ]
        if call.get("fallback"):
            out.append(text(w - 40, sy, f"if down: {call['fallback']}", 12.5, "#fb923c", 500, text_anchor="end"))
    return svg(w, int(height), f"{design['name']} architecture with the {flow} flow", out, defs)


# ── A small drawing kit for the module figures ───────────────────────────────

CYAN = "#33c7ff"
BLUE = "#4f8cff"
VIOLET = "#a78bfa"
GREEN = "#34d399"
PINK = "#f472b6"
ORANGE = "#fb923c"
RED = "#f87171"
GOLD = "#fbbf24"
SILVER = "#c0cadb"
BRONZE = "#d08a4a"
EDGE = "#7d8bb0"


def text_width(s: str, size: float, bold: bool = False) -> float:
    """A rough width for laying out labels (SVG has no text measuring without a browser)."""
    return len(s) * size * (0.6 if bold else 0.54)


class Node:
    """A drawn rectangle-ish thing, with anchor points for arrows."""

    def __init__(self, x: float, y: float, w: float, h: float) -> None:
        self.x, self.y, self.w, self.h = x, y, w, h

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    def pt(self, side: str, t: float = 0.5) -> tuple[float, float]:
        """A point on one side: side in top/bottom/left/right, t from 0 (start) to 1 (end)."""
        if side == "top":
            return (self.x + self.w * t, self.y)
        if side == "bottom":
            return (self.x + self.w * t, self.y + self.h)
        if side == "left":
            return (self.x, self.y + self.h * t)
        return (self.x + self.w, self.y + self.h * t)

    @property
    def top(self) -> tuple[float, float]:
        return self.pt("top")

    @property
    def bottom(self) -> tuple[float, float]:
        return self.pt("bottom")

    @property
    def left(self) -> tuple[float, float]:
        return self.pt("left")

    @property
    def right(self) -> tuple[float, float]:
        return self.pt("right")


Point = tuple[float, float]


class Fig:
    """One figure: bands at the back, then arrows, then cards, then labels and badges on top."""

    def __init__(self, w: int, h: int, title: str, subtitle: str = "", label: str = "") -> None:
        self.w, self.h, self.label = w, h, label or title
        self.back: list[str] = []
        self.edges: list[str] = []
        self.nodes: list[str] = []
        self.front: list[str] = []
        self.markers: dict[str, str] = {}
        self.nodes.append(text(40, 52, title, 26, TEXT, 800, letter_spacing="-0.4"))
        if subtitle:
            self.nodes.append(text(40, 80, subtitle, 14, MUTED))

    # Groups and cards

    def band(
        self, x: float, y: float, w: float, h: float, label: str, color: str, sub: str = "", right: bool = False
    ) -> Node:
        self.back.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="14" fill="{color}" '
            f'fill-opacity="0.06" stroke="{color}" stroke-opacity="0.35"/>'
        )
        if label:
            extra = f'<tspan dx="10" font-size="12.5" font-weight="500" fill="{MUTED}" letter-spacing="0">'
            extra += f"{esc(sub)}</tspan>"
            lx, anchor = (x + w - 18, "end") if right else (x + 18, "start")
            self.back.append(
                f'<text x="{lx:.1f}" y="{y + 27:.1f}" font-size="13" font-weight="800" fill="{color}" '
                f'letter-spacing="1.5" text-anchor="{anchor}">{esc(label.upper())}{extra if sub else ""}</text>'
            )
        return Node(x, y, w, h)

    def box(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        sub: str | list[str] = "",
        color: str = CYAN,
        chip: str = "",
        dashed: bool = False,
        center: bool = False,
        size: float = 15,
        mono: bool = False,
        fill: str = CARD,
        glow: bool = False,
    ) -> Node:
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        if glow:
            self.nodes.append(
                f'<rect x="{x - 3:.1f}" y="{y - 3:.1f}" width="{w + 6:.1f}" height="{h + 6:.1f}" rx="13" '
                f'fill="none" stroke="{color}" stroke-opacity="0.25" stroke-width="5"/>'
            )
        self.nodes.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="10" fill="{fill}" '
            f'stroke="{color}" stroke-opacity="0.85" stroke-width="1.4"{dash}/>'
        )
        lines = [sub] if isinstance(sub, str) and sub else (sub or [])
        block = 20 + len(lines) * 17
        ty = y + (h - block) / 2 + 15
        tx, anchor = (x + w / 2, "middle") if center else (x + 14, "start")
        family = {"font_family": MONO} if mono else {}
        self.nodes.append(text(tx, ty, title, size, TEXT, 700, text_anchor=anchor, **family))
        for k, line in enumerate(lines):
            self.nodes.append(text(tx, ty + 19 + k * 17, line, 12.5, MUTED, text_anchor=anchor))
        if chip:
            self.nodes.append(text(x + w - 12, y + 24, chip, 11, color, 700, text_anchor="end", font_family=MONO))
        return Node(x, y, w, h)

    def store(self, x: float, y: float, w: float, h: float, title: str, sub: str = "", color: str = ORANGE) -> Node:
        e = 9
        self.nodes += [
            f'<path d="M{x:.1f},{y + e} v{h - 2 * e} a{w / 2:.1f},{e} 0 0 0 {w:.1f},0 v-{h - 2 * e}" '
            f'fill="{CARD}" stroke="{color}" stroke-opacity="0.85" stroke-width="1.4"/>',
            f'<ellipse cx="{x + w / 2:.1f}" cy="{y + e}" rx="{w / 2:.1f}" ry="{e}" fill="{CARD}" stroke="{color}" '
            f'stroke-opacity="0.85" stroke-width="1.4"/>',
        ]
        mid = y + h / 2 + (2 if not sub else -2)
        self.nodes.append(text(x + w / 2, mid + 8, title, 14.5, TEXT, 700, text_anchor="middle"))
        if sub:
            self.nodes.append(text(x + w / 2, mid + 25, sub, 12, MUTED, text_anchor="middle"))
        return Node(x, y, w, h)

    def person(self, x: float, y: float, label: str, color: str = TEXT) -> Node:
        """A person icon centred on x, top at y, label underneath."""
        self.nodes += [
            f'<circle cx="{x:.1f}" cy="{y + 10}" r="9" fill="none" stroke="{color}" stroke-width="2"/>',
            f'<path d="M{x - 16:.1f},{y + 40} a16,15 0 0 1 32,0" fill="none" stroke="{color}" stroke-width="2"/>',
            text(x, y + 60, label, 13.5, TEXT, 700, text_anchor="middle"),
        ]
        return Node(x - 20, y, 40, 44)

    def pill(
        self, x: float, y: float, label: str, color: str = CYAN, solid: bool = False, size: float = 12.5, w: float = 0
    ) -> Node:
        """A small rounded label, top-left at (x, y)."""
        w = w or text_width(label, size, solid) + 26
        fill = f'fill="{color}"' if solid else f'fill="{color}" fill-opacity="0.13"'
        self.nodes.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="26" rx="13" {fill} stroke="{color}" '
            f'stroke-opacity="0.7"/>'
        )
        self.nodes.append(
            text(x + w / 2, y + 17.5, label, size, BG if solid else TEXT, 700 if solid else 600, text_anchor="middle")
        )
        return Node(x, y, w, 26)

    def text(self, x: float, y: float, s: object, size: float = 13, fill: str = MUTED, weight: int = 400, **kw) -> None:
        self.front.append(text(x, y, s, size, fill, weight, **kw))

    def lines(self, x: float, y: float, rows: list[str], size: float = 13, fill: str = MUTED, lh: float = 18, **kw):
        for k, row in enumerate(rows):
            self.front.append(text(x, y + k * lh, row, size, fill, **kw))

    def badge(self, x: float, y: float, num: object, color: str = HIGHLIGHT) -> None:
        self.front += [
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="{color}" stroke="{BG}" stroke-width="2"/>',
            text(x, y + 4.5, num, 12, BG, 800, text_anchor="middle"),
        ]

    # Arrows

    def _marker(self, color: str) -> str:
        if color not in self.markers:
            self.markers[color] = f"m{len(self.markers)}"
        return self.markers[color]

    def arrow(
        self,
        a: Point,
        b: Point,
        color: str = EDGE,
        bend: str = "auto",
        via: list[Point] | None = None,
        label: str = "",
        label_color: str = MUTED,
        label_at: Point | None = None,
        dashed: bool = False,
        width: float = 1.6,
        head: bool = True,
        both: bool = False,
        num: object = None,
    ) -> None:
        (ax, ay), (bx, by) = a, b
        if via:
            d, mid = self._elbow([a, *via, b])
        else:
            if bend == "auto":
                bend = "v" if abs(by - ay) > abs(bx - ax) else "h"
            if bend == "line":
                d, mid = f"M{ax:.1f},{ay:.1f} L{bx:.1f},{by:.1f}", ((ax + bx) / 2, (ay + by) / 2)
            else:
                if bend == "h":
                    c1, c2 = ((ax + bx) / 2, ay), ((ax + bx) / 2, by)
                else:
                    c1, c2 = (ax, (ay + by) / 2), (bx, (ay + by) / 2)
                d = f"M{ax:.1f},{ay:.1f} C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {bx:.1f},{by:.1f}"
                mid = ((ax + 3 * c1[0] + 3 * c2[0] + bx) / 8, (ay + 3 * c1[1] + 3 * c2[1] + by) / 8)
        mk = self._marker(color)
        attrs = f' marker-end="url(#{mk})"' if head else ""
        attrs += f' marker-start="url(#{mk})"' if both else ""
        attrs += ' stroke-dasharray="5 4"' if dashed else ""
        self.edges.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round"{attrs}/>'
        )
        lx, ly = label_at or mid
        if label:
            w = text_width(label, 12) + 16
            self.front += [
                f'<rect x="{lx - w / 2:.1f}" y="{ly - 11:.1f}" width="{w:.1f}" height="21" rx="6" fill="{BG}" '
                f'fill-opacity="0.92"/>',
                text(lx, ly + 4, label, 12, label_color, 600, text_anchor="middle"),
            ]
        if num is not None:
            self.badge(lx, ly, num)

    @staticmethod
    def _elbow(pts: list[Point], r: float = 10) -> tuple[str, Point]:
        """A polyline with rounded corners; the label sits in the middle of the longest segment."""
        d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
        for (px, py), (qx, qy), (sx, sy) in zip(pts, pts[1:], pts[2:], strict=False):
            l1 = max(abs(qx - px), abs(qy - py)) or 1
            l2 = max(abs(sx - qx), abs(sy - qy)) or 1
            rr = min(r, l1 / 2, l2 / 2)
            ax, ay = qx - (qx - px) / l1 * rr, qy - (qy - py) / l1 * rr
            bx, by = qx + (sx - qx) / l2 * rr, qy + (sy - qy) / l2 * rr
            d += f" L{ax:.1f},{ay:.1f} Q{qx:.1f},{qy:.1f} {bx:.1f},{by:.1f}"
        d += f" L{pts[-1][0]:.1f},{pts[-1][1]:.1f}"
        seg = max(itertools.pairwise(pts), key=lambda s: abs(s[1][0] - s[0][0]) + abs(s[1][1] - s[0][1]))
        return d, ((seg[0][0] + seg[1][0]) / 2, (seg[0][1] + seg[1][1]) / 2)

    def svg(self) -> str:
        defs = "".join(arrow_marker(mid, color) for color, mid in self.markers.items())
        return svg(self.w, self.h, self.label, self.back + self.edges + self.nodes + self.front, defs)
