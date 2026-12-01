---
name: promote
description: >-
  Counts how often each pitfall rule was hit in recent session logs and drafts
  a sensor (hook, stop check, lint rule or test) for each rule hit in two or
  more sessions. It also groups `fix`/`Revert` commits of the repos in `config/brain-projects.tsv` into mistake classes, and drafts a sensor only for a class with a proof. Step 1c proposes verdicts (helped, hurt, no observed effect, confounded, inconclusive) for harness changes logged by /capture. Step 1d proposes to archive rules with no hit in 90 days, and to restore archived rules hit again. A last step asks the owner to install or reject each open draft. Writes drafts to inbox/sensors/ and never installs anything.
  Use when: "draft sensors", "turn recurring pitfalls into hooks", "which rules keep recurring", or
  after compile in a full brain-audit.
user-invocable: true
---

# brain-audit:promote

A rule that holds most of the time wants to be a sensor. This step finds the rules that recur and drafts their sensors. The user reviews each draft. Nothing installs itself. Vault references are `[[slug]]` wikilinks.

## 1 — Count

`/capture` step 4 writes one `**Pitfall hit:** [[pitfalls#^v3]]` line per Absorb or Improve verdict. Run the counter:

```bash
source ~/ai-dotfiles/skills/brain-audit/scripts/_brain_env.sh
python3 ~/ai-dotfiles/skills/brain-audit/scripts/count-pitfall-hits.py "$BRAIN_PATH" --days "${BRAIN_AUDIT_LOOKBACK_DAYS:-30}"
```

The script maps retired ids to their current id (`## Retired ids` in `pitfalls.md`). It counts distinct session logs per id. It marks an id `candidate` at 2 sessions or more. It marks `skip` an id that has a draft in `inbox/sensors/` or a `(sensor: …)` suffix on its rule. If it prints `0 candidates`, go to step 1b.

## 1b — Repo history

Fix and revert commits record mistakes that no session log names. List them for each registered repo:

```bash
source ~/ai-dotfiles/skills/brain-audit/scripts/_brain_env.sh
tail -n +2 ~/ai-dotfiles/config/brain-projects.tsv | cut -f2 | while read -r p; do
  [ -e "$p/.git" ] || continue
  echo "== $p"
  git -C "$p" log --no-merges --since="${BRAIN_AUDIT_LOOKBACK_DAYS:-30} days ago" --format='%h %s' -E --grep='^(fix|Revert)'
done
```

Group the subjects into mistake classes. A class seen twice, in any repo, is a `candidate`. Name each class and list its SHAs. Skip a class if a draft already holds one of its SHAs:

```bash
grep -l <sha> "$BRAIN_PATH"/inbox/sensors/*.md
```

## 1c — Harness changes

`/capture` writes one `**Harness changes:**` row per harness change. A row has no verdict until this step adds one. List the rows older than 7 days with no verdict:

```bash
python3 -I ~/ai-dotfiles/scripts/harness-metrics.py changes --vault "$BRAIN_PATH"
```

The output is a JSON list. A row item holds `log`, `line`, `date`, `component`, `change`, `expected` and `check`. A malformed row holds `log`, `line` and `"malformed": true`. A malformed row never gets a verdict.

List each malformed row as "fix the row in the log", with its log and line number. Ask the user to fix it. Count it as `malformed` in the report. If the list is empty, go on to step 2.

For each row:

1. Take the number that `check:` names, for the 14 days before and the 14 days after `date`. Take it from the source below.
   - Guard refusals and skill calls: read `meta/harness-sessions/*.jsonl`.
   - Rule hits: count the `**Pitfall hit:**` lines of the session logs with `count-pitfall-hits.py` (step 1). The jsonl files hold no rule hits.
2. Count the sessions on each side, and note the project mix.
3. List every other harness change dated inside that window. Find them in the session logs.
4. Propose a provisional verdict with its numbers and these confounders.

Pick the verdict word from this list:

