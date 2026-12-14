#!/usr/bin/env python3
"""SessionStart hook body: work in progress, shown to the user and to Claude.

The user sees `systemMessage`. Claude sees `additionalContext`.
Never blocks; fail-open (any error drops the line it concerns). Skipped on `compact`.
Three lines at most:
1. Warning: more than SESSIONS_MAX Claude Code sessions are active, this one included.
   Source: ~/.claude/sessions/<pid>.json, an internal Claude Code format
   (not documented: if it changes, the line goes silent).
   A session counts when its pid is alive with the same start time
   (`procStart` = field 22 of /proc/<pid>/stat) and its status is not "shell".
   Cursor and Vibe sessions are not seen.
2. Warning: the owner's open pull and merge requests older than WIP_DAYS days, all of them
   (`gh search prs` on GitHub, `glab api merge_requests` on each host of WIP_GITLAB_HOSTS),
   in parallel, each cut at WIP_NET_TIMEOUT s.
3. Information: agentic work streams.
   A local branch other than main/master/develop/preprod with a `Co-Authored-By: Claude`
   commit of the last WIP_DAYS days that no default branch holds,
   in a repo named by a vault project note (`path:`).
   The day window matters: squash-merged branches stay "unmerged" for git forever.

Settings come from the environment (`.claude/hooks/wip-check.sh` sources config/brain.env first):
BRAIN_PATH, LAB_ROOT, CLAUDE_SESSIONS_DIR, SESSIONS_MAX (2), WIP_DAYS (7),
WIP_GITLAB_HOSTS (""), WIP_NET_TIMEOUT (8).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_BRANCHES = ("main", "master", "develop", "preprod")
PATH_RE = re.compile(r'^path:\s*"?([^"\n]*?)"?\s*$', re.MULTILINE)


def env_int(name: str, default: int) -> int | None:
    """The integer value of an environment variable, or None when it is not a number."""
    value = os.environ.get(name, str(default))
    return int(value) if value.isdigit() else None


def run(cmd: list[str], timeout: float = 10) -> str | None:
    """The stdout of a command, or None on a failure or a timeout."""
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


# ── 1. Active sessions


def stat_fields(pid: int) -> list[str]:
    """Fields of /proc/<pid>/stat after the command name: [1] = ppid, [19] = start time."""
    try:
        return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()
    except (OSError, IndexError):
        return []


def ancestors() -> set[int]:
    """The pids of this process and its ancestors."""
    seen: set[int] = set()
    pid = os.getpid()
    while pid > 1 and pid not in seen:
        seen.add(pid)
        fields = stat_fields(pid)
        pid = int(fields[1]) if len(fields) > 1 and fields[1].isdigit() else 0
    return seen


def sessions_line(folder: Path, limit: int, home: str) -> str | None:
    """A warning when more than `limit` other sessions are active, else None."""
    mine, others = ancestors(), []
    for f in folder.glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            pid = int(d["pid"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        fields = stat_fields(pid)
        if (
            pid in mine
            or d.get("status") == "shell"
            or len(fields) < 20
            or fields[19] != str(d.get("procStart"))
        ):
            continue
        others.append(
            f"{d.get('name') or 'unnamed'} ({str(d.get('cwd', '?')).replace(home, '~', 1)})"
        )
    total = len(others) + 1  # + this session
    if total <= limit:
        return None
    return (
        f"{total} Claude sessions active, this one included (limit {limit}):"
        f" {', '.join(sorted(others))}."
    )


# ── 2. Open pull and merge requests


def github_prs(timeout: float) -> list[tuple[str, str]]:
    """(creation date, reference) of the open GitHub pull requests of the owner."""
    out = run(
        [
            "gh",
            "search",
            "prs",
            "--author",
            "@me",
            "--state",
            "open",
            "--limit",
            "200",
            "--json",
            "repository,number,createdAt",
        ],
        timeout,
    )
    if out is None:
        return []
    try:
        return [
            (pr["createdAt"], f"{pr['repository']['nameWithOwner']}#{pr['number']}")
            for pr in json.loads(out)
        ]
    except (TypeError, ValueError, KeyError):
        return []


def gitlab_mrs(host: str, timeout: float) -> list[tuple[str, str]]:
    """(creation date, reference) of the open merge requests of the owner on a GitLab host."""
    out = run(
        [
            "glab",
            "api",
            "--hostname",
            host,
            "merge_requests?state=opened&scope=created_by_me&per_page=100",
        ],
        timeout,
    )
    if out is None:
        return []
    try:
        # glab can print text after the JSON array
        mrs = json.JSONDecoder().raw_decode(out.lstrip())[0]
        return [(mr["created_at"], mr["references"]["full"]) for mr in mrs]
    except (AttributeError, TypeError, ValueError, KeyError):
        return []


def requests_line(days: int, hosts: list[str], timeout: float, now: datetime) -> str | None:
    """A warning listing the open PR and MR older than `days` days, else None."""
    with ThreadPoolExecutor() as pool:
        jobs = [pool.submit(github_prs, timeout)] + [
            pool.submit(gitlab_mrs, h, timeout) for h in hosts
        ]
        found = [item for job in jobs for item in job.result()]
    cutoff = now - timedelta(days=days)
    old = []
    for created, ref in found:
        try:
            when = datetime.fromisoformat(created.replace("Z", "+00:00"))
        except ValueError:
            continue
        if when < cutoff:
            old.append((when, ref))
    if not old:
        return None
    listed = ", ".join(f"{ref} ({when:%Y-%m-%d})" for when, ref in sorted(old))
    return (
        f"{len(old)} open PR/MR older than {days} days, oldest first: {listed}."
        " Close or finish them."
    )


# ── 3. Agentic work streams


def repo_paths(vault: Path) -> list[Path]:
    """The distinct repo paths named by `path:` in the vault project notes."""
    home, lab = (
        os.environ.get("HOME", ""),
        os.environ.get("LAB_ROOT") or f"{os.environ.get('HOME', '')}/lab_perso",
    )
    paths = []
    for note in sorted((vault / "projects").glob("*.md")):
        m = PATH_RE.search(note.read_text(encoding="utf-8", errors="replace"))
        if m and m.group(1).strip():
            raw = m.group(1).strip()
            raw = home + raw[1:] if raw.startswith("~") else raw
            paths.append(Path(raw.replace("$LAB_ROOT", lab)))
    return list(dict.fromkeys(paths))


def streams_line(vault: Path, days: int) -> str | None:
    """An information line listing the recent unmerged Claude branches, else None."""
    streams: set[str] = set()
    patterns = [p for b in DEFAULT_BRANCHES for p in (f"refs/heads/{b}", f"refs/remotes/*/{b}")]
    for repo in repo_paths(vault):
        if run(["git", "-C", str(repo), "rev-parse", "--git-dir"]) is None:
            continue
        # --glob would append /* to a pattern without wildcard:
        # list the existing default refs instead.
        defaults = (
            run(["git", "-C", str(repo), "for-each-ref", "--format=%(refname)", *patterns]) or ""
        ).split()
        out = (
            run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "log",
                    "--source",
                    f"--since={days}.days",
                    "-i",
                    "--grep=^Co-Authored-By: Claude",
                    "--format=%S",
                    *[f"--exclude={b}" for b in DEFAULT_BRANCHES],
                    "--branches",
                    "--not",
                    *defaults,
                ]
            )
            or ""
        )
        streams.update(f"{repo.name}:{ref.removeprefix('refs/heads/')}" for ref in out.split())
    if not streams:
        return None
    listed = ", ".join(sorted(streams))
    return (
        f"info: {len(streams)} agentic work streams"
        f" (Claude commits in the last {days} days): {listed}."
    )


def main() -> int:
    """Print the SessionStart JSON with the [wip] lines, if any."""
    try:
        source = json.loads(sys.stdin.read() or "{}").get("source", "startup")
    except (ValueError, AttributeError):
        source = "startup"
    if source == "compact":
        return 0
    limit, days, timeout = (
        env_int("SESSIONS_MAX", 2),
        env_int("WIP_DAYS", 7),
        env_int("WIP_NET_TIMEOUT", 8),
    )
    home = os.environ.get("HOME", "")
    sessions_dir = Path(os.environ.get("CLAUDE_SESSIONS_DIR") or f"{home}/.claude/sessions")
    vault = Path(os.environ.get("BRAIN_PATH") or "/nonexistent")
    lines: list[str | None] = []
    if limit is not None and sessions_dir.is_dir():
        lines.append(sessions_line(sessions_dir, limit, home))
    if days is not None and timeout is not None:
        hosts = os.environ.get("WIP_GITLAB_HOSTS", "").split()
        lines.append(requests_line(days, hosts, timeout, datetime.now(timezone.utc)))
    if days is not None and (vault / "projects").is_dir():
        lines.append(streams_line(vault, days))
    shown = [f"[wip] {line}" for line in lines if line]
    if not shown:
        return 0
    text = "\n".join(shown)
    print(
        json.dumps(
            {
                "systemMessage": text,
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": text
                    + "\nTell the user about the [wip] warnings before starting a new topic, "
                    "and ask which session to close or which PR/MR to finish.",
                },
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
