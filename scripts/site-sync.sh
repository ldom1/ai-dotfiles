#!/usr/bin/env bash
# site-sync.sh — rewrite https://www.dombot.tech/ai-dotfiles/ after a push to main of ai-dotfiles.
# Started detached by git-hooks/pre-push.local. An unattended `claude -p` runs the
# `update-ai-dotfiles-page` skill of the dombot-landing repo, which publishes to its main branch.
#
#   scripts/site-sync.sh <sha>      wait until origin/main is <sha>, then run the agent
#   scripts/site-sync.sh --status   print the last status line
#
# Files: ~/.claude/logs/site-sync.log (full output), site-sync.status (one line), site-sync.lock.
# Tunables (env): SITE_REPO, SITE_SYNC_MODEL (sonnet), SITE_SYNC_MAX_USD (5), SITE_SYNC_WAIT (600 s),
# SITE_SYNC_TIMEOUT (3600 s).
set -euo pipefail

LOG_DIR="$HOME/.claude/logs"
STATUS="$LOG_DIR/site-sync.status"
LOG="$LOG_DIR/site-sync.log"
mkdir -p "$LOG_DIR"

if [[ "${1:-}" == --status ]]; then
  cat "$STATUS" 2>/dev/null || echo "site-sync: no run yet"
  exit 0
fi
sha="${1:?usage: site-sync.sh <sha> | --status}"

# A git hook exports GIT_DIR and friends: they would point every git call below at ai-dotfiles.
while IFS= read -r v; do unset "$v"; done < <(env | sed -n 's/^\(GIT_[A-Z_]*\)=.*/\1/p')

DOTFILES="$HOME/ai-dotfiles" # the installed harness: holds config/brain.env, outlives release worktrees
# shellcheck source=/dev/null
[[ -f "$DOTFILES/config/brain.env" ]] && source "$DOTFILES/config/brain.env"
SITE_REPO="${SITE_REPO:-${LAB_ROOT:-$HOME/lab_perso}/dombot-landing}"
MODEL="${SITE_SYNC_MODEL:-sonnet}"
MAX_USD="${SITE_SYNC_MAX_USD:-5}"
WAIT="${SITE_SYNC_WAIT:-600}"
RUN_TIMEOUT="${SITE_SYNC_TIMEOUT:-3600}"

status() { printf '%s %s %s\n' "$(date -Iseconds)" "${sha:0:7}" "$*" | tee "$STATUS" >>"$LOG"; }

exec 9>"$LOG_DIR/site-sync.lock"
flock -w "$RUN_TIMEOUT" 9 || { status "failed: another run still holds the lock"; exit 1; }

status "waiting for origin/main"
deadline=$((SECONDS + WAIT))
until [[ "$(git -C "$DOTFILES" ls-remote origin refs/heads/main 2>/dev/null | cut -f1)" == "$sha" ]]; do
  ((SECONDS < deadline)) || { status "skipped: origin/main never reached this sha (push refused?)"; exit 0; }
  sleep 15
done
git -C "$DOTFILES" fetch -q origin main || true # the skill fetches again; a flaky TLS error must not end the run

[[ -d "$SITE_REPO/.git" ]] || { status "failed: no clone at $SITE_REPO"; exit 1; }
status "running (model $MODEL, max \$$MAX_USD)"
prompt="Use the skill update-ai-dotfiles-page. ai-dotfiles origin/main is now at $sha. \
Follow the skill to the end without asking questions. Your last line must start with 'SITE-SYNC:'."
tools=(Read Edit Write Glob Grep Skill
  "Bash(git:*)" "Bash(gh:*)" "Bash(python3:*)" "Bash(node:*)" "Bash(docker:*)" "Bash(curl:*)"
  "Bash(uv:*)" "Bash(cp:*)" "Bash(ls:*)" "Bash(grep:*)" "Bash(sed:*)" "Bash(cat:*)" "Bash(wc:*)"
  "Bash(date:*)" "Bash(sleep:*)" "Bash(mkdir:*)" "Bash(cut:*)" "Bash(head:*)" "Bash(tail:*)")
rc=0
out=$(cd "$SITE_REPO" && timeout "$RUN_TIMEOUT" claude -p "$prompt" --model "$MODEL" \
  --max-budget-usd "$MAX_USD" --permission-mode acceptEdits --allowedTools "${tools[@]}" \
  --add-dir "$DOTFILES" ${BRAIN_PATH:+--add-dir "$BRAIN_PATH"} 2>&1) || rc=$?
printf '%s\n' "--- $(date -Iseconds) ${sha:0:7} exit $rc" "$out" >>"$LOG"
line=$(grep -o 'SITE-SYNC:.*' <<<"$out" | tail -1 || true)
status "${line:-failed: exit $rc and no SITE-SYNC line, see $LOG}"
