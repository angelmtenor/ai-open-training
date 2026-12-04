# Capstone kit (module 17 lab)

Templates for your project, a brief checker and the Dev Copilot starter dataset.
See the [module README](../README.md).

```bash
make setup
make new NAME=my-product          # projects/my-product/: brief, build log, eval report, demo
make check-brief NAME=my-product  # the gaps anyone will ask about
make example                      # the filled Dev Copilot brief, checked
make dev-extract REPO=/path/to/repo   # Dev Copilot: commits.csv from a git history (WINDOW=30)
make dev-report                   # the dataset's numbers and the size-rule baseline to beat
make check                        # lint, types, tests
```

| Folder | What |
|---|---|
| `templates/` | `brief.md`, `build-log.md`, `eval-report.md`, `demo.md` |
| `examples/dev-copilot/` | a filled brief for the Dev Copilot track |
| `src/capstone/brief.py` | the brief checker: sections, a number in the metric and the cost, scope out, a rung, 3 risks |
| `src/capstone/devcopilot.py` | git history → one row per commit; features from the past only, the `needed_fix` label from the next 30 days; the rule baseline on a split by time |
| `projects/` | your projects (kept in git, they are your work) |
| `output/` | `commits.csv` (git-ignored) |
