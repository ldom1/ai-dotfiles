#!/usr/bin/env bats
# git-hooks/pre-push.local : lance scripts/site-sync.sh seulement pour un push vers main de
# ldom1/ai-dotfiles, et sort toujours en 0. site-sync.sh est remplacé par un stub qui journalise.
# Lancer : npx --yes bats@1.13.0 tests/

bats_require_minimum_version 1.5.0
REPO="$BATS_TEST_DIRNAME/.."
HOOK="$REPO/git-hooks/pre-push.local"
SHA=1111111111111111111111111111111111111111
ZERO=0000000000000000000000000000000000000000

setup() {
  export CALLS="$BATS_TEST_TMPDIR/calls.log"
  export SITE_SYNC_SCRIPT="$BATS_TEST_TMPDIR/stub.sh"
  printf '#!/bin/sh\necho "site-sync $*" >> "$CALLS"\n' > "$SITE_SYNC_SCRIPT"
  unset SITE_SYNC
}

run_hook() { # <url> <stdin>
  run --separate-stderr bash "$HOOK" origin "$1" <<<"$2"
  sleep 0.3 # the stub runs detached
}

@test "push to main of ai-dotfiles starts site-sync with the pushed sha" {
  run_hook https://github.com/ldom1/ai-dotfiles.git "refs/heads/main $SHA refs/heads/main $ZERO"
  [ "$status" -eq 0 ]
  [ "$(cat "$CALLS")" = "site-sync $SHA" ]
}

@test "ssh remote url also matches" {
  run_hook git@github.com:ldom1/ai-dotfiles.git "refs/heads/main $SHA refs/heads/main $ZERO"
  [ "$(cat "$CALLS")" = "site-sync $SHA" ]
}

@test "push to develop starts nothing" {
  run_hook https://github.com/ldom1/ai-dotfiles.git "refs/heads/develop $SHA refs/heads/develop $ZERO"
  [ "$status" -eq 0 ]
  [ ! -e "$CALLS" ]
}

@test "the private repo starts nothing" {
  run_hook https://github.com/ldom1/ai-dotfiles-private.git "refs/heads/main $SHA refs/heads/main $ZERO"
  [ "$status" -eq 0 ]
  [ ! -e "$CALLS" ]
}

@test "deleting main starts nothing" {
  run_hook https://github.com/ldom1/ai-dotfiles.git "(delete) $ZERO refs/heads/main $SHA"
  [ "$status" -eq 0 ]
  [ ! -e "$CALLS" ]
}

@test "SITE_SYNC=0 turns it off" {
  SITE_SYNC=0 run_hook https://github.com/ldom1/ai-dotfiles.git "refs/heads/main $SHA refs/heads/main $ZERO"
  [ "$status" -eq 0 ]
  [ ! -e "$CALLS" ]
}

@test "empty stdin (every ref rejected) exits 0" {
  run_hook https://github.com/ldom1/ai-dotfiles.git ""
  [ "$status" -eq 0 ]
  [ ! -e "$CALLS" ]
}

@test "without SITE_SYNC_SCRIPT, runs ~/ai-dotfiles/scripts/site-sync.sh, not the pushing worktree's copy" {
  unset SITE_SYNC_SCRIPT
  export HOME="$BATS_TEST_TMPDIR/home"
  mkdir -p "$HOME/ai-dotfiles/scripts" "$BATS_TEST_TMPDIR/worktree"
  printf '#!/bin/sh\necho "home-site-sync $*" >> "$CALLS"\n' > "$HOME/ai-dotfiles/scripts/site-sync.sh"
  git -C "$BATS_TEST_TMPDIR/worktree" init -q
  cd "$BATS_TEST_TMPDIR/worktree"
  run_hook https://github.com/ldom1/ai-dotfiles.git "refs/heads/main $SHA refs/heads/main $ZERO"
  [ "$status" -eq 0 ]
  [ "$(cat "$CALLS")" = "home-site-sync $SHA" ]
}
