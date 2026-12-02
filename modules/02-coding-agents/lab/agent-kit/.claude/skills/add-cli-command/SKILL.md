---
name: add-cli-command
description: How to add a new subcommand to the acme-crm CLI, with its library function and tests. Use when the user asks for a new command or option in acme-crm.
---

# Adding a CLI command to acme-crm

Follow these steps in order. Each one keeps the architecture rules in AGENTS.md.

1. **Library first.** Put the logic in a library module under `src/acme_crm/` (an existing one if
   it fits, else a new one). Pure function, typed, Google-style docstring, no printing.
2. **Test the library.** Add `tests/test_<module>.py` cases. Use the `make_customer` fixture from
   `tests/conftest.py` for customers. Cover the normal case, one edge case and one invalid input.
3. **Thin command.** In `cli.py`, add a `cmd_<name>(args) -> int` function that only parses,
   calls the library and prints. Register it in `build_parser()` with a one-line `help=`.
4. **Test the command.** In `tests/test_cli.py`, call `main([...])` and assert on the exit code and
   the `capsys` output.
5. **Verify.** Run `make check` and show the result. If coverage drops below the threshold, add
   meaningful tests; never lower the threshold.
6. **Summarise.** List the files changed and give one example invocation, such as
   `uv run acme-crm <name> data/sample_customers.csv`.
