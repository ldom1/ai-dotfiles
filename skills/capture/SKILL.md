---
name: capture
description: End-of-session workflow — write the session log, refresh the project memory, run the mandatory ontology step, save the session into the harness (`/harness-save` when the workspace has one, else the repo `AGENTS.md`), add cross-project pitfalls, sync the brain vault. Invoke when user types /capture or asks to end the session.
user-invocable: true
---

# capture

Goal: the next session — any agent, any project — starts with the right context and nothing stale. Write for Claude, not for a human reader: terse, current-state, one fact per line. Vault references are `[[slug]]` wikilinks, never paths.

Only Claude Code has a SessionEnd reminder; under Cursor and Mistral Vibe, `/capture` must be invoked manually.

## 0. Owner recall (blocking)

Before any other step, ask the owner in one message: "Write 5 lines from memory, without rereading: what changed, why, what you learned." Then wait for the answer.

- Do not summarise the session first. Do not suggest content.
- Paste the owner's lines verbatim under `**Owner recall:**` in the session log. Never write, reword or complete them.
- If the owner cannot recall, write their own words (for example `could not recall`): that gap is the signal, not a capture failure.
- A lookup-only session skips this step.

## 1. Resolve

```bash
bash ~/ai-dotfiles/skills/brain-load/scripts/load.sh --slug-only   # slug=<project>
date +%Y-%m-%d
```

## 2. Session log (always)

`$BRAIN_PATH/inbox/daily/implementation/<slug>/<TODAY>-<topic>.md` — append if today's file covers the same thread. Lookup-only session: one line, `Lookup/Q&A only. No files modified.`

```markdown
## <topic>

**Owner recall:** <the owner's lines from step 0, verbatim>
**Goal:** <one line>
**Changes:** <bullets: what changed and where; PR/commit ids>
**Commands/tests:** <only commands worth re-running>
**Follow-ups:** <the agent's next steps, or "none">
**Ontologie:** <the elements added to the project note and the ones proposed, or "none (checked: <elements reviewed>)">
**Coverage:** <optional; note=<n> live/code=<n> wrong=<n> vault=<n> repo=<n>>
**Harness changes:** <optional; one row per harness change>
- <component> · <change> · expected: <effect> · check: <metric or command>
**Metrics:** <optional; the `harness-metrics.py` line>
```

Add `**Metrics:**` when `$CLAUDE_SESSION_ID` is set. Run this command and paste its line:

```bash
python3 -I ~/ai-dotfiles/scripts/harness-metrics.py session --id "$CLAUDE_SESSION_ID" --compact
```

A second `/capture` of the same session replaces the line with the same id prefix. If `$CLAUDE_SESSION_ID` is unset (Cursor, Vibe), skip the label and say so. Lookup-only logs get no label.

Add `**Coverage:**` when the project note has `domain: <d>` and the session asked questions about that domain (a `/domain-brief` gap counts). You classify, never the user. For each question, count where the answer came from: `note` (a note of `resources/knowledge/<domain>/` or a SOP gave it), `live/code` (no note did: the session read the live state or the code), `wrong` (a note gave a stale or wrong answer). For each durable fact the session learned, count where you wrote it: `vault` (a domain note or SOP) or `repo` (`<repo>/.claude/memory/`). Fix each `wrong` note in this capture: correct the fact, set `last_verified` and `commits` to what you read. A session with no domain question has no Coverage line.

If the session edited the harness, add one `**Harness changes:**` row per change. The harness is skills, hooks, `AGENTS.md`, the settings template, `pitfalls.md` and pattern notes. `check:` names a number or a command. A guard's refusals and a skill's calls come from the SessionEnd metrics line. A rule's hits come from the `**Pitfall hit:**` lines of the session logs. Leave the verdict empty: `/brain-audit` fills it.

Check the log, then fix every `FAIL` line and run the check again until it prints `OK`:

```bash
python3 ~/ai-dotfiles/skills/capture/scripts/check_log.py "$BRAIN_PATH/inbox/daily/implementation/<slug>/<TODAY>-<topic>.md" --vault "$BRAIN_PATH"
```

