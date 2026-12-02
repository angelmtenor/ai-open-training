"""Diagrams as code: Mermaid diagrams and a Markdown page generated from the design."""

import re

from crm_arch.design import Design, Flow


def node(name: str) -> str:
    """A Mermaid-safe id: `crm-api` → `crm_api`."""
    return re.sub(r"\W", "_", name)


def context_diagram(d: Design) -> str:
    """Who uses the system, and what it depends on outside."""
    lines = ["flowchart LR"]
    lines += [f'  {node(p)}(["{p}"])' for p in d.people]
    lines.append(f'  system["{d.name}"]')
    lines += [f'  {node(e)}["{e}<br/>{x.does}"]:::external' for e, x in d.external.items()]
    lines += [f"  {node(p)} --> system" for p in d.people]
    lines += [f"  system --> {node(e)}" for e in d.external]
    lines.append("  classDef external stroke-dasharray: 5 5")
    return "\n".join(lines)


def container_diagram(d: Design) -> str:
    """Every service by layer, the stores they own and the calls between them, labelled with timeouts."""
    lines = ["flowchart TB"]
    lines += [f'  {node(p)}(["{p}"])' for p in d.people]
    for layer, purpose in d.layers.items():
        lines.append(f'  subgraph layer_{node(layer)}["{layer} — {purpose}"]')
        lines += [f'    {node(n)}["{n}<br/>{s.tech}"]' for n, s in d.services.items() if s.layer == layer]
        lines.append("  end")
    lines.append('  subgraph layer_state["state"]')
    lines += [f'    {node(n)}[("{n}<br/>{s.tech}")]' for n, s in d.stores.items()]
    lines.append("  end")
    lines += [f'  {node(e)}["{e}"]:::external' for e in d.external]
    lines += [f"  {node(p)} --> {node(u)}" for p, x in d.people.items() for u in x.uses]
    for name, s in d.services.items():
        lines += [f"  {node(name)} -->|{c.timeout:g} s| {node(c.to)}" for c in s.calls]
        lines += [f"  {node(name)} -.->|owns| {node(st)}" for st in s.stores]
    lines.append("  classDef external stroke-dasharray: 5 5")
    return "\n".join(lines)


def sequence_diagram(d: Design, flow: Flow) -> str:
    """One flow as a Mermaid sequence diagram."""
    lines = ["sequenceDiagram"]
    seen: list[str] = []
    for step in flow.steps:
        for who in (step.source, step.target):
            if who not in seen:
                seen.append(who)
                kind = "actor" if who in d.people else "participant"
                lines.append(f"  {kind} {node(who)} as {who}")
    for step in flow.steps:
        note = step.note.replace(";", ",") or " "
        lines.append(f"  {node(step.source)}->>{node(step.target)}: {note}")
    return "\n".join(lines)


def services_table(d: Design) -> str:
    """One row per service: what it does and whether it holds state."""
    rows = ["| Service | Layer | Tech | Does | State | Built in |", "|---|---|---|---|---|---|"]
    for name, s in d.services.items():
        state = "owns " + ", ".join(s.stores) if s.stores else "stateless"
        rows.append(f"| `{name}` | {s.layer} | {s.tech} | {s.does} | {state} | module {s.module} |")
    return "\n".join(rows)


def mermaid(code: str) -> str:
    """Wrap Mermaid code in a fenced block."""
    return f"```mermaid\n{code}\n```"


def document(d: Design) -> str:
    """The whole architecture page."""
    parts = [
        f"# {d.name} — architecture",
        "<!-- Generated from architecture.yaml by `make diagram`. Do not edit by hand. -->",
        "## Context",
        mermaid(context_diagram(d)),
        "## Containers",
        "Arrows are calls, labelled with how long the caller waits. Dotted arrows point to the store a service owns.",
        mermaid(container_diagram(d)),
        services_table(d),
        "## Flows",
    ]
    for name, flow in d.flows.items():
        parts += [f"### {name}", f"> {flow.ask}", mermaid(sequence_diagram(d, flow))]
    return "\n\n".join(parts) + "\n"


BEGIN, END = "<!-- BEGIN generated: containers -->", "<!-- END generated: containers -->"


def refresh_block(readme: str, d: Design) -> str:
    """Replace the generated container diagram between the markers of a README."""
    if BEGIN not in readme or END not in readme:
        return readme
    head, rest = readme.split(BEGIN, 1)
    _, tail = rest.split(END, 1)
    return f"{head}{BEGIN}\n\n{mermaid(container_diagram(d))}\n\n{END}{tail}"
