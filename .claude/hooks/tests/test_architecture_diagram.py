"""Dated Mermaid diagram in .claude/memory/ARCHITECTURE.md: template, upgrade backfill, skill contracts."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "config/memory-templates/ARCHITECTURE.md"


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