Anything that needs the human goes to a review item, not to `**Follow-ups:**`. Write `$BRAIN_PATH/inbox/review/<TODAY>-<slug>-<topic>.md` from `$BRAIN_PATH/_templates/review-item.md`.

- A manual action (`type: action`) states `why_not_agent`. If the agent can do it, do it now instead.
- A decision (`type: arbitrage`) lists its `options`, at least two, the recommended one first.
- Fill `session:` with `$CLAUDE_SESSION_ID` when it is set.
- An item this session resolved gets `status: fait` or `écarté`. The agent never sets `répondu` and never ticks `done`: only the human sets `répondu`, with an `answer`, or ticks `done`. Open items are in `$BRAIN_PATH/inbox/review/`.
- If SessionStart printed a `[review] … répondu` line, open this project's items in `$BRAIN_PATH/inbox/review/` that are `répondu`, or arbitrages still `ouvert` with `done: true`. Act on `answer`; with no `answer`, act on the first option. Then set `status: fait`.

Check the items, then fix every `FAIL` line and run the check again until it prints `OK <n> items`:

```bash
uv run --script ~/ai-dotfiles/scripts/tasks-review.py check "${BRAIN_PATH:?}/inbox/review"
```

The session log is the history. Details live here, not in the memory files below.

If `$BRAIN_PATH/inbox/daily/checkpoints/<slug>/<TODAY>.md` exists (written by the PreCompact hook before each compaction), use it to recover what happened before the context was compacted. Fold the useful lines into the log, then delete the checkpoint file.

## 3. Project memory (only what changed)

Files: `<repo>/.claude/memory/` (fallback `$BRAIN_PATH/projects/<slug>/`). Base the update on this session's log, not on older notes.

| File | Rule |
|---|---|
| `CONTEXT.md` | Snapshot — **rewrite in place**: `Live now`, `In flight`, `Blockers / open questions`, `Gotchas`, `Recent history` (≤ 5 `[[session-log]]` links). Drop what is no longer true; never prepend dated banners. |
| `DECISIONS.md` | One line per live decision: `- **<decision>** — <why> (<date>)`. Replace a superseded line instead of adding a contradicting one. |
| `ROADMAP.md` | Keep every line with `<!-- pattern-drift:` (a migration task from `pattern-drift.py scan`): never remove or reword one, or the scan recreates it. Move finished items out (they belong in CHANGELOG); add new follow-ups under `Now` / `Next` / `Later` / `Open debt`. An item waiting on an event goes to `Gates`. A dropped item goes to `Rejected` with its reason. Never delete a `Rejected` line without the user. |
| `ARCHITECTURE.md` | Only durable structure: stack, modules, data flow, invariants. Plus the views: run Architecture views below. |

### Architecture views

The views are the `<view>.mmd` files in the `views:` folder of `ARCHITECTURE.md` (`vault:<path>` is under `$BRAIN_PATH`): the source Claude reads. The `<view>.svg` next to each one is the doc, drawn by the `diagram-design` plugin; in the vault it is `<slug>-<view>.svg` (Obsidian resolves embeds by file name). For a `vault:` folder, read `<view>.svg` as `<slug>-<view>.svg` everywhere in this step. Running `/capture` is consent for steps 1-3. This step never commits in the repo; the vault gets its usual commit in step 5.

First, S6, only when `refresh:` is empty: no `views:`, or no `.mmd` in its folder. Report `vues : aucune`, offer to create `overview.mmd` (row S6 below) and skip the steps. With `refresh:` set and no `.mmd` yet, run step 1: the refresh writes the views.

