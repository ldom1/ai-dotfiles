#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["packaging"]
# ///
"""Print the `.claude/stop-check` command to propose for a Python project.

Usage: uv run --script stop_check_command.py <project>
Exit 0 and print the command; exit 1 and print nothing when the project has no
pyproject.toml or already has a .claude/stop-check (never overwritten).

Ruff runs with C901 (complexity, off by default) on the .py files changed since HEAD
and the untracked ones, through `uv run` when the project declares it, else `uvx`. pytest is appended only when declared and `tests/` exists:
with no tests pytest exits 5, and the Stop hook would block every turn.
"""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

# Changed (not deleted) and untracked .py files only: legacy code the turn did not touch never blocks.
FILES = "{ git diff --name-only --diff-filter=d HEAD -- '*.py'; git ls-files -o --exclude-standard -- '*.py'; }"
RUFF = "ruff check --extend-select C901"


def declared(pyproject: dict) -> set[str]:
    """Canonical names declared in project, optional, dependency-group or uv dev lists."""
    project = pyproject.get("project", {})
    lists = [project.get("dependencies", []), pyproject.get("tool", {}).get("uv", {}).get("dev-dependencies", [])]
    lists += project.get("optional-dependencies", {}).values()
    lists += pyproject.get("dependency-groups", {}).values()
    names = set()
    for spec in (s for group in lists for s in group if isinstance(s, str)):
        try:
            names.add(canonicalize_name(Requirement(spec).name))
        except InvalidRequirement:
            continue
    return names


def stop_check_command(project: Path) -> str | None:
    pyproject = project / "pyproject.toml"
    if not pyproject.is_file() or (project / ".claude/stop-check").exists():
        return None
    deps = declared(tomllib.loads(pyproject.read_text()))
    command = f"{FILES} | xargs -r {'uv run' if 'ruff' in deps else 'uvx'} {RUFF}"
    if "pytest" in deps and (project / "tests").is_dir():
        command += " && uv run pytest -x -q"
    return command


def main(argv: list[str]) -> int:
    command = stop_check_command(Path(argv[0]) if argv else Path.cwd())
    if command is None:
        return 1
    print(command)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
