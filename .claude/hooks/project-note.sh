#!/usr/bin/env bash
# SessionStart: inject the project note (`projects/<slug>.md`), cut at the last whole line within
# PROJECT_NOTE_MAX_BYTES (default 6000).
# A hook of its own: Claude Code caps each hook's output at about 10,000 characters, and
# brain-session-start.sh fills its 9,500 B with the pitfalls. Spec: 2026-12-17-session-start-split-design.
# Waits for the vault pull of brain-session-start.sh (BRAIN_SYNC_WAIT, default 110 s), then reads anyway.
# BRAIN_LOAD_SLIM=1 skips the note. Fail-open: always exit 0.
set -uo pipefail

AI_DOTFILES="${AI_DOTFILES:-$HOME/ai-dotfiles}"
LOG_DIR="$AI_DOTFILES/.claude/logs"
mkdir -p "$LOG_DIR" 2>/dev/null || true
# shellcheck source=../../scripts/brain-context-lib.sh
source "$AI_DOTFILES/scripts/brain-context-lib.sh" || exit 0

INPUT=$(cat 2>/dev/null || true)
brain_wait_for_sync "$INPUT"

if [[ "${BRAIN_LOAD_SLIM:-0}" == "1" ]]; then
  echo "[brain-load] slim mode — project note skipped"
  exit 0
fi

# Claude Code already @-imports .claude/memory/ via the project CLAUDE.md: skip it here.
BRAIN_LOAD_SKIP_MEMORY=1 bash "$AI_DOTFILES/skills/brain-load/scripts/load.sh" \
  --max-bytes "${PROJECT_NOTE_MAX_BYTES:-6000}" 2>>"$LOG_DIR/brain-load.log" || true
bash "$AI_DOTFILES/scripts/log-skill-usage.sh" brain-load "claude:sessionStart" 2>/dev/null || true
exit 0
