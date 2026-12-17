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
and the untracked ones, NUL-separated so any file name passes whole; --force-exclude
keeps the project's exclude settings. `uv run --frozen` is used only for what `uv run`
installs (project dependencies, uv dev-dependencies, default groups) and only with a
uv.lock, so the hook never writes a lock file; otherwise ruff runs through `uvx`.
pytest is appended only when installed that way and tests/ holds a test file: with
no tests pytest exits 5, and the Stop hook would block every turn.
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

FILES = (
    "{ git diff -z --name-only --diff-filter=d HEAD -- '*.py'; "
    "git ls-files -z -o --exclude-standard -- '*.py'; }"
)
RUFF = "ruff check --force-exclude --extend-select C901"
PYTEST = " && uv run --frozen pytest -x -q"


def installed(pyproject: dict) -> set[str]:
    """Canonical names `uv run` installs: project deps, uv dev-dependencies, default groups."""
    uv = pyproject.get("tool", {}).get("uv", {})
    groups = pyproject.get("dependency-groups", {})
    specs = list(pyproject.get("project", {}).get("dependencies", [])) + list(
        uv.get("dev-dependencies", [])
    )
    todo, seen = list(uv.get("default-groups", ["dev"])), set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        for entry in groups.get(name, []):
            if isinstance(entry, dict):
                todo.append(entry.get("include-group", ""))
            else:
                specs.append(entry)
    names: set[str] = set()
    for spec in specs:
        try:
            names.add(canonicalize_name(Requirement(spec).name))
        except (InvalidRequirement, TypeError):
            continue
    return names


def stop_check_command(project: Path) -> str | None:
    """Return the stop-check command for the project, or None when none should be proposed."""
    pyproject = project / "pyproject.toml"
    if not pyproject.is_file() or (project / ".claude/stop-check").exists():
        return None
    deps = (
        installed(tomllib.loads(pyproject.read_text()))
        if (project / "uv.lock").is_file()
        else set()
    )
    command = f"{FILES} | xargs -0 -r {'uv run --frozen' if 'ruff' in deps else 'uvx'} {RUFF}"
    tests = project / "tests"
    if "pytest" in deps and tests.is_dir() and any(tests.rglob("test_*.py")):
        command += PYTEST
    return command


def main(argv: list[str]) -> int:
    """Print the stop-check command for argv[0] (default: cwd); return 1 when there is none."""
    command = stop_check_command(Path(argv[0]) if argv else Path.cwd())
    if command is None:
        return 1
    print(command)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
