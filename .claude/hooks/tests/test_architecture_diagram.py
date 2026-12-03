"""Dated Mermaid diagram in .claude/memory/ARCHITECTURE.md: template, upgrade backfill, skill contracts."""
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "config/memory-templates/ARCHITECTURE.md"
FIXTURE = ROOT / "scripts/tests/diagram-freshness-fixture.sh"


def _frontmatter(text: str) -> str:
    return text.split("\n---\n", 1)[0]


def test_template_has_diagram_and_freshness_keys():
    text = TEMPLATE.read_text()
    head = _frontmatter(text)
    for key in ("updated:", "last_verified:", "source_repos: []", "key_files: {}", "commits: {}"):
        assert key in head
    assert "\n## Diagram\n" in text
    assert "@{ shape }" in text  # named as forbidden in the comment
    assert "--short=12" in text


def test_upgrade_backfills_diagram_into_old_architecture(tmp_path):
    old = tmp_path / "ARCHITECTURE.md"
    old.write_text("---\ntype: architecture\nupdated: 2026-01-01\n---\n\n# Architecture\n\n## Stack\n- Python\n")
    before_body = old.read_text().split("\n---\n", 1)[1]
    out = subprocess.run(
        ["python3", str(ROOT / "scripts/merge-memory-md.py"), str(TEMPLATE), str(old)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    assert out == "changed"
    new = old.read_text()
    head = _frontmatter(new)
    for key in ("last_verified:", "source_repos: []", "key_files: {}", "commits: {}"):
        assert key in head
    assert "updated: 2026-01-01" in new
    assert head.count("updated:") == 1
    assert "\n## Diagram\n" in new
    assert before_body.strip() in new


def test_upgrade_is_idempotent_on_backfilled_architecture(tmp_path):
    old = tmp_path / "ARCHITECTURE.md"
    old.write_text("---\ntype: architecture\nupdated: 2026-01-01\n---\n\n# Architecture\n")
    cmd = ["python3", str(ROOT / "scripts/merge-memory-md.py"), str(TEMPLATE), str(old)]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    once = old.read_text()
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
    assert out == "unchanged"
    assert old.read_text() == once


def test_brain_init_project_asks_for_the_diagram():
    text = (ROOT / "skills/brain-init-project/SKILL.md").read_text()
    assert "Mermaid flowchart" in text
    assert "git rev-parse --short=12 HEAD" in text
    for key in ("source_repos", "key_files", "commits", "last_verified"):
        assert key in text


def test_capture_has_the_six_scenario_freshness_contract():
    text = (ROOT / "skills/capture/SKILL.md").read_text()
    for token in ("git cat-file -e", "..HEAD -- <key_files>", "git status --porcelain -- <key_files>",
                  "S1", "S2", "S3", "S4", "S5", "S6", "ancre déplacée", "key_files complété",
                  "ancre à poser après commit"):
        assert token in text
    assert "origin/<branch>" not in text.split("Diagram freshness", 1)[1].split("\n## ", 1)[0]
    assert "hint" in text and "not a proof" in text


def _freshness_section() -> str:
    text = (ROOT / "skills/capture/SKILL.md").read_text()
    return text.split("### Diagram freshness", 1)[1].split("\n## ", 1)[0]


def test_capture_checks_for_an_empty_diagram_before_the_anchor():
    section = _freshness_section()
    assert "no ```mermaid block" in section
    assert section.index("no ```mermaid block") < section.index("1. Anchor")


def test_capture_structure_check_covers_commits_since_the_anchor():
    section = _freshness_section()
    assert "git diff --name-only <sha>..HEAD" in section
    assert "git status --porcelain --untracked-files=all" in section


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def anchor_of(repo: Path) -> str | None:
    head = _frontmatter((repo / ".claude/memory/ARCHITECTURE.md").read_text())
    found = re.search(r'^\s+fixture: "([0-9a-f]+)"', head, re.M)
    return found.group(1) if found else None


@pytest.mark.parametrize("scenario,commits_on_keys,dirty_keys,anchor_ok,has_mermaid,token", [
    ("S1", 0, False, True, True, "diagramme : à jour"),
    ("S2", 1, False, True, True, "diagramme : réécrit"),
    ("S2-local", 0, True, True, True, "diagramme : réécrit, ancre à poser après commit"),
    ("S3", 1, False, True, True, "diagramme : ancre déplacée"),
    ("S4", 0, False, True, True, "diagramme : réécrit, key_files complété"),
    ("S5", 0, False, False, True, "diagramme : inconnue (ancre)"),
    ("S6", 0, False, None, False, "diagramme : absent (proposer d'en créer un)")])
def test_fixture_builds_the_scenario(tmp_path, scenario, commits_on_keys, dirty_keys, anchor_ok, has_mermaid, token):
    repo = tmp_path / "r"
    out = subprocess.run(["bash", str(FIXTURE), str(repo), scenario], capture_output=True, text=True, check=True)
    assert out.stdout.strip().splitlines()[-1] == token
    text = (repo / ".claude/memory/ARCHITECTURE.md").read_text()
    assert "\n## Diagram\n" in text  # S6 is the state init/upgrade leave: heading present, no block
    assert ("```mermaid" in text) == has_mermaid
    sha = anchor_of(repo)
    if anchor_ok is None:
        assert sha is None and "commits: {}" in _frontmatter(text)
        return
    assert len(sha) == 12
    ok = git(repo, "cat-file", "-e", f"{sha}^{{commit}}").returncode == 0
    assert ok == anchor_ok
    if ok:
        log = git(repo, "log", "--oneline", f"{sha}..HEAD", "--", "app/", "compose.yaml").stdout.splitlines()
        assert len(log) == commits_on_keys
    assert bool(git(repo, "status", "--porcelain", "--", "app/", "compose.yaml").stdout) == dirty_keys


def test_fixture_s4_adds_a_folder_outside_key_files(tmp_path):
    repo = tmp_path / "r"
    subprocess.run(["bash", str(FIXTURE), str(repo), "S4"], capture_output=True, check=True)
    sha = anchor_of(repo)
    changed = git(repo, "diff", "--name-only", f"{sha}..HEAD").stdout.split()
    assert [f for f in changed if not f.startswith(".claude/")] == ["worker/main.py"]


def test_fixture_rejects_unknown_scenario(tmp_path):
    r = subprocess.run(["bash", str(FIXTURE), str(tmp_path / "r"), "S9"], capture_output=True)
    assert r.returncode == 2
