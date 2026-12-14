#!/usr/bin/env python3
"""PreToolUse (Bash): deny `gh pr merge` unless the PR head has a fresh `local-ci/pull_request`
success.

Active only in repos with `git config local-ci.guard true`.
Any error, gap or mismatch denies (fail closed).
In every directory, guard on or off, it denies a merge aimed at another repo (`-R`, `GH_REPO`,
`cd`, `env -C`, a URL for another repo) and a merge
through `gh api`: the guard value comes from the session directory, so these forms would bypass it.
Scope: this guards merges that Claude Code runs through Bash. The GitHub web UI, a human `gh` and
other tools are
not guarded, and GitHub Free private repos enforce nothing.
A command made only of data commands (`grep`, `echo`, `cat > file <<'EOF'`, `gh pr view|edit`,
`git commit -m`) is
allowed first: a merge named in its arguments is text. Every other command keeps the text-based,
fail-closed check.
Spec: vault [[2026-10-07-local-ci-replication-design]] §5, §7.
"""

import json
import os
import re
import shlex
import subprocess
import sys
from typing import NoReturn

GH = os.environ.get("LOCAL_CI_GH", "gh")
IMAGE = "local-ci-runner:24.04"
CONTEXT = "local-ci/pull_request"
DESC = re.compile(r"^full base=([0-9a-f]{40}) img=([0-9a-f]{12}) \S+")
SEPARATORS = {";", "&&", "||", "|", "&", "\n"}
VALUE_OPTS = {
    "-R",
    "--repo",
    "-t",
    "--subject",
    "-b",
    "--body",
    "-F",
    "--body-file",
    "-A",
    "--author-email",
    "--match-head-commit",
}


def deny(reason: str) -> NoReturn:
    """Print a PreToolUse deny decision with the reason and exit 0."""
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": f"local-ci merge guard: {reason}",
                }
            }
        )
    )
    sys.exit(0)


MERGE_RE = re.compile(r"\bgh\b.*\bpr\b.*\bmerge\b", re.DOTALL)
API_MERGE_RE = re.compile(r"pulls/[^/]*/merge|mergePullRequest", re.IGNORECASE)
CD_RE = re.compile(r"(?:^|[\s(])(?:cd|pushd)(?:\s|$)")
# In a command the parser cannot check: any repo flag, GH_REPO or directory change, anywhere.
REDIRECT_RE = re.compile(
    r"(?:^|[\s(;&|'\"`])"
    r"(?:-R|-[A-Za-z0-9]*C|--repo\b|--c(?:h(?:d(?:ir?)?)?)?(?![A-Za-z0-9-])|GH_REPO="
    r"|(?:cd|pushd)(?:[\s;)'\"]|$))"
)
# A PR URL selector (`https://github.com/o/r/pull/5`, scheme optional) names the repo, like -R.
URL_SELECTOR_RE = re.compile(r"^(?:https?://)?([^/\s]+)/([^/\s]+)/([^/\s]+)/pull/", re.IGNORECASE)
SHELL_BUILT_RE = re.compile(r"[$`]")
ASSIGN_RE = re.compile(r"^\w+=")
REDIRECT = (
    "run gh pr merge from the repo directory, without -R/GH_REPO/cd or a URL for another repo"
)
# A command made only of these runs nothing from its arguments, so a merge named there is text
# (a grep pattern, a PR body, a commit message). Anything else keeps the full check below: this
# list may only grow with commands that cannot execute code from their arguments. `git` and `gh`
# run hooks and read config, so a line that also writes a file (which could plant a hook or a
# config entry) is never data.
DATA_COMMANDS = {
    "echo",
    "printf",
    "grep",
    "egrep",
    "fgrep",
    "cat",
    "head",
    "tail",
    "wc",
    "jq",
    "test",
    "[",
    "true",
    "cd",
    "pwd",
    "ls",
}
GH_DATA = {"view", "list", "create", "edit", "comment", "diff", "checks", "status"}
GIT_DATA = {"commit", "log", "show", "diff", "status"}
FD_DUP_RE = re.compile(r"\d*[<>]&(?:\d+|-)")
# The only heredocs read as data: a quoted delimiter (no expansion in the body) and one of 2 exact
# line shapes.
_FILE = r"[^\s;&|<>()`'\"]+"
CAT_FILE_RE = re.compile(
    rf"\s*cat\s+(?:>>?\s*{_FILE}\s+<<-?\s*(['\"])(\w+)\1|<<-?\s*(['\"])(\w+)\3\s+>>?\s*{_FILE})\s*"
)
SUBST_RE = re.compile(r"(.*)\"\$\(cat\s+<<-?\s*(['\"])(\w+)\2\s*")