1. **Refresh the source.**
   - `refresh:` is a command: run it from the repo root, then also read the session diff for structural changes. On a failure, report `vues : rafraîchissement en échec (<code>)`, skip steps 2-3 and still report (step 4).
   - `refresh:` is a `vault:<path>.md` runbook: follow it. It writes the snapshot (`live.yaml`, `taken_at`). Then also read the session diff for structural changes.
   - No `refresh:`: read the session diff (this session's commits and `git status`). Find the structural changes: a new service, module, external dependency or flow, a removal, a rename.
2. **Update the .mmd.**
   - With `refresh:`: the command or the runbook rewrites the views.
   - Without `refresh:`: run Diagram freshness below on the views. Add, remove or rename the touched nodes and edges, with the syntax and size rules of the template's `## Diagram` comment. No structural change: leave the views byte-identical.
   - A structural change outside the `refresh:` source (a service added with no registry entry): report `vues : écart possible (<fichier>)`.
3. **Redraw stale SVGs.** Classify each SVG with the freshness rule below, then for each stale one:
   - Run `/diagram-design:import-mermaid <view>.mmd --size=doc-wide --detail=balanced --audience=engineer` (`--detail=faithful` above 12 nodes), system fonts.
   - Write its HTML to the session scratchpad, never next to the `.mmd` (in a `vault:` folder the vault sync would commit it). If it still wrote `<view>.html` next to the `.mmd`, delete that file after the export, and delete nothing else.
   - Export the HTML with the plugin's `scripts/export_svg.py --system-fonts <html> <view>.svg` (next to its `SKILL.md`), else `/diagram-design:export-diagram <html> --svg-only`.
   - Compare the plugin's fidelity ledger with the `.mmd`. A missing node, edge, label or `focus` accent: redraw once; if still incomplete after the retry, report `vues : fidélité incomplète (<vue>)`.
   - Plugin absent (Cursor, Vibe, fresh machine): report `vues : <n> SVG à redessiner (plugin diagram-design absent)` and go on.
   - Keep the plugin output as is: never edit an SVG by hand, never set `DIAGRAM_DESIGN_AUTO_REPORT`.
4. **Report** one line per state, then the alerts of steps 1-3, then show the `.mmd` diff for the owner to review. Put the lines in the session log and in the final message.
   - For hand-written views, the S1-S6 `diagramme : …` line comes first: it judges the `.mmd`, and `doc :` judges the SVG.
   - `relevé : <taken_at>` (runbook), `relevé : commande OK` (command) or `relevé : session` (no `refresh:`).
   - `source : <n> vues modifiées` or `source : inchangée`.
   - `doc : <n> à jour, <m> redessinées, <k> indéterminées, <o> orphelines`.
5. **Repo copy** (a `vault:` folder only). A repo that tracks `architecture/<view>.svg` keeps a copy of the vault view for its README. For each such file, `cmp -s` it with `<slug>-<view>.svg`. If they differ, copy the vault SVG over the repo file; never redraw it in the repo. Do not commit. Report `copie repo : <n> à jour, <m> copiées`.

Freshness rule of an SVG. Run git from the root of the repo that holds the views (the vault for `vault:`). The first match wins:
- `<view>.svg` with no `<view>.mmd` file: orphan; propose its deletion.
- `<view>.svg` missing: stale.
- `git status --porcelain -- <view>.mmd` not empty (modified or untracked): up to date if `[ <view>.svg -nt <view>.mmd ]` succeeds (the SVG exists and was redrawn after the last edit, not committed yet: `/capture` never commits); else stale.
- `<view>.svg` untracked or modified: undetermined; propose a redraw.
- Both clean: `M=$(git log -1 --format=%H -- <view>.mmd)`, `S=$(git log -1 --format=%H -- <view>.svg)`. `git merge-base --is-ancestor $M $S` succeeds: up to date (same commit included); fails: stale.

### Diagram freshness

The S1-S6 contract for hand-written views: "the diagram" is the set of `.mmd` views; the anchor lives in `ARCHITECTURE.md`.

First, S6, only when `refresh:` is empty: `views:` is empty, or its folder has no `.mmd` (the state `init` and `ai-dotfiles upgrade` leave). Then skip the checks below and go to row S6. With `refresh:` set, the refresh writes the views (Architecture views, step 1).

Otherwise run these checks for each slug in `source_repos`, in that repo:

1. Anchor: `commits[<slug>]` exists and resolves: `git cat-file -e <sha>^{commit}`. Otherwise report `inconnue (ancre)` and stop.
2. Git hint: `git log --oneline <sha>..HEAD -- <key_files>`. Use the local `HEAD`, never the remote branch: `/capture` runs on local work, sometimes unpushed. A failure reports `inconnue (git log)` and stops.
3. Uncommitted changes: `git status --porcelain -- <key_files>`.
4. Structural changes: the files this session changed, plus `git diff --name-only <sha>..HEAD` and `git status --porcelain --untracked-files=all` (no pathspec), also outside `key_files`. This catches a folder an earlier session added without `/capture`.
5. Re-read: read the diagram against the commits of 2, the changes of 3 and the files of 4. Rewrite it as soon as it is no longer faithful, even without an obvious new component (a moved boundary, a reversed flow).
6. A structural file found in 4 and absent from `key_files` is added to `key_files`.

The result of 2 and 3 is a hint (`à jour`, `périmée (n commits)`), not a proof: the re-read of 5 decides. Never report `à jour` without a resolved anchor and a successful `git log`.

| Scenario | Hint | Re-read | Action and report line |
|---|---|---|---|
| S1 | up to date, nothing local | faithful | Change nothing. Report `diagramme : à jour`. |
| S2 | stale, or local changes | no longer faithful | Rewrite; `commits` = `git rev-parse --short=12 HEAD` (quoted), `last_verified` = today. Report `diagramme : réécrit`. |
| S3 | stale | still faithful | Update `commits` and `last_verified` only. Report `diagramme : ancre déplacée`. |
| S4 | up to date | no longer faithful (file outside `key_files`) | Rewrite and add the file to `key_files`. Report `diagramme : réécrit, key_files complété`. |
| S5 | unknown | — | Change nothing. Report `diagramme : inconnue (<raison>)`. |
| S6 | no `views:`, or no `.mmd` in its folder | — | Offer to create `overview.mmd`; never impose it. Report `vues : aucune`. |

Uncommitted change (S2 through check 3): rewrite the diagram, but move `commits` only once a commit exists. Until then keep the old anchor and report `diagramme : réécrit, ancre à poser après commit`. Put the report line in the session log and in the final message. Any change to `ARCHITECTURE.md` also sets `updated` to today; `last_verified` changes only when the views were checked.

Where a fact goes, by its reach:

| Fact true for | Goes to |
|---|---|
| Any project, any stack | `pitfalls.md` or `patterns/*-patterns.md` (step 4) |
| Several repos of a domain, or running the domain (hosts, deployment, exposure, secrets, backups) | A note of `resources/knowledge/<domain>/` or a SOP of the domain |
| One repo | `<repo>/.claude/memory/` (this step) |
| Now only (what runs, what is in flight) | Session log, `CONTEXT.md` → `Live now` |

A project note with `domain: <d>` sends every durable fact to the domain, including a fact about one repo or one app: one note per app in `resources/knowledge/<d>/apps/` (create it from an existing app note); hosts go to `hosts/`, procedures to `sops/`. Its repo memory keeps only state and decisions (`Live now`, `In flight`, `Blockers`, `DECISIONS.md`); its `Gotchas` holds one pointer line to the domain notes. Without `domain:`, project-specific traps discovered this session go to `CONTEXT.md` → `Gotchas` (one line each). Ask the user before reversing a decision, removing an architecture claim, or changing roadmap direction.

## 3.1 Commits of a domain note

For every domain note this capture creates or edits, do this for each repo of its `source_repos`:

1. Run `git fetch`, then read `git log -p <sha>..origin/<branch> -- <key_files>` (a new note: read the key files). `<branch>` is in `repos:` of the domain `index.md`.
2. Correct the note where the diff contradicts it.
3. Set `commits` to the SHA you read, quoted (`homelab: "6913504"`: YAML reads a bare SHA of digits as a number), and `last_verified` to today. If the note has a `**Commits vérifiés**` line under its title, repeat the same SHAs there as GitHub links: Obsidian hides nested properties.

An anchor claims a check. If you did not re-read the whole note against the diff, leave the old anchor and name the note in `**Follow-ups:**`. Never move an anchor only to silence `domain.py check`.

## 3a. Ontologie (MANDATORY, every capture)

Run it at every capture, also when nothing seems to apply (only a lookup-only log, one line, has no ontology line): list the technologies and sujets the session used, compare with the `## Ontologie` line of the project note, then write the result in the `**Ontologie:**` line of the log. `check_log.py` fails when that line is missing or empty.

`$BRAIN_PATH/ontologie/` holds what the owner handles on three levels: `concepts/`, `sujets/` (questions to solve) and `technologies/`. A project note links its elements in its last section `## Ontologie`, one line of `[[slug]]` links.

- Add to that line the existing technologies and sujets that this session really used. A mention is not a use.
- Never create a note in `ontologie/` that the owner did not accept. Never write `level`: only the owner states a level of mastery.
- New elements go to one review item for the session (`type: arbitrage`): the list of proposed elements, each with its level, its French title, one definition line and its links. The owner accepts, renames or rejects in `answer`.
- When an answered item accepts elements, create these notes with the header of an existing note of the same level. Then close the item.
- Then run the three commands. Fix each `FAIL` line: correct the link or the line of the project note. Never fix a `FAIL` by creating a note or by writing `level`. `maps` rewrites `meta/ontologie-maps/<project>-ontologie.md`, the map that the SessionStart hook `ontologie-map.sh` injects in the next session:

```bash
uv run --script ~/ai-dotfiles/scripts/ontologie.py activity
uv run --script ~/ai-dotfiles/scripts/ontologie.py check
uv run --script ~/ai-dotfiles/scripts/ontologie.py maps
```

## 3b. Harness (always check)

A session can have up to three harnesses. Check each one in this order, then the promo video (4).

**1. Workspace harness** (built from `harness-template`, for example `achpc-harness`, `coe-harness`):

```bash
bash ~/ai-dotfiles/skills/capture/scripts/find_harness.sh
```

It prints each root that holds `harness.yaml` and `.claude/skills/harness-save/SKILL.md`, at the git root of the session or in a sibling folder.
- One root: invoke `harness-save` if it is in the skill list. Else read `<root>/.claude/skills/harness-save/SKILL.md` and follow it from `<root>`. It stages without a commit. Do not copy its content into the vault: add one `**Changes:**` bullet that names the staged files. Send its memory candidates to step 3.
- Several roots: ask the user which one, in one question.
- No root: go on.

**2. Vault domain harness** (the project note has `domain: <d>`, for example `homelab`, `lenovo-workstation`, `ai-dotfiles`): step 3 already wrote the durable facts to `resources/knowledge/<d>/`. If this capture created, renamed or removed a domain note, update the `map:` header of `resources/knowledge/<d>/index.md`. Then run the commands and fix each `FAIL`:

```bash
uv run --script ~/ai-dotfiles/scripts/domain.py map <d>
uv run --script ~/ai-dotfiles/scripts/domain.py inventory <d>   # only when index.md has `inventory:`
uv run --script ~/ai-dotfiles/scripts/domain.py check <d>
```

- Run `inventory` before `check`: `check` fails on an `inventory.md` that does not match the repo. Never edit `inventory.md` by hand.
- `check` also reads the `commits:` anchors. `FAIL` (no commit, unknown commit, repo not in `repos:`): fix the note as in step 3.1. `WARN` (stale note, no clone, commit not on the branch): fix the notes this capture edited; for the others, report the count in the log.
- An element with no note (`not covered`): add its id to the `covers:` of the note of its family, with one line on why it exists and when it runs. Unknown why: write `Inconnu`, never a guess.
- An id in `covers:` that the repo no longer has: remove it from `covers:` and the note's text.

**3. Repo files** (always, also with a harness above): update the files that agents read at start when this session made them stale:
- `AGENTS.md` `## Description` and `## Key Files`: a folder, script or command added, renamed or removed.
- The repo index or README that lists them (for example `HOMELAB.md`).

Rewrite in place, keep `AGENTS.md` with its imports under 200 lines (longer files cost context and adherence; move rules that matter for part of the code to path-scoped rules), and add a `CHANGELOG.md` line. If nothing is stale, write nothing.

**4. Promo video** (the repo has `promotion/video/hyperframes/*/manifest.yaml`): apply the staleness rule of `website-to-hyperframes-core` to each manifest. Compare its scenes' `features` and `sources` with `git diff <reference.commit>..HEAD`. Report one line per film in the log and the final message: `vidéo : à jour` or `vidéo : périmée (<scene>: <reason>)`. A stale film gets one review item in `inbox/review/` (the scenes, the reasons, the commit range). Never render: the owner decides when to re-render.

## 4. Pitfalls & lessons (only if cross-project)

`$BRAIN_PATH/resources/operational/ai-agents/pitfalls.md` is injected into every session, so it holds rules, not incidents. It has a 7,000 B cap. It covers both kinds: a **pitfall** (mistake to avoid) and a **lesson** (approach that worked, worth repeating). Add one only if it would apply in a *different* project on any stack. A rule tied to one tool or platform goes to the `## Rules` list of the matching `resources/knowledge/patterns/*-patterns.md`; a rule tied to this project is a Gotcha or Decision (step 3).

- Search the file first, then `pitfalls-archive.md` next to it. An archived rule that covers it gets **Absorb**: cite it as `[[pitfalls-archive#^<id>]]` and do not add a new rule; `/brain-audit` then proposes to restore it. Before writing, pick one verdict and state it to the user:
  - **Absorb into <existing rule>** — a rule already covers it: sharpen that rule. This is the default.
  - **Improve** — the existing rule is wrong or too vague: rewrite it.
  - **Supersede** — the old way became wrong and existing code lags. Improve sharpens a rule that is still true; Supersede replaces a rule that is no longer true. Give the new rule a new id. Move the old rule to the `<name>-superseded.md` note with date, reason, replacing id and a `detect:` block when a reliable pattern exists (format in `~/ai-dotfiles/skills/brain-audit/reference/pitfall-rules.md`). Then run `uv run --script ~/ai-dotfiles/scripts/pattern-drift.py check` and fix each `FAIL`. Then run `uv run --script ~/ai-dotfiles/scripts/pattern-drift.py scan` and tell the user its summary line. Never edit code or commit in the scanned repos: the task waits for the owner. If `AGENTS.md` cites the replaced rule, rewrite that line in the same change and run `bash ~/ai-dotfiles/scripts/build-agent-rules.sh`.
  - **Save** — nothing covers it: add one bullet.
  - **Drop** — one-off, or project-specific (step 3).

  Prefer Absorb: every new bullet competes for the same injected bytes.

  A **lesson** needs an observed contrast. The same task failed or cost more without the approach, and passed with it, in this session. A success seen once is confounded. A success that followed several changes at once is also confounded. Keep it in the session log with verdict **Drop**.
- Write the bullet, its id and the budget check as in `~/ai-dotfiles/skills/brain-audit/reference/pitfall-rules.md`. Do not leave step 4 while the budget check fails.
- For each Absorb or Improve verdict, add `**Pitfall hit:** [[pitfalls#^g6]]` to today's session log (step 2), with the id of the rule hit. For a rule that moved to a pattern note, link that note: `[[git-patterns#^g6]]`. For a rule found in the archive, link it there: `[[pitfalls-archive#^v9]]`; `/brain-audit` then proposes to restore it. `/brain-audit` counts these lines to find rules worth a sensor.

## 5. Sync and hand off

```bash
bash ~/ai-dotfiles/skills/brain-sync/scripts/sync.sh end
```

Then tell the user: `Session documented. You can now close with Ctrl+C.`
