#!/usr/bin/env python3
"""harness-metrics.py: one JSON record per Claude Code session, from its transcript.

  session (--id ID | TRANSCRIPT) [--compact]
      print the record (JSON, or one line)
  append TRANSCRIPT --vault PATH [--host NAME] [--reason R]
      write or replace the record in <vault>/meta/harness-sessions/<YYYY-MM>-<host>.jsonl
  history --vault PATH [--projects DIR] [--skill-log FILE] [--check-log FILE]
      one JSON aggregate over all transcripts, the skill log and the vault
  changes --vault PATH [--days 7]
      JSON list of /capture harness-change rows older than --days with no verdict,
      and of malformed rows

Stdlib only. The record holds names, counts, durations, cost, ids and repo-relative paths.
It never holds prompts, replies, tool inputs, file contents or hook message text.
"""

import argparse
import glob
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from typing import Any

# Refusal prefix (after "PreToolUse:<tool> hook error: ") -> guard name. Only the name is stored.
GUARDS = {
    "local-ci merge guard:": "merge-guard",
    "Commit message format invalid": "commit-scope",
    'Scope "': "commit-scope",
    "hardline-check ": "hardline",
}
HOOK_PREFIX = re.compile(r"^PreToolUse:\S+ hook error: ")
RULE_ID = re.compile(r"\^([a-z]\d+)\b")
RULE_DEF = re.compile(r"\^([a-z]\d+)\s*$")  # a definition ends its line; references do not
# `^v2→^v1` retired-id mapping, not a definition
RETIRED = re.compile(r"\^[a-z]\d+\s*→\s*\^[a-z]\d+")
EDIT_TOOLS = ("Edit", "Write", "MultiEdit")
REPO_DIR = Path(__file__).resolve().parents[1]
RULE_FILES = ("resources/operational/ai-agents/pitfalls.md", "resources/knowledge/patterns")
HOOK_CONFIGS = (".claude/settings.json.tpl", ".cursor/hooks.json", ".vibe/user-hooks.toml")
HOOK_COMMAND = re.compile(r'^\s*"?command"?\s*[:=]')
INSTALLS_AT = re.compile(r"\*\*Installs at:\*\*\s*`([^`\n]+)`")
SHIPPED = re.compile(r"^\*\*Status:\*\*\s*shipped", re.MULTILINE)
# a user-typed /skill: no Skill tool_use
SLASH_COMMAND = re.compile(r"<command-name>/([^<\s]+)</command-name>")


def _roots() -> tuple:
    """The repo root and the vault root, each with a trailing slash."""
    repo = os.environ.get("AI_DOTFILES") or os.path.expanduser("~/ai-dotfiles")
    return repo.rstrip("/") + "/", (os.environ.get("BRAIN_PATH") or "").rstrip("/") + "/"


def harness_path(path: str) -> str | None:
    """Repo-relative path when `path` is a harness file.

    A harness file is a repo file, the vault pitfalls note or a pattern note.
    """
    repo, vault = _roots()
    if path.startswith(repo):
        return path[len(repo) :]
    if len(vault) > 1 and path.startswith(vault):
        rel = path[len(vault) :]
        if rel.endswith("pitfalls.md") or rel.startswith("resources/knowledge/patterns/"):
            return rel
    return None


def _text(content: object) -> str:
    """The text of a message content (a string, or a list of text blocks)."""
    if isinstance(content, list):
        return "".join(b.get("text", "") for b in content if isinstance(b, dict))
    return content if isinstance(content, str) else ""


def _parse_line(line: str) -> dict | None:
    """The JSON object of a transcript line, or None when it is not one."""
    try:
        record = json.loads(line)
    except ValueError:
        return None
    return record if isinstance(record, dict) else None


def _is_human_turn(r: dict, content: object) -> bool:
    """A user record that holds a human prompt, not a tool result."""
    # Injected skill bodies (isMeta) and task notifications are user records, not user turns.
    human = not r.get("isMeta") and (r.get("origin") or {}).get("kind", "human") == "human"
    return bool(
        human
        and (
            isinstance(content, str)
            or (
                isinstance(content, list)
                and any(isinstance(x, dict) and x.get("type") != "tool_result" for x in content)
            )
        )
    )


