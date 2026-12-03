#!/usr/bin/env bash
# Build a git repo that sets up one /capture diagram-freshness scenario (skills/capture/SKILL.md, step 3).
# Usage: diagram-freshness-fixture.sh <dir> <S1|S2|S2-local|S3|S4|S5|S6>
# The last line printed is the report line /capture should give in that repo.
set -euo pipefail

usage() { echo "usage: $0 <dir> <S1|S2|S2-local|S3|S4|S5|S6>" >&2; exit 2; }
[ $# -eq 2 ] || usage
dir=$1 scenario=$2
case "$scenario" in S1|S2|S2-local|S3|S4|S5|S6) ;; *) usage ;; esac

mkdir -p "$dir"
cd "$dir"
git init -q
git config user.name fixture
git config user.email fixture@example.invalid
mkdir -p app .claude/memory
printf 'def main():\n    # serve requests\n    return "ok"\n' > app/main.py
printf 'services:\n  app:\n    build: .\n' > compose.yaml
git add app compose.yaml
git commit -qm "base"
anchor=$(git rev-parse --short=12 HEAD)
[ "$scenario" = S5 ] && anchor=000000000000

{
  printf -- '---\ntype: architecture\nupdated: 2026-12-03\nlast_verified: 2026-12-03\n'
  printf 'source_repos: [fixture]\nkey_files:\n  fixture: [app/, compose.yaml]\n'
  if [ "$scenario" = S6 ]; then
    # the state init and `ai-dotfiles upgrade` leave: empty heading, no anchor
    printf 'commits: {}\n---\n\n# Architecture\n\n## Diagram\n<!-- added by ai-dotfiles upgrade -->\n'
  else
    printf 'commits:\n  fixture: "%s"\n---\n\n# Architecture\n' "$anchor"
    printf '\n## Diagram\n```mermaid\nflowchart LR\n  user([User]) --> app[app/main.py]\n```\n'
  fi
} > .claude/memory/ARCHITECTURE.md
git add .claude
git commit -qm "memory"

add_db() { printf '  db:\n    image: postgres:17\n' >> compose.yaml; }
case "$scenario" in
  S1) echo "diagramme : à jour" ;;
  S2) add_db; git commit -qam "add db service"; echo "diagramme : réécrit" ;;
  S2-local) add_db; echo "diagramme : réécrit, ancre à poser après commit" ;;
  S3) sed -i 's/# serve requests/# serve HTTP requests/' app/main.py
      git commit -qam "reword comment"; echo "diagramme : ancre déplacée" ;;
  S4) mkdir worker; printf 'def run():\n    return "job"\n' > worker/main.py
      git add worker; git commit -qm "add worker"; echo "diagramme : réécrit, key_files complété" ;;
  S5) echo "diagramme : inconnue (ancre)" ;;
  S6) echo "diagramme : absent (proposer d'en créer un)" ;;
esac
