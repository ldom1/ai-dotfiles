---
name: veille-technique
description: Use when the user shares links, repos, articles or tools from AI / agent tech watch and wants them compared with one of their projects — "veille", "veille techno", "regarde ce repo", "compare à mon harness", "gap analysis", "ça vaut le coup d'intégrer ?" — or asks to audit a project's own skills, hooks and rules ("audit des skills", "qu'est-ce qui est redondant ?"). Not for a plain explanation of one tool with no comparison.
user-invocable: true
---

# veille-technique

Router. Goal: one reviewed verdict per component, compared with what the target project already does, and — only on approval — an integration plan. Facts over inference: every claim carries a source URL or `path:line`, or the label `inférence`.

| User says | Subskill |
|-----------|----------|
| "veille", "regarde ce repo / cet article", "ça vaut le coup d'intégrer ?", "compare à mon harness" | `veille` |
| "audit des skills", "qu'est-ce qui est redondant / cassé / obsolète ?", "note mes skills" | `audit` |
| a new element must be compared **precisely** with the target (same layer: review skill vs review skills, memory tool vs memory layer) | `audit` scoped to that layer, then `veille` with the audit artifact as baseline |

Each subskill is `skills/<name>/SKILL.md` under this skill's root (`~/ai-dotfiles/skills/veille-technique/`). Claude Code exposes them as `veille-technique:<name>`; Cursor CLI and Mistral Vibe only see this router, so read the file at that path instead — don't report the subskill as missing.

The steps below are shared. A subskill replaces only its own **Analyse** step.

Gates: stop at the end of steps 0, 3 and 4. Never chain them.

## 0. Cadrage — gate

`grill-me` style: one question at a time, a recommended answer each, skip a question the user already answered.

1. **Mode.** `veille`, `audit`, or `audit` then `veille` (third table row).
2. **Target project.** Recommend the current one: `bash ~/ai-dotfiles/skills/brain-load/scripts/load.sh --slug-only`. Several targets are allowed (e.g. a personal harness and an enterprise kit); each gets its own fit column.
3. **Question behind the request.** What the user hopes to gain, and any hard constraint (no MCP, no new dependency, EU hosting, …).

Restate the three answers in one line, then stop.

## 1. Baseline (read-only)

```bash
BP=$(grep -m1 '^BRAIN_PATH=' ~/ai-dotfiles/config/brain.env | cut -d= -f2 | tr -d '"')
sed -n '1,80p' "$BP/projects/<slug>.md"                          # idea, how it works
ls <repo>/.claude/memory/ 2>/dev/null && sed -n '1,60p' <repo>/.claude/memory/CONTEXT.md
grep -n '^|' <repo>/README.md | sed -n '1,40p'                   # skill / feature table
grep -n '<slug>' "$BP/resources/knowledge/veille-technique.md"   # past verdicts for this target
```

Then run `brain-search` with the component names: a past verdict or prompt on the same item changes the analysis.

### 1b. Captures ciblées (Notion)

The notion-pilot bot lets the owner mark a Telegram capture "à tester pour <slug>". It writes the relation `Cible` (→ the `Projets dev` targets database). List the open ones for the target project with the Notion MCP `notion-query-data-sources`, SQL mode, on the captures data source `collection://3456c451-9465-8055-b6e9-000b7961d10f`:

- keep rows whose `Cible` contains the target's `Projets dev` row and whose `Veille cible faite` is unchecked;
- skip rows whose `Status` is not `Analysed`: the Notion agent has not linked them yet, they come back next run;
- group the rest by linked meta-page (`Tools` or `Data & Tech`): one component per meta-page, whatever the number of captures.

Add these components to the analysis. Never read or write Tools `Statut test`: it is the tool's global status, `Cible` is the per-project intent.

## 2. Analyse

Follow the subskill. Both produce one block per component in this shape, ≤ 300 words, sourced:

```markdown
## <composant>
**Mécanisme :** what it does and where it runs (hook, skill, MCP, CLI, service). Not marketing.
**Affirmations vs preuves :** each measured claim with its source and measurement conditions; unmeasured claims labelled.
**Coût :** install, dependencies, tokens, maintenance, lock-in, licence.
**Déjà couvert par :** <existing skill / hook / rule of the target>, or "rien".
**Écart :** what it does that the target does not.
**Conflit :** which existing mechanism it duplicates or contradicts.
```

Verify one claim per source yourself before synthesis (pitfall ^v10): a README promise or a `WebFetch` paraphrase is not a measurement. Fetch the raw file for the exact wording.

## 3. Rapport (artifact, en français) — gate

Call the `guide` of the `claude-artifacts` MCP server, then publish one HTML artifact in French (icon `report`).

