"""The Dev Copilot starter on a tiny git repository made in the test: labels, features, no leakage."""

import os
import subprocess

import pytest

from capstone import cli
from capstone.devcopilot import baseline, extract, label, read_history, read_rows

DAY = 86400
START = 1_750_000_000  # a fixed time: the tests do not depend on today


def git(repo, *args, at=None):
    env = os.environ | {
        "GIT_AUTHOR_NAME": "Dana",
        "GIT_AUTHOR_EMAIL": "dana@acme.example",
        "GIT_COMMITTER_NAME": "Dana",
        "GIT_COMMITTER_EMAIL": "dana@acme.example",
    }
    if at is not None:
        env |= {"GIT_AUTHOR_DATE": f"@{at} +0000", "GIT_COMMITTER_DATE": f"@{at} +0000"}
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)


def commit(repo, day, message, files):
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git(repo, "add", ".")
    git(repo, "commit", "-m", message, at=START + day * DAY)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q")
    commit(r, 0, "Add the app", {"app/core.py": "a\nb\nc\n", "README.md": "hi\n"})
    commit(r, 2, "Add search", {"app/search.py": "x\n" * 50})
    commit(r, 5, "Docs for search", {"docs/search.md": "how\n"})
    commit(r, 9, "Fix crash in search", {"app/search.py": "y\n" * 50, "tests/test_search.py": "t\n"})
    commit(r, 50, "Tidy core", {"app/core.py": "a\nb\n"})
    commit(r, 120, "Later work", {"app/other.py": "z\n"})  # only to move "now" past the window
    return r


def test_history_is_read_oldest_first_with_line_counts(repo):
    commits = read_history(repo)
    assert [c.subject for c in commits][:2] == ["Add the app", "Add search"]
    assert commits[1].files == {"app/search.py": (50, 0)}
    assert commits[3].is_fix


def test_a_commit_needed_a_fix_if_a_later_fix_touched_its_files_within_the_window(repo):
    commits = read_history(repo)
    assert label(commits, window_days=30) == [0, 1, 0, 0, 0, 0]  # "Add search" was fixed 7 days later
    assert label(commits, window_days=5) == [0, 0, 0, 0, 0, 0]  # …but not within 5 days


def test_features_use_only_the_past(repo, tmp_path):
    rows = {r.subject: r for r in extract(repo, tmp_path / "c.csv")}
    fix = rows["Fix crash in search"]
    assert (fix.n_files, fix.touches_tests, fix.is_fix) == (2, 1, 1)
    assert fix.files_prior_changes == 1  # search.py changed once before
    assert fix.files_prior_fixes == 0  # its own fix is not counted for itself
    assert fix.days_since_files_changed == 7.0
    assert rows["Tidy core"].files_prior_changes == 1
    assert rows["Tidy core"].author_prior_commits == 4
    assert rows["Docs for search"].only_docs == 1
    assert rows["Add the app"].days_since_files_changed == -1.0


def test_commits_whose_future_is_unknown_are_left_out(repo, tmp_path):
    rows = extract(repo, tmp_path / "c.csv", window_days=30)
    assert "Later work" not in {r.subject for r in rows}  # less than 30 days of future
    assert read_rows(tmp_path / "c.csv") == rows  # the CSV round-trips with its types


def test_baseline_splits_by_time_and_scores_the_size_rule(repo, tmp_path):
    rows = extract(repo, tmp_path / "c.csv")
    result = baseline(rows, test_share=0.4)
    assert (result["train"], result["test"]) == (3, 2)
    assert set(result) >= {"precision", "recall", "f1", "positive_rate_test"}


def test_cli(repo, tmp_path, capsys):
    out = tmp_path / "c.csv"
    assert cli.main(["dev-extract", "--repo", str(repo), "--out", str(out)]) == 0
    assert "commits →" in capsys.readouterr().out
    assert cli.main(["dev-report", str(out)]) == 0
    assert '"f1"' in capsys.readouterr().out
    assert cli.main(["new", "demo", "--dir", str(tmp_path)]) == 0
    assert sorted(p.name for p in (tmp_path / "demo").iterdir()) == [
        "brief.md",
        "build-log.md",
        "demo.md",
        "eval-report.md",
    ]
    assert cli.main(["new", "demo", "--dir", str(tmp_path)]) == 1
    assert cli.main(["check-brief", str(tmp_path / "demo/brief.md")]) == 1
    capsys.readouterr()
    from pathlib import Path

    example = Path(__file__).resolve().parents[1] / "examples/dev-copilot/brief.md"
    assert cli.main(["check-brief", str(example)]) == 0
