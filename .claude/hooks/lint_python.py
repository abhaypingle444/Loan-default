#!/usr/bin/env python3
"""PostToolUse hook: format and lint the Python file Claude just wrote or edited.

Runs `ruff format` and then `ruff check` (rules in ruff.toml) on that one file.
Formatting changes layout only. Lint problems are not auto-fixed: the hook exits
2 so Claude sees them and fixes them.
Standard library only; does nothing if ruff isn't installed.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2]).resolve()


def main():
    target = (json.load(sys.stdin).get("tool_input") or {}).get("file_path", "")
    path = Path(target).resolve()
    if path.suffix != ".py" or not path.is_file() or ROOT not in path.parents:
        return
    local = ROOT / ".venv" / "bin" / "ruff"
    ruff = str(local) if local.exists() else shutil.which("ruff")
    if not ruff:
        print(json.dumps({"systemMessage": "Lint skipped: ruff not installed (pip install -r requirements-dev.txt)"}))
        return

    def run(*args):
        command = [ruff, *args, "--force-exclude", str(path)]
        return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=12)

    name = path.relative_to(ROOT)
    before = path.read_bytes()
    formatted = run("format")  # fails on a syntax error, which the check below reports
    reformatted = f"ruff reformatted {name}; read it again before editing." if path.read_bytes() != before else ""
    result = run("check", "--output-format", "concise")
    if result.returncode or formatted.returncode:
        output = result.stdout + result.stderr + formatted.stderr
        print(f"Lint problems in {name}:\n{output}{reformatted}", file=sys.stderr)
        sys.exit(2)
    if reformatted:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": reformatted}}))


if __name__ == "__main__":
    main()
