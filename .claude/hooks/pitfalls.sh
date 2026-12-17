#!/usr/bin/env bash
# SessionStart: maintenance alerts (one weekday), the project's open review items (one line), then
# pitfalls.md within PITFALLS_MAX_BYTES (default 7,000 B, also the write-time cap of
# scripts/check-pitfalls-budget.sh). Claude Code caps each hook's output at about 10,000 characters:
# the whole output stays within 9,500 B (BRAIN_CONTEXT_MAX_BYTES), the pitfalls printed last.
# Waits for the vault pull of brain-session-start.sh (BRAIN_SYNC_WAIT, default 110 s). Fail-open: always exit 0.
set -uo pipefail

AI_DOTFILES="${AI_DOTFILES:-$HOME/ai-dotfiles}"
LOG_DIR="$AI_DOTFILES/.claude/logs"
LOG_FILE="$LOG_DIR/brain-load.log"
mkdir -p "$LOG_DIR" 2>/dev/null || true
# shellcheck source=../../scripts/brain-context-lib.sh
source "$AI_DOTFILES/scripts/brain-context-lib.sh" || exit 0

INPUT=$(cat 2>/dev/null || true)
ENV_FILE="${BRAIN_ENV_FILE:-$AI_DOTFILES/config/brain.env}"
# shellcheck source=/dev/null
[[ -f "$ENV_FILE" ]] && source "$ENV_FILE"
brain_wait_for_sync "$INPUT"

# Buffer stdout: the pitfalls, printed last, get the bytes the lines before them leave.
OUT_BUF=$(mktemp)
exec 3>&1 >"$OUT_BUF"
trap 'exec 1>&3; cat "$OUT_BUF"; rm -f "$OUT_BUF"' EXIT

# Maintenance alerts wait for one day a week, so a session does not open on side tasks.
# BRAIN_MAINT_DAY: ISO weekday (1 = Monday … 7 = Sunday), default 5 (Friday); "all" = every day.
MAINT_DAY="${BRAIN_MAINT_DAY:-5}"
if [[ "$MAINT_DAY" == all || "$MAINT_DAY" == "$(date +%u)" ]]; then
  # Vendored skill pins vs GitHub latest (cached ≤24h, fail-open)
  bash "$AI_DOTFILES/scripts/check-vendored-skill-updates.sh" --inject 2>>"$LOG_FILE" || true

  # local-ci runner manifest vs latest ubuntu24 release (cached 7d, report only, fail-open)
  bash "$AI_DOTFILES/scripts/check-ci-runner-drift.sh" 2>/dev/null || true

  # Maintenance nudge: /brain-audit is manual; its digest step writes meta/last-maintenance.md.
  LAST_MAINT=$(grep -oP '\*\*Epoch Seconds:\*\* \K[0-9]+' "${BRAIN_PATH:-}/meta/last-maintenance.md" 2>/dev/null || echo 0)
  if (( $(date +%s) - LAST_MAINT > 7 * 86400 )); then
    echo "[brain] maintenance due — last /brain-audit: $(date -d "@$LAST_MAINT" +%F 2>/dev/null || echo never). Offer it to the user."
  fi
fi

# Open review items of this project (one line ≤ 300 B, empty when none; fail-open).
REVIEW_SLUG=$(bash "$AI_DOTFILES/skills/brain-load/scripts/load.sh" --slug-only 2>>"$LOG_FILE" | sed -n 's/^slug=//p' | head -1 || true)
if [[ -n "$REVIEW_SLUG" ]]; then
  # uv: PATH, else ~/.local/bin (Claude Code's PATH can lack that folder); a missing uv stays fail-open
  uv=$(command -v uv || echo "$HOME/.local/bin/uv")
  timeout 3 "$uv" run --script "$AI_DOTFILES/scripts/tasks-review.py" summary --project "$REVIEW_SLUG" \
    "${BRAIN_PATH:-}/inbox/review" 2>>"$LOG_FILE" | head -c 300 || true
fi

# pitfalls.md is a distilled rule list. The last-resort cut keeps whole sections only.
brain_print_pitfalls "${BRAIN_PATH:-}/resources/operational/ai-agents/pitfalls.md" \
  "$BRAIN_CONTEXT_MAX_BYTES" "$(wc -c <"$OUT_BUF")"
exit 0
