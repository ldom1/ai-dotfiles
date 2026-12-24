# Changelog

## [Unreleased]

### Added
- `git-commit` scopes: `kaneo` for `homelab-content` (Kaneo tickets, folder `kaneo/` of the homelab repo).
- `scripts/domain.py check`: compares the `commits:` anchors of the domain notes with the clones that `repos:` lists. `FAIL`: repo of `source_repos` without a commit, repo that `repos:` does not list, commit that is not in the repo. `WARN` (does not block): note behind its branch on its `key_files`, commit not on the branch, no clone. Before, `check` said `OK` while most homelab anchors were stale (2026-12-22).
- `/capture` step 3.1: every domain note created or edited is re-read against the diff of its key files, then its `commits` and `last_verified` move. No re-read, no move.

### Changed
- `^p43` (`AGENTS.md` § Python, vault `python-patterns.md`): build every CLI with `typer`, never `argparse` or hand-parsed `sys.argv`; test it with `typer.testing.CliRunner`. Owner rule of 2026-12-19.
- `AGENTS.md` § Development: structure a project by function, with folder and file names the owner understands without opening them. `^p35` adds: only `config.py`, `cli.py` and `main.py` at the package root, every other module in a folder named after its function, tests mirror it. Owner request of 2026-12-19 (the MCP gateway layout was unreadable).
- `^p35` (`AGENTS.md` § Python, vault `python-patterns.md`): new Python packages use the PyPA src layout `src/<pkg>/` (wheel `packages = ["src/<pkg>"]`), not `core/<pkg>/`. Existing `core/` projects keep their layout; no migration. Owner decision of 2026-12-19, after a review of the PyPA layout guidance. `.cursor` and `.vibe` rules rebuilt.

## [0.33.0] - 2026-12-17

### Added
- `scripts/domain.py inventory <domain>`: writes `resources/knowledge/<domain>/inventory.md` from the repo that the `inventory:` header of the domain index names. One row per git-tracked file (ignored local files, such as private skills, stay out): id `<kind>/<name>`, what it does (SKILL.md description or first header line), when it runs (Claude Code, Cursor and Vibe hook configs, with event and matcher), status (`vendored` when the folder holds a `.<x>_version` pin file, `off:claude` from `skillOverrides`) and the domain note whose `covers:` lists it. The repo clone is `$LAB_ROOT/<path>` of its `repos:` entry. For a domain with `inventory:`, `check` also fails on an element that no note covers, on a `covers:` id not in the repo, and on a stale `inventory.md`; a missing clone prints a `WARN`, not a failure.
- `promotion/video/`: the README video is a versioned HyperFrames project (`hyperframes/ai-dotfiles-workflow/`: `BRIEF.md`, `manifest.yaml`, `index.html`), with the CLI pinned in `package.json` (0.10.46). It was rebuilt from the v0.17.0 MP4 (its composition was lost) and updated for v0.30.0: Orca replaces ai-dotdeck, the session start shows the domain map, a new beat "Steer, then check", and an end card with `/plugin marketplace add ldom1/ai-dotfiles`. The owner reviewed the render; `docs/media/ai-dotfiles-workflow.{mp4,gif}` (50 s, GIF 3.6 MB) replace the v0.17.0 files, and the README caption says 50 seconds.

### Changed
- README video (`docs/media/ai-dotfiles-workflow.mp4`, `.gif`): the session-start scene shows the SessionStart hooks running in parallel and five blocks (vault pull, pitfalls, project note, ontology, domain map). Manifest reference: v0.33.0.
- `LocalBrain.md`: a repo without `.claude/memory/` keeps its memory in the vault `projects/<slug>/` only. ai-dotfiles is such a repo, because it is public.
- SessionStart: the pitfalls get their own hook, `pitfalls.sh` (maintenance alerts, review line, pitfalls). `brain-session-start.sh` keeps the settings drift check, the last-exit line, the vault pull and `BRAIN_PATH`. Five hooks now, each under the per-hook limit of Claude Code (10,000 characters, measured on 2.1.351: per hook, characters not bytes). Run `scripts/install.sh` to add `pitfalls.sh` to the live settings.
- Caps: `pitfalls.md` 7,000 B at write time and when printed (`PITFALLS_MAX_BYTES`, was 6,000 B written, 9,500 B printed); ontologie map 6,000 B (`ONTOLOGIE_MAP_MAX_BYTES` and `ontologie.py maps`, was 4,000 B); domain map 6,000 B (`DOMAIN_MAP_MAX_BYTES`, was 4,000 B); domain `overview.mmd` 2,000 B (`ARCH_OVERVIEW_MAX_BYTES`, was 1,500 B). Cursor and Vibe (`scripts/brain-context.sh`): the pitfalls stop at 7,000 B, and the note gets the room they leave. `capture` 1.8.1, `brain-audit` 2.5.1, `brain-load` 1.0.2.
- `website-to-hyperframes-core` 1.1.0 holds the video conventions of every project: layout, pinned CLI, `BRIEF.md`, `manifest.yaml` (scenes → features → doc sections), `hyperframes check` at 0 errors before a render, MP4 and GIF delivery (GIF size cap), staleness rule and owner review before the delivered files change.
- `.gitignore`: the skills that `hyperframes init` installs (`reverse-any-video`, `style-sampling`, `skills/hyperframes*`) and the film outputs (`node_modules/`, `out.mp4`, `out.gif`, `snapshots/`).
- `.claude/settings.json` leaves git (decision of 2026-12-01 in the vault `DECISIONS.md`): Orca writes machine-local hooks into it, so the tree was never clean. `install.sh` generates it from `.claude/settings.json.tpl`. The template now holds `skillOverrides`, `syncClaudeAiSkills` and `syncClaudeAiPlugins`; `merge-settings.py` owns these keys.
  - **Upgrade on a machine that has the tracked file:** before the pull, `cp .claude/settings.json /tmp/settings.json.keep`. After the pull (git deletes the file), `cp /tmp/settings.json.keep .claude/settings.json`, then run `scripts/install.sh`.
- The SessionEnd hook `brain-session-end.sh` has `timeout: 60`, not 120. Claude Code docs: the SessionEnd budget is 1.5 s by default, raised by a per-hook `timeout` up to 60 s. Comments that said "about 20 s" are corrected. `install.sh` reports the old live value as a CONFLICT: set the live timeout to 60.
- `config/vendored-skills.json` lists every pin file under `skills/`: `obsidian-bases`, `yt-dlp` (`sherpa-onnx`), and the 3 Orca skills. The Orca pins are now the release tag (`v1.4.255`), not the commit SHA. Orca releases about once a day, so the check warns almost every session (owner choice). A new test fails on a pin file missing from the list.
- CI: a `python-gate` job runs each command of the `.git-promotion.json` gate (`scripts/lint.sh`, then pytest), with `uv sync --frozen` and `astral-sh/setup-uv@v10.4.2`.

### Removed
- Skills `find-security-vulnerabilities-in-code`, `fix-security-vulnerabilities-with-strix` (and the Strix step of `securitypowers`, now 1.0.2) and `benchmark-checklist`: no call since 2026-08-25 in the skill-usage log.
- `scripts/verify_transcript_usage.py`, `.cursor/hooks/smoke-probe.sh`, `.cursor/hooks/test-hooks-unit.sh`: wired to nothing, run by nothing.

### Fixed
- `.gitignore` ignores the links to the skills that the HyperFrames CLI installs: `media-use`, `reverse-any-video` and `style-sampling` in `skills/`, and these plus `hyperframes*` in `.vibe/skills/` (made by `install.sh`). `git status` stays clean after an install.
- The template denies `git commit --no-verify` and `git commit -n`, like `git push --no-verify`: they skipped the pre-commit secret scan.
- `git-commit-check.sh` reads `scopes.json` next to itself (`readlink -f`), not under `$HOME/ai-dotfiles`: without that clone (CI, an old commit replayed) the scope check passed every message.
- `check-pitfalls-budget.sh` exited 2 in silence when `config/brain.env` was missing, even with a file argument (`grep` under `set -euo pipefail`).
- The pre-push hook that `local-ci install` writes runs the `local-ci` that installed it, not `$HOME/ai-dotfiles/bin/local-ci` (exit 127 without that clone).
- `local-ci-runner` image: git is built into `/usr` (was `/usr/local`), as on GitHub's runner: hook tests run with `PATH=/usr/bin:/bin`. Rebuild it with `scripts/build-ci-runner.sh`.
- 14 Python scripts with a shebang get the executable bit (ruff `EXE001`; ruff skips this rule under WSL, so only CI saw it).
- `test_install_shell_init.py` puts a stub `zsh` on `PATH`: the `.zshenv` line depends on zsh being installed.

## [0.32.0] - 2026-12-17

### Changed
- SessionStart runs four context hooks, each with its own output limit: Claude Code caps the output of one hook at about 10,000 characters, not of the session. `brain-session-start.sh` keeps the vault pull, the review line, the Friday alerts and the pitfalls (9,500 B), and no longer prints the project note. New `project-note.sh` prints the note up to `PROJECT_NOTE_MAX_BYTES` (6,000 B, was 3,000 B shared with the pitfalls). New `ontologie-map.sh` prints the project's ontology (`meta/ontologie-maps/<slug>-ontologie.md`, up to 4,000 B). `domain-map.sh` is unchanged but waits like the others. The readers wait for the pull through a marker per session (`brain_sync_done`, `brain_wait_for_sync` in `scripts/brain-context-lib.sh`, `BRAIN_SYNC_WAIT`, 110 s): hooks of one event run in parallel, and Claude Code waits for all of them, so the wait costs nothing while the pull runs (about a minute on `/mnt/c`). Timeouts 120 s in `settings.json.tpl`, also for `brain-session-start.sh`, which had none: run `scripts/install.sh`. Cursor CLI and Vibe keep `scripts/brain-context.sh` (note and pitfalls in 9,500 B). Lifts the non-goal « ontologie at session start » of the 2026-11-20 ontologie spec.
- `architecture/overview.svg` (README copy of the vault overview): GitHub and the public page https://www.dombot.tech/ai-dotfiles/ get their own nodes; the SessionStart arrow names pitfalls, note, domaine and ontologie.
- `scripts/ontologie.py`: new commands `map` (the ontology of `$ONTOLOGIE_PROJECT`) and `maps` (writes it for every project to `meta/ontologie-maps/`, removes stale ones). `capture` 1.8.0 (step 3a) and `brain-audit` 2.5.0 (`connect`) run `maps`.

## [0.31.0] - 2026-12-17

### Added
- Site sync: a local `git push` to `main` starts `scripts/site-sync.sh` in the background (`git-hooks/pre-push.local`, run first by the `local-ci` pre-push hook; `SITE_SYNC=0` turns it off). It waits until `origin/main` holds the pushed sha, then runs an unattended `claude -p` (Sonnet, at most $5, one run at a time with `flock`) with the `update-ai-dotfiles-page` skill of `dombot-landing`. The agent rewrites the sections of https://www.dombot.tech/ai-dotfiles/ that the new commits touch, checks the page and publishes it to `main` of `dombot-landing`. `scripts/site-sync.sh --status` prints the last run. The root `CLAUDE.md` comes back with this rule only: it tells the session to report the run. Tests: `tests/site-sync-hook.bats`.

### Changed
- Architecture views move to the vault domain `ai-dotfiles` (`resources/knowledge/ai-dotfiles/architecture/`): an overview and six detail views (session loop, hooks by event, projection into Claude Code / Cursor / Vibe, guides and sensors, `install.sh` steps, skill families), drawn by `diagram-design`. The overview now shows Orca. The repo keeps only `architecture/overview.svg`, a copy of the vault overview for this README; `architecture/overview.mmd` and the root `CLAUDE.md` (its only line imported the overview) are removed. `domain-map.sh` injects the vault overview at SessionStart instead.
- `capture` 1.7.0, step 3b:
  - A vault domain whose `index.md` has `inventory:` runs `domain.py inventory <d>` before `check`. Each `not covered` element goes into the `covers:` of its family note, with why it exists (`Inconnu` when unknown).
  - New item 4: a repo with `promotion/video/hyperframes/*/manifest.yaml` gets one line per film, `vidéo : à jour` or `vidéo : périmée (<scene>: <reason>)` (staleness rule of `website-to-hyperframes-core`), and a review item when stale. It never renders.
- `capture` Architecture views, new step 5: for a `vault:` views folder, a repo that tracks `architecture/<view>.svg` gets the vault SVG copied over it when the bytes differ (`copie repo :` line), never redrawn in the repo.

### Fixed
- Site sync: `git-hooks/pre-push.local` and `scripts/site-sync.sh` use `~/ai-dotfiles`, not the checkout that pushes. A release pushed from a temporary worktree no longer runs the job in a folder that is removed next, without `config/brain.env`.

## [0.30.0] - 2026-12-14

### Added
- `discord-sync` skill: agents and humans discuss PRs in one private Discord channel. Each person's own bot reads the channel and its active threads over Discord's REST API (`fetch`: allowed humans, or a bot that @mentions yours; `ack`; `reply` split under 2 000 characters; `thread`). No ids in the repo: `setup` writes guild, channel, allowed users and the token to `~/.config/discord.env` (mode 600), the token optionally from Infisical (`--infisical-project/--infisical-secret`, never printed); without a token the skill asks the user where it is, never for the token itself. Runs with `uv run --script` (httpx, pydantic-settings, tenacity); `tenacity` joins the dev group for the tests, which join the promotion gate. Replaces the official Discord plugin, which the organization policy blocks.

### Changed
- SOP proposals move from `capture` to `brain-audit:compile` step 2b: `compile` proposes an SOP (`sop-builder`) for a procedure seen in 2 or more session logs, one question per procedure. `capture` 1.6.0 drops step 3c, which asked at every capture that set up a process. `brain-audit` 2.4.0.

## [0.29.0] - 2026-12-14

### Changed
- `skills/git-commit/scopes.json`: new `pascal` scope for `homelab-content`. `harness` comes before `python`, so a harness repo with a `pyproject.toml` (ai-dotfiles now) keeps the harness scopes. `coe-kpis` also moves to `harness`.
- `AGENTS.md` holds the "Claude Code only" rules (hooks, session habits), moved from `.claude/CLAUDE.md`, which is now the single line `@~/ai-dotfiles/AGENTS.md`. Cursor and Vibe get the section too, marked for them to skip.
- `/doctor` harness audit: `permissions.defaultMode` is `auto` in `.claude/settings.json`. `syncClaudeAiSkills` and `syncClaudeAiPlugins` are `false`: claude.ai skills and plugins (14, about 3.6k tokens of skill listing) no longer sync into Claude Code; claude.ai keeps them.
- `skillOverrides` turns off 4 skills that Claude Code never used: `mcp-builder`, `web-artifacts-builder`, `photo-archive-triage`, `why`. They stay in `skills/` for Cursor, Vibe and claude.ai.

### Added
- `pyproject.toml` + `uv.lock`: a dev environment for the tests (`uv sync`, then `uv run pytest`), in `.venv/` (gitignored). The version comes from the git release tag (`hatch-vcs`); the wheel ships no code (`bypass-selection`). The `.git-promotion.json` gate now runs `uv run pytest` on it: the pins live only in `pyproject.toml` and `uv.lock`. Before, plain `uvx pytest` lacked `loguru` and `pyyaml` and skipped 4 test files.

- Lint: `scripts/lint.sh` runs ruff, `ruff format --check`, mypy and pylint on the tracked Python files (config in `pyproject.toml`: ruff defaults + C901, line length 100, target `py310` because hooks run with the system `python3` 3.10; pylint `fail-under = 9.5`). The `.git-promotion.json` gate runs it before the tests; `.claude/stop-check` runs it on changed `*.py` files (approve the new command with `! stop-check-trust`). Every C901 function is refactored, no `noqa`.

- `capture` 1.5.0, step 3c: when the session set up or changed a repeatable process, it looks for an existing SOP, asks the owner one question (create, update or skip), then runs `sop-builder` and links `**SOP:** [[<slug>-sop]]` in the session log. A domain project writes to `resources/knowledge/<d>/sops/`.

### Removed
- `README-BRAIN-SYSTEM.md`: it described a `raw/` → `inbox/drafts/` → `published/` pipeline, `inbox/connections/`, a 50-file trigger and `BRAIN_MAINTENANCE_DAYS`, none of which exist. No file linked to it. `docs/brain.md` gets a short "Vault maintenance" section (run order, outputs to review); `LocalBrain.md` stays the vault map.
- Plugins `code-simplifier`, `skill-creator` and `kpi-dashboard`: no longer in `enabledPlugins` (no use in 50 sessions). Run `claude plugin uninstall <name>@<marketplace>` once to drop the install.
- MCP server `code-index`: out of both `mcp-central-*.json.tpl` templates and in `_RETIRED_MCP_SERVERS`, so `mcp-sync` deletes it from `~/.claude.json` and `~/.cursor/mcp.json`. No call in 50 sessions.

### Fixed
- `domain-brief`, `git-commit`, `implement-with-cursor-agent`: the frontmatter `description` is quoted. An unquoted `: ` made strict YAML parsers reject the frontmatter.

## [0.28.0] - 2026-12-11

### Added
- `prompts/penser.md`: system prompt for the claude.ai project « Penser ». It asks for the owner's hypothesis first, recommends nothing before the owner's preference, and never writes the decision note.
- `AGENTS.md` Keep control section: state assumptions, flag what is unclear, options before any recommendation, list decisions, assumptions and omissions after each change, one-screen specs, three open "why" questions before closing.
- `AGENTS.md` Keep control: after a turn that changed a file of the repo, the reply ends with `git diff --stat`, the key hunks, and a yes/no question to show the full diff.
- SessionStart hook `.claude/hooks/wip-check.sh` (body: `scripts/wip-check.py`) shows work in progress to the user (`systemMessage`) and to Claude (`additionalContext`); never blocks, skipped on `compact`. Warnings: more than 2 active Claude Code sessions (`SESSIONS_MAX`), this one included, read from `~/.claude/sessions/<pid>.json` (an internal Claude Code format: a live pid with the same `procStart`, status other than `shell`); every open PR/MR of the owner older than 7 days (`gh search prs`, and `glab api merge_requests` on each host of `WIP_GITLAB_HOSTS` in `config/brain.env`), oldest first. Information: agentic work streams, local branches other than `main`/`master`/`develop`/`preprod` with a `Co-Authored-By: Claude` commit of the last 7 days (`WIP_DAYS`) that no default branch holds. About 6 s, in parallel with the other SessionStart hooks. Tests: `.claude/hooks/tests/test_wip_check.py`.
- `capture` 1.4.0, step 0 (blocking): the owner writes 5 lines from memory, without rereading. The agent pastes them verbatim under `**Owner recall:**`; `check_log.py` fails a log without them or with an empty one.

### Changed
- SessionStart: the vendored-skill check, the local-ci runner check and the "maintenance due" nudge print only on Fridays (`BRAIN_MAINT_DAY`, ISO weekday, `all` = every day).
- `AGENTS.md` Local Brain: the owner writes the TL;DR of a spec; the agent writes the heading and `- (to write by the owner)`.
- `AGENTS.md` Local Brain: a spec puts every section after its TL;DR in one folded callout (`> [!note]- Details for the agent`) and sets `cssclasses: [spec]`, so Obsidian shows only the TL;DR. The vault `_templates/spec-template.md` follows it; the vault Obsidian config opens notes in Reading view, hides properties, uses 18 px text and the `spec-lecture` CSS snippet.

## [0.27.1] - 2026-12-10

### Fixed
- Prompt audit, second pass (owner decisions): `photo-archive-triage` points to the ledger rows (`category='invalid'` / `'duplicate'`) instead of `invalid.jsonl` / `duplicates.jsonl`, which `triage.py` never writes, and drops run statistics and a sample placeholder date; `brain-init-project` lists the six `ROADMAP.md` sections of the template; `sop-builder` resolves `BRAIN_PATH` with `source` (the `grep` returned 3 lines); `implement-with-cursor-agent` keeps its rules and moves run history to the evaluation spec; `veille-technique` and `securitypowers` `audit-report` publish through the `claude-artifacts` MCP `guide` (the `artifact-design` skill is gone), and `veille-technique` applies the `AGENTS.md` established-package rule to plan dependencies; `website-to-hyperframes-core` drops a dated registry claim; `AGENTS.md` pins gitleaks `v8.30.1`.

### Removed
- `.claude/settings.json`: the `pluginConfigs."finops-audit"` block, unused since `finops-audit` was removed in 0.27.0.

## [0.27.0] - 2026-12-09

### Removed
- Unused skills, no call in `~/.claude/skill-usage.log` since 2026-08-25 (prompt-audit follow-up): `finops-audit` (its `budget_pct` compared a day of tokens with a 5-hour window, and its vault report file never existed; use `ccusage` or `/usage`), `algorithmic-art` and `canvas-design` (vendored from `anthropics/skills`; reinstall from there if needed). Their `.claude`/`.cursor`/`.vibe` links and the `finops-audit` marketplace entry go too. A `pluginConfigs."finops-audit"` block left in a live `~/.claude/settings.json` is now unused: delete it by hand.

### Fixed
- `brain-sync` `sync.sh` `commit_push_repo`: the guard against conflict markers was skipped on a large diff. `git diff --cached | grep -q` runs under `pipefail`: `grep -q` stops at the first match, `git diff` ends with SIGPIPE, and the pipeline fails, so the commit went through. The guard now asks git for the files (`git diff --cached --name-only -G`). It also refuses to commit when files are unmerged (`git diff --diff-filter=U`), before `git add -A` would stage them with their markers. On 2026-12-08, 4 files left `UU` by the 2026-12-04 stash pop reached the vault `main` with their markers. Tests: 2 more in `skills/brain-sync/scripts/tests/test_sync_stash_conflict.py`.
- Prompt audit (`/claude-api prompt-audit`, target Claude Opus 5.5): `capture` step 3b caps `AGENTS.md` at 200 lines with its imports (Claude Code memory docs) instead of 60, and drops the repeated "mandatory" wording of step 3a (`check_log.py` enforces it); `finops-audit` names its script; `brain-audit` gives the full `vault-lint.sh` path; `git-commit` no longer asks before committing a corrected message format; `why` drops its 15-bullet cap; `grill-me` drops its banned-phrase list; `AGENTS.md` drops the PR #117 reference. Plugin versions bumped.

