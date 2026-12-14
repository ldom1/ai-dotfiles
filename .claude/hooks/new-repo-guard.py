#!/usr/bin/env python3
"""PreToolUse (Bash, Write, Edit): refuse to create a repo that a recorded decision forbids.

Rules: config/new-repo-guard.json. Each rule names a `dir_glob` under `$LAB_ROOT` (for example
`*-deployment`) and the reason. The hook denies:
- Bash: a word that resolves to `$LAB_ROOT/<name>` or below it, where `<name>` matches the glob and
  `$LAB_ROOT/<name>` does not exist yet (mkdir, cp -r, git init/clone, cd && …). Words with glob
  characters are skipped (`ls ~/lab/*-deployment` reads, it does not create).
- Bash: `gh repo create` with a repo name, or a cwd, that matches the glob, existing dir or not.
- Write/Edit: a file_path below `$LAB_ROOT/<name>` when `$LAB_ROOT/<name>` does not exist yet.
Existing matching dirs stay editable (legacy repos being migrated or archived).
`$LAB_ROOT` comes from the environment, else from config/brain.env. Bad input fails open.
The user can still run a denied command with `! <cmd>`.
"""

import json
import os
import shlex
import subprocess
import sys
from fnmatch import fnmatchcase
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULES = ROOT / "config" / "new-repo-guard.json"


def lab_root() -> str:
    """The lab root from `$LAB_ROOT`, else from config/brain.env, else an empty string."""
    if os.environ.get("LAB_ROOT"):
        return os.environ["LAB_ROOT"]
    env = ROOT / "config" / "brain.env"
    if not env.is_file():
        return ""
    out = subprocess.run(
        ["bash", "-c", 'set -a; . "$1" >/dev/null 2>&1; printf %s "${LAB_ROOT-}"', "_", str(env)],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return out.stdout.strip()


def expand(word: str, cwd: str, lab: str) -> str:
    """Expand `$LAB_ROOT`, `$HOME` and `~` in a command word and make it an absolute path."""
    home = os.environ.get("HOME", "")
    for var, val in (("${LAB_ROOT}", lab), ("$LAB_ROOT", lab), ("${HOME}", home), ("$HOME", home)):
        word = word.replace(var, val)
    if word == "~" or word.startswith("~/"):
        word = home + word[1:]
    if "=" in word and not word.startswith("/"):  # --source=dir, of=dir
        word = word.split("=", 1)[1]
    return os.path.normpath(os.path.join(cwd, word))


def top_dir(path: str, lab: str) -> str | None:
    """The `$LAB_ROOT/<name>` that path is in, or None when path is not below `$LAB_ROOT`."""
    rel = os.path.relpath(path, lab)
    if rel == "." or rel.startswith(".."):
        return None
    return os.path.join(lab, rel.split(os.sep, 1)[0])


def hit(path: str, lab: str, rules: list, new_only: bool = True):
    """The first rule whose `dir_glob` matches the top dir of path, or None."""
    top = top_dir(path, lab)
    if not top or (new_only and os.path.isdir(top)):
        return None
    return next((r for r in rules if fnmatchcase(os.path.basename(top), r["dir_glob"])), None)


def words(cmd: str) -> list[str]:
    """Split a command into shell words, or on whitespace when the quotes do not balance."""
    try:
        lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()<>")
        lex.whitespace_split = True
        return list(lex)
    except ValueError:
        return cmd.split()


def check_bash(cmd: str, cwd: str, lab: str, rules: list):
    """The rule hit by a Bash command that creates a forbidden repo dir, or None."""
    ws = [
        x for w in words(cmd) for x in (words(w) if " " in w or "\n" in w else [w])
    ]  # bash -c '…', one level
    for i in range(len(ws) - 2):
        if ws[i : i + 3] == ["gh", "repo", "create"]:
            args = [
                w for w in ws[i + 3 :] if not w.startswith("-") and not set(w) <= set(";&|()<>")
            ][:1]
            for name in args + [cwd]:
                base = os.path.basename(name.rstrip("/"))
                rule = next((r for r in rules if fnmatchcase(base, r["dir_glob"])), None)
                if rule:
                    return rule
    for w in ws:
        if (
            not w
            or set(w) <= set(";&|()<>")
            or any(c in w for c in "*?[")
            or w.startswith("-")
            and "=" not in w
        ):
            continue
        rule = hit(expand(w, cwd, lab), lab, rules)
        if rule:
            return rule
    return None


def main() -> int:
    """Deny the tool call when it would create a repo that a rule forbids."""
    try:
        event = json.load(sys.stdin)
        rules = json.loads(RULES.read_text())["rules"]
    except (ValueError, OSError, KeyError):
        return 0
    lab = lab_root()
    if not lab or not rules:
        return 0
    lab = os.path.normpath(os.path.expanduser(lab))
    tool, inp = event.get("tool_name", ""), event.get("tool_input") or {}
    cwd = event.get("cwd") or os.getcwd()
    if tool == "Bash":
        rule = check_bash(inp.get("command") or "", cwd, lab, rules)
    elif tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = inp.get("file_path") or inp.get("notebook_path") or ""
        rule = hit(os.path.normpath(os.path.join(cwd, path)), lab, rules) if path else None
    else:
        rule = None
    if not rule:
        return 0
    reason = (
        f"new-repo-guard {rule['id']}: {rule['why']} "
        "Not run. Ask the user; they can run it with ! if intended."
    )
    decision = {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }
    print(json.dumps({"hookSpecificOutput": decision}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
