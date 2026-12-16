# Architecture view, read at session start (ai-dotfiles only; .claude/CLAUDE.md is the global template)
@architecture/overview.mmd

# Site sync (ai-dotfiles only)
A local `git push` to `main` (the `git-promotion` release included) starts `scripts/site-sync.sh` in the background through `git-hooks/pre-push.local`. An unattended agent then rewrites and publishes https://www.dombot.tech/ai-dotfiles/ (skill `update-ai-dotfiles-page` of `dombot-landing`).
- After a release or any push to `main`, run `scripts/site-sync.sh --status` and report its line to the user. `running` or `waiting`: check again before the end of the session. `failed`: read `~/.claude/logs/site-sync.log` and say why.
- A PR landed on `main` from GitHub runs no local hook: start the job yourself with `nohup setsid bash scripts/site-sync.sh <sha of origin/main> >/dev/null 2>&1 &`.
