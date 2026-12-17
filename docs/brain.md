# Local Brain, hooks and rules

The memory layer (an Obsidian vault), the session hooks of each tool, and the shared agent rules. Back to the [README](../README.md).

## Project brain sync

Each project can carry a persistent knowledge layer — git-tracked in the project repo and mirrored in the Local Brain vault. Where session hooks run (Claude Code, Cursor Agent CLI), the agent loads it without manual prompting.

### Prerequisites

| Tool | Install | Required for |
|------|---------|--------------|
| `jq` | `apt install jq` / `brew install jq` | Central + per-project MCP settings merge |
| `qmd` | `npm install -g @tobilu/qmd` | Semantic search over brain vault |

### QMD vault setup (one-time)

First, add `source ~/ai-dotfiles/config/brain.env` to your `~/.zshrc` (or `~/.bashrc`) so that `BRAIN_PATH` and `QMD_INDEX_PATH` are exported into every shell and inherited by Claude Code hooks:

```bash
echo 'source ~/ai-dotfiles/config/brain.env' >> ~/.zshrc
```

Then initialise the central embedding database:

```bash
source ~/ai-dotfiles/config/brain.env
mkdir -p "$(dirname "$QMD_INDEX_PATH")"
INDEX_PATH="$QMD_INDEX_PATH" qmd collection add "$BRAIN_PATH" --name brain
INDEX_PATH="$QMD_INDEX_PATH" qmd context add "qmd://brain" "Local Brain vault"
INDEX_PATH="$QMD_INDEX_PATH" qmd update --collection brain
INDEX_PATH="$QMD_INDEX_PATH" qmd embed --collection brain
```

After this, Claude can query vault notes semantically from any initialized project. The index and embeddings refresh automatically at session end via `brain-sync` (`qmd update` then `qmd embed`, detached, under a `flock` lock so two session ends never run two embeds). Stock macOS has no `flock`: run `brew install util-linux`, or two session ends can still overlap.

`qmd` must run on the same Node major that compiled its native deps (`better-sqlite3`). If Cursor (or another tool) injects a different `node` earlier on `PATH`, `qmd doctor` / `qmd embed` fail with `NODE_MODULE_VERSION` mismatch. Keep nvm's default Node first (`.zshenv` / end of `.zshrc` prepend `$NVM_BIN`); `brain-sync` also prepends the directory that hosts the `qmd` shim before embed.

### Setup

```bash
# 1. Tag the project
echo "my-project" > /path/to/project/.brain-project

# 2. Initialise
ai-dotfiles init /path/to/project
```

This creates `<project>/.claude/memory/` with template files, mirrors them to `$BRAIN_PATH/projects/my-project/`, and registers the project in `config/brain-projects.tsv`. `brain-sync` keeps both sides in sync when session hooks run (Claude Code always; Cursor Agent CLI with prewarm wrapper) — not automatically in Cursor IDE Agent.

### Centrally-managed MCP servers

`qmd` is registered once, globally, instead of being copy-pasted into every project:

- Claude Code: `~/.claude.json` (user scope)
- Cursor: `~/.cursor/mcp.json` (global scope)

`ai-dotfiles init` / `ai-dotfiles upgrade` apply this automatically. Run
`ai-dotfiles mcp-sync` any time to re-apply by hand — e.g. after editing
`config/memory-templates/mcp-central-claude.json.tpl` or
`mcp-central-cursor.json.tpl`, or as a first-time bootstrap on a new machine. Each
sync fully replaces its own managed keys, deletes retired ones (`graphify`, `code-index`), and leaves
every other `mcpServers` entry untouched; a `.bak` copy of the target file is written before every merge.

