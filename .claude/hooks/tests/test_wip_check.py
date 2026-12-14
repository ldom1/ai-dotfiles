"""scripts/wip-check.py (SessionStart hook body).

It prints JSON with a [wip] systemMessage and additionalContext.

Sessions: real `sleep` processes. Work streams: real git repos. PR/MR: `gh` and `glab` stubs on
PATH that print fixtures shaped like their real output (`gh search prs --json`, GitLab
`merge_requests` API).
"""

import json
import os
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts/wip-check.py"
HOOK = REPO / ".claude/hooks/wip-check.sh"
CLAUDE = "\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
OLD, NEW = "2026-01-05T09:00:00Z", "2099-01-01T09:00:00Z"


def git(repo: Path, *args: str, date: str | None = None) -> None:
    """Run a git command in a repo with a fixed author and an optional date."""
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t",
    }
    if date:
        env |= {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)


def make_repo(tmp_path: Path, name: str) -> Path:
    """Create a git repo on main with one initial commit."""
    repo = tmp_path / name
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "commit", "-q", "--allow-empty", "-m", "init" + CLAUDE)
    return repo


def branch(repo: Path, name: str, claude: bool = True, date: str | None = None) -> None:
    """Create a branch off main with one commit, with or without the Claude trailer."""
    git(repo, "checkout", "-q", "-b", name, "main")
    git(
        repo,
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        f"work {name}" + (CLAUDE if claude else ""),
        date=date,
    )
    git(repo, "checkout", "-q", "main")


def stub(bin_dir: Path, name: str, body: str) -> None:
    """Write an executable sh stub in a bin folder."""
    bin_dir.mkdir(exist_ok=True)
    path = bin_dir / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


def run(
    tmp_path: Path, repos: Sequence[Path] = (), source: str = "startup", **env: str
) -> dict | None:
    """Run the WIP check hook with fake gh and glab and return its JSON output."""
    vault = tmp_path / "vault"
    (vault / "projects").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sessions").mkdir(exist_ok=True)
    bin_dir = tmp_path / "bin"
    if not (bin_dir / "gh").exists():
        stub(bin_dir, "gh", "echo '[]'")
        stub(bin_dir, "glab", "echo '[]'")
    for repo in repos:
        (vault / "projects" / f"{repo.name}.md").write_text(
            f'---\ntitle: {repo.name}\npath: "{repo}"\n---\n'
        )
    out = subprocess.run(
        ["python3", "-I", str(SCRIPT)],
        input=json.dumps({"source": source}),
        capture_output=True,
        text=True,
        check=True,
        env={
            **os.environ,
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "BRAIN_PATH": str(vault),
            "CLAUDE_SESSIONS_DIR": str(tmp_path / "sessions"),
            "WIP_GITLAB_HOSTS": "",
            **env,
        },
    )
    return json.loads(out.stdout) if out.stdout.strip() else None


