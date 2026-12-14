#!/usr/bin/env python3
"""Replay past Claude Code Bash calls through hardline-check.py and the template ask list.

Usage: replay-bash-rules.py [--days N]   (default 14; read-only)
- Input: main transcripts ~/.claude/projects/*/*.jsonl. Subagent transcripts
  ~/.claude/projects/*/<session>/subagents/*.jsonl are counted in a separate column.
- Dedupe: by tool_use.id (one call can span several JSONL lines).
  Lines without a tool_use block are ignored.
- Active day: a UTC date with >= 1 Bash tool_use in a main transcript.
- Prompt: an "ask" from the hook's classify(), or else a template Bash(...) ask rule
  that matches a simple command (approximation of Claude Code's own matcher).
  Denies are counted apart: they never prompt.
- Output: prompts per rule, per session and per day,
  then every prompt and deny with an empty label column.
"""

import argparse
import collections
import datetime as dt
import fnmatch
import importlib.util
import json
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]


def load_hook() -> ModuleType:
    """Import .claude/hooks/hardline-check.py as a module."""
    spec = importlib.util.spec_from_file_location(
        "hardline", ROOT / ".claude/hooks/hardline-check.py"
    )
    if spec is None or spec.loader is None:
        raise ImportError("cannot load hardline-check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HOOK = load_hook()
ASK = [
    r[5:-1]
    for r in json.loads((ROOT / ".claude/settings.json.tpl").read_text(encoding="utf-8"))[
        "permissions"
    ].get("ask", [])
    if r.startswith("Bash(")
]


def settings_ask(cmd):
    """The ("ask", rule, "") of the first template ask rule matching cmd, else None."""
    stripped, bodies = HOOK.strip_heredocs(cmd)
    try:
        cmds = HOOK.commands(stripped)
    except ValueError:
        return None
    for c in cmds:
        prog, args, _ = HOOK.resolve(c, bodies)
        text = " ".join([prog] + args)
        for pat in ASK:
            if fnmatch.fnmatchcase(text, pat) or text == pat.removesuffix(" *"):
                return ("ask", f"settings:{pat}", "")
    return None


def calls(days):
    """The unique Bash calls of the last `days` days: (source, session, day, command)."""
    since, seen = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days), {}
    base = Path.home() / ".claude" / "projects"
    for src, pattern in (("main", "*/*.jsonl"), ("subagent", "*/*/subagents/*.jsonl")):
        for f in sorted(base.glob(pattern)):
            session = f.stem if src == "main" else f.parent.parent.name
            for raw in f.open(encoding="utf-8", errors="replace"):
                if '"tool_use"' not in raw:
                    continue
                try:
                    d = json.loads(raw)
                    ts = dt.datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00"))
                except (ValueError, KeyError, AttributeError):
                    continue
                content = (d.get("message") or {}).get("content")
                for b in content if isinstance(content, list) and ts >= since else []:
                    if (
                        isinstance(b, dict)
                        and b.get("type") == "tool_use"
                        and b.get("name") == "Bash"
                    ):
                        cmd = (b.get("input") or {}).get("command") or ""
                        seen.setdefault(b.get("id"), (src, session, ts.date().isoformat(), cmd))
    return seen.values()


def table(title, rows):
    """Print a main/subagent count table for each key of rows."""
    print(f"\n### {title}\n\n| {title.split()[-1]} | main | subagent |\n|---|---|---|")
    for key in sorted({k for k, _ in rows}):
        print(f"| {key} | {rows[key, 'main']} | {rows[key, 'subagent']} |")


@dataclass
class Stats:
    """Counters of one replay."""

    n: collections.Counter = field(default_factory=collections.Counter)
    sessions: dict = field(default_factory=lambda: collections.defaultdict(set))
    active: set = field(default_factory=set)
    per: dict = field(
        default_factory=lambda: {k: collections.Counter() for k in ("rule", "session", "day")}
    )
    listed: list = field(default_factory=list)


def collect(days):
    """Classify every Bash call of the last `days` days and count the prompts and denies."""
    st = Stats()
    for src, session, day, cmd in calls(days):
        st.n["Bash calls", src] += 1
        st.sessions[src].add(session)
        if src == "main":
            st.active.add(day)
        hit = HOOK.classify(cmd) or settings_ask(cmd)
        if not hit:
            continue
        st.n["Prompts" if hit[0] == "ask" else "Denies", src] += 1
        if hit[0] == "ask":
            for k, v in (("rule", hit[1]), ("session", session), ("day", day)):
                st.per[k][v, src] += 1
        st.listed.append((day, src, session, hit[0], hit[1], cmd))
    return st


def print_summary(days, st):
    """Print the window, the totals and the prompt tables."""
    n, active = st.n, st.active
    print(__doc__.split("\n\n", 1)[1].split("- Output")[0].rstrip())
    print(f"\nWindow: last {days} days (UTC).\n\n| | main | subagent |\n|---|---|---|")
    for key in ("Bash calls", "Prompts", "Denies"):
        print(f"| {key} | {n[key, 'main']} | {n[key, 'subagent']} |")
    print(
        f"| Sessions | {len(st.sessions['main'])} | {len(st.sessions['subagent'])} |\n"
        f"| Active days | {len(active)} | - |"
    )
    rate = (n["Prompts", "main"] + n["Prompts", "subagent"]) / len(active) if active else 0
    print(f"\nPrompts per active day (all sources): {rate:.2f}")
    for title, key in (
        ("Prompts per rule", "rule"),
        ("Prompts per session", "session"),
        ("Prompts per day", "day"),
    ):
        table(title, st.per[key])


def print_listing(listed):
    """Print every prompt and deny, oldest first, with an empty label column."""
    print(
        "\n### Every prompt and deny\n\n"
        "| date | source | session | decision | rule | command | label |"
    )
    print("|---|---|---|---|---|---|---|")
    for day, src, session, dec, rule, cmd in sorted(listed):
        text = cmd[:200].replace("\n", " ⏎ ").replace("|", "\\|")
        print(f"| {day} | {src} | {session} | {dec} | {rule} | {text} |  |")


def main():
    """Print the replay report for the last --days days."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--days", type=int, default=14)
    days = ap.parse_args().days
    st = collect(days)
    print_summary(days, st)
    print_listing(st.listed)


if __name__ == "__main__":
    main()