- `helped`: the number moved the expected way, with no confounder.
- `hurt`: the number moved the opposite way, with no confounder.
- `no observed effect`: the number did not move, on 5 sessions or more on each side.
- `confounded`: another harness change falls inside the window.
- `inconclusive`: under 5 sessions on either side, or a weak signal.

If the 14-day after-window ends in the future, say so. The verdict is usually `inconclusive`.

Never write `no observed effect` on a thin sample. A before/after contrast shows correlation, not cause. Say so in the proposal.

Show the proposals to the user. Write only after approval. For each approved row, append ` · verdict: <word> (<numbers>, <today>)` to its line in the session log. Never edit the rest of the row. Skip a rejected row. It stays pending.



## 1d — Unused rules

A rule with no hit for 90 days may cost injected bytes for nothing. Archive it, with the user's approval: it leaves the injected file but stays searchable, and it comes back when a session hits it again. List the candidates:

```bash
source ~/ai-dotfiles/skills/brain-audit/scripts/_brain_env.sh
python3 ~/ai-dotfiles/skills/brain-audit/scripts/count-pitfall-hits.py "$BRAIN_PATH" --unused --days 90
```

Exit 2 means `pitfalls.md` was not found: fix `BRAIN_PATH` and run it again. A rule not committed to the vault yet counts as added today.

The script reads only `pitfalls.md` and `pitfalls-archive.md`. Each line is one of these:

- `^<id> 0 sessions -- added <date|unknown>`: an archive candidate. `has sensor` means a sensor already checks the rule.
- `... -- too new`: the rule is younger than the window. Skip it.
- `^<id> N sessions: <logs> -- restore candidate`: an archived rule that a session hit again.

Ask the user about each candidate, one rule per question, with its text, its added date and its tags. The answers are `archive` or `keep` (`restore` or `leave` for a restore candidate). Change nothing without an answer.

To archive a rule (format in `~/ai-dotfiles/skills/brain-audit/reference/pitfall-rules.md`):

1. Move its line from `pitfalls.md` to `resources/operational/ai-agents/pitfalls-archive.md`, under the same `## <section>` heading. Add the heading if it is missing.
2. Insert ` (archived YYYY-MM-DD)` just before the id.
3. Append ` ^<id>→archive` to the line under `## Retired ids` in `pitfalls.md`.
4. If `pitfalls-archive.md` does not exist, create it with the header below.

