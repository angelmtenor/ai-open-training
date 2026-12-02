"""Architecture rules as code: each rule returns the problems it finds (an empty list means it holds)."""

from collections.abc import Callable

from crm_arch.design import Design

Rule = Callable[[Design], list[str]]


def known_names(d: Design) -> list[str]:
    """Every layer, call target and store exists."""
    targets = set(d.services) | set(d.external)
    problems = []
    for name, s in d.services.items():
        if s.layer not in d.layers:
            problems.append(f"{name} is in layer '{s.layer}', which is not in `layers`")
        problems += [
            f"{name} calls '{c.to}', which is not a service or external system" for c in s.calls if c.to not in targets
        ]
        problems += [f"{name} uses store '{st}', which is not in `stores`" for st in s.stores if st not in d.stores]
    for name, p in d.people.items():
        problems += [f"{name} uses '{u}', which is not a service" for u in p.uses if u not in d.services]
    return problems


def layers_go_down(d: Design) -> list[str]:
    """Calls go down a layer or stay in it, never up."""
    return [
        f"{name} ({s.layer}) calls {c.to} ({d.services[c.to].layer}): a lower layer must not depend on a higher one"
        for name, s in d.services.items()
        for c in s.calls
        if c.to in d.services
        and s.layer in d.layers
        and d.services[c.to].layer in d.layers
        and d.rank(c.to) < d.rank(name)
    ]


def no_cycles(d: Design) -> list[str]:
    """No service ends up calling itself through others."""
    graph = {name: [c.to for c in s.calls if c.to in d.services] for name, s in d.services.items()}
    problems: list[str] = []

    def visit(node: str, path: list[str]) -> None:
        for nxt in graph[node]:
            if nxt in path:
                cycle = [*path[path.index(nxt) :], nxt]
                text = " → ".join(cycle)
                if not any(text in p for p in problems) and nxt == min(cycle):
                    problems.append(f"cycle: {text}")
            else:
                visit(nxt, [*path, nxt])

    for start in graph:
        visit(start, [start])
    return problems


def one_owner_per_store(d: Design) -> list[str]:
    """Each store is used directly by exactly one service; everyone else goes through its API."""
    problems = []
    for store in d.stores:
        owners = d.owners(store)
        if not owners:
            problems.append(f"{store} has no owner")
        elif len(owners) > 1:
            problems.append(f"{store} is used by {', '.join(owners)}: pick one owner, the others call its API")
    return problems


def one_door_per_external(d: Design) -> list[str]:
    """Each external system is called by exactly one service, the only one holding its keys."""
    problems = []
    for ext in d.external:
        callers = [name for name, s in d.services.items() if any(c.to == ext for c in s.calls)]
        if len(callers) > 1:
            problems.append(f"{ext} is called by {', '.join(callers)}: route them through one gateway")
    return problems


def health_checks(d: Design) -> list[str]:
    """Every service has a health check, so a runtime can tell when it is ready or stuck."""
    return [f"{name} has no health check" for name, s in d.services.items() if not s.health]


def flows_follow_the_design(d: Design) -> list[str]:
    """Every step of every flow is a declared call, a store the service owns, or a person using a service."""
    problems = []
    for fname, flow in d.flows.items():
        for step in flow.steps:
            src, dst = step.source, step.target
            ok = (
                (src in d.people and dst in d.people[src].uses)
                or d.call(src, dst) is not None
                or (src in d.services and dst in d.services[src].stores)
            )
            if not ok:
                problems.append(f"{fname}: '{src} -> {dst}' is not in the design")
    return problems


def timeouts_shrink(d: Design) -> list[str]:
    """Inside a flow, each call gives up before the call that is waiting for it."""
    problems = []
    for fname, flow in d.flows.items():
        for i, step in enumerate(flow.steps):
            p = flow.parent(i)
            if p is None:
                continue
            caller = flow.steps[p]
            inner, outer = d.call(step.source, step.target), d.call(caller.source, caller.target)
            if inner and outer and inner.timeout >= outer.timeout:
                problems.append(
                    f"{fname}: {step.source} → {step.target} waits {inner.timeout:g} s, but "
                    f"{caller.source} → {step.source} gives up after {outer.timeout:g} s: the work is wasted"
                )
    return problems


RULES: list[Rule] = [
    known_names,
    layers_go_down,
    no_cycles,
    one_owner_per_store,
    one_door_per_external,
    health_checks,
    flows_follow_the_design,
    timeouts_shrink,
]


def describe(rule: Rule) -> str:
    """The rule's one-line description: the first line of its docstring."""
    return (rule.__doc__ or rule.__name__).strip().splitlines()[0]


def check(d: Design) -> dict[str, list[str]]:
    """Run every rule. Returns {rule description: problems}."""
    return {describe(rule): rule(d) for rule in RULES}
