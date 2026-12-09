"""sync.sh must never leave or commit conflict markers after a conflicting stash pop.

Real case: 2026-11-26 and 2026-11-30, `projects/ai-dotfiles.md` was committed with
`<<<<<<< Updated upstream` / `>>>>>>> Stashed changes` blocks.
"""

import os
import shutil
import subprocess
from pathlib import Path

SYNC = Path(__file__).parent.parent / "sync.sh"


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def init_repo(path: Path) -> None:
    git(path, "init", "-q", "-b", "main")
    git(path, "config", "user.email", "t@example.com")
    git(path, "config", "user.name", "t")


def setup(tmp_path: Path) -> tuple[Path, Path, dict]:
    """A vault clone whose local edit conflicts with a newer upstream commit."""
    remote, vault, other = tmp_path / "remote.git", tmp_path / "vault", tmp_path / "other"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    vault.mkdir()
    init_repo(vault)
    (vault / "note.md").write_text("base\n")
    (vault / "free.md").write_text("base\n")
    git(vault, "add", ".")
    git(vault, "commit", "-qm", "base")
    git(vault, "remote", "add", "origin", str(remote))
    git(vault, "push", "-q", "origin", "main")

    git(tmp_path, "clone", "-q", str(remote), str(other))
    git(other, "config", "user.email", "o@example.com")
    git(other, "config", "user.name", "o")
    (other / "note.md").write_text("upstream\n")
    git(other, "commit", "-qam", "upstream edit")
    git(other, "push", "-q", "origin", "main")

    (vault / "note.md").write_text("local\n")  # conflicts with upstream
    (vault / "free.md").write_text("local\n")  # does not conflict

    # sync.sh derives AI_DOTFILES_PATH from its own location: give it a remote-less repo.
    dot = tmp_path / "dot"
    scripts = dot / "skills/brain-sync/scripts"
    scripts.mkdir(parents=True)
    shutil.copy(SYNC, scripts / "sync.sh")
    init_repo(dot)
    env_file = tmp_path / "brain.env"
    env_file.write_text(f'BRAIN_PATH="{vault}"\n')
    env = {k: v for k, v in os.environ.items() if k != "QMD_INDEX_PATH"}
    env.update(BRAIN_ENV_FILE=str(env_file), HOME=str(tmp_path))
    return vault, scripts / "sync.sh", env


def run(script: Path, cmd: str, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(script), cmd], env=env, capture_output=True, text=True)


def test_conflicting_pop_restores_upstream_and_keeps_stash(tmp_path: Path) -> None:
    vault, script, env = setup(tmp_path)
    run(script, "start", env)

    assert (vault / "note.md").read_text() == "upstream\n"
    assert (vault / "free.md").read_text() == "local\n"
    assert git(vault, "diff", "--name-only", "--diff-filter=U") == ""
    assert git(vault, "diff", "--cached", "--name-only") == ""
    stash = git(vault, "stash", "list")
    assert "brain-sync: pre-pull stash" in stash
    assert git(vault, "show", "stash@{0}:note.md") == "local\n"


def test_end_refuses_to_commit_conflict_markers(tmp_path: Path) -> None:
    vault, script, env = setup(tmp_path)
    git(vault, "checkout", "-q", "--", ".")
    (vault / "note.md").write_text("<<<<<<< Updated upstream\nup\n=======\nlocal\n>>>>>>> Stashed changes\n")
    head = git(vault, "rev-parse", "HEAD")

    result = run(script, "end", env)

    assert result.returncode != 0
    assert "conflict markers" in result.stderr
    assert git(vault, "rev-parse", "HEAD") == head
    assert git(vault, "diff", "--cached", "--name-only") == ""
