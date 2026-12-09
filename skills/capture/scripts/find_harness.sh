#!/usr/bin/env bash
# Print the harness root(s) of the current session: the git root itself, or a sibling of it,
# that holds harness.yaml and .claude/skills/harness-save/SKILL.md (repos built from harness-template).
# No output: the session has no harness.
root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
for d in "$root" "$(dirname "$root")"/*; do
  [ -f "$d/harness.yaml" ] && [ -f "$d/.claude/skills/harness-save/SKILL.md" ] && echo "$d"
done | awk '!seen[$0]++'
