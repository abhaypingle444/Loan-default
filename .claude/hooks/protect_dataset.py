#!/usr/bin/env python3
"""PreToolUse hook: stop Claude deleting, moving or overwriting the dataset.

Reads the tool call as JSON on stdin. Exit code 2 blocks the call and shows
stderr to Claude. It inspects command text, so it is a guard against mistakes,
not a sandbox: a script that builds the file name at run time gets past it.
Standard library only.
"""

import json
import os
import re
import shlex
import sys
from fnmatch import fnmatch
from pathlib import Path

DATASET = "bankloans.csv"
ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2]).resolve()

PUNCTUATION = "();<>|&\n"
REMOVERS = {"rm", "unlink", "shred", "truncate", "mv", "rmdir", "trash"}
COPIERS = {"cp", "rsync", "ln", "install"}
WRAPPERS = {"sudo", "command", "env", "nohup", "time", "xargs", "then", "do", "else"}
SHELLS = {"bash", "sh", "zsh"}
# Code that writes to or removes the dataset by name. Merely mentioning the name is fine.
CODE_WRITES = re.compile(
    r"(remove|unlink|rename|replace|truncate|to_csv)\([^()\n]*bankloans\.csv"
    r"|open\([^()\n]*bankloans\.csv['\"]\s*,\s*(mode\s*=\s*)?['\"][wax]"
    r"|bankloans\.csv['\"]\s*\)\.(unlink|rename|replace|write_text|write_bytes)\("
)


def is_dataset(arg):
    """True if the argument names the dataset, directly or through a glob."""
    arg = arg.split("=", 1)[-1] if arg.startswith(("of=", "--target-directory=")) else arg
    name = os.path.basename(arg.rstrip("/")).lower()
    return bool(name) and fnmatch(DATASET, name)


def holds_dataset(arg):
    """True if the argument is the project folder or a folder above it."""
    path = Path(os.path.expandvars(os.path.expanduser(arg)))
    path = (path if path.is_absolute() else ROOT / path).resolve()
    return path == ROOT or path in ROOT.parents


def segments(command):
    """Split a shell command into simple commands, each a list of tokens."""
    lexer = shlex.shlex(command.replace("\\\n", " "), posix=True, punctuation_chars=PUNCTUATION)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    current = []
    for token in lexer:
        if token and set(token) <= set(PUNCTUATION) and not set(token) & set("<>"):
            yield current
            current = []
        else:
            current.append(token)
    yield current


def check_segment(tokens, command):
    for i, token in enumerate(tokens[:-1]):
        if ">" in token and set(token) <= set(PUNCTUATION) and is_dataset(tokens[i + 1]):
            return "redirects output into the dataset"

    words = list(tokens)
    through_xargs = "xargs" in words
    while words and (os.path.basename(words[0]) in WRAPPERS or re.match(r"^(\w+=|-)", words[0])):
        words.pop(0)
    if not words:
        return None
    name, args = os.path.basename(words[0]), words[1:]
    paths = [a for a in args if not a.startswith("-")]

    if name in SHELLS and "-c" in args[:-1]:
        return check_command(args[args.index("-c") + 1])
    if name == "git" and args:
        flags = "".join(a for a in args[1:] if a.startswith("-"))
        if args[0] == "clean" and re.search("[xX]", flags):
            return "git clean -x/-X deletes ignored files, including the dataset"
        if args[0] in ("rm", "mv") and any(map(is_dataset, paths[1:])):
            return f"git {args[0]} on the dataset"
    if name in REMOVERS:
        if through_xargs and re.search(r"bankloans|\.csv", command):
            return f"pipes file names that may include the dataset into {name}"
        if any(is_dataset(p) or holds_dataset(p) for p in paths):
            return f"{name} would delete or move the dataset"
    if name in COPIERS and len(paths) > 1 and is_dataset(paths[-1]):
        return f"{name} would overwrite the dataset"
    in_place = name in ("sed", "perl") and any(re.match(r"^-[a-zA-Z]*i|^--in-place", a) for a in args)
    if (name == "tee" or in_place) and any(map(is_dataset, paths)):
        return f"{name} would rewrite the dataset"
    if name == "dd" and any(a.startswith("of=") and is_dataset(a) for a in args):
        return "dd would overwrite the dataset"
    if name == "find" and ("-delete" in args or "rm" in args):
        filters = [args[i + 1] for i, a in enumerate(args[:-1]) if a in ("-name", "-iname")]
        if not filters or any(map(is_dataset, filters)):
            return "find could delete the dataset"
    if name.startswith("python") and CODE_WRITES.search(command):
        return "inline or script code that may change the dataset"
    return None


def check_command(command):
    """Return why a shell command is unsafe for the dataset, or None."""
    try:
        parts = list(segments(command))
    except ValueError:  # unbalanced quotes: fall back to a plain text match
        if "bankloans" in command and re.search(r"\b(rm|mv|truncate|shred|unlink)\b|>", command):
            return "unparseable command that may change the dataset"
        return None
    for tokens in parts:
        reason = check_segment(tokens, command)
        if reason:
            return reason
    return None


def check(payload):
    tool_input = payload.get("tool_input") or {}
    if payload.get("tool_name") == "Bash":
        return check_command(tool_input.get("command", ""))
    target = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if os.path.basename(target).lower() == DATASET:
        return "writing to the dataset is not allowed"
    return None


def main():
    reason = check(json.load(sys.stdin))
    if reason:
        print(
            f"Blocked: {reason}. {DATASET} is protected and must not be deleted or changed. "
            "Do not work around this; ask the user if the file really needs to change.",
            file=sys.stderr,
        )
        sys.exit(2)


if __name__ == "__main__":
    main()