Project-specific servers (e.g. a project's own RapidAPI key) stay in that project's
own `.mcp.json` / `.cursor/mcp.json` — only servers meant for every project belong in
the central templates.

### Knowledge files

| File | Purpose | When to update |
|------|---------|----------------|
| `OBJECTIVES.md` | Goals, scope, non-goals | Written once, refined rarely |
| `DESIGN.md` *(on demand)* | Original application intent, UX, and durable product workflows | When product/design intent changes |
| `ARCHITECTURE.md` | Stack decisions, key modules; `## Diagram`: lists the Mermaid views (`views:` folder, `architecture/*.mmd`) and embeds their SVG; dated anchor (`last_verified`, `key_files`, `commits`) | When architecture changes; `/capture` updates the views, redraws stale SVGs and copies a vault view over the repo copy that a README embeds |
| `DECISIONS.md` | Append-only ADR log | After every significant decision |
| `CONTEXT.md` | Current state: done / in-progress / open questions | At session end |
| `ROADMAP.md` | Feature backlog and priorities | When priorities shift |
| `API.md` *(on demand)* | External contracts and endpoints | When API changes |

`init` skips the two *on demand* files: copy them from `config/memory-templates/on-demand/` when a project has a product UX or a public API. `DESIGN.md` is the durable product/application baseline: original intent, UX, and workflows. `ARCHITECTURE.md` is the live technical map: stack, modules, data flow, and implementation trade-offs.

`settings.json` controls which files are injected by `brain-load` at session start (`read_on_session_start`, defaults to `OBJECTIVES.md` + `CONTEXT.md`). The rest are loaded on demand.

### Memory format

Each knowledge file follows [Open Knowledge Format](https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing) conventions, adapted for agentic context (see also [Interpretable Context Methodology, 2025](https://arxiv.org/abs/2603.16021)):

- **Typed frontmatter** — `type:` and `updated:` fields on every file, enabling version-aware tooling and graph-level queries across the vault
- **Token budget** — a `<!-- keep this file under ~N words -->` comment per template guides Claude to keep context files lean for session injection
- **Backward-compatible evolution** — `upgrade` backfills missing frontmatter and new `## sections` from the template into existing files without touching content (`scripts/merge-memory-md.py`)
- **Cross-links over duplication** — `brain-init-project` instructs Claude to link related entries across files (e.g., `DECISIONS.md → ARCHITECTURE.md`) instead of repeating content

### Commands

```bash
ai-dotfiles init <path>              # initialise + register
ai-dotfiles upgrade <path>           # add missing files, backfill frontmatter and sections
ai-dotfiles upgrade --all            # upgrade all registered projects
ai-dotfiles sync <path>              # manual bidirectional rsync
ai-dotfiles sync --all               # sync all registered projects
ai-dotfiles mcp-sync                 # (re)apply centrally-managed MCP servers (qmd)
```

Vault link health: `bash skills/brain-audit/scripts/vault-lint.sh` (step `lint` of `/brain-audit`) lists unresolved links, orphans and missing skill paths through the read-only Obsidian CLI. It needs Obsidian open. On WSL, `install.sh` links `~/.local/bin/obsidian` to the Windows `Obsidian.com`.

### Automatic sync (brain-sync)

`brain-sync start` pulls vault → project for all registered paths. `brain-sync end` pushes project → vault before the vault git commit. Strategy: `rsync --update` (newer mtime wins, no merge). If both copies of one file changed since the last sync, the older edit is overwritten; the vault's git history keeps committed versions. Unregistered projects are skipped silently.

**Who runs it:**

| Tool | Session automation |
|------|-------------------|
| **Claude Code** | Automatic — `.claude/hooks/brain-session-start.sh` / `brain-session-end.sh` (unchanged) |
| **Cursor IDE Agent** | **Off** — no automatic sync, load, or pitfalls injection |
| **Cursor Agent CLI** | **On by default** — see [Cursor Agent CLI brain hooks](#cursor-agent-cli-brain-hooks) below |

Invoke the `brain-sync` / `brain-load` skills manually when hooks are off or the user asks.

### Claude Code hooks

All hooks are declared in `.claude/settings.json.tpl` and always on:

- **SessionStart** `brain-session-start.sh`: settings drift check, vault pull, `BRAIN_PATH`. The last-exit log shrinks to one status line. When the pull is over it touches `~/.claude/cache/brain-sync/<session>.done`: the four hooks below run in parallel with it and wait for that marker (`BRAIN_SYNC_WAIT`, 110 s; Claude Code waits for every SessionStart hook, so the wait costs nothing while the pull runs), then read the vault.
- **SessionStart** `pitfalls.sh`: the maintenance alerts (vendored-skill update check, CI runner drift, `/brain-audit` nudge; one weekday, `BRAIN_MAINT_DAY`), the project's open review items (one `[review] …` line), then `pitfalls.md` up to `PITFALLS_MAX_BYTES` (7,000 B). The same cap applies when pitfalls are written (`scripts/check-pitfalls-budget.sh`). Over it, whole sections are dropped and named. The whole output stays under 9,500 B.
- **SessionStart** `project-note.sh`: the project note (`projects/<slug>.md`), cut at the last whole line within `PROJECT_NOTE_MAX_BYTES` (6,000 B). `BRAIN_LOAD_SLIM=1` skips it.
- **SessionStart** `ontologie-map.sh`: the ontology of the project — the elements of its `## Ontologie` section by level (concepts, sujets, technologies), with titles and the owner's level, plus the concepts they reach. It reads one generated file, `meta/ontologie-maps/<slug>-ontologie.md` (`scripts/ontologie.py maps`, run by `/capture` and `/brain-audit connect`), because the vault can sit on a slow disk. Cut at `ONTOLOGIE_MAP_MAX_BYTES` (6,000 B).
- **SessionStart** `domain-map.sh`: when the project note has `domain: <d>`, injects `resources/knowledge/<d>/map.md` (one line per topic, generated by `scripts/domain.py map`), cut at `DOMAIN_MAP_MAX_BYTES` (6,000 B), then `architecture/overview.mmd` when it is at most `ARCH_OVERVIEW_MAX_BYTES` (2,000 B). Each of these hooks has its own output limit: Claude Code swaps the output of one hook over 10,000 characters for a file and a 2 KB preview. The limit is per hook, not per session, and counts characters, not bytes (measured on Claude Code 2.1.351). It prints `LAB_ROOT` so the model resolves `$LAB_ROOT/<dir>` paths of the vault.
- **SessionEnd** `brain-session-end.sh`: appends the session's metrics line (`scripts/harness-metrics.py`: counts, duration, cost, no conversation text) to `$BRAIN_PATH/meta/harness-sessions/<YYYY-MM>-<host>.jsonl`, then vault commit + push, warning if today has no session log. SessionStart exports `CLAUDE_SESSION_ID` to Bash calls. It gives the model no turn: run `/capture` before you quit.
  - `python3 -I scripts/harness-metrics.py history --vault "$BRAIN_PATH"` prints one JSON aggregate over all transcripts, the skill-usage log and the vault. Each number carries a label (`mesuré`, `déduit`, `incomplet`) and its source. Key `review_questions` (`count`, `active_days`, `per_active_day`, `median_response_s`, `unanswered`) comes from `--check-log` (default `~/.claude/logs/aif-check.log`), which the agent hook writes at each entry into and exit from `check`. A missing log is labelled `absent`.
- **PreToolUse (Bash)** `hardline-check.py` (runs first): a tripwire for a short list of destructive commands. It is not a security boundary: it does not see variables, other interpreters or scripts written to a file.
  - Tier 1 (`deny`, in every mode): `rm -rf` on `/` or home, `mkfs`, `dd` or a redirect to a device, `find -delete` from `/` or home, a fork bomb. If you really want one, check the target, then run it yourself with `!`. The deny reason never repeats the command, so you cannot paste it by mistake.
  - Tier 2 (`ask`): force push to `main`/`master`, `git clean -x`/`-d` on the whole tree, `docker system|volume prune`, `docker volume rm`, `chmod -R 777`, a download piped to a shell. A tier-1 shape with a `$` or backtick target also asks.
  - Rules: `.claude/hooks/hardline-rules.json`. The hook header lists the known bypasses, and the tests assert that they pass.
  - `scripts/replay-bash-rules.py --days 14` replays past Bash calls through the rules and the template `ask` list. It prints the prompts per rule, session and day, and every prompt with an empty TP/FP label column.
- **PreToolUse (Bash, Write, Edit)** `new-repo-guard.py`: denies creating a repo that an owner decision forbids. Rules: `config/new-repo-guard.json` (`dir_glob` under `$LAB_ROOT`, reason). The only rule today: no new `$LAB_ROOT/*-deployment` repo; a public vhost on vps-ovh is one entry in server-setup `edge_vhosts`. It denies a Bash word or a Write/Edit path inside a matching dir that does not exist yet, and `gh repo create` of a matching name or from a matching cwd. Existing matching dirs stay usable. Replay on 2026-11-30: 4,961 calls over 22 active days, 2 denies, both real (`gh repo create` of `calendar-deployment` and `wud-deployment`).
- **PreToolUse (Bash)** `rtk-rewrite.sh`: rewrites commands to shrink their output.
- **PreToolUse (Bash)** `git-commit-check.sh`: rejects an off-list `type(scope)` in a `git commit -m` message. A heredoc or file message only gets a reminder.
- **PreToolUse (Skill)** `log-skill-usage.sh`: appends to `~/.claude/skill-usage.log`.
- **Stop / PreCompact**: the three sensor hooks below.

#### Sensor hooks

| Event | Script | What it does |
|-------|--------|--------------|
| Stop | `stop-check.sh` | If the repo has `.claude/stop-check` (one shell command) and the git tree has changes, runs it (`STOP_CHECK_TIMEOUT`, default 120 s). On failure it blocks the stop and returns the last 40 lines to the agent. It never blocks twice in a row (`stop_hook_active`); a timeout warns only. Runs are logged to `~/.claude/logs/stop-check.log`. |
| Stop | `compact-nudge.sh` | Reads the last request's context size from the transcript. Past 250k tokens (`COMPACT_NUDGE_START`), then every 100k (`COMPACT_NUDGE_STEP`), shows a one-line `/compact` reminder. Once per step per session. |
| PreCompact | `precompact-checkpoint.sh` | Appends a resume note to `$BRAIN_PATH/inbox/daily/checkpoints/<slug>/YYYY-MM-DD.md`: trigger, context size, branch, recent and unpushed commits, changed and edited files, running background agents, a recent tool error, user decisions, the last 5 requests with the assistant text they answer, and the last assistant message. Tokens are masked. `/capture` folds it into the session log, then deletes it. |

Opt a project into the Stop check:

```bash
echo 'ruff check . && pytest -x -q' > .claude/stop-check   # this repo uses shellcheck on changed *.sh
```

Opt-in rule ^v5 sensor: `TEST_CMD='pytest -q' ~/ai-dotfiles/.claude/hooks/fails-on-base.sh [base]`, from `.claude/stop-check` or `git-hooks/pre-push`, exits 1 when a fix commit's changed tests pass on the base code. Nothing wires it by default.

`.claude/stop-check` is a shell command that runs with your user's permissions at the end of every agent turn that left changes. A cloned repo can ship one, so the hook runs it only after you approve it:

```bash
! stop-check-trust          # in the Claude Code prompt, from the repo: prints the command, records the approval
stop-check-trust --list     # show all approvals
stop-check-trust --revoke   # remove the approvals of this repo
```

- Before approval, the hook skips the check, never blocks, and shows one message per session.
- The approval covers the command, not the file. A new command needs a new approval. Comment, blank-line, indentation and CRLF edits do not.
- Approvals live in `~/.claude/stop-check-trust` (`<sha256> <repo id>`). Worktrees of one repo share them.
- The template denies `stop-check-trust` to the agent. Read the command before you approve it.

Tests: `.claude/hooks/tests/` (part of the git-promotion gate). Run from the repo root: `uv sync`, then `uv run pytest -q -p no:cacheprovider .claude/hooks/tests`. `pyproject.toml` declares the test dependencies (dev group, locked in `uv.lock`); `uv sync` installs them in `.venv/`, for this repo only. Lint: `scripts/lint.sh` runs ruff (check and format), mypy and pylint (`fail-under = 9.5`) on the tracked `*.py` files, config in `pyproject.toml`; pass file paths to lint only those. The `.git-promotion.json` gate runs `scripts/lint.sh`, then the same `uv run pytest`. `.claude/stop-check` runs it on the changed `*.py` files. CI does not run these tests.

### Review the agents' work

One place holds the manual steps and the open decisions of all agents on all projects. The vault note `TASKS_REVIEW` shows them.

- Each item is one note in `inbox/review/` (template: `_templates/review-item`).
- An `action` is a manual step the agent cannot do. It carries `why_not_agent`.
- An `arbitrage` is a decision. It carries at least two `options`.
- You write your reply in `answer`, then set `status` to `répondu` (the agent reads `answer`, acts, then sets `fait`), `fait` or `écarté`. The agent closes its own items with `fait` or `écarté`, never `répondu`.
- Quick validation: tick the `done` checkbox in a view. A ticked `action` is closed. A ticked `arbitrage` with no `answer` accepts the first option, the recommended one: the agent acts on it, then sets `fait`.
- `TASKS_REVIEW.base` is an Obsidian Bases file with five views: to do, by project, decisions, manual steps, done this week.

`scripts/tasks-review.py` checks the items. It needs PyYAML, which `uv run --script` installs from the PEP 723 header.

```bash
uv run --script scripts/tasks-review.py check [DIR]                    # FAIL <file>: <reason>, or OK <n> items
uv run --script scripts/tasks-review.py summary --project <slug> [DIR] # one line, or nothing
```

`DIR` defaults to `$BRAIN_PATH/inbox/review`.

### Vault maintenance (`/brain-audit`)

Maintenance is manual. On Fridays (`BRAIN_MAINT_DAY`, ISO weekday, default 5), the SessionStart hook says that `/brain-audit` is due when `meta/last-maintenance.md` is more than 7 days old.

Run order: `qmd-sync` → `compile` → `drift` → `lint` → `promote` → `queries` → `connect` → `insights` → `digest`. `skills/brain-audit/SKILL.md` describes each step. To run one step alone, ask for it by name (`brain-audit:compile`).

Outputs to review:

- `meta/digest-YYYY-MM-DD.md`: the summary of the run. `digest` also resets the 7-day clock; `skills/brain-audit/scripts/digest.sh` resets only the clock.
- `inbox/sensors/`: sensor drafts for rules hit in 2 or more sessions (`promote`).
- `resources/queries/archive/YYYY-MM-DD-knowledge-gaps.md` and `YYYY-MM-DD-roadmap.md` (`queries`).
- `inbox/insights/YYYY-MM-DD.md` (`insights`).
- `compile` writes rules to `pitfalls.md` and `resources/knowledge/patterns/*-patterns.md`. `connect` adds `## Related` links.

SessionEnd commits and pushes the vault. Read `git -C "$BRAIN_PATH" diff` before you end the session. `LocalBrain.md` holds the vault folder layout.

### Ontologie (concepts, sujets, technologies)

The vault folder `ontologie/` is a second axis next to the projects. It shows what the owner handles across projects.

- Three levels that never mix: `concepts/` (a general idea), `sujets/` (a question to solve, asked by the owner, clients or prospects) and `technologies/` (a tool, a product, a provider).
- One short note for each element. Links point up: a technology to its concepts and sujets, a sujet to its concepts, a concept to a wider concept.
- A project note links its technologies and sujets in a last section `## Ontologie`. The SessionStart hook `ontologie-map.sh` injects them as a map, with their titles (see Claude Code hooks).
- Three Obsidian views: `Concepts.base`, `Sujets.base`, `Technologies.base`. `Technologies.base` computes the number of linked projects and their caps from backlinks. The caps show where professional and personal work meet. `Sujets.base` counts the linked projects and technologies. `Concepts.base` counts the linked sujets and technologies.
- `level` (`maîtrise`, `pratique`, `notion`) is the only statement of mastery. Only the owner sets it.
- `project_activity` is the month of the latest session log of the linked projects. It is a proxy, not the last use of the element.
- Each element ends with a derived section `## Dans le vault`. It lists the projects that use the element. Then it lists the session logs, the specs and plans, and the resources that name it, ten for each group.
- A note names an element when it holds the title or an alias as a whole word, or a link to the element. The property `match` (a list of regular expressions) replaces the title and the aliases for an ambiguous name (`Notion`, `Vite`, `act`). A sujet has no name in a text, so its `match` holds the key words of the question.
- Nothing is loaded at session start. An agent reads the folder on demand.

```bash
uv run --script ~/ai-dotfiles/scripts/ontologie.py activity   # write project_activity on technologies and sujets
uv run --script ~/ai-dotfiles/scripts/ontologie.py check      # FAIL lines (exit 1), WARN lines, or OK <n> elements
uv run --script ~/ai-dotfiles/scripts/ontologie.py mentions   # write the last section `## Dans le vault` of each element
```

`/capture` adds the elements a session used to the project note and proposes new elements in a review item. `/brain-audit` (`connect`) runs the three commands and proposes merges. An agent creates an ontologie note only after the owner accepts it, and never writes `level`. The owner's new notes come from the Templater templates `_templates/ontologie-*.md`, which refuse a name that exists in the vault.

### Shared agent rules (AGENTS.md)

`AGENTS.md` at the repo root is the single source of the rules Claude Code, Cursor and Mistral Vibe share. `.claude/CLAUDE.md` imports it (`@~/ai-dotfiles/AGENTS.md`) and adds Claude-only lines. `scripts/build-agent-rules.sh` (run by `install.sh`) generates `.cursor/rules/agents.mdc` (alwaysApply) and `.vibe/AGENTS.md` (`.vibe/bootstrap.md` + `AGENTS.md`); `install.sh` links `~/.vibe/AGENTS.md` to it, so Vibe gets the rules in every project. CI fails if a generated copy is stale. Edit `AGENTS.md`, never the generated files.

### Stack rules by path (Claude Code)

Stack rules live in the vault at `resources/knowledge/patterns/*-patterns.md`. A note with a `paths:` list in its frontmatter becomes a Claude Code rule:

- `install.sh` runs `scripts/link-pattern-rules.sh`. It symlinks each such note into `.claude/rules/<name>.md` (gitignored) and removes links whose note lost `paths:`.
- Claude Code loads the rule when Read, Write or Edit touches a matching file under the session's working directory. It does not load at launch, so SessionStart output does not grow.
- A Bash command such as `cat Dockerfile` or `git add .gitignore` does not trigger a rule. A file outside the working directory does not trigger a user-level rule.
- The links point at the notes, so rule edits are live. Run `install.sh` again after you add or remove `paths:` on a note.

Cursor and Vibe get no equivalent.

### Cursor Agent CLI brain hooks

Cursor **user hooks** (`.cursor/hooks.json`) run brain sync on the **Agent CLI** — not IDE Agent, not Cloud/remote IDE (`CURSOR_CODE_REMOTE=true` → skip).

**Turn-1 context:** use the zsh alias from **any directory** (no `cd` required):

```bash
alias agent='~/ai-dotfiles/scripts/cursor-agent-brain.sh'   # already in ~/.zshrc
agent   # from anywhere
```

Prewarm runs `scripts/brain-context.sh`: the project note (up to 3,000 B, less when the pitfalls need the room) and the pitfalls, inline, within 9,500 B. It writes a global user rule `~/.cursor/rules/brain-hooks-session-inject.mdc` (alwaysApply) + sidecar. It does **not** touch repo-root `AGENTS.md` (the single source of shared rules). Verify: quote `[brain-hooks] sessionStart OK` without Reading files.

### Mistral Vibe launcher

Vibe has no session-start hook. `bin/vibe-brain` (linked into `~/.local/bin` by `install.sh`) runs `sync.sh start`, writes `~/.vibe/brain-context.md` with `scripts/brain-context.sh`, runs `vibe` in the foreground, then runs `sync.sh end`. The context file starts with `cwd:` and `pid:` lines; the launcher deletes it at exit while it still holds its own pid. It exports `BRAIN_PATH` to Vibe and exits with Vibe's code (`130` on INT, `143` on TERM, `129` on HUP). When `sync.sh start` fails, it warns, still runs Vibe and skips `sync.sh end`. Alias it in `~/.zshrc`: `alias vibe=vibe-brain`.

### Mistral Vibe hooks

`install.sh` links `~/.vibe/hooks.toml` to `.vibe/user-hooks.toml`. Vibe then runs four Claude Code sensors:

| Vibe hook | Type | Claude Code hook |
|-----------|------|------------------|
| `hardline` | `pre_tool` (bash), `strict` | `hardline-check.py` |
| `commit-scope` | `pre_tool` (bash), `strict` | `git-commit-check.sh` |
| `new-repo-guard` | `pre_tool` (bash), `strict` | `new-repo-guard.py` |
| `stop-check` | `post_agent`, 180 s | `stop-check.sh` |

`scripts/vibe-claude-hook.py <hook>` runs each one and translates the protocol:

- A Claude `deny` or Stop `block` becomes a Vibe `deny`. Exit 2 also becomes a `deny`, with stderr as the reason.
- A Claude `ask` becomes a `deny` that tells the model to ask the user. Vibe has no ask decision.
- `allow` and empty output pass. `systemMessage` becomes `system_message`.
- Any other output, or another exit code, is an adapter error (exit 1, details on stderr). The two `strict` hooks then deny the bash call.

Differences from Claude Code:

- A `stop-check` deny injects a retry message. Vibe allows 3 retries per hook per turn, then ends the turn.
- Vibe has no session-start hook. `bin/vibe-brain` runs the vault sync and load (see "Mistral Vibe launcher" above); without it, they stay manual (`.vibe/bootstrap.md`).

The file is not named `.vibe/hooks.toml`. In this trusted repo, Vibe would load it twice and warn about each duplicate hook name.
