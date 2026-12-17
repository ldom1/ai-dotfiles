# Budget rules shared by .claude/hooks/pitfalls.sh and scripts/brain-context.sh. Source it.
# shellcheck shell=bash
# Claude Code swaps the output of one hook over 10,000 characters for a file path and a 2 KB preview
# (measured on 2.1.351: 9,900 whole, 10,100 swapped; characters, not bytes; per hook, not per session).
# shellcheck disable=SC2034  # read by the scripts that source this file
BRAIN_CONTEXT_MAX_BYTES=9500
# Cap of pitfalls.md: at write time (scripts/check-pitfalls-budget.sh) and when printed.
PITFALLS_MAX_BYTES="${PITFALLS_MAX_BYTES:-7000}"

# brain_note_max_bytes <budget> <pitfalls-file> <bytes-printed-so-far>
# Rule: pitfalls outrank the project note. The note gets up to 3,000 B (whole lines), less when the
# pitfalls need the room: budget - pitfalls (at most PITFALLS_MAX_BYTES) - printed - 900 B (what prints after the note: review line,
# vendored warnings, maintenance nudge, note frame and cut marker). Prints 0 when no room is left.
brain_note_max_bytes() {
  local size=0 cap
  [[ -f "$2" ]] && size=$(wc -c <"$2")
  (( size < PITFALLS_MAX_BYTES )) || size=$PITFALLS_MAX_BYTES
  cap=$(( $1 - size - $3 - 900 ))
  (( cap < 3000 )) || cap=3000
  (( cap > 0 )) || cap=0
  echo "$cap"
}

# brain_print_pitfalls <pitfalls-file> <budget> <bytes-printed-so-far>
# At most PITFALLS_MAX_BYTES, less when the budget runs out. Whole `## ` sections only
# (scripts/fit-sections.py); head -c is the last resort.
brain_print_pitfalls() {
  [[ -f "$1" ]] || return 0
  local max=$(( $2 - $3 - 200 ))
  (( max < PITFALLS_MAX_BYTES )) || max=$PITFALLS_MAX_BYTES
  (( max > 0 )) || max=0
  echo "--- AI-AGENTS PITFALLS (constraints) ---"
  python3 "$(dirname "${BASH_SOURCE[0]}")/fit-sections.py" "$1" "$max" || head -c "$max" "$1"
  echo "--- END PITFALLS ---"
}

# Hooks of one event run in parallel: brain-session-start.sh pulls the vault, the other SessionStart
# hooks (pitfalls.sh, project-note.sh, domain-map.sh, ontologie-map.sh) read it. The puller touches a marker per
# session when the pull is over; a reader waits for a marker newer than its own start, so a resume
# (same session id) does not reuse the marker of an earlier start.
BRAIN_SYNC_MARKER_DIR="${HOME}/.claude/cache/brain-sync"

# brain_session_id <hook-json>: the session id, or nothing (status 1).
brain_session_id() {
  [[ "$1" =~ \"session_id\"[[:space:]]*:[[:space:]]*\"([^\"]+)\" ]] || return 1
  echo "${BASH_REMATCH[1]}"
}

# brain_sync_done <hook-json>: mark the vault pull of this session as over; drop markers over a day old.
brain_sync_done() {
  local sid
  sid=$(brain_session_id "$1") || return 0
  mkdir -p "$BRAIN_SYNC_MARKER_DIR" && touch "$BRAIN_SYNC_MARKER_DIR/$sid.done"
  find "$BRAIN_SYNC_MARKER_DIR" -name '*.done' -mmin +1440 -delete 2>/dev/null || true
}

# brain_wait_for_sync <hook-json>: wait for this session's marker, newer than the call, at most
# BRAIN_SYNC_WAIT seconds (default 110). Claude Code waits for every SessionStart hook anyway, and the
# pull takes about a minute on a slow disk: a long wait costs nothing while the puller runs.
# Always returns 0: a reader goes on with the vault it has.
brain_wait_for_sync() {
  local sid marker start
  sid=$(brain_session_id "$1") || return 0
  marker="$BRAIN_SYNC_MARKER_DIR/$sid.done"
  start=$(( $(date +%s) - 5 ))  # hooks start together; 5 s covers a puller that ends first
  local wait="${BRAIN_SYNC_WAIT:-110}" i
  [[ "$wait" =~ ^[0-9]+$ ]] || wait=110
  # Count 0.2 s steps: bash SECONDS ticks on whole epoch seconds and can end a 1 s wait after 0.2 s.
  for (( i = 0; i < wait * 5; i++ )); do
    [[ -f "$marker" ]] && (( $(stat -c %Y "$marker" 2>/dev/null || echo 0) >= start )) && return 0
    sleep 0.2
  done
  return 0
}
