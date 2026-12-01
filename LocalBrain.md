# Local Brain

Obsidian vault, git repo. Path: `$BRAIN_PATH` from `~/ai-dotfiles/config/brain.env`. Hooks pull on SessionStart and commit + push on SessionEnd.

| Path | Holds | Written by |
|---|---|---|
| `inbox/daily/implementation/<project>/YYYY-MM-DD-<topic>.md` | Session logs (the history). Same thread today: append | `/capture` |
| `inbox/daily/checkpoints/<project>/YYYY-MM-DD.md` | Pre-compaction breadcrumbs. `/capture` folds them into the session log, then deletes them; until then they are pushed with the vault | PreCompact hook → `/capture` |
| `inbox/daily/specs/<project>/…-design.md` · `inbox/daily/plans/<project>/…-plan.md` | Specs · implementation plans | brainstorming / planning |
| `inbox/daily/products/<project>/…` · `inbox/daily/prompts/<project>/…` | Articles and drafts about a product · saved prompts (`_templates/prompt-template.md`) | user |
| `inbox/review/YYYY-MM-DD-<slug>.md` | Review items: an action to do by hand or a choice to make. The user answers there; `TASKS_REVIEW.base` lists them | agents (`/capture`) |
| `inbox/meetings/<os>/<folder>/<id>-<slug>[-transcript].md` | Meeting and debate notes: `<os>` is `windows` or `ubuntu`, `<folder>` is `Reunions` or `Debats`. Separate repo `ldom1/meeting-transcripts`, ignored by the vault. Read-only for agents: write summary notes elsewhere, with a link to the transcript | OpenWhispr (mirror) |
| `inbox/insights/YYYY-MM-DD.md` | Cross-project insight reports | `/brain-audit` (`insights`) |
| `inbox/sensors/YYYY-MM-DD-<slug>.md` | Sensor drafts for rules hit in ≥ 2 sessions; the user reviews them | `/brain-audit` (`promote`) |
| `raw/` | Raw source material dropped by the user; one file, one future note | user |
| `TASKS_REVIEW.base` · `VEILLE.base` | Obsidian views: open review items · tech-watch notes | user |
| `projects/<slug>.md` | Project one-pager: idea, objectives, how it works, where (printed at session start) | `ai-dotfiles init`/`upgrade` (skeleton), `/brain-init-project` |
| `resources/operational/ai-agents/pitfalls.md` | Cross-project rules, injected every session (≤ 6,000 B and one id per rule, enforced at write time by `scripts/check-pitfalls-budget.sh`) | `/capture`, `/brain-audit` |
| `resources/operational/ai-agents/pitfalls-archive.md` | Pitfall rules archived after 90 days with no hit; not injected, searched on demand; restored when a session hits one again | `/brain-audit` (promote step 1d) |
| `resources/operational/ai-agents/archive/` | Frozen incident logs (pre-2026-09-29 pitfalls/lessons) | — |
| `resources/knowledge/{sops,patterns,homelab,operational}/` (homelab is a domain, see below) | SOPs, infra docs; `patterns/*-patterns.md` `## Rules` hold stack-specific rules (Docker, Python, deployment, observability) | `/brain-audit`, as needed |
| `resources/knowledge/<domain>/index.md` · `resources/knowledge/<domain>/{hosts,apps,sops}/` | Domain registry (repos, apps, secrets, local paths under `$LAB_ROOT`), topic map and authority order · domain notes anchored on repos, one per host, per app and per procedure (`source_repos`, `commits`, `last_verified`, `live:`). Read by `domain-brief` | user, `/capture` (Coverage) |
| `resources/knowledge/security/<concept>.md` | Generic security learning notes, one per concept (no host, IP or finding detail) | `securitypowers` `audit-report` |
| `resources/knowledge/veille/YYYY-MM-DD-<topic>.md` | Tech-watch recap notes | `veille-technique` |
| `resources/knowledge/veille-technique.md` | Veille verdict ledger | `veille-technique` |
| `_templates/` | Note templates used by `load.sh`, `/capture` and `veille-technique` | user |
| `resources/queries/archive/` | Knowledge-gap and roadmap reports | `/brain-audit` (`queries`) |
| `ontologie/{concepts,sujets,technologies}/<slug>.md` | What the owner handles, on three levels that never mix: concepts, sujets (questions to solve), technologies. Links point up; a project note links its elements in a last section `## Ontologie`. `level` is set by the owner only. A last section `## Dans le vault`, written by `scripts/ontologie.py mentions`, lists the projects and notes that name the element | user (validates), `/capture` and `/brain-audit` (propose, link, `scripts/ontologie.py`) |
| `ontologie/Concepts.base` · `ontologie/Sujets.base` · `ontologie/Technologies.base` | Obsidian views: one list for each level. `Technologies.base` shows the linked projects and their caps | user |
| `caps/` | Areas of responsibility | user |
| `meta/` | Digests, `last-maintenance.md` | `/brain-audit` |
| `meta/harness-sessions/<YYYY-MM>-<host>.jsonl` | Per-session harness metrics | SessionEnd hook |
| `archive/` | Retired notes. Move there, never delete | user |

Project memory (architecture, decisions, current state) lives in the repo at `<repo>/.claude/memory/`. `projects/<slug>/` in the vault is a mirror of it (`scripts/sync-project.sh`): edit the repo copy.

The ontologie is not loaded at session start. Read `ontologie/` on demand: to know which technologies the owner handles for a concept, which building block a project already uses, or which sujets clients ask. `scripts/ontologie.py check` verifies its links.

Notes: frontmatter `title`, `created`, `tags`, `status`. Link with `[[slug]]`: filename only, no folder, no `.md`. Backlinks and the graph only see wikilinks.

A domain (today `homelab`) is a system that several repos describe. A project note joins it with `domain: <d>`. Inside a domain, order of truth, highest first: observed live state (read-only, timestamped), default branch of the registry repos, domain notes and SOPs, `<repo>/.claude/memory/` and session logs. Report any disagreement between two sources first, with both sources, even when this order says which one wins.

Where a fact goes: any project → `pitfalls.md` or `patterns`; several repos of a domain or running it → `resources/knowledge/<domain>/` or a domain SOP; one repo → `<repo>/.claude/memory/`, except in a domain: a project with `domain: <d>` puts every durable fact in the domain, one note per app (apps, hosts and procedures each have a subfolder), and its repo memory keeps only state and decisions; now only → session log and `CONTEXT.md` `Live now`.

Order of truth, highest first: live state and git, `<repo>/.claude/memory/`, `projects/<slug>.md`, session log, insights and digests. When two sources differ, trust the higher one.

A skill is written `` `name` ``, never `[[name]]`: a skill is not a vault note, so the wikilink stays unresolved.

Vault access per tool:

- Claude Code: hooks (SessionStart and SessionEnd).
- Cursor CLI: `scripts/cursor-agent-brain.sh`.
- Mistral Vibe: `bin/vibe-brain` (sync start, context file, Vibe, sync end). Without it, `.vibe/bootstrap.md` has the agent run `sync.sh start` and `load.sh` itself.
- Cursor IDE: none. Run `/brain-load` on request.