def _fold_user(r: dict, content: object, acc: dict) -> None:
    """Count a human turn and its slash commands; sort the refusals of its tool results."""
    if _is_human_turn(r, content):
        acc["turns"] += 1
    acc["commands"].update(SLASH_COMMAND.findall(_text(content)))
    for x in content if isinstance(content, list) else []:
        if isinstance(x, dict) and x.get("type") == "tool_result" and x.get("is_error"):
            _refusal(_text(x.get("content")), acc)


def _fold_assistant(content: list, acc: dict, is_main: bool, seen: set) -> None:
    """Count each tool_use block of an assistant record once."""
    for x in content:
        if isinstance(x, dict) and x.get("type") == "tool_use" and x.get("id") not in seen:
            seen.add(x.get("id"))
            _tool_use(x, acc, is_main)


def _fold_record(r: dict, acc: dict, is_main: bool, seen: set) -> None:
    """Fold one transcript record into `acc`."""
    t = r.get("type")
    message = r.get("message")
    content = (message if isinstance(message, dict) else {}).get("content")
    if t == "assistant" and isinstance(content, list):
        _fold_assistant(content, acc, is_main, seen)
    elif (
        t == "attachment" and is_main and (r.get("attachment") or {}).get("type") == "skill_listing"
    ):
        acc["skill_names"].update(r["attachment"].get("names") or [])
    elif t == "user" and is_main:
        _fold_user(r, content, acc)


def _scan(path: Path, acc: dict, is_main: bool) -> None:
    """Fold one transcript file into `acc`. Unparseable lines count in acc['bad']."""
    seen: set = set()  # JSONL writes one line per streamed block: a tool_use id counts once
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            r = _parse_line(line)
            if r is None:
                acc["bad"] += 1
                continue
            if is_main:
                acc["records"].append(r)
            _fold_record(r, acc, is_main, seen)


def _rule_defs(text: object) -> set:
    """The rule ids that a text defines (an id ending a line, not retired)."""
    lines = str(text or "").splitlines()
    return {m[1] for ln in lines if not RETIRED.search(ln) and (m := RULE_DEF.search(ln))}


def _tool_use(x: dict, acc: dict, is_main: bool) -> None:
    """Count one tool_use block: tool, skill, agent, MCP server, harness edit and rule."""
    name, inp = x.get("name") or "?", x.get("input") or {}
    acc["tools" if is_main else "sub"][name] += 1
    if is_main and name == "Skill":
        acc["skills"][inp.get("skill") or "?"] += 1
        if inp.get("skill") == "capture":
            acc["captured"] = True
    elif is_main and name in ("Agent", "Task"):
        acc["agents"][inp.get("subagent_type") or "general-purpose"] += 1
    elif is_main and name.startswith("mcp__"):
        acc["mcp"][name.split("__")[1]] += 1
    fp = inp.get("file_path")
    if name in EDIT_TOOLS and isinstance(fp, str):
        if "/inbox/daily/implementation/" in fp:
            acc["captured"] = True
        rel = harness_path(fp)
        if rel:
            acc["edits"].add(rel)
            if name == "Edit" and (rel.endswith("pitfalls.md") or "/patterns/" in "/" + rel):
                acc["rules"].update(
                    _rule_defs(inp.get("new_string")) - _rule_defs(inp.get("old_string"))
                )


def _refusal(text: str, acc: dict) -> None:
    """Count a refused tool call: a permission prompt, or a hook guard by name."""
    if text.startswith("Permission to use "):
        acc["perm"] += 1
    elif HOOK_PREFIX.match(text):
        body = HOOK_PREFIX.sub("", text, count=1)
        acc["hooks"][next((g for p, g in GUARDS.items() if body.startswith(p)), "other")] += 1


def _ts(s: object) -> datetime | None:
    """The datetime of an ISO timestamp, or None."""
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


