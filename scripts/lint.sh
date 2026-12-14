#!/usr/bin/env bash
# lint.sh — run ruff, mypy and pylint on the tracked Python files (config: pyproject.toml).
# Used by the git-promotion gate (.git-promotion.json).
# Usage: scripts/lint.sh [file.py ...]   (no argument: every tracked *.py except test fixtures)
# mypy and pylint get an explicit file list: `mypy .` skips the hidden .claude/ folder and
# `pylint .` walks untracked folders.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

if (($#)); then
  files=("$@")
else
  mapfile -t files < <(git ls-files -- '*.py' ':!:.claude/hooks/tests/fixtures/**')
fi
((${#files[@]})) || { echo "[lint] no Python files"; exit 0; }

uv run ruff check -- "${files[@]}"
uv run ruff format --check -- "${files[@]}"
uv run mypy -- "${files[@]}"
uv run pylint -- "${files[@]}"