def message(result: dict | None) -> str:
    """System message of a SessionStart output, after checking its shape."""
    assert result is not None
    assert result["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert result["hookSpecificOutput"]["additionalContext"].startswith(result["systemMessage"])
    return result["systemMessage"]


# ── Work streams (information)


def test_streams_across_repos_are_listed(tmp_path):
    """Streams across repos are listed."""
    a, b = make_repo(tmp_path, "alpha"), make_repo(tmp_path, "beta")
    branch(a, "feat/one")
    branch(a, "fix/two")
    branch(b, "feat/three")
    assert message(run(tmp_path, [a, b])) == (
        "[wip] info: 3 agentic work streams (Claude commits in the last 7 days): "
        "alpha:feat/one, alpha:fix/two, beta:feat/three."
    )


def test_ignores_human_old_and_default_branch_commits(tmp_path):
    """Ignores human old and default branch commits."""
    a = make_repo(tmp_path, "alpha")
    branch(a, "feat/human", claude=False)
    branch(a, "feat/old", date="2020-01-01T00:00:00")
    branch(a, "develop")
    branch(a, "feat/fresh-from-main-only", claude=False)
    assert run(tmp_path, [a]) is None


def test_missing_repo_path_is_skipped(tmp_path):
    """Missing repo path is skipped."""
    a = make_repo(tmp_path, "alpha")
    branch(a, "feat/one")
    assert "alpha:feat/one" in message(run(tmp_path, [a, tmp_path / "ghost"]))


# ── Active sessions (warning)


@pytest.fixture(name="sleepers")
def fixture_sleepers():
    """Factory of sleep processes, killed at the end of the test."""
    procs = []

    def spawn() -> subprocess.Popen:
        """Start one sleep process and track it for cleanup."""
        # pylint: disable-next=consider-using-with  # the test signals the process and waits for it itself
        procs.append(subprocess.Popen(["sleep", "60"]))
        return procs[-1]

    yield spawn
    for p in procs:
        p.kill()
        p.wait()


def session(
    tmp_path: Path, pid: int, name: str, status: str = "busy", proc_start: str | None = None
) -> None:
    """Write a Claude session file for a process id."""
    if proc_start is None:
        proc_start = (
            Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()[19]
        )
    folder = tmp_path / "sessions"
    folder.mkdir(exist_ok=True)
    (folder / f"{pid}.json").write_text(
        json.dumps(
            {
                "pid": pid,
                "procStart": proc_start,
                "status": status,
                "name": name,
                "cwd": f"{Path.home()}/{name}",
            }
        )
    )


def test_three_active_sessions_warn(tmp_path, sleepers):
    """Three active sessions warn."""
    session(tmp_path, sleepers().pid, "alpha")
    session(tmp_path, sleepers().pid, "beta", status="idle")
    result = run(tmp_path)
    assert message(result) == (
        "[wip] 3 Claude sessions active, this one included (limit 2): "
        "alpha (~/alpha), beta (~/beta)."
    )
    assert "ask which session to close" in result["hookSpecificOutput"]["additionalContext"]


def test_shell_dead_and_reused_pids_do_not_count(tmp_path, sleepers):
    """Shell dead and reused pids do not count."""
    session(tmp_path, sleepers().pid, "alpha")
    session(tmp_path, sleepers().pid, "shellish", status="shell")
    session(tmp_path, sleepers().pid, "reused", proc_start="1")
    # pylint: disable-next=consider-using-with  # the test signals the process and waits for it itself
    dead = subprocess.Popen(["true"])
    dead.wait()
    session(tmp_path, dead.pid, "dead", proc_start="1")
    assert run(tmp_path) is None


def test_own_session_is_not_counted_twice(tmp_path, sleepers):
    """Own session is not counted twice."""
    session(tmp_path, os.getpid(), "me")
    session(tmp_path, sleepers().pid, "alpha")
    assert run(tmp_path) is None
    assert "2 Claude sessions" in message(run(tmp_path, SESSIONS_MAX="1"))


def test_bad_limit_and_bad_files_fail_open(tmp_path, sleepers):
    """Bad limit and bad files fail open."""
    session(tmp_path, sleepers().pid, "alpha")
    (tmp_path / "sessions" / "broken.json").write_text("{not json")
    assert run(tmp_path, SESSIONS_MAX="1.5") is None
    assert "2 Claude sessions" in message(run(tmp_path, SESSIONS_MAX="1"))


# ── Open PR/MR (warning)


def test_old_requests_from_github_and_each_gitlab_host_are_listed_oldest_first(tmp_path):
    """Old requests from github and each gitlab host are listed oldest first."""
    gh = [
        {"createdAt": OLD, "number": 18, "repository": {"nameWithOwner": "me/tool"}},
        {"createdAt": NEW, "number": 19, "repository": {"nameWithOwner": "me/tool"}},
    ]
    stub(tmp_path / "bin", "gh", f"echo '{json.dumps(gh)}'")
    mr = {"created_at": "2025-03-01T10:00:00.000Z", "references": {"full": "team/app!7"}}
    # One host answers (with trailing text after the JSON), one fails.
    stub(
        tmp_path / "bin",
        "glab",
        (
            f'[ "$3" = git.one ] && {{ echo \'{json.dumps([mr])}\'; echo "trailing"; exit 0; }}; '
            f"exit 1"
        ),
    )
    assert message(run(tmp_path, WIP_GITLAB_HOSTS="git.one git.two")) == (
        "[wip] 2 open PR/MR older than 7 days, oldest first:"
        " team/app!7 (2025-03-01), me/tool#18 (2026-01-05). "
        "Close or finish them."
    )


def test_slow_or_broken_cli_fails_open(tmp_path):
    """Slow or broken cli fails open."""
    stub(tmp_path / "bin", "gh", "sleep 5")
    stub(tmp_path / "bin", "glab", "echo 'not json'")
    assert run(tmp_path, WIP_GITLAB_HOSTS="git.one", WIP_NET_TIMEOUT="1") is None


# ── Hook wrapper


def test_compact_source_is_skipped(tmp_path, sleepers):
    """Compact source is skipped."""
    session(tmp_path, sleepers().pid, "alpha")
    assert run(tmp_path, source="compact", SESSIONS_MAX="1") is None
    assert run(tmp_path, source="clear", SESSIONS_MAX="1") is not None


def test_hook_sources_brain_env_and_prints_only_json(tmp_path):
    """Hook sources brain env and prints only json."""
    dot = tmp_path / "dot"
    (dot / "scripts").mkdir(parents=True)
    (dot / "scripts/wip-check.py").symlink_to(SCRIPT)
    (dot / "config").mkdir()
    a = make_repo(tmp_path, "alpha")
    branch(a, "feat/one")
    vault = tmp_path / "vault"
    (vault / "projects").mkdir(parents=True)
    (vault / "projects/alpha.md").write_text(f'path: "{a}"\n')
    (dot / "config/brain.env").write_text(f"BRAIN_PATH='{vault}'\n")
    stub(tmp_path / "bin", "gh", "echo '[]'")
    out = subprocess.run(
        ["bash", str(HOOK)],
        input='{"source": "startup"}',
        capture_output=True,
        text=True,
        check=True,
        env={
            "PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin",
            "HOME": str(tmp_path / "home"),
            "AI_DOTFILES": str(dot),
        },
    ).stdout
    assert "alpha:feat/one" in json.loads(out)["systemMessage"]