def _heredoc_end(lines: list[str], start: int, delim: str, dash: bool) -> int | None:
    """Index of the line that closes the heredoc opened on line `start`, or None."""
    return next(
        (
            j
            for j in range(start + 1, len(lines))
            if (lines[j].lstrip("\t") if dash else lines[j]) == delim
        ),
        None,
    )


def _prefix_is_plain(prefix: str) -> bool:
    """True when no quote is open before `"$(cat` and the prefix holds no other `<<`."""
    try:
        shlex.split(prefix)
    except ValueError:
        return False
    return "<<" not in prefix


def collapse_heredocs(command: str) -> str | None:
    """The command with each data heredoc collapsed to one line, or None for another `<<` shape."""
    lines, out, i = command.split("\n"), [], 0
    while i < len(lines):
        line = lines[i]
        if "<<" not in line:
            out.append(line)
            i += 1
            continue
        cat, subst = CAT_FILE_RE.fullmatch(line), SUBST_RE.fullmatch(line)
        dash = "<<-" in line
        if cat:  # the two regexes cannot both match one line
            end = _heredoc_end(lines, i, cat.group(2) or cat.group(4), dash)
            if end is None:
                return None
            out.append(line)
            i = end + 1
        # an open quote before `"$(cat` would make the `<<` text, and the body lines code
        elif subst and _prefix_is_plain(subst.group(1)):
            end = _heredoc_end(lines, i, subst.group(3), dash)
            # `... "$(cat <<'EOF'` body `EOF` then `)"...`: one quoted word replaces `$(cat ...)`
            if end is None or end + 1 >= len(lines) or not lines[end + 1].startswith(')"'):
                return None
            out.append(subst.group(1) + '"heredoc"' + lines[end + 1][2:])
            i = end + 2
        else:
            return None
    return "\n".join(out)


def is_data(words: list[str]) -> bool:
    """True when the simple command `words` cannot run code from its arguments."""
    if (
        not words
        or ASSIGN_RE.match(words[0])
        or any(s in w for w in words for s in ("$(", "`", "<(", ">("))
    ):
        return False
    cmd = words[0]
    if cmd == "gh":
        return len(words) > 2 and words[1] in ("pr", "issue") and words[2] in GH_DATA
    if cmd == "git":
        return len(words) > 1 and words[1] in GIT_DATA
    return cmd in DATA_COMMANDS


def only_data(command: str) -> bool:
    """True when every simple command is a data command, so nothing in the line can merge."""
    text = collapse_heredocs(command)
    if text is None:
        return False
    text = FD_DUP_RE.sub(" ", text.replace("\\\n", ""))  # `2>&1`: its `&` is no separator
    lex = shlex.shlex(text, posix=True, punctuation_chars=";&|\n")
    lex.whitespace_split, lex.whitespace, lex.commenters = True, " \t\r", ""
    try:
        tokens = list(lex) + [";"]
    except ValueError:
        return False
    cur, writes, runs_tool = [], False, False
    for tok in tokens:
        if not set(tok) <= set(";&|\n"):
            cur.append(tok)
            continue
        if cur and not is_data(cur):
            return False
        writes = writes or any(
            ">" in w or w.startswith("--output") for w in cur
        )  # `git log --output=<file>`
        runs_tool = runs_tool or (bool(cur) and cur[0] in ("git", "gh"))
        cur = []
    return not (writes and runs_tool)


