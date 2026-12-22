"""Tests that the capture SKILL.md and the memory templates stay consistent."""

import importlib.util
import os
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]


def skill_text() -> str:
    """Return the text of the capture SKILL.md."""
    return (REPO / "skills/capture/SKILL.md").read_text(encoding="utf-8")


def template_headers(name: str) -> list[str]:
    """Return the `## ` headings of a memory template."""
    text = (REPO / "config/memory-templates" / name).read_text(encoding="utf-8")
    return re.findall(r"^## (.+)$", text, re.MULTILINE)


def test_roadmap_template_and_capture_agree():
    """Roadmap template and capture agree."""
    assert template_headers("ROADMAP.md") == [
        "Now",
        "Next",
        "Later",
        "Open debt",
        "Gates",
        "Rejected",
    ]
    skill = skill_text()
    for name in ("Gates", "Rejected"):
        assert f"`{name}`" in skill


def test_capture_routes_human_items_to_review():
    """Capture routes human items to review."""
    skill = skill_text()
    assert "inbox/review/" in skill
    assert "why_not_agent" in skill
    assert "_templates/review-item.md" in skill
    assert (
        'uv run --script ~/ai-dotfiles/scripts/tasks-review.py check "${BRAIN_PATH:?}/inbox/review"'
        in skill
    )


def test_capture_review_agent_side_rules():
    """Capture review agent side rules."""
    skill = skill_text()
    assert (
        '"${BRAIN_PATH:?}/inbox/review"' in skill
    )  # unset BRAIN_PATH fails loudly, not `OK 0 items`
    assert "`status: fait`" in skill and "`écarté`" in skill
    assert "status: répondu" not in skill  # only the human sets répondu
    assert "only the human sets `répondu`" in skill
    assert "[review] … répondu" in skill  # read-back of the human's answers
    assert "`session:` with `$CLAUDE_SESSION_ID`" in skill


def test_capture_reads_ticked_arbitrages():
    """Capture reads ticked arbitrages."""
    skill = skill_text()
    assert (
        "the recommended one first" in skill
    )  # a ticked arbitrage with no answer accepts the first option
    assert "`done: true`" in skill  # read-back covers the checkbox, not only `répondu`
    assert "never ticks `done`" in skill  # the checkbox is the human's


def test_pitfall_rules_have_one_home():
    """Pitfall rules have one home."""
    rules = REPO / "skills/brain-audit/reference/pitfall-rules.md"
    assert rules.is_file()
    assert "Letters in `pitfalls.md`" in rules.read_text(encoding="utf-8")
    compile_text = (REPO / "skills/brain-audit/skills/compile/SKILL.md").read_text(encoding="utf-8")
    for text in (skill_text(), compile_text):
        assert "reference/pitfall-rules.md" in text
        assert (
            "Letters in `pitfalls.md`" not in text
        )  # the id-letter sentence lives only in the reference
        assert "check-pitfalls-budget.sh" not in text


def test_capture_does_not_read_brain_env():
    """Capture does not read brain env."""
    assert "brain.env" not in skill_text()  # SessionStart exports BRAIN_PATH


def test_connect_has_no_commit_step():
    """Connect has no commit step."""
    connect = (REPO / "skills/brain-audit/skills/connect/SKILL.md").read_text(encoding="utf-8")
    assert "git commit" not in connect
    assert "-patterns.md" not in connect
    assert "resources/knowledge/*-patterns" not in connect


def test_compile_writes_patterns_in_one_format():
    """Compile writes patterns in one format."""
    compile_text = (REPO / "skills/brain-audit/skills/compile/SKILL.md").read_text(encoding="utf-8")
    assert "## Rules" in compile_text
    assert "Observed in" in compile_text
    assert "never paths" in compile_text


def test_compile_keeps_paths_and_never_reformats():
    """Compile keeps paths and never reformats."""
    compile_text = (REPO / "skills/brain-audit/skills/compile/SKILL.md").read_text(encoding="utf-8")
    assert "paths:" in compile_text
    assert "Never reformat" in compile_text


def test_capture_and_localbrain_share_destination_rule():
    """Capture and localbrain share destination rule."""
    root = Path(__file__).parents[4]
    capture = (root / "skills/capture/SKILL.md").read_text(encoding="utf-8")
    localbrain = (root / "LocalBrain.md").read_text(encoding="utf-8")
    for text in (capture, localbrain):
        assert "resources/knowledge/<domain>/" in text
        for dest in ("pitfalls.md", "<repo>/.claude/memory/", "Live now"):
            assert dest in text, dest


def test_domain_project_keeps_only_state_in_repo():
    """Domain project keeps only state in repo."""
    capture = (REPO / "skills/capture/SKILL.md").read_text(encoding="utf-8")
    localbrain = (REPO / "LocalBrain.md").read_text(encoding="utf-8")
    for text in (capture, localbrain):
        assert "one note per app" in text
        assert "only state and decisions" in text


def test_capture_has_supersede_verdict():
    """Capture has supersede verdict."""
    skill = skill_text()
    for needle in (
        "**Supersede",
        "-superseded.md",
        "detect:",
        "pattern-drift.py scan",
        "pattern-drift.py check",
        "~/ai-dotfiles/skills/brain-audit/reference/pitfall-rules.md",
        "bash ~/ai-dotfiles/scripts/build-agent-rules.sh",
        "Never edit code or commit in the scanned repos",
    ):
        assert needle in skill


def test_capture_keeps_drift_markers():
    """Capture keeps drift markers."""
    step3 = skill_text().split("## 3.")[1].split("## 4.")[0]
    assert "<!-- pattern-drift:" in step3
    assert "never remove" in step3


