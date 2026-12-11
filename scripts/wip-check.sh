#!/usr/bin/env bash
# SessionStart: work in progress, in two lines. Never blocks; fail-open.
# 1. Warning: more than SESSIONS_MAX Claude Code sessions are active, this one included.
#    Source: ~/.claude/sessions/<pid>.json, written by Claude Code (internal format, not documented: if it changes,
#    this line goes silent). A session counts when its pid is alive with the same start time (`procStart` = field 22
#    of /proc/<pid>/stat) and its status is not "shell". Cursor and Vibe sessions are not seen.
# 2. Information: agentic work streams. A local branch other than main/master/develop/preprod with a
#    `Co-Authored-By: Claude` commit of the last WIP_DAYS days that no default branch holds, in a repo named by a
#    vault project note (`path:`). The day window matters: squash-merged branches stay "unmerged" for git forever.
set -uo pipefail

SESSIONS_DIR="${CLAUDE_SESSIONS_DIR:-$HOME/.claude/sessions}"
SESSIONS_MAX="${SESSIONS_MAX:-2}"
DAYS="${WIP_DAYS:-7}"

# ── 1. Active sessions (warning)
if [[ -d "$SESSIONS_DIR" && "$SESSIONS_MAX" =~ ^[0-9]+$ ]]; then
  python3 -I - "$SESSIONS_DIR" "$SESSIONS_MAX" "$HOME" <<'PY' 2>/dev/null
import json, os, sys
from pathlib import Path

folder, limit, home = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]


def stat_fields(pid: int) -> list[str]:
    """Fields of /proc/<pid>/stat after the command name: [0] = state (field 3), [1] = ppid, [19] = start time."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    except (OSError, IndexError):
        return []


ancestors, pid = set(), os.getpid()
while pid > 1 and pid not in ancestors:
    ancestors.add(pid)
    fields = stat_fields(pid)
    pid = int(fields[1]) if len(fields) > 1 else 0

others = []
for f in folder.glob("*.json"):
    try:
        d = json.loads(f.read_text())
        pid = int(d["pid"])
    except (OSError, ValueError, KeyError, TypeError):
        continue
    fields = stat_fields(pid)
    if pid in ancestors or d.get("status") == "shell" or len(fields) < 20 or fields[19] != str(d.get("procStart")):
        continue
    others.append(f'{d.get("name") or "unnamed"} ({str(d.get("cwd", "?")).replace(home, "~", 1)})')

total = len(others) + 1  # + this session
if total > limit:
    line = (f"[wip] {total} Claude sessions active, this one included (limit {limit}): {', '.join(sorted(others))}. "
            "Tell the user before starting another topic and ask which session to close.")
    print(line[:500])
PY
fi

# ── 2. Agentic work streams (information)
VAULT="${BRAIN_PATH:-}"
[[ -d "$VAULT/projects" && "$DAYS" =~ ^[0-9]+$ ]] || exit 0

DEFAULTS=(main master develop preprod)
ARGS=()
PATTERNS=()
for b in "${DEFAULTS[@]}"; do ARGS+=(--exclude="$b"); PATTERNS+=("refs/heads/$b" "refs/remotes/*/$b"); done

streams=$(
  for note in "$VAULT"/projects/*.md; do
    p=$(sed -n 's/^path: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p' "$note" | head -1)
    [[ -n "$p" ]] || continue
    p=${p/#\~/$HOME}
    p=${p/\$LAB_ROOT/${LAB_ROOT:-$HOME/lab_perso}}
    git -C "$p" rev-parse --git-dir >/dev/null 2>&1 || continue
    # --glob would append /* to a pattern without wildcard: list the existing default refs instead.
    mapfile -t defaults < <(git -C "$p" for-each-ref --format='%(refname)' "${PATTERNS[@]}")
    git -C "$p" log --source --since="$DAYS.days" -i --grep='^Co-Authored-By: Claude' --format=%S \
      "${ARGS[@]}" --branches --not "${defaults[@]}" \
      2>/dev/null | sed "s#^\(refs/heads/\)\{0,1\}#$(basename "$p"):#"
  done | LC_ALL=C sort -u
)
n=$(grep -c . <<<"$streams")
(( n > 0 )) || exit 0
list=$(paste -sd, <<<"$streams" | sed 's/,/, /g')
line="[wip] info: $n agentic work streams (Claude commits in the last $DAYS days): $list."
printf '%s\n' "${line:0:400}"
