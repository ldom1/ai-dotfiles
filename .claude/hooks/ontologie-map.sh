#!/usr/bin/env bash
# SessionStart: inject the ontology of the current project: its elements by level (concepts, sujets,
# technologies), with titles. The map is `meta/ontologie-maps/<slug>-ontologie.md`, written by
# `scripts/ontologie.py maps` in /capture and /brain-audit: one file to read, because the vault can
# sit on a slow disk (/mnt/c under WSL). Spec: 2026-12-17-session-start-split-design.
# ONTOLOGIE_MAP_MAX_BYTES (default 4000) cuts the map at the last whole line.
# Waits for the vault pull of brain-session-start.sh (BRAIN_SYNC_WAIT, default 110 s). Fail-open: always exit 0.
set -uo pipefail

AI_DOTFILES="${AI_DOTFILES:-$HOME/ai-dotfiles}"
MAX_BYTES="${ONTOLOGIE_MAP_MAX_BYTES:-4000}"
# shellcheck source=../../scripts/brain-context-lib.sh
source "$AI_DOTFILES/scripts/brain-context-lib.sh" || exit 0

INPUT=$(cat 2>/dev/null || true)
SLUG="$(bash "$AI_DOTFILES/skills/brain-load/scripts/load.sh" --slug-only 2>/dev/null | sed -n 's/^slug=//p' | head -1)"
[[ -n "$SLUG" ]] || exit 0

ENV_FILE="${BRAIN_ENV_FILE:-$AI_DOTFILES/config/brain.env}"
# shellcheck source=/dev/null
[[ -f "$ENV_FILE" ]] && source "$ENV_FILE"
brain_wait_for_sync "$INPUT"

MAP="${BRAIN_PATH:-}/meta/ontologie-maps/$SLUG-ontologie.md"
if [[ -f "$MAP" ]]; then
  # Bytes, not characters (LC_ALL=C); skip the generated-file comment.
  LC_ALL=C awk -v max="$MAX_BYTES" '
    /^<!--.*-->$/ && NR == 1 { next }
    { n = length($0) + 1; if (used + n > max) { cut = 1; exit } used += n; print }
    END { if (cut) printf "[ontologie-map] truncated: %d B kept, cap %d B\n", used, max }' "$MAP"
elif grep -q '^## Ontologie' "${BRAIN_PATH:-}/projects/$SLUG.md" 2>/dev/null; then
  echo "[ontologie-map] no map for $SLUG: run uv run --script ~/ai-dotfiles/scripts/ontologie.py maps"
fi
exit 0
