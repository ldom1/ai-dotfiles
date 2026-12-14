#!/usr/bin/env python3
"""Count distinct session logs per pitfall id from '**Pitfall hit:**' lines.

Usage: count-pitfall-hits.py BRAIN_PATH [--days N]   (default 30)
An id with >= 2 sessions is a candidate, unless it has a sensor draft in
inbox/sensors/ or a '(sensor: ...)' suffix on its rule. Read-only.

--open-drafts: list the drafts in inbox/sensors/ that still need an owner decision
(one '<file>\t<open|accepted|reject-only>' line each, then 'N open drafts'). A draft
is closed by a '**Decision:** installed|rejected' line, a '**Status:** shipped' line,
or a '(sensor: ...)' suffix on the rule of its 'pitfall:' id.

--unused: list the active pitfalls.md ids with 0 sessions in the window, as
'^<id> 0 sessions -- added <date|unknown>[ -- too new][ -- has sensor]'. The added
date is the first vault commit with a line ending in that id. Then list the ids of
pitfalls-archive.md hit in the window, as '... -- restore candidate'. Last line:
'<N> unused · <M> restore candidates' (too-new ids are not counted).
"""

import argparse
import re
import subprocess
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ID = r"\^([a-z]\d+)"


def retired_map(pitfalls: Path) -> dict:
    """'^g7→^g2' pairs after '## Retired ids', resolved through chains."""
    m = {}
    if pitfalls.exists():
        tail = re.split(r"^## Retired ids\s*$", pitfalls.read_text(), flags=re.MULTILINE)[1:]
        m = dict(re.findall(ID + "→" + ID, "".join(tail)))

    def current(i):
        """Follow the retired-id chain from i to the id that replaced it."""
        for _ in range(len(m) + 1):
            if i not in m:
                break
            i = m[i]
        return i

    return {old: current(old) for old in m}


def has_sensor(i: str, rules: list) -> bool:
    """Return True when a rule line ends with a '(sensor: ...)' suffix before ^i."""
    return any(re.search(rf"\(sensor:[^)]*\)\s*\^{i}\s*$", l) for l in rules)


def load_rules(vault: Path) -> list:
    """Return every line of pitfalls.md and the *-patterns.md files in the vault."""
    rule_files = [
        vault / "resources/operational/ai-agents/pitfalls.md",
        *(vault / "resources/knowledge/patterns").glob("*-patterns.md"),
    ]
    return [l for f in rule_files if f.exists() for l in f.read_text().splitlines()]


def open_drafts(vault: Path) -> int:
    """Print the sensor drafts that still need an owner decision, then their count."""
    rules = load_rules(vault)
    n = 0
    for f in sorted((vault / "inbox/sensors").glob("*.md")):
        text = f.read_text()
        pid = re.search(r"^pitfall:\s*\^([a-z]\d+)\s*$", text, re.MULTILINE)
        if (
            re.search(r"^\*\*Decision:\*\* (installed|rejected)", text, re.MULTILINE)
            or re.search(r"^\*\*Status:\*\* shipped", text, re.MULTILINE)
            or (pid and has_sensor(pid.group(1), rules))
        ):
            continue
        if re.search(r"^\*\*Kind:\*\*.*not mechanizable", text, re.MULTILINE):
            state = "reject-only"
        elif re.search(r"^\*\*Decision:\*\* accepted", text, re.MULTILINE):
            state = "accepted"
        else:
            state = "open"
        print(f"{f.name}\t{state}")
        n += 1
    print(f"{n} open drafts")
    return 0


OPS = "resources/operational/ai-agents"


def hit_sessions(vault: Path, days: int) -> dict:
    """id -> {log stem} from '**Pitfall hit:**' lines of logs dated inside the window."""
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    retired = retired_map(vault / OPS / "pitfalls.md")
    sessions = defaultdict(set)
    for f in sorted((vault / "inbox/daily/implementation").glob("**/*.md")):
        if f.name[:10] < cutoff:  # logs are named YYYY-MM-DD-<topic>.md
            continue
        for line in f.read_text().splitlines():
            if line.startswith("**Pitfall hit:**"):
                for i in re.findall(ID, line):
                    sessions[retired.get(i, i)].add(f.stem)
    return sessions