def test_brain_audit_runs_drift():
    """Brain audit runs drift."""
    text = (REPO / "skills/brain-audit/SKILL.md").read_text(encoding="utf-8")
    assert "`compile` → `drift`" in text
    assert "pattern-drift.py check" in text
    assert "remplace ^" in text


def test_digest_lists_migrations():
    """Digest lists migrations."""
    text = (REPO / "skills/brain-audit/skills/digest/SKILL.md").read_text(encoding="utf-8")
    for needle in (
        "opened",
        "closed",
        "incomplete",
        "à vérifier",
        "modified <slug>",
        "WARN not-cloned",
    ):
        assert needle in text


def _vault() -> Path:
    """Return the vault path from BRAIN_PATH or config/brain.env; skip the test without a vault."""
    brain = os.environ.get("BRAIN_PATH")
    if not brain:
        env = REPO / "config/brain.env"
        if env.is_file():
            m = re.search(
                r"^(?:export\s+)?BRAIN_PATH=[\"']?([^\"'\n]+)", env.read_text(), re.MULTILINE
            )
            brain = m.group(1).replace("$HOME", str(Path.home())) if m else None
    if not brain or not (Path(brain) / "resources/knowledge/patterns").is_dir():
        pytest.skip("no vault: BRAIN_PATH unset or without patterns")
    return Path(brain)


def _parse_rules():
    """Load scripts/pattern-drift.py and return its parse_rules function."""
    spec = importlib.util.spec_from_file_location(
        "pattern_drift", REPO / "scripts/pattern-drift.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.parse_rules


def test_agents_python_ids_are_active():
    """Agents python ids are active."""
    patterns = _vault() / "resources/knowledge/patterns"
    parse_rules = _parse_rules()
    active = {r.id for r in parse_rules(patterns / "python-patterns.md")[0]}
    sup = patterns / "python-patterns-superseded.md"
    superseded = {r.id for r in parse_rules(sup)[0]} if sup.exists() else set()
    text = (REPO / "AGENTS.md").read_text(encoding="utf-8")
    section = re.search(r"^## Python\n(.*?)(?=^## )", text, re.MULTILINE | re.DOTALL).group(1)
    bullets = [b for b in section.splitlines() if b.startswith("- ")]
    assert bullets
    for bullet in bullets:
        ids = re.findall(r"\(\^(p\d+)\)\s*$", bullet)
        assert ids, f"no (^pN) at end of: {bullet[:60]}"
        assert ids[0] in active, f"{ids[0]} not in python-patterns.md"
        assert ids[0] not in superseded, f"{ids[0]} is superseded"


def test_capture_and_compile_search_the_pitfall_archive_before_adding_a_rule():
    """Capture and compile search the pitfall archive before adding a rule."""
    # An archived rule that recurs must be cited from the archive (so promote step 1d restores it),
    # not re-added as a duplicate with a new id.
    compile_text = (REPO / "skills/brain-audit/skills/compile/SKILL.md").read_text(encoding="utf-8")
    for text in (skill_text(), compile_text):
        assert "pitfalls-archive.md" in text
        assert "[[pitfalls-archive#^" in text


def test_sop_proposal_lives_in_brain_audit_compile_not_capture():
    """Owner, 2026-12-14: one SOP question per capture is too many; compile asks for repeats."""
    assert "sop-builder" not in skill_text()
    compile_text = (REPO / "skills/brain-audit/skills/compile/SKILL.md").read_text(encoding="utf-8")
    step = compile_text.split("## 2b")[1].split("## 3")[0]
    assert "2 or more session logs" in step
    assert "`sop-builder`" in step
    assert "resources/knowledge/sops/" in step
    assert "resources/knowledge/<d>/sops/" in step
    assert "Never write an SOP without the owner's yes" in step


def test_domain_harness_regenerates_inventory_before_check():
    """Spec 2026-12-15 harness ai-dotfiles, step 6: 3b runs `inventory` then `check`."""
    step = skill_text().split("## 3b")[1].split("## 4")[0]
    inventory = "uv run --script ~/ai-dotfiles/scripts/domain.py inventory <d>"
    check = "uv run --script ~/ai-dotfiles/scripts/domain.py check <d>"
    assert inventory in step and check in step
    assert step.index(inventory) < step.index(check)  # check also fails on a stale inventory.md
    assert "`inventory:`" in step  # only a domain whose index.md declares it


def test_vault_views_refresh_the_repo_svg_copy():
    """Spec D2: the vault holds the views; the README keeps a byte copy that /capture writes."""
    views = skill_text().split("### Architecture views")[1].split("### Diagram freshness")[0]
    assert "cmp -s" in views  # copy only when the bytes differ
    assert "copie repo :" in views
    assert "never redraw it in the repo" in views


def test_capture_reports_promo_video_staleness_without_rendering():
    """Spec step 6: `vidéo : à jour | périmée`, a review item, never an automatic render."""
    step = skill_text().split("## 3b")[1].split("## 4")[0]
    assert "promotion/video/hyperframes/*/manifest.yaml" in step
    assert "`vidéo : à jour`" in step and "`vidéo : périmée (<scene>: <reason>)`" in step
    assert "website-to-hyperframes-core" in step
    assert "Never render" in step


def test_capture_moves_the_commit_anchor_of_a_domain_note_only_after_a_reread():
    """Every edited domain note gets its commits, and an anchor never moves without a check."""
    skill = skill_text()
    section = skill.split("## 3.1 Commits of a domain note", 1)[1].split("\n## ", 1)[0]
    assert "every domain note this capture creates or edits" in section
    assert "git log -p <sha>..origin/<branch> -- <key_files>" in section
    assert "`last_verified`" in section and "quoted" in section
    assert "leave the old anchor" in section
    assert skill.index("## 3.1 Commits of a domain note") < skill.index("domain.py check <d>")