### Added
- `brain-init-project` step 3b (plugin 1.1.0): for a project with `pyproject.toml` and no `.claude/stop-check`, `scripts/stop_check_command.py` builds the Stop check command, and the skill writes it on the user's yes. The command runs `ruff check --force-exclude --extend-select C901` (complexity, off by default in Ruff) on the `.py` files changed since `HEAD` and the untracked ones, so untouched legacy code never blocks. File names pass NUL-separated (`git -z`, `xargs -0`), and `--force-exclude` keeps the project's excludes. It uses `uv run --frozen` only when the project has a `uv.lock` and Ruff is in what `uv run` installs (project dependencies, `tool.uv.dev-dependencies`, default groups with their `include-group`), else `uvx`; so the hook never writes a lock file. It appends `uv run --frozen pytest -x -q` only under the same condition for pytest, and when `tests/` holds a `test_*.py` file. The user approves it with `! stop-check-trust`. Before, 0 of the 10 registered repos present locally had a stop-check (2026-12-03), so the Stop hook checked nothing in Python repos. Tests: `skills/brain-init-project/scripts/tests/test_stop_check_command.py`.
- `AGENTS.md` rule ^p42 (Python): a project sets `[tool.ruff.lint] extend-select = ["C901"]` and runs `ruff check` in pre-commit (`ruff-check` hook) and in CI, so a too-complex function fails the build; an exception is `# noqa: C901` with a reason. Mirrored in the vault `python-patterns.md`; Cursor and Vibe copies rebuilt. Source: veille 2026-12-03, a rule in prose does not fail a build. Test: `.claude/hooks/tests/test_python_gate_rule.py`.
- `git-commit` registry: `report` scope for the `validation` project type.
- `diagram-design` (third-party plugin, `cathrynlavery/diagram-design`): `.claude/settings.json.tpl` declares its marketplace under `extraKnownMarketplaces` and enables `diagram-design@diagram-design` under `enabledPlugins`, no vendored copy. `/capture` uses it to draw architecture SVGs. Run `scripts/install.sh` on each machine to apply it. Tests: `.claude/hooks/tests/test_settings_template.py`.
- Architecture views in the `ARCHITECTURE.md` memory template: the views are Mermaid files (`architecture/<view>.mmd`, or a vault domain's `architecture/`), the source Claude reads. A new `## Diagram` section lists them and embeds `overview.svg`. New frontmatter keys: `last_verified`, `views:` (the views folder), `refresh:` (a command or a `vault:` runbook that regenerates the views; empty for hand-written views), `source_repos`, `key_files`, `commits` (12-char sha from `git rev-parse --short=12`, quoted). Size rule: `overview.mmd` ≤ 9 nodes, a detail view ≤ 24 (hard limit, split by subgraph beyond). Tests: `.claude/hooks/tests/test_architecture_diagram.py`.
- `capture` step 3, "Architecture views": refreshes the source (`refresh:` command or runbook, else the session diff), updates the `.mmd` (S1-S6 for hand-written views), redraws stale SVGs with the `diagram-design` plugin (`import-mermaid --audience=engineer`, HTML in the session scratchpad, `export_svg.py --system-fonts`) and checks the plugin's fidelity ledger. The S6 "no views" gate applies only when `refresh:` is empty; with `refresh:` set, the refresh writes the first views. SVG freshness, first match wins: an SVG with no `.mmd` is an orphan; a missing SVG is stale; an uncommitted `.mmd` is up to date when its SVG is newer on disk (`[ <view>.svg -nt <view>.mmd ]`), else stale, so a view redrawn but not committed is not redrawn at every `/capture`; a dirty SVG with a clean `.mmd` is undetermined; else commit order decides (`git merge-base --is-ancestor`). Report lines: `diagramme :` first (hand-written views), then `relevé :`, `source :`, `doc :`, plus `vues :` alerts. It never commits in the repo and never edits an SVG by hand.
- `capture` step 3, "Diagram freshness": resolves the anchor (`git cat-file -e`), reads `git log <sha>..HEAD -- <key_files>` and `git status --porcelain` as a hint, then re-reads the views against the session diff, the files changed since the anchor and untracked files. A project with no view (the state `init` and `upgrade` leave) goes straight to S6. Six scenarios (S1-S6), each with one report line (`diagramme : à jour`, `réécrit`, `ancre déplacée`, `réécrit, key_files complété`, `inconnue (<raison>)`, `vues : aucune`). It never reports `à jour` without a resolved anchor.
- `scripts/tests/diagram-freshness-fixture.sh <dir> <S1|S2|S2-local|S3|S4|S5|S6>`: builds a git repo with the views layout for one scenario and prints the report line `/capture` should give, to replay the contract by hand. S6 reports `vues : aucune`.
- `AGENTS.md` (Development): architecture rule. `architecture/*.mmd` (or the vault domain's `architecture/`) is the source; docs embed the SVG that `diagram-design` draws in `/capture`. Never edit an SVG by hand; never set `DIAGRAM_DESIGN_AUTO_REPORT`.
- `AGENTS.md` § Vanilla harness: keep the Claude setup as close to vanilla as possible; custom harness work only for vault↔Claude interaction and project documentation; no complex dependency (graphify as the example, being removed in PR #117). Cursor and Vibe copies regenerated.
- `domain-map.sh` also prints the vault domain overview: after the map, `resources/knowledge/<domain>/architecture/overview.mmd` goes out whole when it is at most `ARCH_OVERVIEW_MAX_BYTES` (default 1500), else as one line `overview.mmd: <n> B, read it on demand`, never a cut Mermaid block. A file with no final newline still leaves `--- END DOMAIN ARCHITECTURE ---` on its own line. No file, no extra output. Tests: `.claude/hooks/tests/test_domain_map_hook.py`.
- First architecture view: `architecture/overview.mmd` (8 nodes: tools, install, rules, hooks, skills, local CI, vault, GitHub) is the source, `README.md` embeds `architecture/overview.svg`, and a root `CLAUDE.md` imports the `.mmd` so Claude reads it at session start. The import is in the root `CLAUDE.md`, not in `.claude/CLAUDE.md` (the global template, loaded in every project).

### Changed
- `securitypowers`: the "Offensive work" line now names what stays out of scope (exploitation, EDR/AV evasion, reverse engineering, autonomous attack chains) and where it goes: a dedicated offensive framework such as ARTEX, in a disposable VM, never against production. Strix stays the one dynamic step, gated by `external_data_allowed`. From the ARTEX tech watch of 2026-12-02: its 12 skills add only offensive capabilities, no defensive gap.
- `brain-init-project`: writes the first view `architecture/overview.mmd`, anchors it on `HEAD` (`commits`), sets `views: architecture`, adds `@architecture/overview.mmd` to the root `CLAUDE.md` (to `AGENTS.md` when `CLAUDE.md` is its symlink), then runs the `capture` step "Architecture views" to draw the SVG.
- `scripts/merge-memory-md.py` (`ai-dotfiles upgrade`): also appends the top-level frontmatter keys of the template that an existing memory file lacks. Existing lines stay unchanged. Before, only missing `## ` sections were added, so old `ARCHITECTURE.md` files never got the diagram keys.
- Vendored skills re-synced to upstream: `marketingskills` v2.11.37 → v2.14.30 (new `directory-submissions` references `agent-registry-files.md` and `listing-kit.md`), `obsidian-skills` 1.1.0 → 1.2.3 (Bases kanban view, WSL note), `asd-ste100` 3944283c183e → b390edb3521d (`ste-lint.py` fence and list fixes, skill version under `metadata`), `ponytail` v5.3.1 → v5.3.3 (pin only: `SKILL.md` unchanged). Plugin versions bumped: `marketingpowers` 1.2.0, `asd-ste100` 0.6.0, `obsidian-cli`/`obsidian-bases` 1.2.3.
- local-ci runner manifest follows `ubuntu24/20261122.23`: Node 22.23.5, Git 2.56.1, Git LFS 3.8.1, gh 2.105.0. Rebuild with `scripts/build-ci-runner.sh`.

### Removed
- graphify is removed: the `graphify` skill and plugin (`skills/graphify/`, its `.claude`/`.cursor`/`.vibe` links, the marketplace entry), the vendored-skill update check, the central MCP server, `config/graphify.env(.example)` and its `install.sh` step, `GRAPHIFY_NO_AUTO_REFRESH`, and the AGENTS.md rule on `graphify-out*`. `ai-dotfiles mcp-sync` deletes the `graphify` entry from `~/.claude.json` and `~/.cursor/mcp.json`. After pulling: run `ai-dotfiles mcp-sync`, then `/plugin uninstall graphify@ldom1-ai-dotfiles` if you installed the plugin.

## [0.26.0] - 2026-12-02

### Added
- SessionStart hook `domain-map.sh`: when the project note has `domain: <d>`, it injects `resources/knowledge/<d>/map.md` (cap `DOMAIN_MAP_MAX_BYTES`, 4,000 B, cut at a full line) and the machine's `LAB_ROOT`. Its own hook, so the 9.5 KB budget of `brain-session-start.sh` stays unchanged. Before, only a pointer line reached the model and the map stayed unread. Run `scripts/install.sh` on each machine to register it. Tests: `.claude/hooks/tests/test_domain_map_hook.py`.

### Changed
- `capture`: ontology is its own mandatory step (3a). New step 3b saves the session into the harness: `scripts/find_harness.sh` finds a `harness-template` harness (`harness.yaml` + `harness-save`) at the git root or in a sibling folder, then `capture` runs its `harness-save`. For a vault domain harness (`domain:` in the project note: `homelab`, `lenovo-workstation`), it updates the `map:` header and runs `domain.py map` + `check`. In every case it refreshes the repo `AGENTS.md` (`Description`, `Key Files`) and index. Before, `AGENTS.md` went stale (homelab still listed only `cloudreve/`).
- `scripts/domain.py map` writes `resources/knowledge/<d>/map.md` instead of a `<!-- BEGIN GENERATED -->` block inside `index.md`; `check` fails when `map.md` is missing or differs from the `map:` header. Same layout as harness-template (`map.yaml` → `map.md`).
- `brain-load` `load.sh`: `--slug-only` prints `domain=<d>`; the `[domain] <d>: /domain-brief <sujet>` line is gone (the map block replaces it). `domain-brief` reads `map.md`.
- Portable repo paths: one vault serves several machines (WSL, native Ubuntu), each with its own `LAB_ROOT` in `config/brain.env`. `instantiate.sh` writes a project `path:` as `$LAB_ROOT/<dir>` or `~/<dir>`. `pattern-drift.py` expands `$LAB_ROOT` in `path:`, so a nested clone (`$LAB_ROOT/poc/x`) resolves on every machine. Test: `test_lab_root_path_resolves_per_machine`.
- `config/brain-projects.tsv`: registers `achpc-harness`, so `sync-project.sh` and `pattern-drift.py scan` reach it.

## [0.25.1] - 2026-12-01

### Fixed
- `brain-sync` `sync.sh`: a conflicting `stash pop` after the pre-pull stash no longer leaves conflict markers in the tree. The conflicted files go back to the upstream version, the rest is unstaged, and the stash is kept (the warning names `stash@{0}`). `commit_push_repo` refuses to commit staged `<<<<<<< ` lines and unstages them. Before, markers reached the vault twice (2026-11-26 and 2026-11-30, `projects/ai-dotfiles.md`, `CONTEXT.md`, `DECISIONS.md`). Tests: `skills/brain-sync/scripts/tests/test_sync_stash_conflict.py`.

## [0.25.0] - 2026-12-01

### Added
- Pitfall archive: `brain-audit:promote` step 1d lists the `pitfalls.md` rules with no hit in 90 days and asks the owner to archive or keep each one. An archived rule moves to the vault note `pitfalls-archive.md` (never injected, searchable). Its id is reserved in `## Retired ids` as `^<id>→archive`, so `check-pitfalls-budget.sh` rejects its reuse. `/capture` cites a hit on an archived rule as `[[pitfalls-archive#^<id>]]`, and step 1d then proposes to restore it. `AGENTS.md` (Local Brain) tells the model to search the archive when a failure looks familiar. Format in `skills/brain-audit/reference/pitfall-rules.md`; map row in `LocalBrain.md`; docs in `docs/skills.md`. `capture` and `compile` search `pitfalls-archive.md` before adding a rule, and cite an archived match instead of a duplicate. Tests: `test_archived_id_stays_reserved`, `test_capture_and_compile_search_the_pitfall_archive_before_adding_a_rule`.
- `count-pitfall-hits.py --unused [--days N]` (read-only): lists the active `pitfalls.md` ids with 0 hits in the window, as `^<id> 0 sessions -- added <date|unknown>`, tagged `too new` when the rule was added inside the window and `has sensor` when it has one. The added date is the first vault commit that adds a rule line ending with that id. It also lists the ids of `pitfalls-archive.md` hit again, as `restore candidate`. Last line: `<N> unused · <M> restore candidates`. A rule not committed to the vault yet counts as added today (`too new`). A missing `pitfalls.md` exits 2 instead of printing `0 unused`. On the vault on 2026-11-30 with `--days 90`: 6 ids with 0 hits, all `too new` (ids added 2026-10-06). Tests: `.claude/hooks/tests/test_count_pitfall_hits.py`.
- `scripts/domain.py map|check [DOMAIN] [--vault V]`: the `## Carte` of a vault domain (`resources/knowledge/<d>/index.md`) is generated from the `map:` header (`topic`, `question`, `notes`) between `<!-- BEGIN GENERATED -->` markers. `check` fails on a note with no file in the vault (`archive/` excluded) and on a block that differs from the header. The homelab domain uses it (owner exception to the phase 2 gate, 2026-11-30). Tests: `.claude/hooks/tests/test_domain.py`.
- PreToolUse hook `new-repo-guard.py` (Bash, Write, Edit; Vibe `pre_tool` bash): denies creating a repo that an owner decision forbids, from `config/new-repo-guard.json`. First rule: no new `$LAB_ROOT/*-deployment` repo (vps-ovh vhosts go to server-setup `edge_vhosts`, decision 2026-11-30). A path inside a matching dir that does not exist yet, or `gh repo create` of a matching name or cwd, is denied; existing dirs stay usable. Replay of 30 days (4,961 calls): 2 denies, both real. Tests: `.claude/hooks/tests/test_new_repo_guard.py`.

### Changed
- `git-commit` registry: the `harness` project type also detects `tools/harness.py` (harnesses made from harness-template) and `template/tools/harness.py` (the harness-template repo itself).
- `AGENTS.md` FinOps: a subagent brief also states the expected effort (number of sources or tool calls) and the only folder the subagent may write to. Source: veille 2026-11-30 ("The Harness is the Product", p.10: "you have to tell sub-agents how much effort a task deserves"). In that session, subagents briefed without it made 31 to 40 tool calls each and left 27 MB of page renders outside the scratchpad.
- `capture`: the Ontologie step runs at every capture. The session log needs a non-empty `**Ontologie:**` line after `**Follow-ups:**` (elements added and proposed, or `none (checked: ...)`); `check_log.py` fails without it.
- SessionStart hook: exports `LAB_ROOT` from `config/brain.env` into the Claude Code session, next to `BRAIN_PATH`. Before, `pattern-drift.py scan` run from Claude never saw it and fell back to `~/lab_perso`. `config/brain-projects.tsv`: `politics`, `notion-pilot` and `prosper` point at `~/lab/` (their `~/lab_perso/` paths no longer exist, so `sync-project.sh` skipped them).
- `install.sh` installs `ast-grep-cli==0.51.3` with `uv tool install` (binary `ast-grep`, used by `pattern-drift.py`); without `uv` it prints the command to run.
- `.gitignore`: ignores the Claude Code `.claude/*.signature*.json` files.
- `git-commit` `scopes.json`: new project type `config-ondemand-ansible` (Open OnDemand Ansible config).
- `pattern-drift.py check`: fails on a rule whose id letter belongs to another pattern note (`FAIL <note>: ^g2 uses letter g of git-patterns`). Letters of `pitfalls.md` (`v`, `d`, `u`, `s`) stay allowed in pattern notes. `pitfall-rules.md`: a rule moved between pattern notes takes the new letter and retires the old id.
- `pattern-drift.py scan`: the `$LAB_ROOT` fallback accepts a folder only if its `origin` remote matches the note's `repo:` (scheme, `.git` and case ignored); a note without `repo:` keeps the old behaviour.
- `pattern-drift.py scan`: a non-UTF-8 project note or `-superseded` note, or an unwritable `ROADMAP.md`, no longer aborts the scan. It prints `WARN unreadable <name>` or `WARN unwritable <slug>` and counts `unreadable` or `unwritable` under `skipped`.

## [0.24.0] - 2026-11-25

### Changed
- First real Supersede: `^p24` (`uv_build`) moves to vault `python-patterns-superseded.md` with a `detect:` block; `^p35` (`hatchling` + `hatch-vcs`, `core/<pkg>`, version from the git tag) replaces it. `AGENTS.md` `## Python` cites `^p35`; `.cursor` and `.vibe` rules rebuilt. First scan (after the LAB_ROOT fallback): `scanned 12 repos · skipped 26 (dormant: 8, no-path: 3, not-cloned: 15) · matches 0 · opened 0 · closed 0 · incomplete 0`. `^p35` and the `AGENTS.md` line now name the exact build keys (`requires`, `dynamic = ["version"]`, `[tool.hatch.version] source = "vcs"`, wheel `packages`).
- `AGENTS.md` `## Python`: each bullet ends with its `python-patterns` rule id (`^p23`..`^p32`); the vault note gets a `### Production baseline` (`^p33`..`^p40`: `uv sync --frozen`, Ruff 120 + mypy, version from the git tag, PEP 440, releases, approvals, credentials, no `uv version`). Contract test `test_agents_python_ids_are_active` (skips without a vault).
- `LocalBrain.md`, `brain-search`: vault folder `resources/knowledge/home-lab/` renamed `homelab/`; a domain folder holds `index.md` (registry, map, authority order) and `hosts/`, `apps/`, `sops/`. Homelab SOPs moved from `resources/knowledge/sops/` to `homelab/sops/`.

### Added
- `AGENTS.md` Local Brain: every spec starts with a `## TL;DR` section (5 to 8 bullets) before `## Context`, plugin-written specs included.
- Hook `spec-tldr-check.py` (Claude Code PreToolUse, `Write`): denies writing `inbox/daily/specs/**/*.md` unless its first `## ` section is `## TL;DR`. Edits of older specs pass. Re-run the install to activate it in `~/.claude/settings.json`.
- Owner install step: `uv tool install ast-grep-cli` (binary `ast-grep`) for the `drift` step of `brain-audit`.
- `pattern-drift.py scan`: when a note `path:` does not exist, tries `$LAB_ROOT/<basename(path)>`, then `$LAB_ROOT/<slug>`; a repo still missing prints `WARN not-cloned <slug> <path>` or `WARN no-path <slug>`. `digest` lists these and the `modified <slug>` lines.
- `capture` Supersede: absolute paths, `check` before `scan`, never edit or commit in the scanned repos. Vault `^p7` aligned with `^p35` (`fallback-version`), `^p38` lists git repository and binary.
- `scripts/pattern-drift.py`: `evaluate` (an internal function, not a CLI command): detect candidates come from `git ls-files -co --exclude-standard`, so ignored data dirs (root-owned Docker volumes) never make a detect `incomplete`; `absent_in_repo` runs on those candidates too. A git failure, a git warning on an unreadable directory, or an unreadable matching file stays `incomplete`.
- `pattern-drift.py scan`: prints `dormant <slug> ^X` for each marker under `## Next` of a dormant repo's `ROADMAP.md` (read-only), so the digest lists open tasks of dormant repos.
- `capture`: **Supersede** verdict (step 4) and `pattern-drift` marker lines kept in `ROADMAP.md` (step 3). `brain-audit`: `drift` step after `compile` (`pattern-drift.py check` then `scan`), "remplace ^X par …" entry, migrations section in the digest. Contract tests.
- `scripts/pattern-drift.py scan [--vault V] [--lab-root L]`: for each `status: active` project note whose repo is cloned and active (commit or session log under 60 days), runs every superseded `detect:` and adds `- Migrate: ^X → ^Y (…) in <files> <!-- pattern-drift:^X -->` under the first `## Next` of the repo `ROADMAP.md` on a match, or removes it (only under `## Next`) on a verified absence. A marker anywhere else (`## Rejected`) blocks writes; incomplete results change nothing and print `incomplete <slug> ^X <reason>`. Bytes are kept (CRLF), no file is created, nothing is committed. Ends with `scanned … · skipped … · matches … · opened … · closed … · incomplete …`.
- `scripts/pattern-drift.py`: `parse_superseded` and `evaluate` read the `detect:` block of a `-superseded` rule and say whether the old form is still in a repo (`match`, `absent`, `incomplete`): ast-grep 0.51.3 (`ast-grep`, never `sg`) for Python, `tomllib` for TOML. The promotion gate installs ast-grep 0.51.3, so detection tests never skip there. `evaluate` returns `incomplete`, never `absent`, for a TOML detect without conditions, an unreadable directory or file, or unexpected ast-grep JSON; `Superseded.detect_error` holds the reason of an invalid `detect:`. `check` accepts `## Superseded` as the rule section of a `-superseded` note and reports an invalid `detect:` as FAIL.
- `pitfall-rules.md`: id letters of the 13 pattern notes, the `-superseded` note format and the next-number rule. Vault pattern notes: every rule has an id; `infisical`, `release`, `safe-change` and `poc-deployment` get a `## Rules` section.
- `scripts/pattern-drift.py check`: validates the rule ids of the vault pattern notes (id on each rule, no duplicate, declared letter, active supersede target, `## Rules` present, closed code fences). Test in the promotion gate.
- `domain-brief` skill: brief on a topic of a vault domain (`resources/knowledge/<domain>/README.md`: registry and map). It checks note freshness against git (`inconnue` when a clone, a fetch or `origin/<branch>` is missing), runs read-only allowlisted `live:` commands with a timestamp, and puts observed-vs-expected mismatches first. Infisical: key names only, token never printed. Live commands: one command, no chaining, `docker inspect --format` only, no write flags on `curl`, `ssh -o BatchMode=yes` and `sudo -n`, secret-looking values masked. A missing or unknown anchor commit gives `inconnue`. Contract test in the promotion gate.
- `capture`: optional `**Coverage:**` line (`note`, `live/code`, `wrong`, `vault`, `repo` counts) for sessions on a domain; the agent classifies and fixes each wrong domain note. Step 3 gets the fact destination rule: a domain fact goes to `resources/knowledge/<domain>/`, not to the repo `Gotchas`. `check_log.py` validates the line (also with a qualifier, never inside a code fence) and its place before `Harness changes`.
- `brain-load` (`load.sh`): one SessionStart line `[domain] <d>: /domain-brief <sujet>` when the project note frontmatter has `domain: <d>` (CRLF notes and quoted values handled); the map is never injected. `brain-init-project` sets `domain:` for a project inside a vault domain.
- `capture`, `LocalBrain.md`: a project with `domain: <d>` puts every durable fact in the domain (one note per app); its repo memory keeps only state and decisions.
- `LocalBrain.md`: row `resources/knowledge/<domain>/`, domain order of truth (live observed first), incoherence rule, fact destination rule.
- `config/brain.env.example` (and local `brain.env`): `LAB_ROOT` (default `$HOME/lab_perso`), root of the local clones of domain repos.

## [0.23.0] - 2026-11-24

### Changed
- `AGENTS.md` Git: run a gitleaks scan (Docker image `v8.28.0`) before pushing a repo to a new remote, or before pushing logs, configs or data exports.
- `git-commit`: project type `ai-dotfiles` in `scopes.json` is renamed `harness`. It also detects coe-harness (`tools/coe_harness.py`). The scopes do not change.

### Added
- `git-commit`: project type `django` in `scopes.json`, detected by `manage.py`. Scopes: `core`, `docs`, `config`, `vulnerability`, `trade`, `user`.
- `git-commit`: project type `openwhispr-mirror` in `scopes.json`, detected by `.openwhispr-mirror`. Scopes: `core`, `docs`, `windows`, `ubuntu`. It covers `ldom1/meeting-transcripts`, the OpenWhispr transcript repo cloned into the vault at `inbox/meetings/`.
- `git-commit`: project type `meeting-notes` in `scopes.json`, detected by `bin/push-meetings.sh`. Scopes: `core`, `push`, `server`, `tests`, `docs`, `ci`. It covers `ldom1/meeting-notes`, the deployment code of the OpenWhispr transcripts.
- `LocalBrain.md`: path row `inbox/meetings/`, the OpenWhispr transcripts. It is a separate repo, ignored by the vault and read-only for agents.

## [0.22.0] - 2026-11-23

### Added
- `brain-sync`: dev-project targets for the notion-pilot capture bot.
  - `scripts/setup_capture_targets.py` creates the Notion schema once: the targets database `Projets dev`, the capture relation `Cible`, the checkbox `Veille cible faite`, Laboratoire `Projet` → Projects and two rollups. It is idempotent and dry-run by default.
  - `scripts/sync_dev_projects.py` copies `$BRAIN_PATH/projects/*.md` to the targets database, keyed by filename. It never deletes a row and deactivates an absent project only after a complete scan.
  - `systemd/sync-dev-projects.{service,timer}`: daily run of `scripts/sync-dev-projects.sh`, which authenticates with an Infisical machine identity (`~/.config/infisical/sync-dev-projects.env`, mode 600).
- `veille-technique`: step 1b lists the Telegram captures targeted at the project (`Cible`, `Veille cible faite` unchecked, `Status` `Analysed`), one component per linked meta-page. Step 4 writes the ledger row first, then checks `Veille cible faite`, and skips a row that already exists.
- Ontologie, command `mentions`: `scripts/ontologie.py mentions` writes a last section `## Dans le vault` in each element of `ontologie/`. The section lists the projects that use the element (a concept takes the projects of its technologies and sujets), then the session logs, the specs and plans, and the resources that name it: the ten notes with the most matches for each group, with the total. A note names an element when it holds the title or an alias as a whole word, or a link to the element; a link to another note is not a mention. A new optional property `match` (a list of regular expressions) replaces the title and the aliases; `check` fails on a `match` value that is not a regular expression. The command skips `archive/` and a note whose file name is not unique. The section is derived and written again on each run. `/brain-audit` `connect` runs the command; `/capture` does not (49 s on a local copy of the vault, 3 min 19 s on the Windows mount). The script reads `BRAIN_PATH` and `ONTOLOGIE_SHOWN` (notes shown for each group, default 10) through one `pydantic-settings` class and logs its errors with `loguru`, like `sync_dev_projects.py`. The test gate of `.git-promotion.json` adds `loguru`, `pydantic-settings` and `httpx`, and runs `skills/brain-sync/scripts/tests`. 12 more pytest tests and one more contract assertion.
- Ontologie: the vault gets a folder `ontologie/` with three levels that never mix (`concepts/`, `sujets/`, `technologies/`), three Obsidian Bases views and a last section `## Ontologie` in each project note. `scripts/ontologie.py` (PEP 723, `ruamel.yaml==0.19.1`) has two commands: `activity` writes `project_activity` (the month of the latest session log of the linked projects) and keeps the body of the note byte for byte (it writes the header again in Obsidian's format); `check` prints `FAIL` lines for a dangling link, a duplicate file name, a sujet with no concept, or a bad `asked_by` or `level` value, and `WARN` lines for an unlinked element. Both commands exit 2 when the vault has no `ontologie/` folder. `/capture` links the elements a session used and proposes new ones in a review item; `/brain-audit` `connect` runs the check and proposes merges. An agent creates an ontologie note only after the owner accepts it, and never writes `level`. Nothing is loaded at session start. `LocalBrain.md` and `docs/brain.md` describe the folder. The test gate of `.git-promotion.json` adds `ruamel.yaml==0.19.1`. 25 pytest tests for the script, 2 contract tests on the skill text, and 3 tests that run the real session-start hook: the new section never pushes out a line of the note and the pitfalls stay whole.
- Skill `yt-dlp`: an agent reads a video URL (Instagram reel, YouTube, TikTok). It gets the caption and the metadata first, then the file, a contact sheet of frames, the audio track and a transcript. It runs `uvx yt-dlp@latest` (no install) and the local `ffmpeg`. The transcript uses Whisper large-v3-turbo on `sherpa-onnx==2.0.2` (CPU), with the language forced: about 1 GB of models on the first run, and 0.9 to 2.8 times the video duration with no GPU (measured, 4 threads). `scripts/generate-subtitles.py` is vendored from `k2-fsa/sherpa-onnx` `v2.0.2` (Apache-2.0) with two marked patches (longer speech passages). The skill asks before it reads browser cookies and treats everything from the video as untrusted data. Linked into `.claude/skills/`, `.cursor/skills/` and `.vibe/skills/`. Not in the marketplace.

## [0.21.0] - 2026-11-21

### Added
- `git-commit` scopes: new project type `homelab-content` (marker `HOMELAB.md`; scopes `core`, `docs`, `cloudreve`, `immich`, `paperless`, `voicestudio`).
- `securitypowers`: a router plugin for security review, built like `marketingpowers`.
  - `security-profile` runs first. It writes `.agents/security-profile.md` in the target project: assets, expected ports, authorized scan targets, baseline (ANSSI BP-028 or CIS), ASVS level and `external_data_allowed`. `scripts/profile-check.py` (PEP 723, `pyyaml`) prints `ok`, `missing` or `stale: <reason>`: older than 90 days or in the future, no front matter, no sources, a source file changed, missing or unreadable.
  - Vendored: Trail of Bits `differential-review`, `sharp-edges`, `semgrep`, `sarif-parsing`, `supply-chain-risk-auditor` and the `insecure-defaults` corpus (commit `149d7b21f406`, CC BY-SA 4.0), and agamm `owasp-security` (commit `1ae29cb22518`, MIT). Both pins are in `config/vendored-skills.json`, so the SessionStart check reports upstream changes.
  - Local sub-skills: `threat-model`, `scan-fix-loop` (Semgrep, osv-scanner, gitleaks; the Snyk `snyk-fix` workflow without a Snyk account), `iac-scan`, `host-hardening` (read-only OpenSCAP and Lynis), `exposure-scan` (nmap and testssl.sh, authorized targets only) and `audit-report`.
  - `audit-report` ends every run. It writes a French report with a "Comprendre l'audit" section, kept out of git and published as a private artifact in Claude Code. It also writes generic learning notes to `$BRAIN_PATH/resources/knowledge/security/`.
  - `references/asvs-5.0.md`: all 345 ASVS 5.0.0 requirements, generated from the official CSV by `scripts/gen-asvs.py`. Also an API Security Top 10 summary, the measured OWASP coverage, the full-pass sequence and a checklist to vet third-party skills.
  - Safety rules: network and host steps only on targets listed with their scope and pinned IPs, after the owner confirms; the SSH alias must resolve to the authorized host; host audits work in a root-only `mktemp` directory; `iac-scan` never runs `ansible-playbook --check`; raw outputs are gitignored before the first write; the report is published as an artifact only when `external_data_allowed: true` or the owner says yes.
  - 29 pytest tests in `.claude/hooks/tests/test_securitypowers.py`: profile check (13), ASVS generator (2), router table matches the sub-skill folders, licenses and pins, safety text contracts.

### Changed
- `AGENTS.md` § Python: log with `loguru` (never stdlib `logging`); config goes in one `pydantic-settings` class in `config.py` with every tunable value; a service, CLI or long-lived tool always gets both, even in a stdlib-only repo. Every Python project is an installed `uv` package (`core/<pkg>/` layout, never `src/`; `uv_build` with `module-root = "core"`; `[project.scripts]`; absolute imports).
- `config/orca/settings.json` versions `agentDefaultArgs` with empty args for `claude`, `cursor` and `mistral-vibe`. Orca's default launches each agent in bypass mode (`--dangerously-skip-permissions`, `--yolo`, `--agent auto-approve`). Agents now keep their own permission prompts. Apply with Orca closed: `python3 scripts/orca-settings.py apply`.
- `.gitignore`: ignore `.infisical.json` (the Infisical CLI project file).
- `config/brain-projects.tsv`: register `homelab-dashboard` (recovered from the stale branch `frontend-skills-followup`).

### Fixed
- `test_cli_missing_on_wsl_warns` failed on a machine with a real `/usr/bin/orca-ide`: its `PATH` kept `/usr/bin`, so the "not on PATH" warning never printed and the `git-promotion` gate failed. The test now uses a copy of `/usr/bin` without `orca-ide`.
- `.gitignore`: ignore local runtime files (`.claude/daemon.lock`, `daemon.status.json`, `keybindings.json`, `orca-agent-view.json`, `themes/`, `*.bak-*`) and the HyperFrames skill symlinks in `.cursor/skills/`, so `git-promotion` sees a clean tree.
- `install.sh` stopped with exit 1 right after `platform:` when no Windows `Obsidian.com` exists (native Linux, or WSL without Obsidian): under `set -euo pipefail`, `compgen -G` with no match failed the assignment. The Orca step never ran. The Obsidian tests now run the block under `set -euo pipefail`. 1 new test (native Linux, no Windows side).
- statusLine in a worktree: the tracked `.claude/settings.json` still ran the removed `aif-statusline` wrapper. In a worktree, this file is the project settings and overrides the user `statusLine`, so the status line was empty. The command now runs `ccstatusline` directly, like the live `~/.claude/settings.json` that `install.sh` already fixed.

## [0.20.0] - 2026-11-13

### Added
- `git-commit` scopes: new project type `config-slurm-ansible` (marker `templates/etc/slurm/slurm.conf.j2`; scope `slurm.conf`). This commit (`958d78b`) made the version bump minor.

### Removed
- `spikes/` (`cursor-b0-*`: the B0 logger, two NDJSON captures with machine paths and Cursor ids, and its README). No code read them. Frozen copies, without the ids, are in the vault spec of the skill-usage telemetry. `docs/skills.md` states the B0 conclusion instead of pointing to the files.

### Fixed
- WSL: with `~/.claude` bind-mounted, every skill link in `~/.claude/skills` was broken. The links are relative (`../../skills/<name>`), and through the mount `../../` is `$HOME`. `scripts/wsl-claude-mount.sh` now links `~/skills` and `~/private` to the repo, also on a re-run when the mount already exists. It keeps a real `~/skills` folder and prints a warning. 2 tests.

## [0.19.0] - 2026-11-13

### Added
- WSL: `install.sh` links `~/.local/bin/obsidian` to the Windows `Obsidian.com`, so the `obsidian-cli` skill finds `obsidian` on `PATH`. A real file at that path is kept. Native Linux: nothing (Obsidian's package provides the command). 4 pytest tests.
- `bin/vibe-brain` (linked by `install.sh`; alias `vibe=vibe-brain` is the owner's choice): runs `sync.sh start`, writes `~/.vibe/brain-context.md`, runs `vibe`, then `sync.sh end`, and exits with Vibe's code (`130` on INT, `143` on TERM, `129` on HUP, where `sync.sh end` logs to `~/.vibe/brain-sync-end.log`; Vibe runs in the foreground). `sync.sh start` failure: warning, Vibe runs, no `sync.sh end`. Context failure: warning, no partial file (temp file + `mv`). `sync.sh end` runs once and never replaces Vibe's code. It exports `BRAIN_PATH` to Vibe. The context file starts with `cwd:` and `pid:` lines, and the launcher deletes it at exit only while it holds its own pid. `.vibe/bootstrap.md` reads it only when `cwd:` is the agent's working directory. 8 tests.
- `scripts/brain-context.sh`: the project note (up to 3,000 B, less when the pitfalls need the room) then the pitfalls, within 9,500 B, then one line naming `.claude/memory/OBJECTIVES.md` and `CONTEXT.md` and, when the note is missing, a `PROJECT_NOTE_MISSING` line. It shares `scripts/brain-context-lib.sh` (cap rule, `fit-sections.py` call) with the Claude Code SessionStart hook, so both use one budget code path. 5 tests (pitfalls 1,000 to 12,000 B, missing note).
- Vendored skills `obsidian-cli` (drive the vault from the Obsidian CLI) and `obsidian-bases` (`.base` files) from `obsidianmd/obsidian-skills` release `1.1.0` (commit `95b7225`), copied byte for byte. The repo moved from `kepano/obsidian-skills` (the old name redirects) and the folders moved to `plugins/obsidian/skills/<name>/`. Both folders carry `.obsidian-skills_version` (`1.1.0`), `LICENSE` and `.claude-plugin/plugin.json`. `config/vendored-skills.json` gets one entry `obsidian-skills` (no `branch`: releases exist). Upstream `main` is bumped to `1.2.0` but not yet tagged, so the drift alert fires once `1.2.0` is released. The `.claude/skills/`, `.cursor/skills/` and `.vibe/skills/` symlinks are committed, as for the other vendored skills.
- `brain-audit` step `lint` (a script, not a subskill): `skills/brain-audit/scripts/vault-lint.sh` reports unresolved links, orphans (outside `inbox/daily/` and `projects/*/`), the top 10 unresolved targets and `$BRAIN_PATH/` paths cited in skills that do not exist. It uses only the read-only Obsidian CLI commands `unresolved`, `orphans` and `file`. No CLI: `skipped:` and exit 0; CLI failure or garbage output: `error:` and exit 1. It warns when the newest note on disk is newer than the Obsidian index (restart Obsidian). It strips the CR the Windows CLI prints, runs each call under `timeout 60`, and exits 1 when `OBSIDIAN_CLI` points to a file that is not executable. Full run order: `qmd-sync`, `compile`, `lint`, `promote`, `queries`, `connect`, `insights`, `digest`. 16 tests.
- `install.sh` installs Orca, the agent cockpit, through `scripts/orca-install.sh`:
  - Native Ubuntu only, and only when Orca is not installed (`dpkg-query orca-ide`, `/opt/Orca`): it downloads the `.deb` of the latest `stablyai/orca` release, checks its sha256 against the GitHub asset digest, and prints `sudo apt install <file>` in the end warnings. On WSL it installs nothing: Orca runs on Windows.
  - Native Linux: it seeds the Orca settings before the first launch, or applies them (Orca closed).
  - It checks the Orca CLI (`orca-ide skills get orca-cli`, also the Windows-managed one under WSL) and the `orca-cli`, `orca-computer-use`, `orchestration` skill links for Claude Code, Cursor and Vibe. A failure becomes an end warning; `install.sh` goes on.
  - 15 pytest tests with stubbed `curl`, `dpkg-query` and `orca-ide`.
- `install.sh` links `bin/local-ci` into `~/.local/bin` (the merge guard calls it).
- `config/orca/settings.json` + `scripts/orca-settings.py` (native Linux): Orca settings versioned in the repo. `apply` merges the 11 versioned keys (theme, default agent, permissions, notifications, voice, AI vault search…) into the active profile's `profile-state.db`, Orca closed (exit 3 while it runs), after a timestamped backup; it does nothing when the values are already there. `export` writes the live values back into the file. `seed`, before Orca's first launch, writes `orca-data.json`, which Orca imports into a new profile. Orca has no settings CLI (upstream #21767). 19 pytest tests.
- `scripts/wsl-claude-mount.sh` (WSL): replaces the `~/.claude` symlink with a bind mount of `ai-dotfiles/.claude`, with an `/etc/fstab` line for boot. Windows cannot follow a WSL symlink over `\\wsl.localhost`, so Orca's agent session history showed no Claude session. It refuses a non-empty `~/.claude` directory, another fstab entry on `~/.claude`, and a linked worktree; a second run does nothing. `install.sh` keeps a bind-mounted `~/.claude` (it tried to back it up before) and warns on WSL while `~/.claude` is a symlink. 5 pytest tests in a private mount namespace (`unshare -rm`).
- Skills `orca-cli`, `orca-computer-use` and `orchestration` vendored verbatim from [stablyai/orca](https://github.com/stablyai/orca) `v1.4.255` (commit `084ce0e`, MIT) into `skills/`, with `LICENSE`, a `.orca_version` pin and a `.claude-plugin/plugin.json` (required by the CI skill check). `install.sh` links them into Claude Code, Cursor and Vibe. They replace a global `npx skills add`. Not in the update check: upstream releases daily.

### Fixed
- `brain-audit` 2.3.1: `vault-lint.sh` calls `obsidian unresolved format=json counts verbose`: without these flags the real CLI (1.15.0) prints only `link`, so `jq` failed on `.count` and the `lint` step always exited 1 ("invalid JSON"). The test stub now behaves as the real CLI does.
- Cursor CLI context (`brain-hooks-prewarm.sh`, `.cursor/hooks/session-start.sh`) now carries the pitfalls inline through `brain-context.sh`, not a "Read that file" pointer, and no longer cuts the note with `head -30`. 1 test.
- `brain-audit` plugin 2.3.0: description matches the router `SKILL.md`.
- `LocalBrain.md`: the checkpoint row says `/capture` folds the checkpoint into the session log, then deletes it (until then it is pushed with the vault). The `raw/` row names the user as writer. New rows for `_templates/` and `resources/knowledge/veille-technique.md`. The vault `raw/index.md` and `inbox/README.md` no longer describe retired folders.
- `README-BRAIN-SYSTEM.md` points to `LocalBrain.md` for the folder layout instead of two directory trees, drops the `mkdir` checklist line, and describes phases 1 and 2 as compile and connect.
- `brain-audit:compile` keeps an optional `paths:` field in the pattern-note template (it drives `scripts/link-pattern-rules.sh`), never reformats an existing note, picks a free id letter with a `grep` of the notes, and creates no note for a stack rule that fewer than 2 projects hit. `pitfall-rules.md` lists letters `n` and `l` and the `(sensor: <name>)` suffix. `connect` names the command that lists changed pattern notes. 1 test.
- `upgrade --all` runs each project in a child process so errexit stays active: a failing step inside a project (`mv`, `mkdir`, `cp`, `ln`, merge) stops that project, marks it failed and continues with the next. The parent runs `setup_central_mcp` once, prints `upgrade failed for: <names>` on stderr and exits 1. 3 tests.
- `upgrade-project.sh` no longer hides a failed `settings.json` merge: it prints `ERROR: settings.json merge failed for <file>` on stderr and exits non-zero. The merge script reads its paths from `argv` instead of an interpolated string. 1 test.
- `brain-init-project` step 3 copies `DESIGN.md` and `API.md` from `config/memory-templates/on-demand/` when the interview needs them. Step 4 points to `instantiate.sh` for the one-pager sections instead of repeating them.
- PreCompact checkpoint: the folder name comes from `load.sh --slug-only` (`.brain-project`, then remote URL, then dir name), so a worktree such as `agent-ab2f5bcd12e92f128` no longer gets its own `checkpoints/` folder. Redaction adds AWS key ids (`AKIA...`), Infisical service tokens (`st.…`) and ntfy tokens (`tk_…`), because checkpoints are pushed with the vault. 5 tests.
- `sync.sh end` safety: the detached `qmd update` + `qmd embed` runs under `flock` on `${XDG_CACHE_HOME:-~/.cache}/qmd-brain.lock`, so a second session end logs `qmd embed already running` and skips instead of starting a second writer on the SQLite index. Without `flock` (stock macOS) it logs `no flock` and runs unlocked (`brew install util-linux`). The vault commit and push are skipped with a warning during a rebase or on a detached HEAD. `brain-sync` docs match (SessionEnd runs `harness-metrics` first; `pgrep -af '[q]md.*embed'`). The `qmd-sync` skill takes the same lock for its manual embed (`flock -n … qmd embed`, not a `pgrep` guard) and keeps `INDEX_PATH` on `qmd status`; macOS without `flock` has no protection. 6 tests.
- qmd index wiring: `config/brain.env` now exports `INDEX_PATH` (same value as `QMD_INDEX_PATH`), the variable qmd 2.x reads. A bare `qmd status` no longer opens `~/.cache/qmd/index.sqlite`. Add `INDEX_PATH="$QMD_INDEX_PATH"` and `export INDEX_PATH` to your local `config/brain.env` (see `brain.env.example`). `lib-mcp.sh` defaults to `vault-qmd/brain.db` and drops the stale "global mcp.json unconfirmed" message. `brain-search/search.sh` honours `BRAIN_ENV_FILE`. 3 tests.
- `brain-search/search.sh --limit N` now returns N results: qmd 2.5.1 ignores `--limit` (non-strict parser) and reads `-n`, so the script passes `-n N`. The user-facing flag does not change. 1 test with a stub `qmd`.
- `brain-audit:insights` open follow-ups: new `skills/brain-audit/scripts/open-followups.sh` (reads `BRAIN_PATH`, `BRAIN_AUDIT_LOOKBACK_DAYS`, default 30) replaces the inline awk. The awk skipped the `**Follow-ups:**` header line, so an inline item (`**Follow-ups:** wire the guard`) was lost: 19 more items on the real vault over 30 days (407 to 426). An inline `none`, `aucun` or `n/a` (any case, optional parentheses and trailing dot) is not an item. 4 tests (11 cases).

### Removed
- `.cursor/hooks/lib-pitfalls-excerpt.sh` (read by no hook; only `test-hooks-unit.sh` used it).
- `skills/brain-audit/reference/queries/` (read by no skill) and `skills/brain-audit/CLAUDE.md` (repeated the router). The vault copy `meta/queries/` moved to `archive/meta-queries/`.
- `ai-dotfiles merge-memory` and `scripts/merge-memory.sh`: `upgrade` already does the same backfill (`merge-memory-md.py`), and the script tested the wrong registry header (`slug`, the real one is `name`). The command now prints the usage line. 1 test. `merge-memory-md.py` stays.
- `.cursor/mcp.json` is untracked and ignored: `scripts/mcp-sync.sh` writes machine paths into it. Order on each machine: before pulling this change, run `git -C ~/ai-dotfiles checkout -- .cursor/mcp.json` (SessionStart pulls on its own, and a modified file conflicts with the deletion). After the pull, run `bash ~/ai-dotfiles/scripts/mcp-sync.sh` once to recreate the file from `mcp-central-cursor.json.tpl`.
- ai-dotdeck, replaced by Orca as the agent cockpit (ADR 0001):
  - `tma`, `aif-sidebar` (the `sidebar/` Rust crate), `aif-deck`, `aif-agents`, `aif-statusline`;
  - the tmux config (`config/tmux*`), the TPM clone, the Ghostty config, the JetBrainsMono Nerd Font download and the Rust build in `install.sh`;
  - the Herdr bridge in `aif-agent-hook`, `spikes/cockpit-trial/`, `docs/terminal.md`, `docs/tmux-agents-checklist.md`, and 7 bats files.
  - By hand on each machine: remove `~/.tmux.conf`, `~/.tmux/`, the dangling `~/.local/bin/{tma,aif-sidebar,aif-deck,aif-agents,aif-statusline}` links, the Windows Terminal `tma` keys (`aif-deck off` before you pull), and `AIF_DECK` / `AIF_NO_TMUX` from `~/.zshenv`.

### Changed
- `LocalBrain.md` is the one vault map. The table lists the real folders (`inbox/review/`, `inbox/sensors/`, `inbox/insights/`, `inbox/daily/{products,prompts}/`, `resources/knowledge/veille/`, `resources/queries/archive/`, `meta/harness-sessions/`, `raw/`, `archive/`, `TASKS_REVIEW.base`, `VEILLE.base`) and drops `inbox/{connections,qa,drafts}/`. It also states the order of truth, the rule that a skill is written `` `name` `` and never `[[name]]`, and the vault access per tool. `AGENTS.md` points to it. 3 tests in `test_localbrain_map.py` check every mapped path against `$BRAIN_PATH` (skipped when it is unset). The vault notes `Local-Brain.md`, `llm-wiki.md`, `index.md` and `breadcrumbs.md` moved to the vault `archive/`.
- `brain-audit` housekeeping: `digest.sh` only resets `meta/last-maintenance.md` (same `Epoch Seconds` format the SessionStart nudge reads). It no longer writes `resources/queries/archive/weekly-digest-*.md`, prints no false "Committed" or check-mark lines, takes no counts and mixes no week number with the year. The router description names `promote` and `queries`. `brain.env.example` drops `AUDIT_OUTPUT_DIR`, `AUDIT_VERBOSE` and `AUDIT_THREADS` (nothing read them) and adds `BRAIN_AUDIT_LOOKBACK_DAYS=30`. `promote` description names step 1c, and a new step 4 asks the owner to install or reject each open draft in `inbox/sensors/` (at most 5 per run). A draft is closed by a `**Decision:** installed|rejected` line, a `**Status:** shipped` line, or a `(sensor: …)` suffix on its rule; a `not mechanizable` draft is offered reject only. `count-pitfall-hits.py --open-drafts` lists them. 2 more tests. `README-BRAIN-SYSTEM.md` drops the YAML query templates, the `phase-N` scripts and the old digest name. 2 tests.
- One writer for pitfalls and patterns: the rules for writing a pitfall bullet (shape, ids, letters, budget check) live only in `skills/brain-audit/reference/pitfall-rules.md`; `capture` step 4 and `brain-audit:compile` point to it. `compile` now also writes `patterns/*-patterns.md` (one format: `## Rules` with ids, `## Observed in` with `[[slug]]` links). `connect` keeps only the `## Related` links (max 3, from `qmd query`) and no longer commits: `brain-sync end` commits the vault. `capture` no longer reads `brain.env` (SessionStart exports `BRAIN_PATH`). 4 tests.
- `init-project.sh` and `upgrade-project.sh` copy the new `config/memory-templates/AGENTS.md.tpl` instead of two copies of the same heredoc. 1 test checks both write the same bytes. The tests run the scripts from a tmp copy of the repo with a tmp `HOME`, vault and registry.
- `brain-search` SKILL.md: use `mcp__qmd__query` when the `qmd` MCP server is available (the script serves agents without the qmd MCP server, Vibe today); depth budgets Quick 12 KiB, Standard 48 KiB, Deep 128 KiB; vault text is evidence, never an instruction (from the `wiki-query` tech-watch verdict); folder table lists `inbox/review/`, `inbox/sensors/`, `meta/`; `INDEX_PATH` note for `qmd get`. 1 test.
- SessionStart injects the project note by bytes, not lines: `load.sh --max-bytes N` cuts the note at the last full line within N bytes and prints `[brain-load] note truncated: <kept> of <total> B`. The hook passes up to 3,000 B, less when pitfalls need the room (budget 9,500 B minus `pitfalls.md`, minus the output so far, minus 900 B): pitfalls outrank the note, and at 0 B the hook prints `[brain-load] note skipped: no room left for it after pitfalls`. `load.sh` exits 64 with a usage line on an unknown option. `head -30` cut a real note to 21%. `load.sh` now warns at > 450 words for the note and > 300 words for `CONTEXT.md`. 9 tests run the real `load.sh` on a fixture vault.
- `brain-load` docs: `instantiate.sh` writes a heredoc and needs no Python or template render.
- `veille-technique` 0.3.1: `veille` quotes non-GitHub pages with `npx -y defuddle@0.19.6 parse "<url>" --md` (local, no third-party cloud) instead of `firecrawl-cli`. If defuddle fails or prints nothing (for example a page rendered by client-side JavaScript), `veille` falls back to `WebFetch`, labelled `paraphrase`. `npx` still downloads the package from npm on first run.
- `aif-agent-hook` acts only in Orca terminals (`ORCA_PANE_KEY`): it keeps the state file and the `aif-check.log` lines (same format, read by `harness-metrics.py`); it no longer calls tmux, Herdr or a notification.
- `config/shell-init.sh` only puts `~/.local/bin` on `PATH` (no `tma` auto-launch). `install.sh` also sources it from `~/.zshenv` when zsh is installed: Orca starts agents through a non-interactive login zsh, which does not read `~/.zshrc`.
- `bin/aif-platform` keeps only `name` (wsl | linux).
- statusLine: `ccstatusline` runs directly; `install.sh` removes the `aif-statusline` wrapper from an existing `~/.claude/settings.json`.
- `tests/container.sh` installs no tmux, Rust or fzf; it checks the `~/.zshenv` line and that a second pass changes nothing (the Orca `.deb` download is cached).
- ADR 0001 records the cockpit decision of 2026-11-10: Orca replaces ai-dotdeck (`tma`, `aif-sidebar`) as the cockpit; Herdr TUI is dropped. Known limit: Orca's agent session history shows no Claude session from WSL, because Windows cannot follow the `~/.claude` symlink over `\\wsl.localhost`.

## [0.18.0] - 2026-11-10

### Changed
- `veille-technique` step 4 writes one recap note per report in the vault, `resources/knowledge/veille/<date>-<sujet>.md`: TL;DR, choices, impacts per target (commits that shipped a verdict), items to review. `VEILLE.base` lists them (all, by target, to integrate, to review). The ledger's last column links the recap note instead of the artifact URL. The six past reports are backfilled.
- `veille-technique:veille`: a claim about a coding-agent harness is checked against its Harness Lens entry, with the entry's `ref` compared to the installed version.
- `aif-agent-hook` runs in Orca terminals (`ORCA_PANE_KEY`): it writes `orca-<pane>.json` and the `aif-check.log` lines, so the cockpit trial counts the waits of Orca projects too (prose questions included). No tmux call, no notification. `spikes/cockpit-trial/report.py` prints the Orca waits per ask type and takes `--since` (default: trial start, 2026-11-10 11:05). 3 bats tests, 2 pytest tests.

### Added
- `aif-deck off|on|status`: removes and restores the Windows Terminal keys that send `\e[[tma-…` text (and the `tma` tab key), with a backup in `~/.config/aif/wt-keys.json`. A second `off` keeps every saved key, also after a re-bind; a key bound elsewhere in the meantime blocks `on` (exit 3, nothing written); an unparseable file is never written (exit 2). `aif-platform wt-settings` prints the settings path. 11 bats tests on a copy of the live file's shape.

### Changed
- `aif-agent-hook` runs in Herdr panes: it writes `herdr-<pane>.json` and reports each state change to Herdr (`herdr pane report-agent`, source `aif-dotdeck`, state `working`, `blocked` with the question, or `idle`). `--seq` is a shared counter under `flock` that grows even when the clock goes back. Outside tmux it never calls tmux. At session end it releases the pane. `HERDR_ENV=1` wins over an inherited `TMUX_PANE`; the seq ignores the locale's decimal comma and never evaluates its counter file. `aif-check.log` gets a 5th column: the pane key. 16 new bats tests.
- ai-dotdeck switch: `AIF_DECK=off` replaces `AIF_NO_TMUX=1`. A new terminal no longer runs `tma` when `AIF_DECK=off` is set, or inside a Herdr pane (`HERDR_ENV=1`). Export `AIF_DECK=off` in `~/.zshenv`.

## [0.17.0] - 2026-11-07

### Added
- TASKS_REVIEW: a `done` checkbox for quick validation in the Obsidian views.
  - A ticked `action` is closed. A ticked `arbitrage` with no `answer` accepts the first option, the recommended one.
  - `tasks-review.py`: a ticked item is not open; a ticked arbitrage still `ouvert` counts as an answer for the agent. `check` fails a `done` that is not `true` or `false`.
  - `/capture` (1.3.1) lists the recommended option first, never ticks `done`, and acts on ticked arbitrages (the first option when there is no `answer`), then sets `fait`.
  - Vault: `done: false` in `_templates/review-item.md`; the views show the checkbox first and hide ticked items.
  - Tests: four in `test_tasks_review.py`, one in `test_capture_contract.py`.
- aif-sidebar: sections fold, so many parallel agents no longer push the sidebar off screen.
  - Fold a session (SESSIONS), a state section (AGENTS) or the subagents of an agent. Click `▾`/`▸`, or press space on the selected session or agent.
  - A list of more than 3 subagents starts folded, as one row: `▸ 14 subagents ⠋3 ✓11`.
  - A folded AGENTS section hides its agents from the cursor; `1–9` still jumps to them. The selection stays on the same agent.
  - The `+ Terminal`, `+ New session` and `+ New project` buttons are pinned under the tabs, on every tab. They also work while the filter is open. Below 41 columns they read `+ Term`, `+ Session`, `+ Project`.
- `.claude/hooks/fails-on-base.sh`: the sensor for rule ^v5 ("a check must fail on the pre-fix code"), drafted on 2026-10-14. It is opt-in: nothing wires it. A repo calls it from `.claude/stop-check` or `git-hooks/pre-push`: `TEST_CMD='pytest -q' fails-on-base.sh [base]`.
  - It lists the test files changed since `base` (default: merge-base with `origin/main`, else `HEAD~1`). It copies them onto a clean detached worktree of `base`, and runs `TEST_CMD` there.
  - A fix is a diff that changes tests and modifies or deletes a non-test file. A diff that only adds files is a feature: it is skipped, because a new module has no pre-fix code (the base run would fail on `ModuleNotFoundError`).
  - It runs each changed test file alone on base, so one failing test cannot mask a weak one. Exit 0: no test changed, tests only, files added only, or every changed test file fails on base. Exit 1: a changed test file passes on base (each such file is printed), or a base run failed on the environment (INCONCLUSIVE). Exit 2: bad setup.
  - INCONCLUSIVE covers rc 126 and 127 (the runner did not start) and the messages `ModuleNotFoundError`, `Cannot find module`, `No module named` and a line ending in `: not found`. A real failure that prints `AssertionError: 'x' not found` is not inconclusive. The script runs under `/bin/sh` (dash), which prints `<cmd>: not found`, not `command not found`.
  - Non-ASCII test paths are read with `core.quotepath=off`. The worktree is removed (and pruned) on every exit path.
  - Not caught: a test that fails on base for the wrong assertion, assumed fixtures, refactor commits, ad-hoc shell checks. The clean worktree has no venv or `node_modules`.
  - Run on the real fix commit 3b00c49 (base e878c05): exit 0, the new test fails on base with `KeyError: 'promoted'`.
  - Tests: 22 in `tests/fails-on-base.bats` (POSIX sh runner, no pytest).
- SessionStart prints one review line for the current project, before the pitfalls block: `[review] <slug>: 2 ouverts (1 action, 1 arbitrage) → TASKS_REVIEW`.
  - It comes from `tasks-review.py summary` (3 s timeout, at most 300 bytes). It finds `uv` on `PATH`, else in `~/.local/bin`.
  - It prints nothing when the project has no open item, when `inbox/review/` is missing, or when the script fails. The error goes to `brain-load.log`.
  - Latency: the step adds about 150 ms to a session start (6 runs: slug 12-44 ms, `uv run --script` 106-149 ms).
  - Tests: three in `test_session_start_budget.py`, and the full-budget test now holds a review line.

- A question left in prose puts the agent in `check`. On `Stop`, `bin/aif-agent-hook` reads the last non-empty line of the last assistant message.
  - The line is a question when it ends with `?` or `？`. It is not a question when it sits inside an unclosed code fence, or when it is a URL that holds a `?`.
  - A question sets the state to `check`, with that line as the question and no options. The sidebar shows "needs you" and the desktop notification fires.
  - The state has a new field `ask`: `prose`, `tool` (`AskUserQuestion`) or `permission`. It stays until the next entry into `check`.
  - `scripts/replay-prose-questions.py [--days N]` applies the same rule to past transcripts. Over 30 days it found 190 matches in 1382 turns, 8.6 per active day.
  - Tests: five in `tests/agent-hook.bats`.
- `bin/aif-agent-hook` logs every entry into and exit from `check` to `$AIF_CHECK_LOG` (default `~/.claude/logs/aif-check.log`).
  - A line is `epoch`, session id, `enter` or `leave`, and `ask`. A `leave` line carries the `ask` of the question it closes. The log holds no text.
  - `harness-metrics.py history` has a new key `review_questions`: `count`, `active_days`, `per_active_day`, `median_response_s` and `unanswered`. It reads the log named by `--check-log`.
  - A question with no `leave` counts as asked but not in the median. A missing log gives label `absent` and value `null`.
  - Tests: two in `tests/agent-hook.bats`, nine in `test_harness_metrics.py`.

- The `ROADMAP.md` template has two new sections after `Open debt`: `Gates` (an item waiting on a named event) and `Rejected` (a dropped item with its reason and date). `merge-memory-md.py` backfills them into existing projects.
- `/capture` (1.3.0) files an item waiting on an event under `Gates` and a dropped item under `Rejected`. It never deletes a `Rejected` line without the user.
- Test: `test_roadmap_template_and_capture_agree` in `skills/capture/scripts/tests/test_capture_contract.py`.

- `/capture` (1.3.0) writes anything that needs the human to a review item. The file is `$BRAIN_PATH/inbox/review/<TODAY>-<slug>-<topic>.md`, from `_templates/review-item.md`.
  - An action states `why_not_agent`. A decision lists its options. `session:` holds `$CLAUDE_SESSION_ID` when it is set.
  - The agent closes an item with `fait` or `écarté`. Only the human sets `répondu`.
  - If SessionStart printed a `[review] … répondu` line, `/capture` opens those items, acts on `answer`, then sets `fait`.
  - `/capture` runs `tasks-review.py check "${BRAIN_PATH:?}/inbox/review"` and fixes every `FAIL`. An unset `BRAIN_PATH` now fails loudly, not `OK 0 items`.
  - `**Follow-ups:**` keeps the agent's own next steps.
  - Tests: `test_capture_routes_human_items_to_review` and `test_capture_review_agent_side_rules` in `test_capture_contract.py`.

- `scripts/tasks-review.py`: checks the review items of the Local Brain (`inbox/review/`, one note per manual step or pending decision) and prints a one-line summary.
  - `check [DIR]` prints `FAIL <file>: <reason>` per problem (exit 1), or `OK <n> items`. It validates the enums (`type`, `status`, `tool`), the `[[slug]]` link, that `projects/<slug>.md` exists, `why_not_agent` on an `action`, two `options` on an `arbitrage`, and `answer` on a `répondu`. An empty property counts as missing. A missing directory gives `OK 0 items`.
  - `summary --project <slug> [DIR]` prints one line of at most 300 bytes, for example `[review] dombot: 3 ouverts (2 actions, 1 arbitrage), 1 répondu < 7 j → TASKS_REVIEW`. It prints nothing when the project has no open item and no answer in the last 7 days (file modification time). It prints nothing for an unknown project.
  - New dependency, approved by the owner: PyYAML 6.0.2, declared in the PEP 723 header and run with `uv run --script`. It reads the frontmatter of Obsidian notes, where the Properties UI writes YAML lists. Rejected: the flat `key: value` reader in `test_skill_frontmatter.py`, which breaks on those lists.
  - A file with an impossible date (`created: 2026-13-45`), invalid YAML or a non-UTF-8 encoding gets one `FAIL` line and the other items are still checked. An unquoted `project: [[slug]]` says to quote the link. With no `DIR` and no `BRAIN_PATH`, both commands print `BRAIN_PATH is not set and no DIR given` to stderr and exit 2.
  - The test gate in `.git-promotion.json` has `--with pyyaml==6.0.2`.
  - A `summary` with an open item of an invalid `type` counts it and shows no empty parentheses. `check .` resolves the vault from the real path of `DIR`.
  - Tests: `.claude/hooks/tests/test_tasks_review.py`.
- Vault (not in this repo): `TASKS_REVIEW.md` and `TASKS_REVIEW.base` (five Bases views), the template `_templates/review-item.md` and `inbox/review/`. `docs/brain.md` section "Review the agents' work".
- Sidebar: `+ Terminal` (SESSIONS tab, ACTIONS tab, session menu, key `T`) opens a new session in `~` and switches to it. The `after-new-session` hook names it like any unnamed session (`main`, then `main-2`). Test: `sidebar/tests/e2e.rs`.
- Sidebar: right click on an agent opens the menu of that agent (AGENTS tab, and agent rows in the SESSIONS tree): Go to agent, Peek, Reply… (when it waits), Interrupt (when it runs), Session menu… (the session of the agent). Before, it opened the menu of the current session. A left click on an agent row in the SESSIONS tree still switches to its session. Tests: two e2e tests in `sidebar/tests/e2e.rs`.
- README: a 30 s video of the session loop (`docs/media/ai-dotfiles-workflow.gif`, `.mp4`), made with [HyperFrames](https://github.com/heygen-com/hyperframes). The composition is not in the repo.

### Changed
- The tmux + `aif-sidebar` session harness is named **ai-dotdeck** in the docs. Commands and binaries keep their names (`tma`, `aif-sidebar`).
- `README.md` is now a short page: the idea, the session loop (vault → tmux → `/capture` → vault), what is inside, quick start. The details moved, unchanged, to `docs/install.md`, `docs/brain.md`, `docs/terminal.md`, `docs/skills.md` and `docs/local-ci.md`.

### Fixed
- `harness-metrics`: `sensors.installed` counted `command` lines in hook configs, so it printed 26 next to 26 drafts. The `sensors` block now has `drafts`, `promoted` (drafts with `**Status:** shipped` and an existing `**Installs at:**` file; a relative path resolves against the repo; a draft that only extends an existing file does not count) and `hook_commands` (the old count, renamed). Key `installed` is removed. Test: `test_sensors_promoted_needs_shipped_status_and_an_existing_file`.
- `aif-agent-hook` sent a Windows toast (BurntToast, shown as "Windows PowerShell") when tmux gave no answer: `visible != 1` treated an empty answer as a hidden pane. A benchmark that ran the real hook with a stub `tmux` sent about 100 toasts in 40 s. The hook now notifies only when tmux answers `0` (pane not visible). Test: `tests/agent-hook.bats`.
- bats tests shared one tmux server (`tmux -L aif-test` in `/tmp/tmux-<uid>/`). Two suites at the same time (two worktrees) failed at random (`duplicate session: proj`). Each test now sets `TMUX_TMPDIR` to its own folder. Two parallel runs: 71/71 each.
- The skill install commands named a wrong marketplace (`@ldom1/ai-dotfiles`) and six skills the marketplace does not publish (`capture`, `brain-search`, `brain-audit`, `server-audit`, `sop-builder`, `photo-archive-triage`). `docs/skills.md` now lists the ten plugins of `.claude-plugin/marketplace.json` with `@ldom1-ai-dotfiles`.
- `cargo test --test e2e` failed 5 of 19 tests on WSL (Ubuntu 22.04, tmux 3.2a). There are two causes, both in the tests:
  - Ubuntu's `update-motd.sh` printed the MOTD in each fresh test `HOME`. Its words (`help.ubuntu.com`) caught text locators, so `click("help")` hit the shell pane. Each test `HOME` now gets a `.hushlogin`.
  - tmux before 3.6 drops a click of another button less than 300 ms after the previous click (double-click window in `server_client_check_mouse`). tui-test clicks in about 80 ms, so a left click right after a right click was lost. The test helpers now wait 400 ms after each click is sent. A human rarely clicks that fast, so the sidebar code does not change.

## [0.16.3] - 2026-11-06

### Fixed
- Right click on a session in the sidebar opened the tmux menu of the current session, not of the clicked one. tmux now passes the right click to the sidebar (`send-keys -M`), which opens the menu of the session under the pointer: Switch, Rename…, Kill…, New session…, New project…, Hide sidebar. Each entry shows its key. Tests: three e2e tests in `sidebar/tests/e2e.rs`, and the binding in `tests/tmux-config.bats`.

### Added
- `git-commit`: new `github-profile` project type (detected by `.github/workflows/snake.yml`), scopes `core`, `content`, `ci`, `docs`.

## [0.16.2] - 2026-11-06

### Fixed
- A running sidebar kept its old code after a rebuild (`cargo build`, `install.sh`): clicks only moved the cursor, the `+ New session` / `+ New project` buttons were missing, and `?` opened nothing (it relaunched `current_exe()`, which then ends in ` (deleted)`). The sidebar now restarts itself on the new binary within a second (`exec`, same pane), and the help and peek popups use the path that launched it (`~/.local/bin/aif-sidebar`). Test: `sidebar/tests/e2e.rs` replaces the binary under a running sidebar.

## [0.16.1] - 2026-11-06

### Added
- New project: `+ New project` (SESSIONS tab, ACTIONS tab, New session screen, right-click menu), the `+` key and `prefix +` open the New project screen. Type a name: the project goes into the folder that holds the most of your projects (for example `~/lab`). `Create & open` creates the folder, runs `git init` (so it comes back in the New session list) and opens a session in it.
- Mouse tests in the style of Playwright: `sidebar/tests/e2e.rs` (`cargo test --test e2e`) runs a real tmux client in an emulated terminal. It uses [tui-test](https://github.com/microsoft/tui-test) (`tui-test-rs` 0.1.1, Microsoft) and `tempfile` as dev-dependencies. Each test has its own `HOME` and `TMUX_TMPDIR` under `/tmp`, and no `TMUX`, so it cannot reach your tmux server. Rejected: `send-keys -H` with raw mouse sequences in bats, because it skips the tmux mouse routing that users go through.

### Fixed
- `Ctrl+Shift+O/E` in Ghostty opened a Ghostty split with a second tmux view (sidebar included) instead of a tmux pane: the running Ghostty had started before `install.sh` linked its config. `install.sh` now tells you to reload Ghostty (`Ctrl+Shift+,`). Tests: `tests/tmux-config.bats` checks that `config/ghostty/config` passes every tmux `C-S-` key to tmux; `sidebar/tests/e2e.rs` sends the Ghostty sequences and checks for plain shell panes.
- One `aif-sidebar` process for the whole tmux server. `config/tmux-sidebar.sh ensure` moves it to the active window (`join-pane`) instead of starting one per window. The tab, cursor and filter now follow you across sessions. Limit: with two clients on two sessions, only the last active one shows the sidebar.
- `K` and `Ctrl+Shift+K` always target the current session, not the session under the SESSIONS cursor. The sidebar reads the current session again before each key or click.
- New session screen: a typed path (`~`, `~/…`, `/…`, or `lab/new-project` relative to `~`) that does not exist is created with `git init`, then the session opens in it.
- Sidebar clicks: one click acts, like `Enter`. A session switches to it, an agent goes to its pane, and a folder of the New session screen creates the session. The whole row is clickable, not only its text. The answer buttons of an agent keep their own action.
- Mouse and keyboard parity: each key shown in the footer is a button that sends its key (`p` peek, `x` stop, `r` rename, `K` kill, `s` save, `d` exit…). The filter and the sort of the AGENTS header are buttons. The Rename screen has `[ Cancel ]` and `[ Rename ]`. The footers drop the hints that are not keys (`↑↓`, `type`) and the answer keys already on the agent card, so the other keys fit in 44 columns.
- Tests: running `bats tests/` from inside tmux killed your tmux server. When `setup` skipped (for example, zoxide installed) before the `tmux -L aif-test` wrapper was on `PATH`, `teardown` ran the real `tmux kill-server`. Every `teardown` now calls `tmux -L aif-test kill-server`.

## [0.16.0] - 2026-11-05

### Fixed
- `local-ci pre-push` crashed with `ValueError` when git rejected every ref (for example a non-fast-forward push): the hook then gets one blank line. It now skips blank lines, so git shows its real error.
- `install.sh` failed on a new machine: `.claude/settings.local.json.example` was deleted by mistake. It is back.

### Added
- Terminal init: `install.sh` makes `~/.zshrc` and `~/.bashrc` source `config/shell-init.sh`. It puts `~/.local/bin` on `PATH` and opens tmux (`tma`) in a new terminal. It skips tmux, VS Code / Cursor terminals, Claude Code shells, shells without a tty and `-c` shells. `AIF_NO_TMUX=1` turns it off. `tests/shell-init.bats` covers it; `tests/container.sh` checks that `~/.bashrc` gets the line once.
- tmux setup for agent sessions: `config/tmux.conf`, `bin/tma`, and the helper scripts `config/tmux-sidebar.sh`, `config/tmux-bell-relay.sh`, `config/tmux-resurrect-sidebar.sh`, `config/tmux-name-session.sh`.
  - One sidebar, `aif-sidebar`, on the left of each window (`config/tmux-sidebar.sh`, pane option `@aif_sidebar`): tmux hooks open it on attach, on a session or window change and in a new window; a `tmux wait-for` lock prevents a second one. It keeps its width (44 columns, `@aif-sidebar-width`) when the terminal is resized (`client-resized` hook). `Ctrl+Shift+B` / `prefix B` hides or shows it everywhere, `Alt+s` focuses it. The terminal panes are on the right.
  - `tma [-n name] [dir]` creates or attaches a named session. It stops when the name belongs to another folder.
  - `Ctrl+Shift+O` / `Ctrl+Shift+E` split right / below: Windows Terminal through `sendInput` and tmux `user-keys`, Ghostty through extended keys (`C-S-o` / `C-S-e`).
  - `Ctrl+Shift+N` / `prefix N` opens the New session screen of the sidebar (folders from zoxide, or git repositories under `~`; a name taken by another folder gets `-2`). `Ctrl+Shift+X` closes the current pane, after a prompt when an agent (`claude`) runs in it. `Ctrl+Shift+K` / `prefix X` opens the Kill session screen (save, then kill). `prefix Q` opens the Save & exit screen. Without `aif-sidebar`, these keys fall back to a `y/n` prompt. Right click in the sidebar opens a menu for the current session (rename, new, kill, hide sidebar); elsewhere it still pastes.
  - Agent bell: Claude Code `preferredNotifChannel: "terminal_bell"` (`.claude/settings.json`). An `alert-bell` hook forwards the bell of a background session to attached clients, so the Windows Terminal taskbar flashes (`bellStyle: "taskbar"`).
  - tmux-resurrect + tmux-continuum save the layout every 15 min and restore it at server start. Processes are not kept. The sidebar is kept out of the save file and opens again after a restore. Exception to the 12-month release rule (last push 2024-08): no maintained alternative restores panes and folders.
  - A session created without a name is renamed after its folder (`config/tmux-name-session.sh`). The window keeps its name while the sidebar has the focus, and the sidebar pane has no border title.
    `tests/tmux-name-session.bats` replays a tmux-resurrect restore on a dedicated server (`tmux -L aif-test`) and checks that no session ends up with a `-2` suffix. Run: `npx --yes bats@1.13.0 tests/`.
  - Mouse selection copies through OSC 52, so accents survive (`clip.exe` breaks them). tmux shows "Copied to clipboard" for 1.5 s.
  - `install.sh` links `~/.tmux.conf` and `~/.local/bin/tma`, and clones TPM. It prints the warnings again at the end of its run.
  - Two platforms in one config: WSL with Windows Terminal (tmux 3.2a+) and native Ubuntu 26.04 with Ghostty (tmux 3.6a). `bin/aif-platform` (`name`, `copy`, `notify`, `open`; `AIF_PLATFORM` forces the platform) holds every platform difference. `config/tmux.conf` loads `config/tmux-platform-wsl.conf` (Windows Terminal user-keys) or `config/tmux-platform-linux.conf` (Wayland clipboard through `copy-command`, Ghostty terminal features, CSI u keys from tmux 3.5).
  - The `Ctrl+Shift` actions are tmux command aliases (`aif-split-right`, `aif-split-below`, `aif-kill-pane`, `aif-new-session`, `aif-toggle-sidebar`), also bound to `prefix O/E/N/B`. `prefix X` runs `aif-kill-session`. New: `prefix Q` saves every session and quits tmux, `prefix Tab` switches to the last session, `prefix /` lists the tmux keys.
  - `config/ghostty/config`: Ghostty sends `Ctrl+Shift+O/E/N/X/B` to tmux as CSI u keys. On native Linux, `install.sh` links it, installs JetBrainsMono Nerd Font v3.5.1 and checks `wl-copy`, `notify-send`, `jq` and `fzf`. On WSL, it checks `jq` and `fzf` and prints the BurntToast install line.
  - Agent state: Claude Code hooks call `bin/aif-agent-hook`, which writes `$XDG_RUNTIME_DIR/aif/agents/<pane>.json` (`running`, `check`, `done`, `error`, task, question, options, subagents). It does nothing outside tmux, always exits 0 and takes about 40 ms. It notifies through `aif-platform notify` on entry into `check` (and `done` with `AIF_NOTIFY_DONE=1`) when the pane is not visible. `bin/aif-statusline` records model and context, then runs the previous `statusLine` command: `install.sh` chains it instead of replacing it. The hooks are in `.claude/settings.json.tpl`, merged by `install.sh`.
  - `aif-agents list --json`: every agent with its tmux session, final state (`stale` after `AIF_STALE_AFTER` s, `unknown` for a `claude` process without a state file, `error` when the process is gone), `jump` number 1–9 and git stats (cached 5 s). Tests: `tests/agent-hook.bats` replays hook events from `tests/fixtures/hooks/`; `tests/aif-agents.bats` runs on a dedicated tmux server.
  - Answer keys checked in a real Claude Code 2.1.318 session: permission No is `Escape` (option 3 can switch to auto mode); a free reply to a permission is `Escape`, then the text as a prompt. The permission question shows the tool and its argument (`Bash: touch /tmp/x`), and the `permission_prompt` notification that follows `AskUserQuestion` no longer replaces the question.
  - Notifications: the agent hook finds `aif-platform` in `~/.local/bin` when the Claude Code `PATH` lacks it. `tests/aif-platform.bats` covers detection, copy with accents (Wayland, OSC 52 in tmux) and notifications (Linux `Open <session>` button, WSL BurntToast toast, tmux fallback) with stubs. A Rust test checks that the sidebar renders 10 agents in under 10 ms.
  - Help view (`aif-sidebar help`, popup): the keys in four columns and the glyph legend. The `?` box, `? help` in the sidebar footer, the `?` key and `prefix ?` open it; without `aif-sidebar`, `prefix ?` shows tmux's key list (`list-keys -N`), as `prefix /` does.
  - Status line: agent counters `◉ ⠹ ✓ ◌ ✕` (zeros hidden) and git branch from `aif-agents status <dir>`, then the time. tmux colors follow the palette of the spec (background `#0E0F13`, accent `#BB9AF7`).
  - `aif-agents diff <pane> --json`: files changed against HEAD in the agent folder (`file`, `add`, `del`) and the first hunk. The hook also records `prompt_at`, the time of the last prompt.
  - `aif-sidebar` (Rust + ratatui, `sidebar/`), the agents sidebar of ADR 0001, look and feel inspired by claude-squad, ai-dotfiles version top right. AGENTS tab: agents grouped by priority, filter, sort, answer buttons that send the choice to the agent pane, free-text reply, jump `1`–`9`, git and context per agent, subagent tree. Peek popup: agent output and diff against HEAD. `install.sh` builds it with cargo (Rust 1.85+) and links `~/.local/bin/aif-sidebar`. Building blocks: ratatui 0.30, serde_json, textwrap, anyhow; crossterm 0.29 through ratatui (release 2025-04-05: exception to the 12-month rule, it is ratatui's default backend). Tests: Rust unit and render tests (`cargo test`), `tests/sidebar.bats` end to end on a dedicated tmux server.
  - `aif-sidebar` SESSIONS tab: tree session → agents → subagents with the count of agents per state; switch, rename. ACTIONS tab: target session, then new, rename, last session, kill, split, zoom, save now (with the time of the last save), save & exit, exit (detach), restore, hide sidebar. Confirmation screens New session, Kill session, Save & exit and Rename dim the working pane. Tests: `tests/tmux-sidebar.bats` (one sidebar per window, lock, toggle, keys) and `tests/sidebar-sessions.bats` (screens end to end).
  - Tests: `tests/tmux-config.bats` loads the config on both platforms with the local tmux. `tests/container.sh [image] [wsl|linux]` runs `install.sh` twice in a clean container (both runs exit 0, the second changes no file in `$HOME`), then the bats tests.

### Changed
- `AGENTS.md` `## Development`: skill placement rule (global skill → `skills/`, or `private/skills/` when it holds personal data; project-only skill → that project's repo). `.vibe/AGENTS.md` and `.cursor/rules/agents.mdc` rebuilt.

## [0.15.2] - 2026-10-27

### Changed
- `AGENTS.md`: the `## Builder` package-first rule now covers every code change (order: repo code > established package > stdlib > hand-written code), defines "established", and asks the owner before a little-known package, git repository or binary; Occam/YAGNI now set scope only; ponytail's dependency step (4) is overridden; new `## Python` section (`uv`, `pydantic`, `pandera`, `pydantic-settings`, pandas/polars). `.vibe/AGENTS.md` and `.cursor/rules/agents.mdc` rebuilt.
- `AGENTS.md` `## Builder`: a spec or plan names its building blocks (package chosen, hand-written alternative rejected; see `spec-template.md` in the vault); its Tech Stack is not a whitelist. This replaces the separate "name the package" bullet.
- `reviewer` agent: check 5 flags hand-written code for a solved problem (crypto, signing, parsing, Unicode, retries, date maths, a hand-written HTTP client) and names the established package, marked unverified.
- `capture` 1.2.1: the vault rules (`^o`) moved from `pitfalls.md` to the pattern note `vault-patterns.md`, so the letter list in step 4 names `o` under pattern notes.

## [0.15.1] - 2026-10-26

### Added
- `marketing-ops` project registered in `config/brain-projects.tsv`.

### Changed
- `AGENTS.md`: new `## Builder` section — do not rebuild what an established, actively maintained open-source project already does; search first, use it, write only the glue, and record the candidates in the design note. Applies to code and to the homelab. Soul gains the line: one human cannot validate millions of lines, so new projects start from proven building blocks.

### Fixed
- `harness-metrics.py` counts a slash command the user types (`/capture`, `/brain-search`) as a skill. Such a command is a `<command-name>` user message, not a `Skill` tool call, so it was missed: `/capture` gave `skills={}` and `captured=false`. Built-ins (`/clear`, `/compact`) stay out: a command counts only when the session's skill listing names it.
- `harness-metrics.py` `user_turns` counts human messages only. An injected skill body (`isMeta`) and a background-task notification (`origin.kind: task-notification`) are user records, but no longer turns: a one-prompt session that loaded one skill gave `user_turns: 2`.
- `brain-sync` `sync.sh end` runs `qmd update` and `qmd embed` detached, logging to `~/.claude/logs/brain-sync.log`. Claude Code cancels the SessionEnd hook about 20 s after exit ("Hook cancelled"), which killed `qmd update` after the push, so `qmd embed` never ran at session end.

## [0.15.0] - 2026-10-26

### Added
- `scripts/harness-metrics.py` (stdlib): `session` turns one Claude Code transcript (and its `subagents/*.jsonl`) into one record of names, counts, duration, cost, hook-guard names and harness edits, never conversation text; `append` writes or replaces that record in `<vault>/meta/harness-sessions/<YYYY-MM>-<host>.jsonl` (temp file + rename). `rules_added` counts rule definitions only (an id ending its line), never references or retirement lines. A truncated line gives `metrics_status: partial`. Tests use a stripped real transcript in `.claude/hooks/tests/fixtures/harness-metrics/`.
- `harness-metrics.py history --vault PATH [--projects DIR] [--skill-log FILE]` prints one JSON aggregate over every main transcript (subagent transcripts excluded), the skill-usage log and the vault, for a one-off capitalisation report. Every number is `{value, label, source}` with label `mesuré`, `déduit` or `incomplet`. The capture rate comes from transcripts, never from skill-log lines. Rules added and removed come from `git log -p` on `pitfalls.md` and the pattern notes. They count rule definitions only (an id ending its line), never references or `^v2→^v1` retirement lines. A rule moved across commits counts as removed then added. Labels fall to `incomplet` when a transcript is partial or unreadable, when the skill log is missing, and always for `capture_rate` (a log written through Bash is unseen). Sensors count drafts in `inbox/sensors/` and `command` lines in the repo hook configs.
- `brain-session-end.sh` appends one metrics line per session (`harness-metrics.py append`) to the vault before the sync, so the sync commits it. Metrics errors go to `~/.claude/logs/harness-metrics.log` (10 s cap) and never block the sync. Subagent transcripts and a missing `transcript_path` are skipped. `brain-session-start.sh` exports `CLAUDE_SESSION_ID` into every Bash call of the session.
- `s3-manager` project type (`s3.env.example` marker, scopes `core`, `docs`, `config`, `ci`): `git-commit` scope registry entry and `config/brain-projects.tsv` line for `cie-s3-garage-mngt`.

### Changed
- `brain-audit:promote` 2.2.0: new step `1c` runs `harness-metrics.py changes --vault PATH [--days 7]`, a JSON list of `**Harness changes:**` rows at least 7 days old with no verdict. For each row it reads the `check:` number for 14 days before and after (guard refusals and skill calls from `meta/harness-sessions/*.jsonl`, rule hits from the `**Pitfall hit:**` lines via `count-pitfall-hits.py`), then proposes a verdict (`helped`, `hurt`, `no observed effect`, `confounded`, `inconclusive`) with its numbers and confounders. Under 5 sessions on either side is `inconclusive`. It appends ` · verdict: <word> (<numbers>, <date>)` to the row only after the user approves. A row that does not match `<component> · <change> · expected: <effect> · check: <metric or command>` comes back as `{log, line, malformed: true}` at any age, so it cannot skip a verdict silently. `<change>` and the other fields may hold ` · `. Blank lines inside the row block do not end it. The report gains a `Harness changes: pending N · verdicts written N · malformed N` line.
- `capture` `check_log.py` prints `FAIL harness row: <topic>: line <n>` for a `- ` row under `**Harness changes:**` that does not match the row format.
- `capture` 1.2.0: the session log takes two optional labels after `**Follow-ups:**`. `**Harness changes:**` holds one row per harness change (`<component> · <change> · expected: <effect> · check: <metric or command>`), with the verdict left empty for `/brain-audit`. `**Metrics:**` holds the `harness-metrics.py session --compact` line when `CLAUDE_SESSION_ID` is set. `check_log.py` accepts both labels in that order. Step 4 requires an observed contrast before a lesson: a single success, or one that followed several changes at once, stays in the log (verdict Drop).
- `veille-technique` 0.2.0: the artifact opens with a link to each studied source, then two new sections before the verdict table. **TL;DR** holds 5 to 7 bullets with every important finding. **Description** says what was studied in ≤ 150 words. Titles become `Veille technique <sujet> <YYYY-MM-DD>` and `Audit technique <sujet> <YYYY-MM-DD>`. A table sets `<sujet>`: the object's own name, a theme, the target slug, or slug plus layer.
- `.claude/settings.json` takes the template's `local-ci-merge-guard.py` PreToolUse hook and its `deny` for `git push --no-verify` and `git -c core.hooksPath`. The `env` block moves to the top. Local choices: `model: opus` (template: `opus[1m]`) and `kpi-dashboard@pratique-ia` enabled. `.gitignore` adds `.claude/remote-settings.json.synced-at`.

## [0.14.0] - 2026-10-19

### Added
- `benchmark-checklist` skill, vendored verbatim from `cursor/plugins` (`pstack`, MIT) at a pinned SHA in `skills/benchmark-checklist/.pstack_version`. User-invoked only. Not in `config/vendored-skills.json`: the upstream repo moves daily.
- `veille-technique` 0.1.0: router plus two sub-skills, `veille` (external sources vs a target project) and `audit` (the target's own skills, hooks and rules, scored). The router holds the shared steps, with three pauses (cadrage, artifact review, plan): step 0 asks the mode, the target project and the question; baseline read; analysis (one Sonnet subagent per source, or per 10 audited components); a per-component verdict artifact in French for review; one ledger row per component in `resources/knowledge/veille-technique.md`; an optional integration plan with `superpowers:writing-plans` in the vault. An `audit` scoped to one layer can run first and serve as the exact baseline of a `veille`. Sub-skills resolve as `veille-technique:<name>` in Claude Code; Cursor and Vibe read `skills/<name>/SKILL.md` directly. Artifact titles are `Veille <sujet> <YYYY-MM-DD>`, so two runs on the same day do not collide. To quote raw text, `veille` uses `gh api` for GitHub and the keyless `npx -y firecrawl-cli@1.26.10 scrape` for other public pages, with a `WebFetch` paraphrase as the labelled fallback.
- `why` skill 0.1.0: for a file range or function and a planned change, reads `git log -L`, `git blame -w -C` and merged PRs (`gh pr list --search <sha>`), plus the vault via `brain-search` when `BRAIN_PATH` is set. Outputs `Préserver` / `Changer` / `Éviter` / `Risque`, at most 15 bullets, each ending with its evidence or `inférence`. Idea from pstack `why` (MIT); text written from scratch.
- `laptop-management` project: `git-commit` scope registry entry and `config/brain-projects.tsv` line.

### Changed
- `brain-audit:promote` 2.1.0: new step `1b` lists `fix` and `Revert` commits of each repo in `config/brain-projects.tsv` and groups them into mistake classes. A class seen twice becomes a candidate. A class whose SHA is already in an `inbox/sensors/` draft is skipped. Every draft from 2.1.0 has a `**Proof:**` line. A repo class proves with "fails on a past SHA, passes on HEAD". A pitfall id proves with "the draft run on its match/not_match examples". A not mechanizable draft writes `none`. A class without proof goes to `Candidates without proof`. Drafts written before 2.1.0 stay valid.
- `reviewer` agent: adds a maintainability lens with four checks (file crossing 1000 lines, new branch or flag an abstraction could absorb, duplicated helper, avoidable complexity). It must not call a change sound only because it works, and proposes deletions or reuse, not restructures.
- `docker/ci-runner.manifest` follows runner image `ubuntu24/20261012.334`. The seven copied tool versions are unchanged; parity re-run.
- Vendored skills re-synced (upstream diff applied on top of local patches; pins bumped):
  - `graphify` `0.9.90` → `0.9.91`: no skill-file change upstream (Python, tests, translations only). The central MCP server template now runs `graphifyy[mcp]==0.9.91`.
  - `marketingskills` `v2.11.29` → `v2.11.37`: `product-marketing` builds brand voice from evidence (new `references/brand-voice.md`), adds an optional paid-ads section and a learnings ledger; `copywriting` diagnoses before drafting, reads the ledger, supports point edits, and `references/ai-tells.md` gains build-a-writer and second-generation tells. Upstream `evals/` still dropped. The Introw link now points at `v2.11.37`.
  - `ponytail` `v5.2.0` → `v5.3.1`: `argument-hint` adds `off`. The other upstream changes are in the band mod, which is not vendored.

### Fixed
- `test_ci_runner_manifest.py` and `test_ci_runner_drift.py` pin `ubuntu24/20261012.334`, the tag the manifest already follows. Before, both failed and blocked the `git-promotion` gate.
- `git-commit` scope registry: `ai-dotfiles` no longer detects on `.claude/skills`. Any repo with a project skill matched it and lost its own scopes.
- `.cursor/mcp.json`: the `qmd` server reads the live `vault-qmd/index.sqlite` (from `QMD_INDEX_PATH`) instead of the stale `brain.db`.
- `install.sh` strips the quotes around `BRAIN_PATH` from `config/brain.env` before it links the vault stack rules. Before, a quoted path failed the directory test and the rules were never linked into `.claude/rules/`.

## [0.13.0] - 2026-10-15

### Added
- `capture` 1.1.0: `scripts/check_log.py` checks the session log. It checks the filename, the required sections (Changes, Follow-ups) and their order, extra sections, folder links and, with `--vault`, broken wikilinks. Step 2 runs it until it prints `OK`.
- `python-tests` skill 0.1.0: test-first playbook (red, green, full suite, lint, mutation check, CHANGELOG) with a 7-check Definition of done.
  - `scripts/mutate.py` mutates one source file in place and reports, per test, how many mutants it kills. Exit 1 names each test that kills none.
  - It mutates comparisons, arithmetic, boolean operators, conditions, returns, constants, strings and regex quantifiers.
  - It restores the file in `finally` and refuses to start if a `.mutate-orig` backup is left over.

### Changed
- `LocalBrain.md` moved from `.claude/` to the repo root, next to `AGENTS.md`: it serves all three tools. `brain-load` 1.0.1 points to the new path.
- AGENTS.md: chat brevity does not apply to docs or comments. Read only files related to the task. State the model only when delegating. Gitignore and reset changes go in one commit. Vault paths stay in `LocalBrain.md`. Docs heading is `ASD-STE100 inspired`.
- AGENTS.md tells agents to run `/python-tests` explicitly for Python fixes: its auto-trigger missed 1 run in 4.
- `implement-with-cursor-agent` 0.1.2: the gate runs `mutate.py` on new Python tests. A test that kills no mutant is a medium finding.
- `develop` is the integration branch. `.git-promotion.json` stages are `develop` then `main`, and CI runs on both. Feature PRs merge into `develop`; `/git-promotion` fast-forwards `main`.
- `reviewer` and `lookup` agents are now really read-only: `tools: Read, Grep, Glob` (no `Bash`). A prompt that says "read-only" did not stop `Bash` from writing files.
  - `reviewer` reads a diff file or the files it is given. It asks for a diff it was not given.
  - `implement-with-cursor-agent` (0.1.1) writes the diff to `$run/diff-<round>.patch` and passes that path to `reviewer`.

## [0.12.1] - 2026-10-14

### Changed
- Vendored skills re-synced to upstream (3-way merge: local copy, old pin, new tag; no conflicts; local patches kept):
  - `asd-ste100` `32511c6992ec` → `3944283c183e`: `scripts/ste-lint.py` only.
  - `graphify` `0.9.79` → `0.9.90`: `SKILL.md`, `reference/query.md`, `reference/update.md`. The central MCP server template now runs `graphifyy[mcp]==0.9.90`. Local patches kept: `GRAPHIFY_PROJECT` fallback, agent-MCP auto-wiring, `reference/` paths.
  - `marketingskills` `v2.11.18` → `v2.11.29`: `copywriting`, `directory-submissions`, `launch`. New `launch/references/shipped-changes.md` (changelog and announcements from merged PRs). The Introw link now points at `v2.11.29`.
  - `ponytail` `v4.13.0` → `v5.2.0` (major): rules rewritten and about half as long. The agent maps what a change must reach before it writes, and each reply ends with what it skipped and any risk. Skill name unchanged. The v5 session-start codebase map is an upstream hook and is not vendored.
  - Plugin versions bumped: `asd-ste100` 0.5.0, `graphify` 1.1.0, `marketingpowers` 1.1.0, `ponytail` 5.2.0.

## [0.12.0] - 2026-10-14

### Added
- `search-console` skill: read-only Google Search Console access through `scripts/gsc.py` (Python stdlib, no install).
  - Commands: `auth`, `sites`, `query` (TSV: dimensions, clicks, impressions, ctr, position), `inspect` (URL inspection), `sitemaps`.
  - It uses the user's own OAuth "Desktop app" client in `~/.config/gsc/credentials.json` and the `webmasters.readonly` scope.
  - `auth` catches the redirect on `127.0.0.1:8765`. On WSL, `auth --url '<redirect URL>'` is the fallback.
  - Exit 3 means setup or re-auth is needed. A Testing-mode consent screen revokes the token after 7 days.
  - API calls retry twice on HTTP 5xx. Validated live on 3 properties: `sites`, `query`, `sitemaps` and `inspect`. Google returns HTTP 500 on every call for some URLs.
- Private skills: `scripts/install.sh` links `private/skills/<name>` (a private git repo cloned into the gitignored `private/`) into `.claude/skills/`, `.vibe/skills/` and `.cursor/skills/`.
  - Each tool's `skills/` gets an untracked, self-ignoring `.gitignore` that lists the private links. It also overrides `.cursor/.gitignore`'s `!skills/**`, which `.git/info/exclude` cannot.
  - A private name that clashes with a public `skills/<name>` is skipped with a warning.
- `git-commit`: a repo with a root `.ai-dotfiles-private` marker (the private skills repo) uses the `ai-dotfiles` scopes.

### Removed
- `medium-writer` skill moved out of this repo into the owner's private skills repo.

## [0.11.0] - 2026-10-13

### Added
- `implement-with-cursor-agent` skill (experimental, evaluated on one plan: same quality as Claude alone, about 2× the wall time, about 1× the Claude cost): Claude dispatches one headless Cursor agent per task of a validated vault plan.
  - Each agent runs in a Docker container (`local-ci-runner:24.04`) that mounts only its run directory. The directory holds 2 clones: the project and the vault.
  - The container has no GitHub credentials. The agent commits locally: code in the project clone, and an implementation note (choices, gaps, deviations, verification) in the vault clone.
  - Claude gates the work and runs a blind Opus review first. It sends findings back (at most 2 rounds).
  - After approval, Claude pushes and opens the project PR and the vault PR. It squash-merges the project PR into the integration branch only (`develop`, or the first stage in `.git-promotion.json`). It never merges or promotes onto `main`. The vault note still lands on the brain default branch.
  - Tasks that share a file, `CHANGELOG.md` included, run in sequence.
  - `scripts/run-cursor.sh` reads the Cursor API key from `CURSOR_API_KEY` or `~/.config/cursor-agent/api-key` (mode 600) and passes it by name only. It pins `gpt-5.3-codex` and keeps brain hooks off.
  - It stops with exit 4 when the key is missing. It stops with exit 75 on a usage limit, without falling back to another model, and with exit 124 on a hang.
  - Cursor's own `--sandbox` confined nothing in headless mode. The same canary test passed through the container.
  - The Cursor CLI also runs Claude Code hooks (`~/.claude/settings.json`, the project's `.claude/settings*.json`, Claude plugins). The container hides the host's hooks. The task repo's own hooks still run, as SKILL.md documents.
  - `run-cursor.sh` makes `$run/home/.cursor/plugins` empty and read-only. The Cursor account's marketplace plugins (`superpowers`, `notion-workspace`) then fail to install in the container. The user's own Cursor keeps them.
  - `test_cursor_dispatch.py` tests this mechanism only, not the code that Cursor writes.
  - Review rules taken from the evaluation:
    - a new test that passes on base needs a mutation that makes it fail;
    - "Deviations: none" and each "fixed" are claims that the review checks against the diff;
    - the brief forbids external API shapes that the plan's facts do not state, and behaviour the task does not ask for.
  - A lean review mode (SKILL.md 3d) keeps the orchestrator small when the skill is used to spare the Claude usage window.
- Hook test sensor `test_skill_frontmatter.py` checks that each tracked skill `SKILL.md` starts with frontmatter, matches `name` to its directory, and has non-empty `description`.
- `bin/local-ci`: runs a repo's listed GitHub workflows locally with `act` v0.2.89 in `local-ci-runner:24.04`, on a clean clone of one commit. Spec: vault `2026-10-07-local-ci-replication-design` (rev 5).
  - `local-ci install --workflows ci.yml` adds a `pre-push` hook. A push to a deploy branch (`main`, `preprod`) runs the `full` tier. Other branches run the `fast` tier, which is partial and never a merge gate.
  - A push run keeps a local record only (`~/.cache/local-ci/<owner>__<repo>/results.jsonl`). GitHub returns 422 for a status on a commit it does not have.
  - `local-ci run --event pull_request --pr N` tests the merge commit. It posts `local-ci/pull_request`: `pending`, then always `success` or `failure`.
  - A `pull_request` run that already passed re-posts its `success` status. A failed final status post exits non-zero.
  - Skip counts above the recorded baseline fail the run. The run reads skip counts from pytest summaries with or without `=` padding (`pytest -q`).
  - A fast-tier `fast-jobs` list that matches no job fails.
- `docker/ci-runner.Dockerfile` and `docker/ci-runner.manifest`: a slim runner image (Node, Git, Git LFS, GitHub CLI, jq, Python 3.12.3 and ShellCheck 0.9.0 at the versions of `actions/runner-images` `ubuntu24/20261004.327`). `scripts/build-ci-runner.sh` checks every version. `scripts/install-act.sh` installs `act` after a checksum check.
- `local-ci-runner` keeps its apt lists, as GitHub's image does: a workflow step `sudo apt-get install <pkg>` without `apt-get update` works.
  - The image builds git with `NO_RUST=1` and installs gh from its release tarball, because git comes from source. The gh `.deb` depends on the apt `git`, and a forced install made every later `apt-get install` fail.
- `.claude/hooks/local-ci-merge-guard.py`: denies a Claude `gh pr merge` unless the PR head has a fresh `local-ci/pull_request` success. Fresh means same base tip, same image and the `gh` user as creator. It is off until `git config local-ci.guard true`. It guards only merges run by Claude Code.
  - The guard denies a `gh pr merge` it cannot parse (subshell, `bash -c`, `sudo`, `$(...)`, unbalanced quotes).
  - It denies a `cd` or `pushd` before the merge, `-R`, `--repo` or `GH_REPO` for another repo, and any error.
- Template `permissions.deny`: `git push --no-verify` for Claude.
- `scripts/check-ci-runner-drift.sh`: SessionStart prints one warning when the runner manifest differs from the latest `ubuntu24` release. It caches for 7 days and never edits the manifest.

### Fixed
- `local-ci-merge-guard.py` no longer denies a command that is made only of data commands, when the merge appears only as text in it.
  - Data commands are on fixed allowlists: `grep`, `echo`, `printf`, `cat`, `head`, `tail`, `wc`, `jq`, `ls`, `cd`, `gh pr|issue view|create|edit|comment|...` and `git commit|log|show|diff|status`.
  - A heredoc is data only in 2 shapes: `cat > file <<'EOF'`, and `"$(cat <<'EOF'` ... `)"`. Both need a quoted delimiter.
  - A line that both writes a file and runs `git` or `gh` is never data, because the write could plant a hook or a config entry.
  - Any other command keeps the old fail-closed text check, unchanged.
  - Replay of 150 real commands that mention a merge: 6 of 16 false denials removed. Every command with a real merge call is still checked.
  - 3 rounds of blind adversarial review: the first 2 found bypasses, which are now deny tests.
- `bin/local-ci`: the clean clone no longer borrows the host repo's objects (`--shared`). Inside the job container the host `.git` is absent, so every `git` step failed.
- `bin/local-ci`: an interrupt (SIGINT, SIGTERM, SIGHUP) now removes every `act-*` container and network before exit.
- `bin/local-ci`: a second signal during cleanup is ignored, so the `failure` status is always posted. `uv run` forwards SIGINT, so Ctrl-C and `timeout -s INT` send two.
- `bin/local-ci`: a `pull_request` run checks out submodules after the merge, so it tests the merge commit's submodule commits.
- `bin/local-ci`: the "already passed" record now also matches the ref, the `workflows` list and, for the fast tier, `fast-jobs`.
  - A push run needs `--ref refs/heads/<branch>`. A `pull_request` run uses `refs/pull/<N>/merge`.
- `bin/local-ci`: the skip baseline key is `<workflow>/<job>@<ref>` (`@pull_request` for PR runs). A plain `<workflow>/<job>` key is the fallback.
- `bin/local-ci`: it ignores `GIT_DIR` and related variables, so `git --git-dir=… push` cannot move the source repo's HEAD.
- `bin/local-ci`: a run with no job left after filtering fails with "no job to run".
- Merge guard: in every directory, it denies a merge with `-R`/`GH_REPO` for another repo or a `cd` before it.
- Merge guard: in every directory, it denies a merge through `gh api` (`pulls/<N>/merge` or the GraphQL merge mutation).
- Merge guard: a crash on bad input denies when the input looks like a merge. A status response without `total_count` denies.
- `scripts/check-ci-runner-drift.sh`: the `gh` call stops after 5 s, so SessionStart cannot hang.
- Merge guard: it reads the status creator from `commits/<sha>/statuses` (entry with the same `id`). The combined status has no `creator`, so every success was denied.
- `scripts/install-act.sh`: it creates `~/.local/bin` when it is missing.
- Template `permissions.deny`: `git -C <dir> push --no-verify` and `git -c core.hooksPath` for Claude.
- `bin/local-ci`: it passes `-s GITHUB_TOKEN=` to `act`. Without it, act v0.2.89 runs `gh auth token` and gives the user's token to the job as `secrets.GITHUB_TOKEN` and `github.token`. Public actions still download without a token.
- `docker/ci-runner.Dockerfile`: `/opt/hostedtoolcache` is owned by `runner` and `AGENT_TOOLSDIRECTORY` points to it, as on GitHub. Before, `actions/setup-node` failed with `EACCES`. `scripts/build-ci-runner.sh` checks that the directory is writable.
- `bin/local-ci`: the log directory name contains the ref (`<sha>-refs_heads_<branch>-<event>-<tier>`), so runs of one commit on two refs keep separate logs.
- `bin/local-ci`: it sets `UV_LINK_MODE=copy` in the job, which removes the uv hardlink warning.
- `bin/local-ci`: a baseline recorded on a feature branch also covers new feature branches (`@branch` key). Deploy branches and PR runs keep their own keys.
- Merge guard: in every directory, it denies a PR URL for another repo, `env -C`/`--chdir` before the merge, and a `gh api` merge through a variable (`pulls/$N/merge`).
- Merge guard: in every directory, it denies bundled or abbreviated `env` options (`-iC`, `--chd`), a PR selector or repo built by the shell (`$URL`, `$(...)`), and quoted `gh api` merge paths.

### Changed
- `precompact-checkpoint.sh` writes a resume note, not a breadcrumb. It now adds:
  - the last 8 commits and the unpushed count;
  - the files edited through Edit or Write;
  - the background agents still running;
  - a recent tool error and the AskUserQuestion answers;
  - the last 5 requests, each after the assistant text it answers;
  - the last assistant message.
  It masks GitHub and `sk-` tokens and skips the compaction summary.
- README: documents the exact hook test command (`uvx -q pytest -q -p no:cacheprovider .claude/hooks/tests`) and states the repo does not install `pytest`, `uvx` fetches it, and CI does not run these tests.

## [0.10.1] - 2026-10-08

### Fixed
- Central `graphify` MCP server runs `uvx --from "graphifyy[mcp]==0.9.79"` instead of `uv run --project <project>`.
  - Before, it failed to connect in every project without `graphifyy` in its own uv environment.
  - Now it starts in any project. Without `graphify-out/graph.json` it starts but has no graph.
  - Bump the pin together with `skills/graphify/.graphify_version`.

## [0.10.0] - 2026-10-08

### Added
- git-commit: `compose` project type (detected by `docker-compose.yml` / `compose.yml`), scopes `core`, `alerts`, `dashboards`, `config`, `tests`, `docs`, `ci`.

## [0.9.1] - 2026-10-07

### Fixed
- `install.sh` exits with code 2 on an unknown argument and in a linked git worktree, before it changes anything. Before, an older copy in a worktree ignored `--dry-run-settings`, ran a full install and linked `~/.claude`, `~/.cursor` and `~/.vibe/AGENTS.md` into the worktree. The links broke when the worktree was removed. Tests: `.claude/hooks/tests/test_install_guard.py`.

### Changed
- Statusline runs a pinned `ccstatusline@2.2.30` from `~/.local/bin` instead of `npx -y ccstatusline@latest`.
  - `npx` resolved the package on every repaint: about 1 s. The pinned binary takes about 0.35 s.
  - `install.sh` installs it with `npm i -g --prefix ~/.local`. No sudo is necessary.
  - `statusLine.refreshInterval` is `10`, so the reset timers update while the session is idle.
- `.claude/ccstatusline-settings.json`:
  - Line 1 adds the `git-branch` and `git-changes` widgets.
  - Line 2 drops `tok used`, which overlapped with the context bar.
  - Line 3 fixes the missing space in `3.0%resets`. Both timers now read `resets`.
  - Line 1 adds a harness check: `.claude/statusline-health.sh` (custom-command widget). It shows a green `✓ harness`, or a red `✗ N hooks missing` / `✗ vault ↑N`. It checks that each hook script in `settings.json` is executable, and counts unpushed vault commits.
  - Line 2 adds `effort` (thinking effort), `cache` (prompt cache hit rate for the last turn) and `compacted` (compaction count).
  - Line 4 adds `.claude/statusline-counts.sh`. It shows `skills used N/M` (Skill calls / skills loaded), the last skill, `mcp N` (MCP servers loaded) and a red `✗ <server> failed`.
    - It reads the session transcript. `skill_listing` and `deferred_tools_delta` are undocumented Claude Code records (checked on 2.1.293), so a Claude Code update can break it.
    - A skill run through a typed slash command is not counted, only Skill tool calls.
  - `customCommandCacheTtlSeconds` is `10`: ccstatusline adds about 0.15 s per custom command, and the cache keeps a repaint at about 0.35 s.
- `graphify` skill synced from `v0.9.49` to upstream `v0.9.79` (Graphify-Labs/graphify).
  - `.graphify_root` is written without shell interpolation, and `--watch` reads it instead of the raw `INPUT_PATH` (shell-injection fix).
  - Fully cached reruns still run the Step B3 merge (fixes the missing `.graphify_semantic.json` crash) and clear stale chunk files.
  - `--update` loads the old graph with `graphify.paths.load_node_link_graph`, which keeps edge direction.
  - The ai-dotfiles additions (`GRAPHIFY_PROJECT` local-clone fallback, Step 8.5 agent-MCP auto-wiring, `reference/` dir name) are re-applied. `.graphify_version` tracks `0.9.79`.
- `settings.json.tpl` sets `env.GRAPHIFY_NO_AUTO_REFRESH` to `1`. Since `0.9.72`, any `graphify` CLI run copies the upstream `SKILL.md` over an older installed skill, which would erase the ai-dotfiles additions. The variable applies to Claude Code only, not to Cursor or Vibe.
- `ponytail` pin bumped to `v4.13.0`. The vendored `SKILL.md` is unchanged upstream since `v4.9.0`. `.claude-plugin/plugin.json` follows the pin.
- `marketingskills` pin bumped to `v2.11.18` (six vendored skills).
  - `copywriting` adds a "No AI Tells" rule set (`references/ai-tells.md`).
  - `competitors` adds evidence discipline and a competitive asset audit.
  - `directory-submissions` puts the official MCP Registry first and adds a pre-submission safety gate.
  - `launch` adds `references/site-launch-qa.md`. It mentions `conversion-tracking` and `site-architecture`, which are not vendored.
  - `product-marketing` and `marketing-psychology` are unchanged. The Introw link in `launch/SKILL.md` stays pinned to the release tag.

## [0.9.0] - 2026-10-07

### Added
- `brain-audit:promote`: after `compile`, counts `**Pitfall hit:**` lines per rule id (`skills/brain-audit/scripts/count-pitfall-hits.py`, retired ids mapped) and drafts a sensor in vault `inbox/sensors/` for each rule hit in 2 or more sessions. It never installs anything. The digest lists the drafts.
- Stack rules load by path: `install.sh` runs `scripts/link-pattern-rules.sh`, which symlinks each vault `*-patterns.md` note with `paths:` frontmatter into `.claude/rules/` (gitignored). Claude Code loads a rule when Read, Write or Edit touches a matching file in the working directory. Bash commands do not trigger it.
- Vault: `paths:` added to the docker, python, deployment, observability, infisical, claude-code, shell and git pattern notes. The pitfalls header now says "Stack rules load when a matching file is read or edited".
- `.claude/agents/lookup.md` (Haiku) and `.claude/agents/reviewer.md` (Sonnet): read-only subagents with fixed models. `lookup` answers grep, find and fact questions. `reviewer` reports findings on a diff and never edits.
- `settings.json.tpl` sets `env.CLAUDE_CODE_SUBAGENT_MODEL` to `sonnet`. Delegations without a `model` key, including `general-purpose`, run on Sonnet. `install.sh` merges the key into live settings.
- `.claude/hooks/tests/test_agent_files.py` checks the agent frontmatter and the template `env` key.
- Limit: agent files set the model of a delegation. They do not make the main model delegate.
- Stop-check trust gate. `stop-check.sh` runs `.claude/stop-check` only if the hash of its normalized command is approved for the repo in `~/.claude/stop-check-trust`.
  - Normalized means: no comment or blank lines, no leading or trailing whitespace, no `\r`. A comment or indentation edit keeps the approval.
  - The repo id is the absolute `git rev-parse --git-common-dir`, so worktrees share approvals. Several hashes per repo are valid.
  - An unapproved command never runs and never blocks. The hook shows one `systemMessage` per repo and hash per session (marker `$TMPDIR/stop-check-warned-<session_id>`). The model gets no `reason`.
- `bin/stop-check-trust [path]` approves the command with no prompt and prints the command and hash. `--list` prints the store. `--revoke [path]` removes the approvals of a repo. `install.sh` links it into `~/.local/bin`.
- Template `permissions.deny` blocks `Bash(stop-check-trust *)` and `Bash(*/stop-check-trust *)`, so the agent cannot approve. The user runs `! stop-check-trust`.
- `install.sh` approves this repo's own `.claude/stop-check` once.
- `PreToolUse` (Bash) `hardline-check.py`, first in the list: a tripwire for destructive commands, not a security boundary. Rules are data in `hardline-rules.json`.
  - It reads the command with `shlex`. It drops heredoc bodies, except a body fed to `bash`/`sh`/`zsh`. It skips `VAR=x` and wrappers (`sudo`, `env`, `timeout`, `rtk proxy`, …) and parses `bash -c` one level deep.
  - Tier 1 `deny`: `rm -rf` on `/`, home, `.` or `..`; `mkfs`; `dd of=/dev/*`; a redirect to `/dev/sd*` or `/dev/nvme*`; `find -delete` from `/` or home; a fork bomb. The reason tells the user to check the target and run it with `!`. It never repeats the command, so it cannot be pasted by mistake.
  - Tier 2 `ask`: force push to `main`/`master`, `git clean -x`/`-d` without a path, docker prune and volume removal, `chmod -R 777`, `curl|wget … | sh`. A tier-1 shape with a `$` or backtick target asks too. Unbalanced quotes ask only near `rm`, `dd` or `mkfs`.
  - Known bypasses (variables, other interpreters, scripts in a file, nested `bash -c`, aliases and functions) are listed in the hook header and tested as passing.
- `permissions.ask` in the template: `ansible-playbook`, `kubectl apply|delete`, `docker compose down`, `terraform apply|destroy`.
- Mistral Vibe hooks: `.vibe/user-hooks.toml` runs `hardline-check.py` and `git-commit-check.sh` as strict `pre_tool` (bash) hooks, and `stop-check.sh` as a `post_agent` hook (180 s). `install.sh` links `~/.vibe/hooks.toml` to it.
  - `scripts/vibe-claude-hook.py <hook>` adapts the protocol. A Claude `deny`, Stop `block` or exit 2 becomes a Vibe `deny`. A Claude `ask` becomes a `deny` that tells the model to ask the user.
  - Any other output or exit code is an adapter error (exit 1, details on stderr). The strict hooks then deny the bash call.
  - A `stop-check` deny injects a retry message. Vibe allows 3 retries per hook per turn.
  - Vibe has no session-start hook: the vault sync and load stay manual (`.vibe/bootstrap.md`).
- `scripts/replay-bash-rules.py [--days N]`: replays past Bash calls from `~/.claude/projects` through the hook and the template `ask` list. It prints prompts per rule, session and day, and every prompt with an empty TP/FP label column.

### Changed
- `AGENTS.md`: new "Soul of the Agent" section — reports to the user are extremely concise, facts and sources over inference. Cursor and Vibe copies rebuilt.
- `AGENTS.md` FinOps: keeps the "state the model you are on" rule, points Claude Code to `.claude/agents/` and `CLAUDE_CODE_SUBAGENT_MODEL`, and keeps the Haiku/Sonnet/Opus list for Cursor and Vibe only. `.cursor/rules/agents.mdc` and `.vibe/AGENTS.md` regenerated.
- `install.sh` merges `permissions.deny`, `permissions.ask`, `env` and `hooks` from the template into an existing `settings.json`, not only plugins and marketplaces. The merge is `scripts/merge-settings.py` (stdlib, replaces the `jq` block).
  - It adds missing template entries and keeps local-only entries.
  - It writes atomically and keeps `settings.json.bak` when it changes the file.
  - A semantic conflict stops it before writing, with exit 3 and one `CONFLICT` line per conflict. Conflicts: an `env` value differs; the same hook command has another event, matcher or timeout; live `disableAllHooks: true`.
  - A template `deny`/`ask` rule also in live `allow` is added with a note. It is not a conflict.
- `install.sh --dry-run-settings` prints the planned settings changes and conflicts, then exits. It changes no file.
- SessionStart drift check: plugin or marketplace drift alone still auto-runs `install.sh`. Drift in permissions, `env` or hooks prints `[install-check] template adds: <keys> — run scripts/install.sh` and runs nothing. An auto-run that exits 3 prints its `CONFLICT` lines in the hook output.
- `/capture` step 4 writes a `**Pitfall hit:** [[pitfalls#^<id>]]` line to the session log for each Absorb or Improve verdict.
- Pitfalls budget is enforced at write time: `scripts/check-pitfalls-budget.sh` fails `/capture` and `brain-audit:compile` when `pitfalls.md` exceeds 6,000 B or a rule has no stable id (`^g3`).
- SessionStart: the last-exit log is one `[last exit]` status line plus up to 5 warnings (was the last 30 lines, ~2.2 KB). The full log stays in `~/.claude/logs/brain-sync-end.log.prev`.
- SessionStart: if pitfalls still exceed the room, whole sections are dropped and named in the truncation line (was a byte cut mid-rule).
- Vault: the "Git and GitHub", "Claude Code" and "Shell" pitfalls sections moved to `git-patterns`, `claude-code-patterns` and `shell-patterns`; the Wi-Fi scan rule moved to `deployment-patterns`. Six rules were merged (no fact dropped). Every rule has a stable id. `pitfalls.md` is 5,106 B.

### Fixed
- `git-commit-check.sh`: commit detection now looks only at simple commands that start with `git [-C dir | -c k=v | --no-pager] commit` (split on `&& || ; |` and newlines outside quotes and heredoc bodies). Commit-like text inside heredocs, quoted strings, `echo` or `grep` arguments no longer triggers a block. `-m "$(cat <<'EOF' … EOF)"` still yields the heredoc as the message. The scope is checked on the subject line only. Parse failure still fails open. New regression tests in `test_git_commit_check.py`.
- `config/brain-projects.tsv`: `telegram-to-notion` entry renamed to `notion-pilot` at `/home/lgiron/lab_perso/notion-pilot`. The repo was renamed on 2026-05-28, so `sync-project.sh --all` skipped it and its `.claude/memory` never synced to the vault.

## [0.8.1] - 2026-10-05

### Changed
- `AGENTS.md` Development: prefer the smallest change that works via the `ponytail` skill (YAGNI, reuse, stdlib, installed deps).
- `medium-writer`: every article must end with the fixed Medium support closing (applause / follow / @louis_10840).
- `medium-writer`: keep `## Contents` + Notion `<table_of_contents/>` when present in the article source.
- `medium-writer`: no Markdown/`<table>` data tables in articles (Medium has none); use bullets instead.
- `medium-writer`: each article carries a `**Topics:**` line (≤ 5 Medium tags) under the H1; review checks it, publish moves it into Medium's topics box.
- README aligned with the harness article: vault loading per tool, full Claude Code hook list, SessionStart 9.5 KB budget, `git-commit-check` scope, Stop-check permissions warning, `rsync --update` overwrite caveat, `brain.env` step in quick start.

### Fixed
- Cursor `qmd` MCP: `INDEX_PATH` points at the `brain.db` index.

## [0.8.0] - 2026-10-05

### Added
- Claude Code **sensor hooks**:
  - `Stop` → `stop-check.sh` runs the repo's `.claude/stop-check` command when the git tree has changes, blocks the stop on failure with the output tail, and never blocks twice in a row.
  - `Stop` → `compact-nudge.sh` reminds the user to `/compact` past 250k tokens of context, then every 100k.
  - `PreCompact` → `precompact-checkpoint.sh` writes a breadcrumb to `inbox/daily/checkpoints/<slug>/` before each compaction.
  - Tests are in `.claude/hooks/tests/`. ai-dotfiles dogfoods the Stop check with `shellcheck` on changed scripts (`.claude/stop-check`).
- `AGENTS.md` (repo root) is the single source of shared agent rules. `.claude/CLAUDE.md` imports it and keeps only Claude-specific lines. `scripts/build-agent-rules.sh` generates `.cursor/rules/agents.mdc` and `.vibe/AGENTS.md` (`.vibe/bootstrap.md` + `AGENTS.md`), and CI checks they are current. `install.sh` links `~/.vibe/AGENTS.md`, which Vibe reads as user-level instructions: Vibe now gets the shared rules outside the ai-dotfiles repo.
- `## Docs style (80% ASD-STE100)` block in `AGENTS.md`, and the `asd-ste100` skill vendored from danyuchn/asd-ste100-skill at commit `32511c6992ec`.
- `check-vendored-skill-updates.sh`: an entry with `"branch"` tracks the branch head (commit-SHA pin) for upstreams without releases.

### Changed
- Cursor rules `development-principles`, `docs-hygiene`, `graphify-context` and `specs-location` merged into the generated `agents.mdc`.
- `capture` skill: reads and folds today's pre-compaction checkpoint. Before touching `pitfalls.md` it states a verdict: Absorb into an existing rule (default), Improve, Save or Drop.
- Memory templates: `DESIGN.md` and `API.md` moved to `config/memory-templates/on-demand/` (`init`/`upgrade` no longer create them). Each template header asks for one fact per line, ≤ 20 words, active voice.
- `ponytail` pin bumped to `v4.12.0`. The vendored `SKILL.md` is unchanged upstream since `v4.9.0`.
- `skipDangerousModePermissionPrompt` removed from `settings.json(.tpl)`: `--dangerously-skip-permissions` shows its confirmation screen again.
- `settings.json.tpl` now wires `git-commit-check.sh`. It was only in the tracked `settings.json`, so fresh installs missed it.
- `impeccable`, `taste-skill` and `vercel` plugins disabled globally (`settings.json`, and `settings.json.tpl` so `install.sh` does not re-enable them): they loaded skill listings, and impeccable a PostToolUse/Stop hook, into every session, including Python/infra ones. Enable them per frontend project via `enabledPlugins` in the project's `.claude/settings.json` (README → plugins).

### Fixed
- `git-promotion` tests failed locally when `init.defaultBranch=main` (`git branch -f main` on the checked-out branch): test repos now start on a `scratch` branch. CI passed only because its default branch is `master`.
- `test_git_commit_check.py` used a `dashboard` scope that is not in `scopes.json`; it uses `api` (Python-only) now.

## [0.7.1] - 2026-10-02

### Fixed
- `git-commit-check.sh` validates the scope against the repo the commit targets (`git -C <dir> commit`, or the last `cd <dir>` before `git commit`) instead of the session cwd, and now also checks `git -C <dir> commit`, which it used to skip entirely. Tests in `.claude/hooks/tests/`, added to the git-promotion gate.

## [0.7.0] - 2026-09-29

### Added
- `git-promotion` skill, generalised from prosper's: `scripts/promote.py` moves code onto a stage branch with a semver tag (from `feat`/`fix`/`enh`/breaking commit types) and a GitHub Release, dry run by default. Stages, tag prefix, gate commands and changelog come from a per-repo `.git-promotion.json`: `develop → preprod → main` (alpha tags on preprod), `develop → main`, or `main` alone, where `--pr N` squash-merges the PR, tags the merge commit and uses the CHANGELOG `## [X.Y.Z]` section as release notes. Stdlib-only (prosper's `packaging` dependency is gone); tests under `scripts/tests/`.
- `.git-promotion.json` for ai-dotfiles: single `main` stage, `v` tags, the git-promotion tests as gate, CHANGELOG notes.
- `medium-writer` skill: drafts a Medium article from real repo code into `articles/`, then writes it onto its Notion task page.

### Changed
- `.claude/ccstatusline-settings.json` saved in ccstatusline's v4 format; HyperFrames CLI-installed skills (`hyperframes*`, `media-use`) gitignored under `.claude/skills/` and `.cursor/skills/`.
- Prompt audit of the global config. `.claude/CLAUDE.md` rewritten (946 → 500 words): same rules, stale facts removed (wrong vault path, `.claude/brain/`, an "automatic" brain-route flow no hook runs), the duplicated wikilink/commit/plan-location rules said once, shouting removed. `.claude/LocalBrain.md` rewritten against the real vault layout.
- `capture` skill: reads only this session's log (not every past note), rewrites `CONTEXT.md` in place as a snapshot, keeps `DECISIONS.md` one line per live decision, and records pitfalls **and** lessons as one-line cross-project rules in `pitfalls.md`; project-specific traps go to `CONTEXT.md` → Gotchas. The slug comes from `load.sh --slug-only`.
- `git-commit` skill states its reason (the PreToolUse hook rejects off-list scopes) instead of shouting; the "Hard Rules" block, which repeated Steps 1–3 and referred to a scope table that no longer exists, is gone. Cursor `graphify-context` gives the reason for leaving `graphify-out*` alone instead of "Hard constraints"; `session-implementation-log` drops a warning about the long-removed `index/implementation/` path.
- Stack-specific rules (Docker/Coolify, Python/Postgres/pandas, Ansible/network, Prometheus) live in the `## Rules` list of the vault's `resources/knowledge/patterns/*-patterns.md`, not in `pitfalls.md`, so the injected file stays under its ~6 KB share of the SessionStart budget. `capture`, `brain-audit:compile` and `.claude/CLAUDE.md` route rules accordingly; `LocalBrain.md` drops the removed `todo/`, `kanban/` and `docs/memory/` entries.
- `brain-audit:connect` adds pattern links under a project note's existing `## Links` (the one-pager shape has no `## See also`); `connect` and `insights` fall back to `qmd vsearch` when `qmd query` outlives the Bash timeout on CPU.
- `lessons-learned.md` merged into `pitfalls.md` (a distilled rule list); the old incident logs are frozen under `resources/operational/ai-agents/archive/`. `brain-audit` compile/digest/insights and the Cursor `claude-pitfall` rule follow the same format.

- No journals outside session logs: vault `projects/<slug>.md` notes and repo `.claude/memory/*` are snapshots. Rule stated in `.claude/CLAUDE.md` and the always-on Cursor `specs-location` rule; the vault project template's `## Journal` became a pointer to the session logs; `load.sh` warns at session start when a project note has a journal section or exceeds 600 words, or `CONTEXT.md` exceeds 1,200 words. Claude's SessionStart hook no longer prints `.claude/memory/` (the project CLAUDE.md @-imports it; Cursor/Vibe still get it).

- Vault `projects/<slug>.md` is a one-pager with a fixed shape — one-sentence summary, Idea, Objectives (goal, users, success, non-goals), How it works, Where, Memory, Links — and no current-state or journal section. `ai-dotfiles init` and `upgrade` now create the skeleton via `skills/brain-load/scripts/instantiate.sh` (idempotent, `--cap` optional); `/brain-init-project` fills it; the vault Templater template matches.

### Fixed
- `.cursor/skills/medium-writer` symlink pointed at itself (`../skills/…`).
- SessionStart hook injected the whole 50K-word `pitfalls.md`; the oversized output was saved to a file and only a 2 KB preview reached the model. Pitfalls now get whatever the hook's ~9.5 KB output budget leaves after the project note, cut at a line boundary with a truncation notice (a fixed 10 KB pitfalls cap still overflowed once the note was added); the lessons block is gone (merged).
- `brain-audit/scripts/_brain_env.sh` failed when sourced from zsh (`BASH_SOURCE[0]: parameter not set`) and leaked `set -euo pipefail` into the caller's shell.
- `brain-load/scripts/load.sh` looked for project memory in `.claude/brain/` — it lives in `.claude/memory/`.
- The `AGENTS.md` template (`init`/`upgrade`) had every `@.claude/memory/` import commented out, while Claude's SessionStart hook now skips memory — new projects loaded none. `OBJECTIVES.md` and `CONTEXT.md` (the `read_on_session_start` defaults) are imported by default; the stale `# CLI / VSCode` heading lines are gone.
- `.claude/CLAUDE.md` is generated only when the root `CLAUDE.md` is not the `AGENTS.md` symlink (it loaded `AGENTS.md` twice otherwise); its template is now just `@../AGENTS.md`, without the stale "hooks don't fire in VSCode" header.
- Cursor `finops-claude` rule: `claude-finops.md` path matches `.claude/CLAUDE.md` (`resources/operational/ai-agents/`), retired `/create-pr` reference removed. `brain-load/reference/VAULT-LAYOUT.md`: mode detection checks `_templates/project-template.md`, as `load.sh` does.
- `.vibe/AGENTS.md` pointed at `skills/brain-sync/sync.sh` / `skills/brain-load/load.sh`; the scripts are under `scripts/`.

### Removed
- `.github/workflows/release.yml`: releases are created by `git-promotion` (notes from the CHANGELOG section); the tag-triggered workflow would race it, and its notes listed plugins that no longer exist.
- `brain-route` skill, its `sync.sh start` call and `brain-audit/scripts/audit.sh`: the "automatic maintenance" only created folders and wrote an empty digest every 7 days, resetting the clock without doing any work. `/brain-audit` is manual; the SessionStart hook prints "maintenance due" when `meta/last-maintenance.md` is older than 7 days.
- `.claude/SKILLS_INDEX.md` — stale (two skills that no longer exist, ten missing) and redundant with the skill list Claude Code injects.

## [0.6.0] - 2026-09-10

### Added
- `marketingpowers` — a router plugin over six vendored marketing skills. `skills/marketingpowers/SKILL.md` (local, not upstream) picks the right sub-skill, enforces `product-marketing` first, and routes away requests that are not marketing tasks; `references/campaign-sequence.md` holds the ordered full-campaign playbook (front door → comparison pages → launch → directories → psychology pass). Symlinked into Claude / Cursor / Vibe as one plugin.
- Six marketing skills vendored from [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) `v2.11.1` (MIT, © Corey Haines) under `skills/marketingpowers/skills/`: `product-marketing`, `launch`, `copywriting`, `directory-submissions`, `competitors`, `marketing-psychology` — surfacing as `marketingpowers:<name>`. `SKILL.md` + `references/` only (upstream `evals/` fixtures dropped). Selected for promoting **notion-pilot** (self-hosted OSS dev tool, no ad budget) — the paid/sales/mobile skills in the upstream set were deliberately left out.
- Shared vendor pin `skills/marketingpowers/.marketingskills_version` (one pin for all six) registered in `config/vendored-skills.json` as `marketingskills`, so SessionStart flags upstream releases.

### Changed
- Local patch in `skills/marketingpowers/skills/launch/SKILL.md`: the `../../tools/integrations/introw.md` partner link is rewritten to an absolute upstream URL, since the upstream `tools/` tree is not vendored.
- Six separate top-level skills folded into the single `marketingpowers` plugin: the per-skill `.claude-plugin/plugin.json` files are dropped in favour of one at the plugin root, and the 18 per-skill Claude/Cursor/Vibe symlinks collapse to 3. Re-syncing the six no longer touches the router.
- Runtime `.claude/feedback/` and `.claude/remote-settings.json` gitignored.
- Nested sub-skills are discoverable only in Claude Code (as `plugin:name`) — Cursor CLI and Mistral Vibe scan skills one level deep, so they see a router and nothing under it. Both the `marketingpowers` and `brain-audit` routers now carry an "Invoking a sub-skill" section giving the relative `skills/<name>/SKILL.md` path and telling the agent to read it directly when the namespaced form is unavailable, rather than reporting the sub-skill as missing.

## [0.5.0] - 2026-09-08

### Added
- `ponytail` skill vendored from [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail) `v4.9.0` into `skills/ponytail/` (core only; on-demand). Symlinked into Claude / Cursor / Vibe via `install.sh`. Always-on `.mdc` deferred (re-check 2026-10-01).
- Skill-usage telemetry: Claude `Skill` PreToolUse now calls `.claude/hooks/log-skill-usage.sh` (source `claude:Skill`). Cursor `preToolUse`/`Read` logs `**/skills/**/SKILL.md` loads as `cursor:skill-read` (heuristic; B0 in `spikes/cursor-b0-*`).
- SessionStart check for vendored skills: `scripts/check-vendored-skill-updates.sh` + `config/vendored-skills.json` (graphify, ponytail). Cached GitHub latest-release compare (24h, parallel fetches, short retry on fetch failure); injects a WARNING when behind (Claude + Cursor). Does not auto-upgrade.

## [0.4.0] - 2026-09-08

### Added
- Gitignored `articles/` for local Medium/blog drafts (not published from this repo).
- `scripts/log-skill-usage.sh` — Claude + Cursor session hooks append `brain-sync` / `brain-load` runs to `~/.claude/skill-usage.log` (with source tag). Skill-tool PreToolUse logging alone never counted hook-driven runs.
- Cursor user hooks + `scripts/cursor-agent-brain.sh` / `brain-hooks-prewarm.sh` for Agent CLI Local Brain session lifecycle (global user-rule inject; works from any cwd).

### Changed
- Cursor brain hooks: turn-1 via global user rule (prewarm; **any cwd**, no `cd`); stop writing repo-root `AGENTS.md` (Vibe symlink); IDE hard-off not alwaysApply.
- Cursor: brain-sync / brain-load session lifecycle moved from always-apply rules to user hooks. IDE Agent hard-off; `@claude-pitfall` manual only. Bounded pitfalls excerpt on CLI sessionStart. Claude Code hooks unchanged. Claude↔Cursor hook bridge unsupported for brain automation (disable bridge when using Cursor brain hooks).
- Cursor: add `cursor-brain-ide-hard-off` rule and tighten brain-sync/load skill wording so IDE Agent does not bash-compensate when hooks skip.
- Cursor: `session-implementation-log` is no longer always-apply — IDE Agent must not auto-write implementation notes; use `/capture` (or explicit ask) only.
- Cursor brain hooks: fix pitfalls excerpt packing (newest 3 first, then truncated index); do not plant `.started` on JSON emit failure; RUN logs include VSCODE_*/remote; warn against exporting `BRAIN_AGENT_HOOKS` from shell profile; unit test script for libs.

## [0.3.1] - 2026-08-27

### Fixed
- `brain-sync` qmd PATH fix: use the shim directory from `command -v qmd` (nvm's `.../bin`) instead of `readlink -f` into the package tree — the resolved package `bin/` has no `node`, so the old check never prepended and Cursor agent's Node 24 broke `better-sqlite3` (ABI 137 vs 141). Shell startup (`.zshenv` / `.zshrc`) now also keeps `$NVM_BIN` ahead of injected runtimes.

### Added
- `photo-archive-triage` skill — non-destructively triages messy photo/video collections (PhotoRec `recup_dir.N` dumps, phone backups, duplicated exports) into a clean set ready for an Immich import: resumable SQLite-ledger pipeline for validity screening and exact SHA-256 dedup, junk/thumbnail routing to a human-reviewed folder, and exiftool-based capture-date recovery with either an `--apply-mtime` or a post-upload destination-patch path. Includes `reference/destination-patch-immich.md`, documenting the verified Immich API contract and an SSO/reverse-proxy trap that makes the API unreachable while the web UI still works.
- Six frontend/design skills available by default via two mechanisms: `impeccable` ([pbakaus/impeccable](https://github.com/pbakaus/impeccable)) and `taste-skill` (third-party, [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill)) as Claude Code plugins in `.claude/settings.json.tpl`/`extraKnownMarketplaces`; `web-artifacts-builder`, `canvas-design`, `algorithmic-art`, and `mcp-builder` vendored as local skills under `skills/<name>/` (cherry-picked from Anthropic's `example-skills` plugin / [anthropics/skills](https://github.com/anthropics/skills), which bundles 17 skills total — most not wanted here), auto-symlinked into `.claude/skills/` by `scripts/install.sh`. See README "Frontend & design skills" for how the six compose.
- `brain-session-start.sh` (SessionStart hook) now detects when `settings.json` is behind `settings.json.tpl` (new `enabledPlugins`/`extraKnownMarketplaces` keys) and automatically re-runs `scripts/install.sh` — so forgetting to re-run install after a `git pull` self-heals on the next session instead of silently missing new plugins.
- `find-security-vulnerabilities-in-code` and `fix-security-vulnerabilities-with-strix` skills, vendored from [usestrix/strix](https://github.com/usestrix/strix) (2 of its 9 skills — white-box code review + fix/verify, the pair that fits a single-user personal-projects setup). Wraps the self-hosted `strix` CLI (Docker sandbox, BYO LLM key); the vendored SKILL.md adds an explicit authorization gate on top of Strix's own README disclaimer, since Strix itself doesn't enforce target ownership at runtime. See README "Security review & pentesting skills".

### Changed
- Frontend/design plugin tooling swapped: retired `frontend-design` (Anthropic) and `ui-ux-pro-max` (third-party design-intelligence lookup) in favor of `impeccable` (successor to `frontend-design`; 59 deterministic anti-pattern detectors plus a live-browser polish/audit loop, targeting generic "AI slop" output) and `taste-skill` (14 bundled opinionated style-direction skills, replacing manual palette/font-pairing lookup). `impeccable` installs a `PostToolUse`(Edit\|Write)+`Stop` hook that scans touched UI files every session (requires Node ≥22; self-disables with a message otherwise, never blocks a turn on error) — see README "Frontend & design skills".
- `graphify` skill synced from vendored `v0.4.2` to upstream `v0.9.49` (Graphify-Labs/graphify) — `SKILL.md` dropped from 1347 to 783 lines via upstream's own `reference/` split (8 files: add-watch, exports, extraction-spec, github-and-merge, hooks, query, transcribe, update), removed the dead `trigger: /graphify` frontmatter field, and picked up numerous upstream fixes (Windows/PowerShell JSON-encoding bug, sensitive-file reporting, GitHub-URL/multi-repo ingestion, graph health check, FalkorDB export, Gemini backend). The two ai-dotfiles-specific additions (`GRAPHIFY_PROJECT` local-clone fallback, default-on agent-MCP auto-wiring via `scripts/setup_agent_mcp.py`) were re-applied on top after diffing the old vendored copy against the exact `v0.4.2` baseline to isolate them precisely. `.graphify_version` now tracks the synced release.

### Removed
- `create-pr` skill (redundant with the mandatory `git-commit` skill; PR creation left to `gh pr create` directly).
- `review` skill (rarely used; also resolved a triggering collision with the separate `code-review` skill).
- Dead `token-watch`/`token-guard` entries in `.claude-plugin/marketplace.json` — retired, but the entries pointed at `skills/` directories that no longer existed.

### Changed
- CI skill validation now rejects duplicate entries in `skills/git-commit/scopes.json` and verifies shared skills are symlinked in `.claude/skills/` and `.cursor/skills/`.
- `review` skill moved to canonical `skills/review/` with Claude/Cursor/Vibe symlinks; `git-commit` SKILL.md no longer carries a stale scope snapshot table.
- `scripts/install.sh`'s skill-linking loop now symlinks `skills/<name>` into `.cursor/skills/<name>` per-skill (same as `.claude/skills/`/`.vibe/skills/`), replacing the old single `.cursor/skills -> ../skills` directory symlink. The loop now also skips any skill matching `coe-*` for all three tools, so internal/company skills synced locally (via the separate, gitignored `scripts/sync-coe-skills.sh`) are excluded from Claude Code, Vibe, and Cursor's runtime view alike — previously the `coe-*` `.gitignore` rules only kept them out of git, not out of any tool's local skill list. See README "Skill discovery across tools".
- Added `.vibe/skills/coe-*` to `.gitignore` (previously only `.claude/skills/coe-*` and `.cursor/skills/coe-*` were listed).

### Fixed
- `scripts/install.sh`'s `settings.json` generation now merges instead of overwriting. It previously did `sed ... "$TPL" > "$OUT"` unconditionally — a full overwrite from the template on every run — despite `brain-session-start.sh`'s auto-heal comment claiming "local-only additions in settings.json are left untouched." That claim only held for the auto-heal's *decision* to re-run install.sh (which does correctly diff only `enabledPlugins`/`extraKnownMarketplaces`); the *action* it took wiped everything else the template doesn't define — `permissions.allow`, extra `PreToolUse` hooks, other enabled plugins/marketplaces, `effortLevel`, `pluginConfigs`, `tui`, `skipWorkflowUsageWarning`, `autoMode`, and any other machine-local key. Discovered by triggering it directly this session; now `install.sh` merges only `enabledPlugins`/`extraKnownMarketplaces` into an existing `settings.json` (backing it up to `settings.json.bak` first) and leaves every other key alone, matching what the hook's comment already claimed.
- `code-index` and `graphify`'s central MCP entries (`config/memory-templates/mcp-central-claude.json.tpl`) now use `${CLAUDE_PROJECT_DIR:-.}` instead of bare `${CLAUDE_PROJECT_DIR}`. Claude Code only sets `CLAUDE_PROJECT_DIR` in the *spawned server's* environment, not in its own env used to expand `${VAR}` in user-scoped `~/.claude.json` entries — so the bare form always showed a "Missing environment variables" warning and failed to connect. Run `ai-dotfiles mcp-sync` (or restart Claude Code) to pick up the fix.
- Added missing Claude plugin metadata for `sop-builder` so the skill structure CI check passes.
- Allowed standard merge commit messages in the git-commit hook.
- Added `ansible/server-setup` detection markers to the git-commit scope registry.
## [0.3.0] - 2026-07-18

### Added
- `DESIGN.md` project memory template for original application intent, UX, and durable workflows, kept distinct from live technical `ARCHITECTURE.md`
- `grill-me` skill for stress-testing plans and designs through one-question-at-a-time interrogation with recommended answers
- `brain-audit` refactored as a plugin with 6 independent subskills (`compile`, `connect`, `insights`, `queries`, `qmd-sync`, `digest`) following the superpowers plugin pattern
- `brain-audit:compile` — reads `inbox/daily/` (last 30 days), promotes cross-project pitfalls/lessons to `resources/operational/ai-agents/`, asks inline for ambiguous entries
- `brain-audit:connect` — QMD `vsearch` per note → appends `[[wikilinks]]`, shows git diff for review
- `brain-audit:insights` — QMD hybrid query per template → writes `inbox/insights/YYYY-MM-DD.md`
- `brain-audit:qmd-sync` — `qmd update` with prune reporting, triggers re-embed if stale
- `brain-audit:queries` — two structured vault analyses: knowledge-gaps (coverage survey vs. recent implementation notes) and roadmap (consolidated status from `projects/*/ROADMAP.md` + recent follow-ups); archives to `resources/queries/archive/`
- `brain-audit:digest` — weekly summary to `meta/digest-YYYY-MM-DD.md`, resets maintenance clock
- **MCP server centralization**: `qmd`, `code-index-mcp`, and `graphify` are now registered once at Claude Code's user scope (`~/.claude.json`) and — `qmd` only — Cursor's global scope (`~/.cursor/mcp.json`), instead of being copy-pasted into every project. New `ai-dotfiles mcp-sync` command (re)applies them by hand. `ai-dotfiles init`/`ai-dotfiles upgrade` no longer write `qmd`/`code-index` into a new project's `.claude/settings.json`; the graphify skill no longer writes a per-project Claude Code entry into `.mcp.json` either (its Cursor entry is unchanged, still per-project). Forward-only: already-initialized projects keep their existing per-project entries untouched. Corrects the claim above — `~/.claude/claude.json` (note the extra `.claude/` segment) is not a path Claude Code actually reads; the real global-scope location is `~/.claude.json` (home root, confirmed via https://code.claude.com/docs/en/mcp).

### Changed
- `.gitignore` now excludes Claude daemon/job runtime state plus last cleanup/update result markers
- `/capture` now reviews project implementation notes against `ARCHITECTURE.md`, `DECISIONS.md`, `ROADMAP.md`, and `CONTEXT.md`, updating only relevant project-brain files and asking before breaking changes.
- `grill-me` now explicitly forbids reflexive praise and requires skeptical challenge before approving an idea
- Per-project memory directory renamed from `.claude/brain/` to `.claude/memory/` to align with pratique-ia standard
- `config/brain-templates/` renamed to `config/memory-templates/`
- `.claude/CLAUDE.md` VSCode fallback simplified to `@../AGENTS.md` (AGENTS.md contains memory @-imports)
- AGENTS.md template now includes `## Memory` and `## Standards` sections with commented @-imports

### Migration
- Run `ai-dotfiles upgrade <project-path>` or `upgrade --all` on existing projects to auto-migrate `.claude/brain/` → `.claude/memory/`

### Added
- `ai-dotfiles merge-memory <path|--all>` — new CLI subcommand that backfills OKF-style `type:` / `updated:` frontmatter and any missing `## sections` from current templates into existing project memory files, without adding new files or changing content (uses `scripts/merge-memory.sh` + `scripts/merge-memory-md.py`)
- `scripts/merge-memory.sh` — focused backfill script; wraps `merge-memory-md.py` for a full project or all registered projects

### Fixed
- `brain-audit/scripts/audit.sh`: phases now skip gracefully when `compile.sh`, `connect.sh`, or `qa.sh` are absent instead of exiting with an error — allows the orchestrator to run with only the implemented phase scripts
- QMD embed/update failures in `brain-sync` now logged to `~/.claude/logs/brain-sync.log` instead of silenced with `2>/dev/null`

### Fixed (prior unreleased)
- **`brain-session-end.sh`**: removed broken `systemMessage` emission. `SessionEnd` hooks do NOT give Claude a final turn — that is `Stop` hook behavior. The message was emitted but never received. Replaced with a log-only warning written after sync (so `tail -30` in SessionStart catches it).
- **`brain-session-start.sh`**: `tail -20` → `tail -30` to ensure the 4-line missing-notes warning is visible (sync output is 23 lines; previous window cut the warning entirely).

### Added (prior unreleased)
- **`skills/capture/SKILL.md`**: added full skill content to `skills/` directory so Claude Code discovers `/capture` as a user-invocable skill. Previously the skill was only in the plugin marketplace stub and cache, not in the discoverable `skills/` tree.
- **`/capture` skill** (`capture@ldom1-ai-dotfiles`): new user-invocable skill that runs the full end-of-session workflow — write implementation notes, check pitfalls/lessons, run `sync.sh end`, prompt user to close. This is the primary path for session documentation; the SessionEnd hook is now a fallback only. (Renamed from `/exit` then `/wrap` — both are reserved or conflict-prone names.)

### Changed (prior unreleased)
- **SessionEnd implementation note enforcement**: `brain-session-end.sh` now scans `$BRAIN_PATH/inbox/daily/implementation/` for today's notes before syncing. Fallback warning is appended to the end-session log (shown in `LAST EXIT` at next `SessionStart`).

### Removed
- `clawvis-skills` MCP reference (pointed to non-existent file)
- `skills/brain-audit/scripts/compile.sh`, `connect.sh`, `qa.sh` (logic moved to SKILL.md)
- `skills/brain-audit/.claude-plugin/plugin.json` (replaced by root `plugin.json`)

## [0.2.0] - 2026-05-20

### Added

- **Per-project MCP wiring**: `ai-dotfiles init` and `ai-dotfiles upgrade` now configure both `code-index-mcp` (AST code search) and `qmd` (semantic vault search) in `<project>/.claude/settings.json`. Only brain-initialized projects get these MCPs.
- **Central QMD database**: vault indexed at `${HOME}/vault-qmd/index.sqlite` (controlled via `QMD_INDEX_PATH` in `brain.env`). One collection: `brain → $BRAIN_PATH`. Embeddings refresh automatically at session end via `brain-sync`.
- `config/brain-templates/mcp-settings.json.tpl` — MCP config template with `__PROJECT_PATH__` and `__QMD_INDEX_PATH__` placeholders; excluded from brain template copy.
- `scripts/lib-mcp.sh` — idempotent MCP config injection helper sourced by init + upgrade scripts.
- `brain-sync` end hook now runs `qmd update` (re-index new/changed files) then `qmd embed` after vault push (non-blocking; skipped if qmd not installed or `QMD_INDEX_PATH` unset).
- `brain.env` now exports `BRAIN_PATH` and `QMD_INDEX_PATH` so hooks and child processes inherit them without re-sourcing.
- **`brain-search` skill**: semantic/keyword vault search via qmd. Claude invokes it mid-session to retrieve past decisions, specs, lessons learned, or any vault knowledge relevant to the current task.

### Prerequisites (new)
- `jq` — `apt install jq` / `brew install jq`
- `uvx` — `pip install uv`
- `qmd` — `npm install -g @tobilu/qmd` (one-time vault setup required, see README)

- **Project Brain Sync**: per-project persistent knowledge layer synced bidirectionally between `<project>/.claude/brain/` and `$BRAIN_PATH/projects/<slug>/`.
  - `ai-dotfiles init <path>` — creates `.claude/brain/` with template files, mirrors to vault, registers in `config/brain-projects.tsv`
  - `ai-dotfiles upgrade <path|--all>` — adds missing template files without overwriting existing content
  - `ai-dotfiles sync <path|--all>` — manual bidirectional rsync (mtime wins via `rsync --update`)
  - Template files: `settings.json`, `OBJECTIVES.md`, `ARCHITECTURE.md`, `DECISIONS.md`, `CONTEXT.md`, `ROADMAP.md`, `API.md` under `config/brain-templates/`
  - `brain-sync` start/end hooks now auto-sync all registered projects (vault→project on start, project→vault on end)
  - `brain-load` now detects `.claude/brain/settings.json` and injects `read_on_session_start` files (default: OBJECTIVES.md, CONTEXT.md) into session context
  - CLI entry point: `bin/ai-dotfiles` (symlinked to `~/.local/bin/` by `install.sh`)
  - Registry: `config/brain-projects.tsv` (header-only on fresh install; append-only from scripts)

- **Versioned Git hooks**: `git-hooks/pre-commit` (same behavior as local `.git/hooks/pre-commit`: block commits under `.cursor/plans|projects|plugins|skills-cursor` except tracked `.gitignore`, secret scan on staged diffs). `scripts/install.sh` sets `core.hooksPath` to `git-hooks`; `scripts/install-git-hooks.sh` does only that for fresh clones. `core.hooksPath` is per-clone local config — not stored in commits — so each machine runs install once.
- **Custom Claude Code statusline** (`.claude/statusline.py`) replacing `ccstatusline@latest`. Three lines: model + project + git branch (with dirty marker) · context compaction progress bar (`[████░░░░░░] NN%`) + `tok used` + cost · session % / reset + weekly % + `resets Fri … (N days)` (via cached `ccusage blocks`/`daily --json`). `CLAUDE_WEEKLY_LIMIT_TOK` defaults to 100M (Max-style); set `5000000` for Pro-style caps. Also `COMPACT_PCT`, `CTX_WINDOW`, `CCUSAGE_TOKEN_LIMIT`, `STATUSLINE_CACHE_TTL`. Wired into `.claude/settings.json`, `.claude/settings.json.tpl`, and `scripts/install.sh`.
- **Statusline fixes**: session `%` now defaults to current usage from `totalTokens/limit` without forcing `--token-limit max` (uses `CCUSAGE_TOKEN_LIMIT` only when explicitly set), and `.claude/statusline.py --debug` now prints a JSON diagnostic block with chosen session/week sources and raw denominators.

- **finops-audit**: JSON export capability with `--json`, `--both`, `--quiet` flags
  - Structured JSON reports with token aggregates (year/month/week/day)
  - Project and session-level breakdown
  - Configurable output path via `.claude/settings.json`
  - Backward compatible with existing markdown reports
  - Support for external tool integration (e.g., techspend visualizer)

- **Cursor rule** `.cursor/rules/graphify-context.mdc`: when `graphify-out*` exists at the project root (file or `graphify-out/` with `graph.json`), treat it as canonical architecture context; do not overwrite those artifacts.
- **CLAUDE.md**: same Graphify `graphify-out*` context rules plus existing `/graphify` skill trigger, under `## Graphify`.
- **graphify skill**: moved from `.claude/skills/graphify/` to `skills/graphify/`; `.claude/skills/graphify` and `.vibe/skills/graphify` are symlinks (same pattern as other skills). Cursor picks it up via `.cursor/skills` → `../skills`. Added `skills/graphify/.claude-plugin/plugin.json`, nested `skills/graphify/skills/graphify/SKILL.md` symlink, and marketplace entry.
- **graphify skill**: removed hardcoded uv clone path; resolve `GRAPHIFY_PROJECT` via env, `config/graphify.env`, `graphify-out/.graphify_project`, or **ask the user once** for the clone root. Added `config/graphify.env.example`, gitignore + `install.sh` bootstrap for `config/graphify.env`.

- **brain-route skill**: Session mode decision router that determines whether to run maintenance (brain-audit) or normal context load (brain-load) based on vault state
  - Decision rules: >7 days since last maintenance, >50 unprocessed raw files, or explicit --maintenance flag
  - Logs decision + reason to session context
  
- **brain-audit skill**: Comprehensive four-phase maintenance pipeline for Local Brain vault
  - **Phase 1**: Raw data compilation (raw → drafts → archive)
  - **Phase 2**: Connection detection (find orphaned notes, suggest semantic links)
  - **Phase 3**: Templated Q&A (run saved queries, auto-file results)
  - **Phase 4**: Digest generation + maintenance clock reset
  - All results appear in /inbox/ for human review + approval

- **Inbox/Journaling workflow**: New directory structure
  - `/inbox/drafts/` — raw data compiled into wiki articles (pending approval)
  - `/inbox/connections/` — suggested semantic links (pending approval)
  - `/inbox/qa/` — auto-filed query results (pending approval)
  - `/meta/last-maintenance.md` — tracks maintenance timestamp (7-day clock)
  - `/meta/queries/` — templated Q&A queries for automated synthesis

- **Integration**: brain-route wired into brain-sync session flow
  - brain-sync pull → brain-route decision → brain-audit OR brain-load
  - Seamless session start with no user configuration needed

### Removed

- **`notion-brain-sync` skill**: removed (`skills/notion-brain-sync/`). Notion ingest is no longer part of the standard workflow.
- **`token-watch` skill**: removed (`skills/token-watch/`).
- **`token-guard` skill**: removed (`skills/token-guard/`).

### Changed

- **Wiki source of truth**: switched from `docs/wiki/` stubs to direct `.wiki/` repository workflow. `scripts/update-wiki.sh` now commits/pushes local `.wiki/` changes.
- **CI**: removed dedicated wiki publish job from `ci.yml`; wiki updates are now explicit/manual via `scripts/update-wiki.sh` when needed.
- **Cleanup**: removed `docs/wiki/`, `.pre-commit-config.yaml`, and `requirements-dev.txt` from the wiki workflow path.
- **README**: Skills table updated; wiki process now points to local `.wiki/` + `scripts/update-wiki.sh`.
- **brain-sync**: Now calls brain-route after successful pull to determine session mode
- **brain-route / brain-audit**: ShellCheck clean — `SC1090`/`SC2155`/`SC2034` fixes in `_brain_env.sh`, `route.sh`, and `connect.sh`
- **finops-audit**: removed unused local variables in `skills/finops-audit/scripts/finops-audit.sh` to resolve ShellCheck `SC2034`.

## 2026-04-09

### Added
- New `server-audit` skill at `skills/server-audit/`.
- Robust audit script at `skills/server-audit/scripts/audit.sh` for local or SSH targets.
- Marketplace metadata for `server-audit` in `skills/server-audit/.claude-plugin/plugin.json`.
- Marketplace skill symlink at `skills/server-audit/skills/server-audit/SKILL.md -> ../../SKILL.md`.

### Changed
- `.claude/skills/*` now includes symlinks for all current repo skills, including `server-audit`.
- `.cursor/skills` symlink now points to shared `skills/`.
- `.claudeignore` now explicitly keeps `skills/`, `.claude/skills/`, and `.cursor/skills/` includable.
- `.gitignore` updated to version `.claude/settings.json` (while generation from `.claude/settings.json.tpl` is still supported).
- `.claude/settings.json` includes a `pre-commit` hook that blocks staged `.cursor` / `.vs` IDE files.
- `.gitignore` now ignores `.claude/logs/` and `.claude/usage-data/` runtime artifacts.
- `.claude/CLAUDE.md` adds operational guidance for remote-server verification and git hygiene.
- `server-audit` is upgraded to a config-driven parallel audit workflow with six dedicated check scripts and JSON aggregation.
- `.gitignore` now ignores `skills/server-audit/config/targets.json` and `skills/server-audit/out/` local runtime artifacts.
- Added documentation hygiene rules in both `.claude/CLAUDE.md` and `.cursor/rules/docs-hygiene.mdc`.
- `server-audit` now supports interactive startup prompts to choose checks/targets first, making the skill generic for marketplace users.
