#!/usr/bin/env python3
"""PostToolUse hook: lint the Python file Claude just wrote or edited.

Runs `ruff check` (rules in ruff.toml) on that one file and, if it finds
problems, exits 2 so Claude sees them. It never rewrites files.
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
    result = subprocess.run(
        [ruff, "check", "--force-exclude", "--output-format", "concise", str(path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=20,
    )
    if result.returncode:
        print(f"Lint problems in {path.relative_to(ROOT)}:\n{result.stdout}{result.stderr}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
