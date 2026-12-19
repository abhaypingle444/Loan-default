"""Tests for the dataset guard and lint hooks. Nothing here touches the real dataset."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1] / ".claude" / "hooks"
sys.path.insert(0, str(HOOKS))
from protect_dataset import check, check_command  # noqa: E402


@pytest.mark.parametrize(
    "command",
    [
        "rm bankloans.csv",
        "rm -f ./bankloans.csv",
        "rm *.csv",
        "rm -rf .",
        "cd /tmp && rm ../bankloans.csv",
        "echo ok\nrm bankloans.csv",
        "mv bankloans.csv old.csv",
        "cp other.csv bankloans.csv",
        "echo x > bankloans.csv",
        "echo x >> bankloans.csv",
        "cat other | tee bankloans.csv",
        "sed -i '' 's/1/2/' bankloans.csv",
        "truncate -s 0 bankloans.csv",
        "git clean -fdx",
        "find . -name '*.csv' -delete",
        "ls *.csv | xargs rm",
        "bash -c 'rm bankloans.csv'",
        "python -c \"import os; os.remove('bankloans.csv')\"",
    ],
)
def test_blocks_changes_to_dataset(command):
    assert check_command(command)


@pytest.mark.parametrize(
    "command",
    [
        "head -5 bankloans.csv",
        "cp bankloans.csv /tmp/copy.csv",
        "wc -l < bankloans.csv",
        "rm -rf .deploy",
        "rm notes.txt",
        "git status 2>&1 | tail -2",
        ".venv/bin/python .claude/skills/eda/eda.py bankloans.csv",
        "find . -name '*.pyc' -delete",
        "python -c \"print(open('bankloans.csv').readline())\"",
        "python -c \"open('notes.md', 'w').write('about bankloans.csv')\"",
    ],
)
def test_allows_safe_commands(command):
    assert check_command(command) is None


@pytest.mark.parametrize("tool", ["Write", "Edit"])
def test_blocks_file_tools_on_dataset(tool):
    assert check({"tool_name": tool, "tool_input": {"file_path": "/x/bankloans.csv"}})
    assert check({"tool_name": tool, "tool_input": {"file_path": "/x/app/main.py"}}) is None


def test_blocking_exit_code_and_message():
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "rm bankloans.csv"}})
    result = subprocess.run(
        [sys.executable, str(HOOKS / "protect_dataset.py")], input=payload, capture_output=True, text=True
    )
    assert result.returncode == 2
    assert "Blocked" in result.stderr


@pytest.mark.parametrize(
    "source, code, expected",
    [
        ("x = {'a':1}\n", 0, 'x = {"a": 1}\n'),
        ("import os\nx=1\n", 2, "import os\n\nx = 1\n"),  # formatted, unused import left for Claude
        ("def broken(:\n", 2, "def broken(:\n"),
    ],
)
def test_lint_hook_formats_and_reports(tmp_path, source, code, expected):
    root = HOOKS.parents[1]
    ruff = root / ".venv" / "bin" / "ruff"
    if not (ruff.exists() or shutil.which("ruff")):
        pytest.skip("ruff not installed")
    hooks = tmp_path / ".claude" / "hooks"
    hooks.mkdir(parents=True)
    shutil.copy(HOOKS / "lint_python.py", hooks)
    shutil.copy(root / "ruff.toml", tmp_path)
    target = tmp_path / "sample.py"
    target.write_text(source)
    env = {"CLAUDE_PROJECT_DIR": str(tmp_path), "PATH": f"{ruff.parent}:/usr/bin:/bin"}
    payload = json.dumps({"tool_input": {"file_path": str(target)}})
    result = subprocess.run(
        [sys.executable, str(hooks / "lint_python.py")], input=payload, env=env, capture_output=True, text=True
    )
    assert result.returncode == code
    assert target.read_text() == expected