def parse(command: str) -> tuple[list[list[str]], list[str], bool, bool]:
    """(argument lists after `gh pr merge`, GH_REPO values, uncheckable, cd before a merge).

    Fail closed: `uncheckable` is true when the command may run `gh pr merge` in a form this parser
    cannot check (subshell, `bash -c`, `sudo`, `if ... then`, command substitution, unbalanced
    quotes, line continuation).
    """
    calls: list[list[str]] = []
    env_repos: list[str] = []
    uncheckable, cd_seen, cd_before = False, False, False
    for line in command.split("\n"):
        lex = shlex.shlex(line, posix=True, punctuation_chars=";&|")
        lex.whitespace_split = True
        try:
            tokens = list(lex) + [";"]
        except ValueError:
            return calls, env_repos, bool(MERGE_RE.search(command)), cd_before
        cur = []
        for tok in tokens:
            if tok not in SEPARATORS:
                cur.append(tok)
                continue
            env_repos += [w[len("GH_REPO=") :] for w in cur if w.startswith("GH_REPO=")]
            words = list(cur)
            while words and ASSIGN_RE.match(words[0]):
                words.pop(0)
            joined = " ".join(cur)
            if words[:3] == ["gh", "pr", "merge"]:
                calls.append(words[3:])
            elif MERGE_RE.search(joined):
                uncheckable = True
            else:
                cd_seen = cd_seen or bool(CD_RE.search(joined))
                cur = []
                continue
            cd_before = cd_before or cd_seen
            cur = []
    return calls, env_repos, uncheckable, cd_before


