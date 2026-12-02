"""Command line: `crm-arch show | check | diagram | walk FLOW`."""

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from crm_arch.design import DESIGN_FILE, LAB_DIR, Design, load
from crm_arch.render import document, refresh_block
from crm_arch.rules import check
from crm_arch.walk import walk

DOC_FILE = LAB_DIR / "docs" / "architecture.md"
README = LAB_DIR.parent / "README.md"


def show(d: Design) -> None:
    """Print each service: layer, state and the calls it makes."""
    for name, s in d.services.items():
        state = "owns " + ", ".join(s.stores) if s.stores else "stateless"
        calls = ", ".join(c.to for c in s.calls) or "—"
        print(f"{name:<12} {s.layer:<7} {state:<15} calls: {calls}")  # noqa: T201


def run_check(d: Design) -> int:
    """Print every rule with ✓ or ✗ and its problems. Returns the number of problems."""
    total = 0
    for rule, problems in check(d).items():
        print(f"{'✗' if problems else '✓'} {rule}")  # noqa: T201
        for p in problems:
            print(f"    {p}")  # noqa: T201
        total += len(problems)
    print(f"\n{'✓ the design follows every rule' if not total else f'✗ {total} problem(s)'}")  # noqa: T201
    return total


def diagram(d: Design, check_only: bool) -> int:
    """Write docs/architecture.md and the README diagram, or (with --check) only report if they are stale."""
    wanted = {DOC_FILE: document(d)}
    if README.exists():
        wanted[README] = refresh_block(README.read_text(encoding="utf-8"), d)
    stale = [p for p, text in wanted.items() if not p.exists() or p.read_text(encoding="utf-8") != text]
    if check_only:
        for p in stale:
            print(f"✗ {p.name} is out of date: run `make diagram`")  # noqa: T201
        return len(stale)
    for p in stale:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(wanted[p], encoding="utf-8")
    print(f"✓ {DOC_FILE.name} and the module README diagram are up to date")  # noqa: T201
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="crm-arch", description=__doc__)
    parser.add_argument("--file", type=Path, default=DESIGN_FILE, help="architecture file (default: %(default)s)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("show", help="list the services")
    sub.add_parser("check", help="check the design against the rules")
    dia = sub.add_parser("diagram", help="generate docs/architecture.md")
    dia.add_argument("--check", action="store_true", help="only report whether the docs are up to date")
    w = sub.add_parser("walk", help="follow one request through the design")
    w.add_argument("flow")
    args = parser.parse_args(argv)

    try:
        d = load(args.file)
    except ValidationError as e:
        print(f"✗ {args.file.name} is not a valid design:\n{e}")  # noqa: T201
        return 1
    match args.command:
        case "show":
            show(d)
        case "check":
            return 1 if run_check(d) else 0
        case "diagram":
            return 1 if diagram(d, args.check) else 0
        case "walk":
            if args.flow not in d.flows:
                print(f"✗ unknown flow '{args.flow}'. Flows: {', '.join(d.flows)}")  # noqa: T201
                return 1
            print(walk(d, args.flow))  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
