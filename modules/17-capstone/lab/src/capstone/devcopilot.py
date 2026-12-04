"""Dev Copilot starter: turn any git repository's history into a dataset of commits.

One row per commit (merges left out). The question: *will this commit need a fix soon?*

- **Features** use only what was known when the commit was made: its own size and shape, and the
  history before it (how often its files changed, how often they needed fixes, the author's
  experience). Nothing from the future: that would be leakage (module 04).
- **Label** `needed_fix`: within the next `window_days`, a *fix commit* (its message says fix, bug,
  revert…) changed one of the same files. A rough, cheap version of the SZZ algorithm. It is noisy:
  check 20 labels by hand before you trust it.

Standard library and `git` only. `python -m capstone.devcopilot extract --repo PATH` writes a CSV;
`report` adds the rule baseline your model must beat.
"""

from __future__ import annotations

import csv
import re
import subprocess
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

FIX = re.compile(r"\b(fix(e[sd])?|bug|hotfix|revert(s|ed)?|regression|broken|crash)\b", re.I)
DOCS = re.compile(r"(\.(md|rst|txt|adoc)$|^docs?/|^LICENSE|^CHANGES)", re.I)
TESTS = re.compile(r"(^|/)(tests?|spec)/|(^|/)test_[^/]+$|_test\.\w+$", re.I)
RECORD, FIELD = "\x1e", "\x1f"


@dataclass
class Commit:
    """One commit, as git reports it."""

    sha: str
    author: str
    at: int  # unix seconds
    subject: str
    files: dict[str, tuple[int, int]]  # path -> (lines added, lines deleted); binary files count 0

    @property
    def is_fix(self) -> bool:
        """Does the message say it fixes something?"""
        return bool(FIX.search(self.subject))


@dataclass
class Row:
    """The dataset row of one commit."""

    sha: str
    date: str
    subject: str
    n_files: int
    n_dirs: int
    lines_added: int
    lines_deleted: int
    touches_tests: int
    only_docs: int
    is_fix: int
    hour_utc: int
    weekday: int
    message_words: int
    author_prior_commits: int
    files_prior_changes: int  # how many times these files changed before
    files_prior_fixes: int  # how many fix commits touched these files before
    days_since_files_changed: float  # -1 when every file is new
    needed_fix: int  # the label


def read_history(repo: Path) -> list[Commit]:
    """Every non-merge commit, oldest first."""
    out = subprocess.run(  # noqa: S603 - fixed arguments, the repo path is the only input
        ["git", "-C", str(repo), "log", "--reverse", "--no-merges", "--numstat", "--no-renames",  # noqa: S607
         f"--format={RECORD}%H{FIELD}%an{FIELD}%at{FIELD}%s"],
        check=True, capture_output=True, text=True, errors="replace",
    ).stdout  # fmt: skip
    commits = []
    for block in out.split(RECORD)[1:]:
        header, _, stats = block.partition("\n")
        sha, author, at, subject = header.split(FIELD, 3)
        files = {}
        for line in stats.strip().splitlines():
            added, deleted, path = line.split("\t", 2)
            files[path] = (int(added) if added != "-" else 0, int(deleted) if deleted != "-" else 0)
        commits.append(Commit(sha, author, int(at), subject, files))
    return commits


def label(commits: list[Commit], window_days: int = 30) -> list[int]:
    """needed_fix per commit: a later fix commit touched one of its files within the window."""
    window = window_days * 86400
    labels = []
    for i, c in enumerate(commits):
        hit = 0
        for later in commits[i + 1 :]:
            if later.at - c.at > window:
                break
            if later.is_fix and later.files.keys() & c.files.keys():
                hit = 1
                break
        labels.append(hit)
    return labels


def features(commits: list[Commit], labels: list[int]) -> list[Row]:
    """One row per commit, from the commit itself and the history BEFORE it."""
    changes: dict[str, int] = defaultdict(int)
    fixes: dict[str, int] = defaultdict(int)
    last_change: dict[str, int] = {}
    by_author: dict[str, int] = defaultdict(int)
    rows = []
    for c, needed_fix in zip(commits, labels, strict=True):
        when = datetime.fromtimestamp(c.at, UTC)
        seen = [last_change[f] for f in c.files if f in last_change]
        rows.append(
            Row(
                sha=c.sha[:12],
                date=when.date().isoformat(),
                subject=c.subject[:120],
                n_files=len(c.files),
                n_dirs=len({str(PurePosixPath(f).parent) for f in c.files}),
                lines_added=sum(a for a, _ in c.files.values()),
                lines_deleted=sum(d for _, d in c.files.values()),
                touches_tests=int(any(TESTS.search(f) for f in c.files)),
                only_docs=int(bool(c.files) and all(DOCS.search(f) for f in c.files)),
                is_fix=int(c.is_fix),
                hour_utc=when.hour,
                weekday=when.weekday(),
                message_words=len(c.subject.split()),
                author_prior_commits=by_author[c.author],
                files_prior_changes=sum(changes[f] for f in c.files),
                files_prior_fixes=sum(fixes[f] for f in c.files),
                days_since_files_changed=round((c.at - max(seen)) / 86400, 2) if seen else -1.0,
                needed_fix=needed_fix,
            )
        )
        # Only now does this commit become "history" for the next ones.
        by_author[c.author] += 1
        for f in c.files:
            changes[f] += 1
            fixes[f] += int(c.is_fix)
            last_change[f] = c.at
    return rows


def extract(repo: Path, out: Path, window_days: int = 30) -> list[Row]:
    """Read the history, label it, compute the features, write the CSV. Returns the rows."""
    commits = read_history(repo)
    rows = features(commits, label(commits, window_days))
    # The last `window_days` cannot be labelled yet: their future is not written. Leave them out.
    if commits:
        cutoff = commits[-1].at - window_days * 86400
        rows = [r for r, c in zip(rows, commits, strict=True) if c.at <= cutoff]
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(Row.__dataclass_fields__))
        writer.writeheader()
        writer.writerows(asdict(r) for r in rows)
    return rows


def read_rows(path: Path) -> list[Row]:
    """Read a commits.csv back, each value with its type."""
    casts: dict[str, Any] = {"int": int, "float": float, "str": str}
    types = {name: casts[str(f.type)] for name, f in Row.__dataclass_fields__.items()}
    with path.open(encoding="utf-8") as f:
        return [Row(**{k: types[k](v) for k, v in row.items()}) for row in csv.DictReader(f)]


def baseline(rows: list[Row], test_share: float = 0.3) -> dict[str, float]:
    """The rule to beat, scored on the LAST `test_share` of commits (a split by time, never random).

    Rule: a commit is risky if it is bigger than 75% of the training commits (lines changed).
    """
    split = int(len(rows) * (1 - test_share))
    train, test = rows[:split], rows[split:]
    sizes = sorted(r.lines_added + r.lines_deleted for r in train)
    threshold = sizes[int(len(sizes) * 0.75)] if sizes else 0
    flagged = [r.lines_added + r.lines_deleted > threshold for r in test]
    tp = sum(f and r.needed_fix for f, r in zip(flagged, test, strict=True))
    precision = tp / max(1, sum(flagged))
    recall = tp / max(1, sum(r.needed_fix for r in test))
    return {
        "commits": len(rows),
        "train": len(train),
        "test": len(test),
        "positive_rate_test": round(sum(r.needed_fix for r in test) / max(1, len(test)), 3),
        "rule_threshold_lines": threshold,
        "flagged_share": round(sum(flagged) / max(1, len(test)), 3),
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(2 * precision * recall / max(1e-9, precision + recall), 3),
    }