def rule_ids(path: Path) -> list:
    """Ids ending a '- ' rule line, outside '## Retired ids'. Missing file: none."""
    if not path.exists():
        return []
    ids, retired = [], False
    for line in path.read_text().splitlines():
        if line.startswith("## "):
            retired = line[3:].strip() == "Retired ids"
        elif not retired and line.startswith("- "):
            m = re.search(ID + r"\s*$", line)
            if m:
                ids.append(m.group(1))
    return ids


def rule_added(vault: Path, rid: str) -> str | None:
    """Date of the first vault commit adding a pitfalls.md rule line ("- ...") that ends with ^rid.
    Today when git works but no commit holds the rule yet; None when git cannot answer."""
    try:
        out = subprocess.run(
            [
                "git",
                "-C",
                str(vault),
                "log",
                "--reverse",
                "--format=%as",
                "-G",
                rf"^- .*\^{rid}[[:space:]]*$",
                "--",
                f"{OPS}/pitfalls.md",
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        return None  # no git, or not a repo: age unknown
    return out[0] if out else date.today().isoformat()  # not committed yet: added today


def unused(vault: Path, days: int) -> int:
    """Print active pitfall ids with no session in the window and archived ids that were hit."""
    if not (vault / OPS / "pitfalls.md").exists():
        print(f"no such file: {vault / OPS / 'pitfalls.md'} (is BRAIN_PATH set?)", file=sys.stderr)
        return 2
    cutoff = (date.today() - timedelta(days=days)).isoformat()
    sessions = hit_sessions(vault, days)
    rules = load_rules(vault)
    n_unused = n_restore = 0
    for i in rule_ids(vault / OPS / "pitfalls.md"):
        if sessions.get(i):
            continue
        added = rule_added(vault, i)
        tags = f" -- added {added or 'unknown'}"
        if added and added > cutoff:
            tags += " -- too new"
        else:
            n_unused += 1
        if has_sensor(i, rules):
            tags += " -- has sensor"
        print(f"^{i} 0 sessions{tags}")
    for i in rule_ids(vault / OPS / "pitfalls-archive.md"):
        logs = sessions.get(i)
        if logs:
            n = len(logs)
            print(
                f"^{i} {n} session{'s' * (n != 1)}: {', '.join(sorted(logs))} -- restore candidate"
            )
            n_restore += 1
    print(f"{n_unused} unused · {n_restore} restore candidates")
    return 0


def main() -> int:
    """Parse the command line and print the pitfall hit counts or the requested list."""
    ap = argparse.ArgumentParser()
    ap.add_argument("brain_path", type=Path)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--open-drafts", action="store_true")
    ap.add_argument("--unused", action="store_true")
    a = ap.parse_args()
    vault = a.brain_path
    if a.open_drafts:
        return open_drafts(vault)
    if a.unused:
        return unused(vault, a.days)
    sessions = hit_sessions(vault, a.days)

    rules = load_rules(vault)
    drafts = (
        "\n".join(f.read_text() for f in (vault / "inbox/sensors").glob("*.md"))
        if (vault / "inbox/sensors").is_dir()
        else ""
    )

    candidates = 0
    for i, logs in sorted(sessions.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        n = len(logs)
        status = ""
        if n >= 2:
            if re.search(rf"\^{i}\b", drafts):
                status = " -- skip: draft exists"
            elif has_sensor(i, rules):
                status = " -- skip: has sensor"
            else:
                status, candidates = " -- candidate", candidates + 1
        print(f"^{i} {n} session{'s' * (n != 1)}: {', '.join(sorted(logs))}{status}")
    print(f"{candidates} candidates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
