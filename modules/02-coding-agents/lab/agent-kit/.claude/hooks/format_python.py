"""PostToolUse hook: format a Python file right after the agent edits it.

Claude Code sends the tool call as JSON on stdin. We read the edited file's path and run
`ruff format` on it. Exit code 0 always: formatting is a convenience, never a blocker.
"""

import json
import os
import subprocess
import sys

event = json.load(sys.stdin)
path = event.get("tool_input", {}).get("file_path", "")
if path.endswith(".py"):
    subprocess.run(
        ["uv", "run", "-q", "ruff", "format", path],
        cwd=os.environ.get("CLAUDE_PROJECT_DIR", "."),
        capture_output=True,
        check=False,
    )
sys.exit(0)
