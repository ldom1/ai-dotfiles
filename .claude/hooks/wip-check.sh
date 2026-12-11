#!/usr/bin/env bash
# SessionStart: work in progress (active sessions, old open PR/MR, agentic work streams). See scripts/wip-check.py.
# A separate hook: its stdout must be one JSON object (`systemMessage` reaches the user), so it cannot share
# brain-session-start.sh, which prints plain text. Fail-open: always exit 0.
set -uo pipefail

AI_DOTFILES="${AI_DOTFILES:-$HOME/ai-dotfiles}"
ENV_FILE="${BRAIN_ENV_FILE:-$AI_DOTFILES/config/brain.env}"
# shellcheck source=/dev/null
[[ -f "$ENV_FILE" ]] && source "$ENV_FILE"
export BRAIN_PATH LAB_ROOT WIP_GITLAB_HOSTS 2>/dev/null
python3 -I "$AI_DOTFILES/scripts/wip-check.py" 2>/dev/null || true
