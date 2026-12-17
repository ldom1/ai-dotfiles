#!/usr/bin/env bash
# SessionStart: settings drift check, last-exit summary, brain-sync start (startup/resume only);
# export BRAIN_PATH for Bash tools. The pitfalls, the project note, the domain map and the ontology
# have their own hooks (pitfalls.sh, project-note.sh, domain-map.sh, ontologie-map.sh): Claude Code
# caps each hook's output at 10,000 characters. They read the vault this hook pulls:
# brain_sync_done tells them it is over.
set -euo pipefail

AI_DOTFILES="${AI_DOTFILES:-$HOME/ai-dotfiles}"
SYNC="$AI_DOTFILES/skills/brain-sync/scripts/sync.sh"
LOG_DIR="$AI_DOTFILES/.claude/logs"
LOG_FILE="$LOG_DIR/brain-load.log"

mkdir -p "$LOG_DIR"

# shellcheck source=../../scripts/brain-context-lib.sh
source "$AI_DOTFILES/scripts/brain-context-lib.sh"

# Hook JSON is on stdin; do not rely on jq (may be missing in hook PATH).
INPUT=$(cat || true)
# On any exit, release the reader hooks.
trap 'brain_sync_done "$INPUT"' EXIT

# ── Settings drift (e.g. after a git pull that changed settings.json.tpl).
# merge-settings.py --dry-run lists what install.sh would add. Plugin and
# marketplace drift alone auto-runs install.sh. Drift in permissions, env or
# hooks is only reported: it changes behavior, so the user runs install.sh.
# Changes take effect from the *next* session — Claude Code has already read
# settings.json by the time this hook runs.
TPL_FILE="$AI_DOTFILES/.claude/settings.json.tpl"
SETTINGS_FILE="$AI_DOTFILES/.claude/settings.json"
MERGE="$AI_DOTFILES/scripts/merge-settings.py"
if [[ -f "$TPL_FILE" && -f "$MERGE" ]]; then
  # Key paths of planned additions, e.g. enabledPlugins.x, permissions.deny, hooks.Stop
  ADDS=$(python3 "$MERGE" --dry-run "$TPL_FILE" "$SETTINGS_FILE" 2>/dev/null | sed -n 's/^add \([^:]*\):.*/\1/p' | awk '!seen[$0]++' || true)
  NEW_KEYS=$(grep -v -E '^(enabledPlugins|extraKnownMarketplaces)\.' <<<"$ADDS" | paste -sd, - | sed 's/,/, /g' || true)
  if [[ -n "$NEW_KEYS" ]]; then
    echo "[install-check] template adds: $NEW_KEYS — run scripts/install.sh" | tee -a "$LOG_FILE"
  elif [[ -n "$ADDS" ]]; then
    echo "[install-check] settings.json missing: $(paste -sd, - <<<"$ADDS") — running scripts/install.sh" | tee -a "$LOG_FILE"
    RC=0
    RUN_OUT=$(bash "$AI_DOTFILES/scripts/install.sh" 2>&1) || RC=$?
    echo "$RUN_OUT" >>"$LOG_FILE"
    if (( RC == 0 )); then
      echo "[install-check] install.sh done — new plugins active from next session"
    else
      grep '^CONFLICT ' <<<"$RUN_OUT" || true
      echo "[install-check] install.sh failed (exit $RC) — see $LOG_FILE"
    fi
  fi
fi

ENV_FILE="${BRAIN_ENV_FILE:-}"
if [[ -z "$ENV_FILE" || ! -f "$ENV_FILE" ]]; then
  ENV_FILE="$AI_DOTFILES/config/brain.env"
fi
if [[ -f "$ENV_FILE" ]]; then
  # shellcheck source=/dev/null
  source "$ENV_FILE"
fi

SID=""
if [[ "$INPUT" =~ \"session_id\"[[:space:]]*:[[:space:]]*\"([^\"]+)\" ]]; then
  SID="${BASH_REMATCH[1]}"
fi
if [[ -n "${CLAUDE_ENV_FILE:-}" && -n "${BRAIN_PATH:-}" ]]; then
  printf 'export BRAIN_PATH=%q\n' "$BRAIN_PATH" >> "$CLAUDE_ENV_FILE"
fi
# pattern-drift.py reads LAB_ROOT from the environment (default ~/lab_perso).
if [[ -n "${CLAUDE_ENV_FILE:-}" && -n "${LAB_ROOT:-}" ]]; then
  printf 'export LAB_ROOT=%q\n' "$LAB_ROOT" >> "$CLAUDE_ENV_FILE"
fi
# Lets /capture find this session's transcript (harness-metrics.py session --id).
if [[ -n "${CLAUDE_ENV_FILE:-}" && -n "$SID" ]]; then
  printf 'export CLAUDE_SESSION_ID=%q\n' "$SID" >> "$CLAUDE_ENV_FILE"
fi

SOURCE="startup"
if [[ "$INPUT" =~ \"source\"[[:space:]]*:[[:space:]]*\"([^\"]+)\" ]]; then
  SOURCE="${BASH_REMATCH[1]}"
fi

if [[ "$SOURCE" == "startup" || "$SOURCE" == "resume" ]]; then
  # Summarize the last exit log before pulling (so user sees what happened on /exit)
  # One status line (+ ≤ 5 notable lines); the full log stays readable as .prev.
  EXIT_LOG="$HOME/.claude/logs/brain-sync-end.log"
  if [[ -f "$EXIT_LOG" ]]; then
    python3 "$AI_DOTFILES/scripts/summarize-sync-log.py" "$EXIT_LOG" || tail -5 "$EXIT_LOG"
    mv -f "$EXIT_LOG" "$EXIT_LOG.prev"
  fi
  "$SYNC" start >>"$LOG_FILE" 2>&1 || true
  bash "$AI_DOTFILES/scripts/log-skill-usage.sh" brain-sync "claude:sessionStart" 2>/dev/null || true
fi
# Also with no pull (clear, compact): the readers wait for this marker.
brain_sync_done "$INPUT"

# Always emit BRAIN_PATH so Bash tool processes can use it
echo "BRAIN_PATH=${BRAIN_PATH:-unset}"