def parse_session(transcript: Path | str) -> dict:
    """The session record of a transcript and its subagent transcripts."""
    transcript = Path(transcript)
    acc: dict[str, Any] = {
        "bad": 0,
        "records": [],
        "turns": 0,
        "skills": Counter(),
        "agents": Counter(),
        "mcp": Counter(),
        "tools": Counter(),
        "sub": Counter(),
        "hooks": Counter(),
        "perm": 0,
        "captured": False,
        "edits": set(),
        "rules": set(),
        "commands": Counter(),
        "skill_names": set(),
    }
    status = "ok"
    try:
        _scan(transcript, acc, True)
        for sub in sorted(glob.glob(str(transcript.with_suffix("") / "subagents" / "*.jsonl"))):
            _scan(Path(sub), acc, False)
    except OSError:
        status = "failed"
    # Built-ins (/clear, /compact) are not in the session's skill listing;
    # without a listing, keep all.
    for cmd, n in acc["commands"].items():
        if not acc["skill_names"] or cmd in acc["skill_names"]:
            acc["skills"][cmd] += n
            acc["captured"] |= cmd == "capture"
    recs = acc["records"]
    if status == "ok" and not recs:
        status = "failed"
    elif acc["bad"]:
        status = "partial"
    cost: dict[str, Any] = next((r for r in reversed(recs) if r.get("type") == "cost-state"), {})
    stamps = [t for t in (_ts(r.get("timestamp")) for r in recs) if t]
    if cost.get("totalDuration") is not None:
        duration = round(cost["totalDuration"] / 1000)
    else:
        duration = round((stamps[-1] - stamps[0]).total_seconds()) if len(stamps) > 1 else 0
    first = recs[0] if recs else {}
    cwd = next((r["cwd"] for r in recs if r.get("cwd")), "")
    return {
        "session_id": first.get("sessionId") or transcript.stem,
        "date": next(
            (r["timestamp"] for r in recs if r.get("timestamp")),
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
        ),
        "project": os.path.basename(cwd.rstrip("/")),
        "host": socket.gethostname(),
        "tool": "claude-code",
        "duration_s": duration,
        "user_turns": acc["turns"],
        "cost_usd": cost.get("totalCostUSD"),
        "tokens": {
            m: (u.get("inputTokens") or 0) + (u.get("outputTokens") or 0)
            for m, u in (cost.get("modelUsage") or {}).items()
        },
        "skills": dict(acc["skills"]),
        "mcp": dict(acc["mcp"]),
        "agents": dict(acc["agents"]),
        "tools": dict(acc["tools"]),
        "subagent_tools": dict(acc["sub"]),
        "hook_refusals": dict(acc["hooks"]),
        "permission_refusals": acc["perm"],
        "captured": acc["captured"],
        "harness_edits": sorted(acc["edits"]),
        "rules_added": sorted(acc["rules"]),
        "reason": None,
        "metrics_status": status,
    }


def append_record(record: dict, vault: Path, host: str) -> Path:
    """Write the record in the month file of the vault, replacing the line of its session id."""
    target = Path(vault) / "meta" / "harness-sessions" / f"{record['date'][:7]}-{host}.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = target.read_text(encoding="utf-8").splitlines() if target.exists() else []
    new = json.dumps(record, ensure_ascii=False)
    for i, line in enumerate(lines):
        try:
            same = json.loads(line).get("session_id") == record["session_id"]
        except (ValueError, AttributeError):
            same = False
        if same:
            lines[i] = new
            break
    else:
        lines.append(new)
    tmp_name = ""
    try:
        # closed before the rename: NTFS (drvfs) cannot rename or unlink an open file
        with tempfile.NamedTemporaryFile(
            "w", dir=target.parent, delete=False, suffix=".tmp", encoding="utf-8"
        ) as tmp:
            tmp_name = tmp.name
            tmp.write("\n".join(lines) + "\n")
        os.replace(tmp_name, target)
    except BaseException:
        if tmp_name:
            Path(tmp_name).unlink(missing_ok=True)
        raise
    return target


