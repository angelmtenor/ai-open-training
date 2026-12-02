# CLAUDE.md

Read and follow [AGENTS.md](AGENTS.md): it is the single source of truth for this repository.

Claude-specific notes:
- The `add-cli-command` skill in `.claude/skills/` describes how to add a CLI command here.
- A hook (`.claude/hooks/format_python.py`, wired in `.claude/settings.json`) formats every Python
  file you edit, so do not reformat by hand.
