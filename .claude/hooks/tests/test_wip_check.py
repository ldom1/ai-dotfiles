"""scripts/wip-check.sh: warn above SESSIONS_MAX active Claude sessions; list agentic work streams as information."""
import json
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/wip-check.sh"
CLAUDE = "\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"


def git(repo: Path, *args: str, date: str | None = None) -> None:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}
    if date:
        env |= {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env=env)


def make_repo(tmp_path: Path, name: str) -> Path:
    repo = tmp_path / name
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "commit", "-q", "--allow-empty", "-m", "init" + CLAUDE)
    return repo


def branch(repo: Path, name: str, claude: bool = True, date: str | None = None) -> None:
    git(repo, "checkout", "-q", "-b", name, "main")
    git(repo, "commit", "-q", "--allow-empty", "-m", f"work {name}" + (CLAUDE if claude else ""), date=date)
    git(repo, "checkout", "-q", "main")


def run(tmp_path: Path, repos: list[Path] = (), **env: str) -> str:
    vault = tmp_path / "vault"
    (vault / "projects").mkdir(parents=True, exist_ok=True)
    (tmp_path / "sessions").mkdir(exist_ok=True)
    for repo in repos:
        (vault / "projects" / f"{repo.name}.md").write_text(f'---\ntitle: {repo.name}\npath: "{repo}"\n---\n')
    out = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, check=True,
                         env={**os.environ, "BRAIN_PATH": str(vault), "CLAUDE_SESSIONS_DIR": str(tmp_path / "sessions"),
                              **env})
    return out.stdout


# ── Work streams (information)

def test_streams_across_repos_are_listed(tmp_path):
    a, b = make_repo(tmp_path, "alpha"), make_repo(tmp_path, "beta")
    branch(a, "feat/one")
    branch(a, "fix/two")
    branch(b, "feat/three")
    out = run(tmp_path, [a, b])
    assert out == ("[wip] info: 3 agentic work streams (Claude commits in the last 7 days): "
                   "alpha:feat/one, alpha:fix/two, beta:feat/three.\n")


def test_ignores_human_old_and_default_branch_commits(tmp_path):
    a = make_repo(tmp_path, "alpha")
    branch(a, "feat/human", claude=False)
    branch(a, "feat/old", date="2020-01-01T00:00:00")
    branch(a, "develop")
    branch(a, "feat/fresh-from-main-only", claude=False)
    assert run(tmp_path, [a]) == ""


def test_missing_repo_path_is_skipped(tmp_path):
    a = make_repo(tmp_path, "alpha")
    branch(a, "feat/one")
    assert "alpha:feat/one" in run(tmp_path, [a, tmp_path / "ghost"])


# ── Active sessions (warning)

@pytest.fixture
def sleepers():
    procs = []

    def spawn() -> subprocess.Popen:
        procs.append(subprocess.Popen(["sleep", "60"]))
        return procs[-1]

    yield spawn
    for p in procs:
        p.kill()
        p.wait()


def session(tmp_path: Path, pid: int, name: str, status: str = "busy", proc_start: str | None = None) -> None:
    if proc_start is None:
        proc_start = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    folder = tmp_path / "sessions"
    folder.mkdir(exist_ok=True)
    (folder / f"{pid}.json").write_text(json.dumps(
        {"pid": pid, "procStart": proc_start, "status": status, "name": name, "cwd": f"{Path.home()}/{name}"}))


def test_three_active_sessions_warn(tmp_path, sleepers):
    session(tmp_path, sleepers().pid, "alpha")
    session(tmp_path, sleepers().pid, "beta", status="idle")
    out = run(tmp_path)
    assert out == ("[wip] 3 Claude sessions active, this one included (limit 2): alpha (~/alpha), beta (~/beta). "
                   "Tell the user before starting another topic and ask which session to close.\n")


def test_shell_dead_and_reused_pids_do_not_count(tmp_path, sleepers):
    session(tmp_path, sleepers().pid, "alpha")
    session(tmp_path, sleepers().pid, "shellish", status="shell")
    session(tmp_path, sleepers().pid, "reused", proc_start="1")
    dead = subprocess.Popen(["true"])
    dead.wait()
    session(tmp_path, dead.pid, "dead", proc_start="1")
    assert run(tmp_path) == ""


def test_own_session_is_not_counted_twice(tmp_path, sleepers):
    session(tmp_path, os.getpid(), "me")
    session(tmp_path, sleepers().pid, "alpha")
    assert run(tmp_path) == ""
    assert "2 Claude sessions" in run(tmp_path, SESSIONS_MAX="1")


def test_bad_limit_and_bad_files_fail_open(tmp_path, sleepers):
    session(tmp_path, sleepers().pid, "alpha")
    (tmp_path / "sessions" / "broken.json").write_text("{not json")
    assert run(tmp_path, SESSIONS_MAX="1.5") == ""
    assert "2 Claude sessions" in run(tmp_path, SESSIONS_MAX="1")