def _leaf(value: object, label: str, source: str) -> dict:
    """A measured value with its label and its source."""
    return {"value": value, "label": label, "source": source}


def _tally(records: list, key: str) -> dict:
    """The sum of the counters `key` of all records, most common first."""
    total: Counter[str] = Counter()
    for r in records:
        total.update(r[key])
    return dict(total.most_common())


def _counts(records: list, key: str, label: str) -> dict:
    """The total and the by-name counts of the counters `key`."""
    return {
        "total": _leaf(sum(_tally(records, key).values()), label, "transcripts"),
        "by_name": _leaf(_tally(records, key), label, "transcripts"),
    }


def _skill_log(path: Path, window: dict) -> dict:
    """Aggregate the skill usage log."""
    src = f"skill-usage.log ({path.name})"
    label = "mesuré" if path.exists() else "incomplet"
    rows = []
    for line in (
        path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else []
    ):
        parts = line.split()
        if len(parts) >= 2:
            rows.append((parts[0][:10], parts[1], parts[2] if len(parts) > 2 else "untagged"))
    inside = [r for r in rows if window["from"] and window["from"] <= r[0] <= window["to"]]
    days = sorted(r[0] for r in rows)
    return {
        "range": {"from": days[0] if days else None, "to": days[-1] if days else None},
        "total": _leaf(len(rows), label, src),
        "in_window": _leaf(len(inside), label, src),
        "by_month": _leaf(dict(sorted(Counter(r[0][:7] for r in rows).items())), label, src),
        "by_source": _leaf(dict(Counter(r[2] for r in rows).most_common()), label, src),
        "by_skill_in_window": _leaf(dict(Counter(r[1] for r in inside).most_common()), label, src),
    }


def _session_logs(vault: Path, window: dict) -> dict:
    """Aggregate the pitfall hits of the session logs inside the window."""
    files = hits = 0
    by_rule: Counter[str] = Counter()
    for f in glob.glob(str(vault / "inbox/daily/implementation/**/*.md"), recursive=True):
        day = os.path.basename(f)[:10]
        if not (window["from"] and window["from"] <= day <= window["to"]):
            continue
        files += 1
        for line in Path(f).read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("**Pitfall hit:**"):
                hits += 1
                by_rule.update(RULE_ID.findall(line))
    src = "inbox/daily/implementation/**/*.md"
    return {
        "files": _leaf(files, "mesuré", src),
        "pitfall_hits": _leaf(hits, "mesuré", src),
        "hits_by_rule": _leaf(dict(by_rule.most_common()), "mesuré", src),
    }


RULES_CMD = (
    f"git log --reverse -p -- {' '.join(RULE_FILES)}; rule definitions only (id ending a line); "
    "a rule moved between files in one commit is neutral, "
    "across commits it counts removed then added"
)