```markdown
---
title: Archived pitfalls
tags: [ai-agents, pitfalls, archive]
---

Rules moved out of [[pitfalls]] after 90 days with no hit. Never injected. Search here when a failure looks familiar; cite a hit as `[[pitfalls-archive#^id]]`. `/brain-audit` (promote step 1d) restores a rule hit again.
```

To restore a rule:

1. Move its line back under its section in `pitfalls.md`, without the `(archived …)` part.
2. Remove ` ^<id>→archive` from `## Retired ids`.

After any change, run `bash ~/ai-dotfiles/scripts/check-pitfalls-budget.sh`. It must print `ok`: an id still listed in `## Retired ids` fails as `retired id reused`.

If steps 1 to 1d found nothing, go to step 3 and report the counts, then do step 4. If only step 1c or 1d found rows, skip step 2.

## 2 — Draft

For each pitfall `candidate` from step 1, read its rule (the line ending with `^<id>` in `pitfalls.md` or a `*-patterns.md` note) and its citing logs. Write `inbox/sensors/YYYY-MM-DD-<slug>.md` with:

```markdown
---
date: YYYY-MM-DD
type: sensor-draft
pitfall: ^v3
---

# Sensor draft: <slug>

**Rule:** <the rule text>
**Cited in:** pitfall id: [[log-1]], [[log-2]] | repo class: <repo> <sha>, <sha>, …
**Kind:** PreToolUse hook | Stop check | lint rule | pytest | not mechanizable (<reason>)
**Installs at:** <file or setting where it would live>
**Proof:** pitfall id: ran <cmd> on match/not_match: <result> | repo class: fails on <sha>, passes on HEAD: <cmd> | not mechanizable: none

## Draft (≤ 40 lines)
<code>

## Examples
- match: <input the sensor must catch>
- not_match: <input the sensor must let through>
```

Pick the kind whose guarantee you can state exactly. If no sensor can check the rule, write `not mechanizable` with the reason and no code. The `pitfall:` field is how the counter finds the draft later, so keep it.

Write a draft for a repo-history class too, with `pitfall:` set to a short kebab-case class name. Keep one form per slot.

- Noise filter: grouping commit subjects is a judgment call. A repo class becomes a draft only with a proof SHA.
- No proof: report the class under `Candidates without proof` and write no draft.
- `not mechanizable` is only for a rule that no sensor can check. Never use it for an unproven class.
- Repo class: list all its SHAs in `**Cited in:**`. The SHA grep finds the draft by them.
- Repo class proof: fails on the past SHA, passes on HEAD.
- Run the proof read-only: feed the sensor `git -C <repo> show <sha>:<path>`, or `git -C <repo> diff <sha>~1 <sha>`. HEAD means that repo's HEAD. Never check out, stash or reset a registered repo.
- Pitfall id proof: run the draft code on the `match` and `not_match` examples. Name the command and the result, with no SHA.
- A `not mechanizable` draft has no code and writes `**Proof:** none`.
- Drafts written before 2.1.0 have no Proof line. Leave them as they are.

## 3 — Report

```
brain-audit:promote complete
  Window: N days · ids with hits: N
  Candidates: N · drafts written: N · skipped (draft or sensor exists, classes included): N
  Repo classes: N · with proof: N · without proof: N
  Harness changes: pending N · verdicts written N · malformed N
  Unused: N · archived N · kept N · restore candidates N · restored N
  Drafts: [[YYYY-MM-DD-<slug>]], …
  Candidates without proof: <class> (<sha>, …)
  Open drafts (no decision): N
```

The user accepts a draft by asking for it as a normal task. After it ships, add `(sensor: <hook name>)` before the rule's id in `pitfalls.md`. A rule with a sensor is a merge candidate when the budget is tight.

## 4 — Open drafts

A draft is closed when any of these is true:

- It has a `**Decision:** installed <hook or file> <YYYY-MM-DD>` or `**Decision:** rejected: <reason> <YYYY-MM-DD>` line.
- It has a `**Status:** shipped` line.
- The rule of its `pitfall:` id carries a `(sensor: …)` suffix (the `skip: has sensor` test of step 1).

List the open drafts with the same script:

```bash
source ~/ai-dotfiles/skills/brain-audit/scripts/_brain_env.sh
python3 ~/ai-dotfiles/skills/brain-audit/scripts/count-pitfall-hits.py "$BRAIN_PATH" --open-drafts
```

Each line is `<file><TAB><state>`:

- `open`: offer install, reject, or leave open.
- `accepted`: the owner chose install earlier, and no `installed` line exists. Ask if it shipped. If yes, write the `installed` line. Otherwise leave it open.
- `reject-only`: the draft is `not mechanizable`. Offer reject or leave open. Never offer install.

Ask the owner one draft at a time, oldest first, at most 5 per run. Say how many remain. Show the draft's `**Rule:**` and `**Kind:**` lines.

Write only after the answer. Append the line after the last header-field line of the draft (the last line that starts with `**`). Some drafts have no `**Proof:**` line.

- Install chosen: write `**Decision:** accepted <YYYY-MM-DD>`. The owner asks for the sensor as a normal task. Never install it here. When the sensor exists, write `**Decision:** installed <hook or file> <YYYY-MM-DD>`.
- Reject chosen: write `**Decision:** rejected: <reason> <YYYY-MM-DD>`.
- Left open: write nothing.

If the list is empty, say so.
