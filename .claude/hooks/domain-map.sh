#!/usr/bin/env bash
# SessionStart: inject the map of the current project's vault domain.
# The project note (`projects/<slug>.md`) names the domain in its frontmatter (`domain: homelab`).
# The map is `resources/knowledge/<domain>/map.md`, written by `scripts/domain.py map <domain>`.
# A separate hook from brain-session-start.sh (pitfalls, 9,500 B) and project-note.sh (note): Claude
# Code caps each hook's output at about 10,000 characters.
# DOMAIN_MAP_MAX_BYTES (default 4000) cuts the map at the last full line.
# After the map, `architecture/overview.mmd` prints whole when <= ARCH_OVERVIEW_MAX_BYTES (default 1500),
# else as a one-line pointer (never a cut Mermaid block). Fail-open: always exit 0.
set -uo pipefail

AI_DOTFILES="${AI_DOTFILES:-$HOME/ai-dotfiles}"
LOAD="$AI_DOTFILES/skills/brain-load/scripts/load.sh"
MAX_BYTES="${DOMAIN_MAP_MAX_BYTES:-4000}"
ARCH_MAX_BYTES="${ARCH_OVERVIEW_MAX_BYTES:-1500}"

INPUT=$(cat 2>/dev/null || true)
# shellcheck source=../../scripts/brain-context-lib.sh
source "$AI_DOTFILES/scripts/brain-context-lib.sh" 2>/dev/null || true

INFO="$(bash "$LOAD" --slug-only 2>/dev/null || true)"
DOMAIN="$(sed -n 's/^domain=//p' <<<"$INFO" | head -1)"
[[ -n "$DOMAIN" ]] || exit 0

ENV_FILE="${BRAIN_ENV_FILE:-$AI_DOTFILES/config/brain.env}"
# shellcheck source=/dev/null
[[ -f "$ENV_FILE" ]] && source "$ENV_FILE"
# Read the vault once brain-session-start.sh has pulled it (BRAIN_SYNC_WAIT, default 110 s).
declare -F brain_wait_for_sync >/dev/null && brain_wait_for_sync "$INPUT"
MAP="${BRAIN_PATH:-}/resources/knowledge/$DOMAIN/map.md"

echo "--- DOMAIN MAP: $DOMAIN (LAB_ROOT=${LAB_ROOT:-unset}) ---"
if [[ -f "$MAP" ]]; then
  # Bytes, not characters (LC_ALL=C); skip a frontmatter block if one exists.
  LC_ALL=C awk -v max="$MAX_BYTES" -v total="$(wc -c <"$MAP")" '
    NR == 1 && $0 == "---" { fm = 1; next }
    fm { if ($0 == "---") fm = 0; next }
    { n = length($0) + 1; if (used + n > max) { cut = 1; exit } used += n; print }
    END { if (cut) printf "[domain-map] truncated: %d of %d B\n", used, total }' "$MAP"
else
  echo "[domain-map] no map.md: run uv run ~/ai-dotfiles/scripts/domain.py map $DOMAIN"
fi
echo "--- END DOMAIN MAP --- /domain-brief <sujet> reads the notes of one topic"
REL="resources/knowledge/$DOMAIN/architecture/overview.mmd"
OVERVIEW="${BRAIN_PATH:-}/$REL"
if [[ -f "$OVERVIEW" ]]; then
  SIZE="$(wc -c <"$OVERVIEW")"
  echo "--- DOMAIN ARCHITECTURE: $DOMAIN ($REL) ---"
  if [[ "$ARCH_MAX_BYTES" =~ ^[0-9]+$ ]] && (( SIZE <= ARCH_MAX_BYTES )); then
    cat "$OVERVIEW"
    [[ -z "$(tail -c1 "$OVERVIEW")" ]] || echo  # no final newline: keep the end marker on its own line
  else
    echo "overview.mmd: $SIZE B, read it on demand"
  fi
  echo "--- END DOMAIN ARCHITECTURE ---"
fi
exit 0