def _rules_git_log(vault: Path) -> str | None:
    """The patch history of the rule files of the vault, or None when it is not a repo."""
    try:
        if not (vault / ".git").exists():
            raise OSError("not a repo root")
        return subprocess.run(
            [
                "git",
                "-C",
                str(vault),
                "log",
                "--reverse",
                "--format=%x00%ad",
                "--date=short",
                "-p",
                "--",
                *RULE_FILES,
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def _rule_changes(out: str) -> tuple[list[str], list[str]]:
    """The commit dates of each rule addition and removal in a patch history."""
    seen: set[str] = set()
    present: set[str] = set()
    added: list[str] = []
    removed: list[str] = []
    for chunk in out.split("\0")[1:]:
        day, _, diff = chunk.partition("\n")
        lines = [
            ln
            for ln in diff.splitlines()
            if ln.startswith(("+", "-")) and not ln.startswith(("+++", "---"))
        ]
        plus, minus = (
            {
                m[1]
                for ln in lines
                if ln[0] == c and not RETIRED.search(ln) and (m := RULE_DEF.search(ln))
            }
            for c in "+-"
        )
        added += [day] * len(plus - seen)
        removed += [day] * len((minus - plus) & present)
        seen |= plus
        present = (present | plus) - (minus - plus)
    return added, removed


def _rules(vault: Path, window: dict) -> dict:
    """Count the rules added and removed in the vault history, in total and inside the window."""
    out = _rules_git_log(vault)
    if out is None:
        bad = _leaf(None, "incomplet", RULES_CMD)
        return {k: bad for k in ("added", "removed", "added_in_window", "removed_in_window")}
    added, removed = _rule_changes(out)

    def inside(days: list[str]) -> int:
        return sum(1 for d in days if window["from"] and window["from"] <= d <= window["to"])

    return {
        "added": _leaf(len(added), "mesuré", RULES_CMD),
        "removed": _leaf(len(removed), "mesuré", RULES_CMD),
        "added_in_window": _leaf(inside(added), "mesuré", RULES_CMD),
        "removed_in_window": _leaf(inside(removed), "mesuré", RULES_CMD),
    }


def _sensors(vault: Path) -> dict:
    """Count the sensor drafts, the shipped ones and the hook commands of the configs."""
    drafts = (
        [p for p in (vault / "inbox/sensors").glob("*") if p.is_file()]
        if (vault / "inbox/sensors").is_dir()
        else []
    )
    promoted = 0
    for p in drafts:
        text = p.read_text(encoding="utf-8", errors="replace")
        # a draft that extends an existing file is not shipped: needs the status too
        m = INSTALLS_AT.search(text)
        # absolute stays absolute
        promoted += bool(
            SHIPPED.search(text) and m and (REPO_DIR / os.path.expanduser(m[1])).is_file()
        )
    hook_commands = sum(
        1
        for c in HOOK_CONFIGS
        if (REPO_DIR / c).is_file()
        for ln in (REPO_DIR / c).read_text(encoding="utf-8", errors="replace").splitlines()
        if HOOK_COMMAND.match(ln)
    )
    return {
        "drafts": _leaf(len(drafts), "mesuré", "inbox/sensors/*"),
        "promoted": _leaf(
            promoted,
            "mesuré",
            "inbox/sensors/* with **Status:** shipped and an existing **Installs at:** file",
        ),
        "hook_commands": _leaf(
            hook_commands, "mesuré", "lines with `command` in " + ", ".join(HOOK_CONFIGS)
        ),
    }


def _pair_questions(text: str) -> list[tuple[int, int | None]]:
    """(enter epoch, seconds to the leave, None if unanswered) for each question of the log."""
    open_at: dict[str, int] = {}
    asked: list[tuple[int, int | None]] = []
    for line in text.splitlines():
        f = line.split("\t")
        if len(f) < 3 or not f[0].isdigit():
            continue
        t, sid, kind = int(f[0]), f[1], f[2]
        if kind == "enter":
            if sid in open_at:  # entered again with no leave in between: the first is unanswered
                asked.append((open_at[sid], None))
            open_at[sid] = t
        elif kind == "leave" and sid in open_at:
            start = open_at.pop(sid)
            asked.append((start, t - start))
    asked += [(t, None) for t in open_at.values()]
    return asked


def _epoch_day(t: int) -> str:
    """The UTC date of an epoch."""
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")


def _review_questions(log: Path | None, window: dict) -> dict:
    """Questions the agent put to the user, from the check log of bin/aif-agent-hook.

    A log line is: epoch, session, enter|leave, ask.
    An enter pairs with the next leave of the same session; one with no leave is unanswered.
    """
    src = "aif-check.log"
    keys = ("count", "active_days", "per_active_day", "median_response_s", "unanswered")
    try:
        text = Path(log).read_text(encoding="utf-8", errors="replace") if log else None
    except OSError:
        text = None
    if text is None:  # no log given, or never written
        return {k: _leaf(None, "absent", src) for k in keys}
    asked = _pair_questions(text)
    if window["from"] and window["to"]:
        asked = [a for a in asked if window["from"] <= _epoch_day(a[0]) <= window["to"]]
    answers = [d for _, d in asked if d is not None]
    n_days = len({_epoch_day(t) for t, _ in asked})
    vals = (
        len(asked),
        n_days,
        round(len(asked) / n_days, 2) if n_days else None,
        median(answers) if answers else None,
        len(asked) - len(answers),
    )
    return {k: _leaf(v, "mesuré", src) for k, v in zip(keys, vals)}


def history(
    projects_dir: Path, skill_log: Path, vault: Path, check_log: Path | None = None
) -> dict:
    """One aggregate over every main transcript, the skill log and the vault.

    Subagent transcripts are not sessions.
    """
    recs = [parse_session(p) for p in sorted(glob.glob(os.path.join(projects_dir, "*", "*.jsonl")))]
    failed = sum(1 for r in recs if r["metrics_status"] == "failed")
    recs = [r for r in recs if r["metrics_status"] != "failed"]
    days = sorted(r["date"][:10] for r in recs)
    window = {"from": days[0] if days else None, "to": days[-1] if days else None}
    n, captured = len(recs), sum(r["captured"] for r in recs)
    lab = "incomplet" if failed or any(r["metrics_status"] == "partial" for r in recs) else "mesuré"
    costs = [r["cost_usd"] for r in recs if r["cost_usd"] is not None]
    return {
        "window": window,
        "sessions": {
            "count": _leaf(n, lab, "transcripts"),
            "unreadable": _leaf(failed, "mesuré", "transcripts"),
            "partial": _leaf(
                sum(r["metrics_status"] == "partial" for r in recs), "mesuré", "transcripts"
            ),
            "user_turns": _leaf(sum(r["user_turns"] for r in recs), lab, "transcripts"),
            "duration_s": _leaf(sum(r["duration_s"] for r in recs), lab, "transcripts"),
            "cost_usd": _leaf(
                round(sum(costs), 2),
                "mesuré" if len(costs) == n and lab == "mesuré" else "incomplet",
                "transcripts",
            ),
            "by_project": _leaf(
                dict(Counter(r["project"] for r in recs).most_common()), lab, "transcripts"
            ),
        },
        "capture_rate": _leaf(
            round(captured / n, 3) if n else None,
            "incomplet",
            "transcripts: sessions with a capture skill call or an implementation-log write;"
            " a log written through Bash is unseen, so a lower bound",
        ),
        "skills": _counts(recs, "skills", lab),
        "mcp": _counts(recs, "mcp", lab),
        "agents": _counts(recs, "agents", lab),
        "hook_refusals": {
            **_counts(recs, "hook_refusals", lab),
            "by_guard": _leaf(_tally(recs, "hook_refusals"), lab, "transcripts"),
            "permission": _leaf(sum(r["permission_refusals"] for r in recs), lab, "transcripts"),
        },
        "skill_log": _skill_log(Path(skill_log), window),
        "session_logs": _session_logs(Path(vault), window),
        "rules": _rules(Path(vault), window),
        "sensors": _sensors(Path(vault)),
        "harness_sessions": _leaf(
            sum(
                1
                for f in glob.glob(str(Path(vault) / "meta/harness-sessions/*.jsonl"))
                for ln in Path(f).read_text(encoding="utf-8", errors="replace").splitlines()
                if ln.strip()
            ),
            "mesuré",
            "meta/harness-sessions/*.jsonl",
        ),
        "review_questions": _review_questions(check_log, window),
    }


# Same row regex as skills/capture/scripts/check_log.py
# (separate plugins, no shared import): keep both in sync.
LABEL = re.compile(r"\*\*[^*]+:\*\*")
ROW = re.compile(r"^- (.+?) · (.+?) · expected: (.+?) · check: (.+?)(?: · (verdict: .+))?$")


def pending_changes(vault: Path, min_age_days: int = 7) -> list:
    """Harness-change rows at least `min_age_days` old with no verdict.

    Every malformed row is listed too, whatever its age.
    """
    cutoff = (datetime.now(timezone.utc) - timedelta(days=min_age_days)).strftime("%Y-%m-%d")
    out = []
    for log in sorted(Path(vault).glob("inbox/daily/implementation/*/*.md")):
        date = log.name[:10]
        if not re.match(r"\d{4}-\d{2}-\d{2}-", log.name):
            continue
        in_rows = False
        for n, line in enumerate(log.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if line.startswith("**Harness changes:**"):
                in_rows = True
            elif line.startswith("## ") or LABEL.match(line):
                # next label or heading ends the block; blank lines do not
                in_rows = False
            elif in_rows and line.startswith("- "):
                m = ROW.match(line)
                if not m:
                    out.append({"log": str(log), "line": n, "malformed": True})
                elif not m.group(5) and date <= cutoff:
                    out.append(
                        {
                            "log": str(log),
                            "line": n,
                            "date": date,
                            "component": m.group(1),
                            "change": m.group(2),
                            "expected": m.group(3),
                            "check": m.group(4),
                        }
                    )
    return out


def compact(record: dict) -> str:
    """The one-line summary of a session record."""
    cost = record["cost_usd"]
    return (
        f"{record['session_id'][:8]} {record['date'][:10]} {record['project']} "
        f"{round(record['duration_s'] / 60)}min {f'${cost:.2f}' if cost is not None else '$?'} "
        f"turns={record['user_turns']} skills={sum(record['skills'].values())} "
        f"agents={sum(record['agents'].values())} mcp={sum(record['mcp'].values())} "
        f"refused={sum(record['hook_refusals'].values())}h/{record['permission_refusals']}p "
        f"captured={'yes' if record['captured'] else 'no'} edits={len(record['harness_edits'])} "
        f"rules={len(record['rules_added'])} {record['metrics_status']}"
    )


def _find(session_id: str) -> Path | None:
    """The transcript of a session id, or None."""
    root = os.environ.get("CLAUDE_PROJECTS_DIR") or os.path.expanduser("~/.claude/projects")
    hits = glob.glob(os.path.join(root, "*", f"{session_id}.jsonl"))
    return Path(hits[0]) if hits else None


def main(argv: list[str] | None = None) -> int:
    """Run the session, append, history or changes command."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("session")
    s.add_argument("transcript", nargs="?")
    s.add_argument("--id")
    s.add_argument("--compact", action="store_true")
    a = sub.add_parser("append")
    a.add_argument("transcript")
    a.add_argument("--vault", required=True)
    a.add_argument("--host", default=socket.gethostname())
    a.add_argument("--reason")
    h = sub.add_parser("history")
    h.add_argument("--vault", required=True)
    h.add_argument(
        "--projects", default=os.environ.get("CLAUDE_PROJECTS_DIR") or "~/.claude/projects"
    )
    h.add_argument("--skill-log", default="~/.claude/skill-usage.log")
    h.add_argument("--check-log", default="~/.claude/logs/aif-check.log")
    c = sub.add_parser("changes")
    c.add_argument("--vault", required=True)
    c.add_argument("--days", type=int, default=7)
    args = ap.parse_args(argv)
    if args.cmd == "changes":
        print(
            json.dumps(pending_changes(Path(args.vault), args.days), ensure_ascii=False, indent=1)
        )
        return 0
    if args.cmd == "history":
        agg = history(
            Path(args.projects).expanduser(),
            Path(args.skill_log).expanduser(),
            Path(args.vault),
            Path(args.check_log).expanduser(),
        )
        print(json.dumps(agg, ensure_ascii=False, indent=1))
        return 0
    if args.cmd == "session":
        path = _find(args.id) if args.id else Path(args.transcript) if args.transcript else None
        if path is None:
            print(
                "harness-metrics: transcript not found (give TRANSCRIPT or a known --id)",
                file=sys.stderr,
            )
            return 2
        rec = parse_session(path)
        print(compact(rec) if args.compact else json.dumps(rec, ensure_ascii=False))
    else:
        rec = parse_session(Path(args.transcript))
        rec["host"], rec["reason"] = args.host, args.reason
        append_record(rec, Path(args.vault), args.host)
    return 0


if __name__ == "__main__":
    sys.exit(main())
