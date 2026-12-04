"""capstone: the module 17 kit.

capstone new NAME              a project folder with the four templates
capstone check-brief PATH      what a reviewer will ask about your brief, before they ask
capstone dev-extract --repo P  Dev Copilot track: a repository's history as a dataset
capstone dev-report CSV        the dataset's numbers and the rule baseline to beat
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from capstone.brief import check_file
from capstone.devcopilot import baseline, extract, read_rows

LAB_DIR = Path(__file__).resolve().parents[2]
TEMPLATES = LAB_DIR / "templates"


def main(argv: list[str] | None = None) -> int:
    """Run one command."""
    parser = argparse.ArgumentParser(prog="capstone", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("new", help="create a project folder from the templates")
    new.add_argument("name")
    new.add_argument("--dir", type=Path, default=LAB_DIR / "projects")
    chk = sub.add_parser("check-brief", help="check a one-page brief")
    chk.add_argument("path", type=Path)
    ext = sub.add_parser("dev-extract", help="git history → commits.csv")
    ext.add_argument("--repo", type=Path, required=True)
    ext.add_argument("--out", type=Path, default=LAB_DIR / "output" / "commits.csv")
    ext.add_argument("--window-days", type=int, default=30)
    rep = sub.add_parser("dev-report", help="dataset numbers and the baseline")
    rep.add_argument("csv", type=Path, nargs="?", default=LAB_DIR / "output" / "commits.csv")
    args = parser.parse_args(argv)

    if args.command == "new":
        target = args.dir / args.name
        if target.exists():
            print(f"{target} already exists")
            return 1
        shutil.copytree(TEMPLATES, target)
        print(f"✓ {target}: brief.md, build-log.md, eval-report.md, demo.md — start with the brief")
        return 0

    if args.command == "check-brief":
        report = check_file(args.path)
        for p in report.problems:
            print(f"✗ {p}")
        for w in report.warnings:
            print(f"! {w}")
        print("✓ the brief answers the usual questions" if report.ok else f"\n{len(report.problems)} to fix")
        return 0 if report.ok else 1

    if args.command == "dev-extract":
        rows = extract(args.repo, args.out, args.window_days)
        positives = sum(r.needed_fix for r in rows)
        print(f"✓ {len(rows)} commits → {args.out} ({positives} needed a fix within {args.window_days} days)")
        return 0

    print(json.dumps(baseline(read_rows(args.csv)), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
