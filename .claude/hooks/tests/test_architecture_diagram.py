"""Architecture views (Mermaid source, diagram-design SVG) and their dated anchor.

Covers the template, the upgrade and the skill contracts.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "config/memory-templates/ARCHITECTURE.md"
FIXTURE = ROOT / "scripts/tests/diagram-freshness-fixture.sh"


def _frontmatter(text: str) -> str:
    """The frontmatter block of a Markdown text."""
    return text.split("\n---\n", 1)[0]


def test_template_has_diagram_and_freshness_keys():
    """The ARCHITECTURE template has a Diagram section and the freshness keys."""
    text = TEMPLATE.read_text()
    head = _frontmatter(text)
    for key in ("updated:", "last_verified:", "source_repos: []", "key_files: {}", "commits: {}"):
        assert key in head
    assert "\n## Diagram\n" in text
    assert "@{ shape }" in text  # named as forbidden in the comment
    assert "--short=12" in text


def test_template_declares_views_and_refresh():
    """The template declares `views:` and `refresh:` and states the diagram size rules."""
    text = TEMPLATE.read_text()
    head = _frontmatter(text)
    assert "\nviews:" in head and "\nrefresh:" in head
    diagram = text.split("\n## Diagram\n", 1)[1]
    for token in (
        "overview.mmd",
        "≤ 9 nodes",
        "≤ 24",
        "![overview](../../architecture/overview.svg)",
        "<slug>-<view>.svg",
        "classDef focus",
    ):
        assert token in diagram
    assert "Aim for ≤ 15 nodes" not in text
    assert "```mermaid" not in text


def test_upgrade_backfills_diagram_into_old_architecture(tmp_path):
    """The memory merge adds the diagram keys and section to an old ARCHITECTURE file."""
    old = tmp_path / "ARCHITECTURE.md"
    old.write_text(
        "---\ntype: architecture\nupdated: 2026-01-01\n---\n\n"
        "# Architecture\n\n## Stack\n- Python\n"
    )
    before_body = old.read_text().split("\n---\n", 1)[1]
    out = subprocess.run(
        ["python3", str(ROOT / "scripts/merge-memory-md.py"), str(TEMPLATE), str(old)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert out == "changed"
    new = old.read_text()
    head = _frontmatter(new)
    for key in (
        "last_verified:",
        "views:",
        "refresh:",
        "source_repos: []",
        "key_files: {}",
        "commits: {}",
    ):
        assert key in head
    assert "updated: 2026-01-01" in new
    assert head.count("updated:") == 1
    assert "\n## Diagram\n" in new
    assert before_body.strip() in new


def test_upgrade_is_idempotent_on_backfilled_architecture(tmp_path):
    """A second memory merge leaves a backfilled ARCHITECTURE file unchanged."""
    old = tmp_path / "ARCHITECTURE.md"
    old.write_text("---\ntype: architecture\nupdated: 2026-01-01\n---\n\n# Architecture\n")
    cmd = ["python3", str(ROOT / "scripts/merge-memory-md.py"), str(TEMPLATE), str(old)]
    subprocess.run(cmd, capture_output=True, text=True, check=True)
    once = old.read_text()
    out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
    assert out == "unchanged"
    assert old.read_text() == once


def test_brain_init_project_asks_for_the_diagram():
    """The brain-init-project skill asks for a Mermaid diagram and the freshness keys."""
    text = (ROOT / "skills/brain-init-project/SKILL.md").read_text()
    assert "Mermaid flowchart" in text
    assert "git rev-parse --short=12 HEAD" in text
    for key in ("source_repos", "key_files", "commits", "last_verified"):
        assert key in text


def test_brain_init_project_adds_overview_import():
    """The brain-init-project skill adds the overview import to CLAUDE.md and AGENTS.md."""
    text = (ROOT / "skills/brain-init-project/SKILL.md").read_text()
    for token in (
        "architecture/overview.mmd",
        "@architecture/overview.mmd",
        "@../architecture/overview.mmd",
        "CLAUDE.md",
        "AGENTS.md",
        "symlink",
        "views: architecture",
        "### Architecture views",
    ):
        assert token in text


def _views_section() -> str:
    """The Architecture views section of the capture skill."""
    text = (ROOT / "skills/capture/SKILL.md").read_text()
    return text.split("### Architecture views", 1)[1].split("### Diagram freshness", 1)[0]


VIEW_REPORT_LINES = (
    "relevé : <taken_at>",
    "relevé : commande OK",
    "relevé : session",
    "source : <n> vues modifiées",
    "source : inchangée",
    "doc : <n> à jour, <m> redessinées, <k> indéterminées, <o> orphelines",
    "vues : rafraîchissement en échec (<code>)",
    "vues : écart possible (<fichier>)",
    "vues : fidélité incomplète (<vue>)",
    "vues : <n> SVG à redessiner (plugin diagram-design absent)",
    "vues : aucune",
)


def test_capture_has_architecture_views_step():
    """The capture skill has the four ordered architecture view steps and their rules."""
    section = _views_section()
    steps = [
        "1. **Refresh the source",
        "2. **Update the .mmd",
        "3. **Redraw stale SVGs",
        "4. **Report",
    ]
    positions = [section.index(s) for s in steps]
    assert positions == sorted(positions)
    for token in (
        "session diff",
        "git merge-base --is-ancestor",
        "git status --porcelain",
        "undetermined",
        "orphan",
        "fidelity ledger",
        "focus",
        "never commits",
        "export_svg.py --system-fonts",
        "/diagram-design:import-mermaid",
        "--size=doc-wide",
        "--svg-only",
        "<slug>-<view>.svg",
        "never edit an SVG by hand",
        "DIAGRAM_DESIGN_AUTO_REPORT",
        "Diagram freshness",
        *VIEW_REPORT_LINES,
    ):
        assert token in section, token
    # the freshness rule tests a dirty SVG before the commit order,
    # so a dirty SVG is never "up to date"
    assert section.index("undetermined") < section.index("git merge-base --is-ancestor")
    # first match wins: an SVG with no .mmd is an orphan, never "stale" (nothing to redraw from)
    rule = section.split("The first match wins:", 1)[1]
    assert rule.index("orphan") < rule.index("`<view>.svg` missing: stale")
    # an uncommitted .mmd whose SVG was redrawn after it is up to date: /capture never commits
    mmd_dirty = rule.split("`git status --porcelain -- <view>.mmd` not empty", 1)[1].split("\n", 1)[
        0
    ]
    assert (
        "[ <view>.svg -nt <view>.mmd ]" in mmd_dirty
        and "up to date" in mmd_dirty
        and "else stale" in mmd_dirty
    )
    assert rule.index("missing: stale") < rule.index("-nt") < rule.index("undetermined")


def test_capture_views_step_s6_gate_waits_for_refresh():
    """The S6 gate of the views step waits for the refresh when `refresh:` is set."""
    section = _views_section()
    gate = section.split("First, S6", 1)[1].split("1. **Refresh the source", 1)[0]
    assert "only when `refresh:` is empty" in gate
    assert "With `refresh:` set and no `.mmd` yet, run step 1" in gate
    assert "only when `refresh:` is empty" in _freshness_section().split("1. Anchor", 1)[0]


def test_capture_views_step_import_flags_scratchpad_and_report_order():
    """The views step sets the import flags, writes to the scratchpad and orders the report."""
    section = _views_section()
    assert "--audience=engineer" in section
    assert "Write its HTML to the session scratchpad, never next to the `.mmd`" in section
    assert "delete nothing else" in section
    step4 = section.split("4. **Report", 1)[1]
    assert "the S1-S6 `diagramme : …` line comes first" in step4
    assert step4.index("diagramme : …") < step4.index("relevé :")


def test_capture_views_step_covers_vault_names_refresh_diff_and_retry():
    """The views step covers vault file names, the refresh diff and the retry report."""
    section = _views_section()
    assert (
        "For a `vault:` folder, read `<view>.svg` as `<slug>-<view>.svg` everywhere in this step."
        in section
    )
    step1 = section.split("1. **Refresh the source", 1)[1].split("2. **Update the .mmd", 1)[0]
    assert (
        step1.count("also read the session diff for structural changes") == 2
    )  # command and runbook
    assert "skip steps 2-3 and still report" in step1
    assert (
        "if still incomplete after the retry, report `vues : fidélité incomplète (<vue>)`"
        in section
    )


def test_capture_has_the_six_scenario_freshness_contract():
    """The capture skill holds the freshness contract for the six scenarios."""
    text = (ROOT / "skills/capture/SKILL.md").read_text()
    for token in (
        "git cat-file -e",
        "..HEAD -- <key_files>",
        "git status --porcelain -- <key_files>",
        "S1",
        "S2",
        "S3",
        "S4",
        "S5",
        "S6",
        "ancre déplacée",
        "key_files complété",
        "ancre à poser après commit",
    ):
        assert token in text
    assert "origin/<branch>" not in text.split("Diagram freshness", 1)[1].split("\n## ", 1)[0]
    assert "hint" in text and "not a proof" in text


def _freshness_section() -> str:
    """The Diagram freshness section of the capture skill."""
    text = (ROOT / "skills/capture/SKILL.md").read_text()
    return text.split("### Diagram freshness", 1)[1].split("\n## ", 1)[0]


def test_capture_checks_for_missing_views_before_the_anchor():
    """The freshness check looks for missing views before it reads the anchor."""
    section = _freshness_section()
    assert "no `.mmd`" in section
    assert section.index("no `.mmd`") < section.index("1. Anchor")
    assert "```mermaid" not in section


def test_capture_structure_check_covers_commits_since_the_anchor():
    """The structure check covers commits since the anchor and uncommitted files."""
    section = _freshness_section()
    assert "git diff --name-only <sha>..HEAD" in section
    assert "git status --porcelain --untracked-files=all" in section


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    """Run a git command in a repo and return the completed process."""
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
    )


def anchor_of(repo: Path) -> str | None:
    """The fixture anchor sha in the ARCHITECTURE frontmatter, or None."""
    head = _frontmatter((repo / ".claude/memory/ARCHITECTURE.md").read_text())
    found = re.search(r'^\s+fixture: "([0-9a-f]+)"', head, re.MULTILINE)
    return found.group(1) if found else None


@pytest.mark.parametrize(
    "scenario,expected",
    [  # expected: (commits_on_keys, dirty_keys, anchor_ok, has_view, token)
        ("S1", (0, False, True, True, "diagramme : à jour")),
        ("S2", (1, False, True, True, "diagramme : réécrit")),
        ("S2-local", (0, True, True, True, "diagramme : réécrit, ancre à poser après commit")),
        ("S3", (1, False, True, True, "diagramme : ancre déplacée")),
        ("S4", (0, False, True, True, "diagramme : réécrit, key_files complété")),
        ("S5", (0, False, False, True, "diagramme : inconnue (ancre)")),
        ("S6", (0, False, None, False, "vues : aucune")),
    ],
)
def test_fixture_builds_the_scenario(tmp_path, scenario, expected):
    """The fixture builds each freshness scenario with the expected anchor, view and git state."""
    commits_on_keys, dirty_keys, anchor_ok, has_view, token = expected
    repo = tmp_path / "r"
    out = subprocess.run(
        ["bash", str(FIXTURE), str(repo), scenario], capture_output=True, text=True, check=True
    )
    assert out.stdout.strip().splitlines()[-1] == token
    text = (repo / ".claude/memory/ARCHITECTURE.md").read_text()
    assert "\n## Diagram\n" in text  # S6 is the state init/upgrade leave: heading present, no view
    assert (repo / "architecture/overview.mmd").exists() == has_view
    assert ("\nviews: architecture\n" in _frontmatter(text)) == has_view
    sha = anchor_of(repo)
    if anchor_ok is None:
        assert sha is None and "commits: {}" in _frontmatter(text)
        return
    assert len(sha) == 12
    ok = git(repo, "cat-file", "-e", f"{sha}^{{commit}}").returncode == 0
    assert ok == anchor_ok
    if ok:
        log = git(
            repo, "log", "--oneline", f"{sha}..HEAD", "--", "app/", "compose.yaml"
        ).stdout.splitlines()
        assert len(log) == commits_on_keys
    assert (
        bool(git(repo, "status", "--porcelain", "--", "app/", "compose.yaml").stdout) == dirty_keys
    )


def test_fixture_s4_adds_a_folder_outside_key_files(tmp_path):
    """Scenario S4 changes a folder outside the key files after the anchor."""
    repo = tmp_path / "r"
    subprocess.run(["bash", str(FIXTURE), str(repo), "S4"], capture_output=True, check=True)
    sha = anchor_of(repo)
    changed = git(repo, "diff", "--name-only", f"{sha}..HEAD").stdout.split()
    assert [f for f in changed if not f.startswith(".claude/")] == ["worker/main.py"]


def test_fixture_rejects_unknown_scenario(tmp_path):
    """The fixture exits with code 2 for an unknown scenario."""
    r = subprocess.run(
        ["bash", str(FIXTURE), str(tmp_path / "r"), "S9"], capture_output=True, check=False
    )
    assert r.returncode == 2
