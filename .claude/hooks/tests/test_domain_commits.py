"""domain.py check: the `commits:` anchors of the domain notes exist and are compared with their repo.

FAIL blocks (missing anchor, unknown commit or repo); WARN only informs (stale note, no clone).
"""

import importlib.util
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "domain.py"
spec = importlib.util.spec_from_file_location("domain", SCRIPT)
assert spec is not None and spec.loader is not None
domain = importlib.util.module_from_spec(spec)
spec.loader.exec_module(domain)

INDEX = """---
title: homelab
repos:
  - {key: app, remote: me/app, branch: main, path: app}
  - {key: absent, remote: me/absent, branch: main, path: absent}
map:
  - topic: App
    question: How does it run?
    notes: [app-note]
---
# homelab
"""


def git(repo: Path, *args: str) -> str:
    """Run git in a test repo with a fixed identity and return its output."""
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.org"]
    out = subprocess.run(
        ["git", "-C", str(repo), *identity, *args], check=True, capture_output=True, text=True
    )
    return out.stdout.strip()


def commit(repo: Path, rel: str, text: str) -> str:
    """Commit one file and return the full SHA."""
    (repo / rel).write_text(text, encoding="utf-8")
    git(repo, "add", rel)
    git(repo, "commit", "-qm", f"change {rel}")
    return git(repo, "rev-parse", "HEAD")


class Lab:
    """A vault with one domain, an upstream repo and its clone under LAB_ROOT."""

    def __init__(self, tmp_path: Path) -> None:
        self.vault, self.lab, self.upstream = (tmp_path / d for d in ("vault", "lab", "upstream"))
        self.lab.mkdir()
        subprocess.run(["git", "init", "-qb", "main", str(self.upstream)], check=True)
        self.first = commit(self.upstream, "compose.yml", "v1\n")
        subprocess.run(
            ["git", "clone", "-q", str(self.upstream), str(self.lab / "app")], check=True
        )
        self.folder = self.vault / "resources/knowledge/homelab"
        (self.folder / "apps").mkdir(parents=True)
        (self.folder / "index.md").write_text(INDEX, encoding="utf-8")
        self.note("")
        domain.write_map(self.vault, "homelab")

    def note(self, header: str) -> None:
        """Write the app note with these header lines."""
        path = self.folder / "apps/app-note.md"
        path.write_text(f"---\ntitle: app\n{header}---\n# app\n", encoding="utf-8")

    def anchored(self, sha: str, repo: str = "app") -> None:
        """Write the app note anchored to a commit, with compose.yml as its key file."""
        self.note(
            f"source_repos: [{repo}]\nkey_files:\n  {repo}: [compose.yml]\n"
            f'commits:\n  {repo}: "{sha}"\n'
        )

    def check(self) -> int:
        """Run `check` on the domain."""
        return domain.check(self.vault, "homelab", self.lab)


@pytest.fixture
def lab(tmp_path: Path) -> Lab:
    """A fresh lab."""
    return Lab(tmp_path)


def test_check_is_silent_on_a_current_anchor_and_on_a_note_without_repo(lab, capsys):
    """A note that cites no repo needs no anchor; an up-to-date one gives no line."""
    assert lab.check() == 0
    lab.anchored(lab.first[:7])
    assert lab.check() == 0
    out = capsys.readouterr().out
    assert "WARN" not in out and "FAIL" not in out


def test_check_fails_when_a_note_cites_a_repo_without_commit(lab, capsys):
    """`source_repos` without an entry in `commits` blocks."""
    lab.note("source_repos: [app]\n")
    assert lab.check() == 1
    assert "FAIL resources/knowledge/homelab/index.md: [[app-note]] app: no commit" in (
        capsys.readouterr().out
    )


def test_check_fails_on_an_unknown_commit(lab, capsys):
    """A SHA that is not in the repo, even after a fetch, blocks."""
    lab.anchored("deadbeef")
    assert lab.check() == 1
    assert "[[app-note]] app: commit deadbeef is not in the repo" in capsys.readouterr().out


def test_check_fails_on_a_repo_that_the_index_does_not_list(lab, capsys):
    """An anchor to a deleted or renamed repo cannot be checked: it blocks."""
    lab.anchored(lab.first, repo="old-dashboard")
    assert lab.check() == 1
    assert "[[app-note]] old-dashboard: not in repos:" in capsys.readouterr().out


def test_check_fetches_before_it_calls_a_commit_unknown(lab, capsys):
    """An anchor newer than the local clone is not a failure."""
    lab.anchored(commit(lab.upstream, "compose.yml", "v2\n"))
    assert lab.check() == 0
    assert "FAIL" not in capsys.readouterr().out


def test_check_only_warns_when_a_commit_cannot_be_fetched(lab, capsys):
    """Offline, an unknown commit proves nothing."""
    lab.upstream.rename(lab.upstream.with_name("gone"))
    lab.anchored("deadbeef")
    assert lab.check() == 0
    assert "WARN [[app-note]] app: commit deadbeef not checked" in capsys.readouterr().out


def test_check_warns_on_a_stale_note_for_its_key_files_only(lab, capsys):
    """Commits on the key files make a note stale; other files do not."""
    lab.anchored(lab.first)
    commit(lab.upstream, "README.md", "doc\n")
    git(lab.lab / "app", "fetch", "-q")
    assert lab.check() == 0
    assert "WARN" not in capsys.readouterr().out
    commit(lab.upstream, "compose.yml", "v2\n")
    git(lab.lab / "app", "fetch", "-q")
    assert lab.check() == 0
    out = capsys.readouterr().out
    assert "WARN [[app-note]] app: 1 commits behind origin/main on its key files" in out
    assert "OK homelab: 1 topics" in out


def test_check_warns_on_a_commit_that_is_not_on_the_branch(lab, capsys):
    """A squash-merged branch leaves an anchor that the branch never had."""
    clone = lab.lab / "app"
    git(clone, "checkout", "-qb", "feature")
    lab.anchored(commit(clone, "compose.yml", "wip\n"))
    assert lab.check() == 0
    assert "is not on origin/main" in capsys.readouterr().out


def test_check_warns_when_the_repo_is_not_cloned(lab, capsys):
    """A repo that is not on this machine is not a failure."""
    lab.anchored("deadbeef", repo="absent")
    assert lab.check() == 0
    assert "WARN [[app-note]] absent: not checked, no clone" in capsys.readouterr().out
