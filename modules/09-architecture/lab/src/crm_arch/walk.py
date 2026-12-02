"""Walk one request through the design: hops, timeouts, and what happens when a part is down."""

from crm_arch.design import Design, Flow


def chain(flow: Flow, i: int) -> list[int]:
    """Step `i` and every step that is waiting for it, innermost first."""
    out = [i]
    while (p := flow.parent(out[-1])) is not None:
        out.append(p)
    return out


def if_down(d: Design, flow: Flow) -> dict[str, str]:
    """For each part a flow reaches: does the request fail, or degrade (and how)?"""
    result: dict[str, str] = {}
    for i, step in enumerate(flow.steps):
        if step.target in result or step.target in d.people:
            continue
        fallbacks = [c.fallback for j in chain(flow, i) if (c := d.call(flow.steps[j].source, flow.steps[j].target))]
        caught = next((f for f in fallbacks if f), None)
        result[step.target] = f"degraded: {caught}" if caught else "the request fails"
    return result


def walk(d: Design, name: str) -> str:
    """A text report of one flow."""
    flow = d.flows[name]
    lines = [f"{name}: {flow.ask}", ""]
    first_wait = None
    for i, step in enumerate(flow.steps):
        call = d.call(step.source, step.target)
        wait = f"{call.timeout:g} s" if call else "—"
        if call and first_wait is None:
            first_wait = (call.timeout, f"{step.source} → {step.target}")
        hop = "  " * flow.depth(i) + f"{step.source} → {step.target}"
        lines.append(f"{i + 1:>2}. {hop:<36} {wait:>6}  {step.note}")
    if first_wait:
        lines += ["", f"Longest wait before an error: {first_wait[0]:g} s (the timeout of {first_wait[1]})."]
    lines += ["", "If one part is down:"]
    lines += [f"  {part:<14} {effect}" for part, effect in if_down(d, flow).items()]
    return "\n".join(lines)