Title: `Veille technique <sujet> <YYYY-MM-DD>` or `Audit technique <sujet> <YYYY-MM-DD>`. Pick `<sujet>` by this rule:

| Studied | `<sujet>` | Example |
|---|---|---|
| One tool, repo, paper or article | The object's own name, as its authors write it. Not the URL, not the owner. | `Veille technique Harness² 2026-10-26` |
| Several sources on one theme | The theme in 2–4 French words | `Veille technique mémoire d'agent 2026-10-19` |
| A whole target project | The target slug | `Audit technique ai-dotfiles 2026-10-19` |
| One layer of a target | Slug, then the layer | `Audit technique ai-dotfiles hooks 2026-10-19` |

Two runs on the same day must not share a title: add a distinguishing word to `<sujet>`.

Under the title, before any section: a link to each studied source (repo, article, paper), with its name as link text. Audit: the target repo or path.

Sections, in this order:

1. **TL;DR** — 5 to 7 bullets for a human reader. Together they hold every important finding: what was studied, the verdict count, each Adopter or Adapter with its smallest change, the key measured claim with its conditions, the main risk or open question. One full sentence per bullet, ≤ 25 words. No jargon without a gloss.
2. **Description** — what was studied, ≤ 150 words, before any verdict. Veille: what the object is and its purpose, who makes it, licence, maturity (first and last release, activity), how it works in 3–5 sentences, and its headline claim. Audit: the target, the layers and number of components audited, and why.
3. **Verdict** — one table row per component: `Composant | Verdict | Plus petit changement | Cible | Effort S/M/L`. Verdict vocabulary comes from the subskill.
4. **Par composant** — the step-2 block, plus the fit: which target and which layer (règle, skill, hook, capteur, MCP).
5. **Transversal** — overlaps between components, and what they say together about the target.
6. **Questions ouvertes** — what blocks a verdict.
7. **Sources** — numbered URLs or `path:line`.

Give the URL and ask the user to review. Stop. Apply review comments to the artifact (same `file_path`) until the user approves the verdicts.

## 4. Trace — gate

1. Write one recap note: `$BP/resources/knowledge/veille/<YYYY-MM-DD>-<sujet-slug>.md`, from `$BP/_templates/veille-recap.md`.
   - Frontmatter: verdict counts, `artifact` URL, `cible` links, `statut`, `revoir` (earliest dated Surveiller).
   - Body: the artifact's TL;DR bullets as they are, the **Choix** table (component, verdict, smallest change or reason), **Impacts** per target, **À revoir**, **Sources**.
   - `VEILLE.base` at the vault root lists the notes. Nothing else to update.
2. Append one row per component to `$BP/resources/knowledge/veille-technique.md` (create it with the header on first use). The last column links the recap note:

```markdown
| Date | Composant | Verdict | Cible | Récap |
|---|---|---|---|---|
| 2026-10-19 | pstack `why` | Adapter | ai-dotfiles | [[2026-10-19-pstack-shunt-thermo]] |
```

For components that came from step 1b, in this order:
1. Before you append a row, `grep` the ledger for the same component and target. If the row exists (a retry after a partial failure), do not write it again.
2. After the row is written, check `Veille cible faite` on every grouped capture (Notion MCP `notion-update-page`). Never check it before the ledger row exists.

When an Adopter or Adapter ships, in this session or a later one, add the commit to the recap note: one **Impacts** line (change, short hash, PR, date), the hash in `commits`, and `statut: intégré` when nothing is left. This note answers "why did this change?" from a commit.

Ask: "Plan d'intégration pour les composants retenus ?" Stop. **No**, or nothing to integrate: done.

## 5. Plan d'intégration

**REQUIRED SUB-SKILL:** `superpowers:writing-plans`. Save the plan in the vault, not in `docs/`: `$BP/inbox/daily/plans/<target-slug>/<YYYY-MM-DD>-<topic>-plan.md`. Scope it to the **Plus petit changement** column. New dependency: apply the established-package rule of `AGENTS.md`; ask only for a little-known one, or for any dependency added to the harness. Code follows `ponytail`; prose follows the docs style in `AGENTS.md`.

## Done when

- The artifact URL is in chat and the user approved the verdicts.
- The recap note exists, and the ledger has one row per component that links it.
- Either the user declined a plan, or the plan file exists in the vault.

## Common mistakes

- Opening the artifact on the verdict table: the reader does not yet know what was studied. TL;DR and Description come first.
- Analysing the source before the baseline: produces "new" features the target already has.
- Repeating the source's own numbers ("90% fewer tokens") without the measurement conditions.
- Writing the plan into the artifact: the artifact is the analysis; the plan lives in the vault.
- One verdict per source instead of per component: a repo often holds one Adopter and ten Ignorer.