def gh(cwd: str, *args: str) -> str:
    """Run `gh` in `cwd` and return its stripped stdout; raise if it fails."""
    return subprocess.run(
        [GH, *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def split_args(args: list[str]) -> tuple[str | None, list[str]]:
    """(PR selector, repos named by `-R`/`--repo` or a URL selector) after `gh pr merge`."""
    selector, repos, i = None, [], 0
    while i < len(args):
        a = args[i]
        if a in VALUE_OPTS:
            if a in ("-R", "--repo") and i + 1 < len(args):
                repos.append(args[i + 1])
            i += 2
            continue
        if a.startswith("--repo="):
            repos.append(a[len("--repo=") :])
        elif a.startswith("-R"):
            repos.append(a[2:].lstrip("="))
        elif not a.startswith("-") and selector is None:
            selector = a
        i += 1
    url = URL_SELECTOR_RE.match(selector or "")
    if url:  # a host other than github.com stays in the name, so it never equals the origin slug
        host, owner, name = url.groups()
        repos.append(
            f"{owner}/{name}" if host.lower() == "github.com" else f"{host}/{owner}/{name}"
        )
    return selector, repos


def origin_slug(cwd: str) -> str | None:
    """The `owner/name` slug of the GitHub origin remote in `cwd`, or None."""
    url = subprocess.run(
        ["git", "-C", cwd, "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    m = re.search(r"github\.com[:/]([^/]+)/(.+?)(?:\.git)?\s*$", url)
    return f"{m.group(1)}/{m.group(2)}" if m else None


def _our_status(cwd: str, slug: str, head: str, number: int) -> dict:
    """The one `local-ci/pull_request` status of the PR head; deny when absent or not a success."""
    combined = json.loads(gh(cwd, "api", f"repos/{slug}/commits/{head}/status?per_page=100"))
    if combined.get("sha") != head:
        deny(f"combined status is for {combined.get('sha')}, not the PR head {head}")
    statuses = combined.get("statuses") or []
    if combined["total_count"] > len(statuses):
        deny(f"incomplete status response ({len(statuses)} of {combined.get('total_count')})")
    mine = [s for s in statuses if str(s.get("context", "")).lower() == CONTEXT]
    if not mine:
        deny(
            f"no {CONTEXT} status on {head[:12]}: "
            f"run `local-ci run --event pull_request --pr {number}`"
        )
    if len(mine) != 1:
        deny(f"expected exactly one {CONTEXT} status, found {len(mine)}")
    s = mine[0]
    if s.get("state") != "success":
        deny(f"{CONTEXT} state is {s.get('state')}")
    return s


def _check_description(s: dict, base_tip: str) -> None:
    """Deny when the status description shows a stale base or a changed runner image."""
    d = DESC.fullmatch(s.get("description") or "")
    if not d:
        deny(f"unexpected status description: {s.get('description')!r}")
    if d.group(1) != base_tip:
        deny(f"stale: re-run local-ci (tested base {d.group(1)[:12]}, base is now {base_tip[:12]})")
    image_id = (
        os.environ.get("LOCAL_CI_IMAGE_ID")
        or subprocess.run(
            ["docker", "image", "inspect", "-f", "{{.Id}}", IMAGE],
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
    )
    if image_id[7:19] != d.group(2):
        deny(
            f"image changed since the run (status {d.group(2)}, "
            f"local {image_id[7:19] or 'missing'}): re-run local-ci"
        )


def _check_creator(cwd: str, slug: str, head: str, s: dict) -> None:
    """Deny when the status was not created by the gh user."""
    # The combined status has no `creator`: read it from the statuses list entry with the same id.
    listed = json.loads(gh(cwd, "api", f"repos/{slug}/commits/{head}/statuses?per_page=100"))
    entry = next((e for e in listed if e.get("id") == s["id"]), None)
    if entry is None:
        deny(f"status {s['id']} is not in the statuses list of {head[:12]}")
    creator = (entry.get("creator") or {}).get("login")
    if creator != gh(cwd, "api", "user", "-q", ".login"):
        deny(f"status creator {creator} is not the gh user")


def check(cwd: str, args: list[str]) -> None:
    """Deny unless the PR head has a fresh, successful local-ci status made by the gh user."""
    selector, _repos = split_args(args)  # main() has checked the repos
    slug = origin_slug(cwd)
    if not slug:
        deny("cannot read the origin GitHub URL")
    pr = json.loads(
        gh(
            cwd,
            "pr",
            "view",
            *([selector] if selector else []),
            "--json",
            "number,headRefOid,baseRefName",
        )
    )
    head = pr["headRefOid"]
    base_tip = gh(cwd, "api", f"repos/{slug}/branches/{pr['baseRefName']}", "-q", ".commit.sha")
    s = _our_status(cwd, slug, head, pr["number"])
    _check_description(s, base_tip)
    _check_creator(cwd, slug, head, s)


def _deny_shell_built(calls: list[list[str]]) -> None:
    """Deny a PR selector or repo built by the shell: it cannot be checked."""
    for args in calls:
        selector, repos_ = split_args(args)
        if any(SHELL_BUILT_RE.search(v) for v in [selector or "", *repos_]):
            deny("cannot check a PR selector built by the shell; use a plain number")


def _deny_other_repo(cwd: str, env_repos: list[str], calls: list[list[str]]) -> None:
    """Deny a merge aimed at a repo other than the origin of `cwd`."""
    repos = env_repos + [r for args in calls for r in split_args(args)[1]]
    if repos:
        slug = origin_slug(cwd)
        other = [r for r in repos if not slug or r.lower() != slug.lower()]
        if other:
            deny(f"{REDIRECT} ({other[0]} is not {slug or 'the origin of ' + cwd})")


def _guard_enabled(cwd: str) -> bool:
    """True when `git config local-ci.guard` is `true` in `cwd`."""
    on = subprocess.run(
        ["git", "-C", cwd, "config", "--get", "local-ci.guard"],
        capture_output=True,
        text=True,
        check=False,
    )
    return on.stdout.strip() == "true"


def main(raw: str) -> None:
    """Read the hook input and deny a `gh pr merge` that the guard cannot approve."""
    data = json.loads(raw or "{}")
    if data.get("tool_name") != "Bash":
        return
    cwd = data.get("cwd") or os.getcwd()
    command = data.get("tool_input", {}).get("command", "")
    if only_data(command):  # every other command gets the full, text-based check below
        return
    if API_MERGE_RE.search(command):
        deny("merge PRs with a plain `gh pr merge <N>` from the repo directory")
    calls, env_repos, uncheckable, cd_before = parse(command)
    if not calls and not uncheckable:
        return
    # Before the guard value: it is read from the session directory, which these forms leave.
    if cd_before or (uncheckable and REDIRECT_RE.search(command)):
        deny(REDIRECT)
    _deny_shell_built(calls)
    _deny_other_repo(cwd, env_repos, calls)
    if not _guard_enabled(cwd):
        return
    if uncheckable:
        deny("cannot parse this gh pr merge command; run it as a plain `gh pr merge <N>` line")
    for args in calls:
        try:
            check(cwd, args)
        # SystemExit from deny() is not an Exception; anything else must deny, never crash open
        except Exception as e:  # noqa: BLE001  # pylint: disable=broad-exception-caught
            deny(f"cannot verify the local-ci status ({type(e).__name__}): denied")


if __name__ == "__main__":
    stdin = sys.stdin.read()
    try:
        main(stdin)
    # bad input or a bug outside check(): deny what may be a merge, allow the rest
    except Exception as e:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        if MERGE_RE.search(stdin) or API_MERGE_RE.search(stdin):
            deny(f"cannot read the hook input ({type(e).__name__}): denied")
