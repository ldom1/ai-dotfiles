"""Tests for check_log: the capture session log format checks."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from check_log import check, main  # pylint: disable=wrong-import-position  # sys.path set above

GOOD = """## Fix the merge guard

**Owner recall:** the guard blocked data-only commands; it now passes them.
**Goal:** stop false positives.
**Changes:**
- `.claude/hooks/merge-guard.sh`: pass data-only commands (#50). See [[git-patterns#^g7]].
**Commands/tests:** `pytest .claude/hooks/tests`
**Follow-ups:** none
**Ontologie:** none (checked: python, pytest)
**Pitfall hit:** [[pitfalls#^v5]]
"""


def write(tmp_path: Path, text: str, name: str = "2026-10-15-merge-guard.md") -> Path:
    """Write text to a session log file in tmp_path and return its path."""
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def make_vault(tmp_path: Path) -> Path:
    """Build a small vault with two notes and a hidden folder holding one more."""
    vault = tmp_path / "vault"
    (vault / "resources/knowledge/patterns").mkdir(parents=True)
    (vault / "resources/knowledge/patterns/git-patterns.md").write_text("x")
    (vault / "pitfalls.md").write_text("x")
    (vault / ".obsidian").mkdir()
    (vault / ".obsidian/hidden-note.md").write_text("x")
    return vault


def test_good_log_passes(tmp_path):
    """Good log passes."""
    assert not check(write(tmp_path, GOOD), make_vault(tmp_path))


def test_lookup_only_passes(tmp_path):
    """Lookup only passes."""
    assert not check(write(tmp_path, "Lookup/Q&A only. No files modified.\n"))


def test_bad_filename(tmp_path):
    """Bad filename."""
    fails = check(write(tmp_path, GOOD, name="notes.md"))
    assert any(f.startswith("filename:") for f in fails)


def test_no_topic_block(tmp_path):
    """No topic block."""
    fails = check(write(tmp_path, "**Goal:** x\n"))
    assert any(f.startswith("structure:") for f in fails)


def test_missing_section(tmp_path):
    """Missing section."""
    fails = check(write(tmp_path, GOOD.replace("**Follow-ups:** none\n", "")))
    assert "section: 'Follow-ups' appears 0 times in 'Fix the merge guard'" in fails


def test_extra_section(tmp_path):
    """Extra section."""
    fails = check(write(tmp_path, GOOD + "**Decisions:** keep it\n"))
    assert "extra section: 'Decisions' in 'Fix the merge guard'" in fails


def test_wrong_order(tmp_path):
    """Wrong order."""
    text = GOOD.replace("**Goal:** stop false positives.\n", "") + "**Goal:** late\n"
    fails = check(write(tmp_path, text))
    assert any(f.startswith("order:") for f in fails)


def test_second_block_is_checked(tmp_path):
    """Second block is checked."""
    text = GOOD + "\n## Second topic\n\n**Goal:** x\n**Follow-ups:** none\n"
    fails = check(write(tmp_path, text))
    assert "section: 'Changes' appears 0 times in 'Second topic'" in fails


def test_real_variants_pass(tmp_path):
    """Real variants pass."""
    text = GOOD + (
        "\n## Same thread, later\n\n**Owner recall:** same guard, second PR.\n"
        "**Changes (notion-pilot `develop`):** x\n"
        "**Follow-ups:** none\n**Ontologie:** none (checked: notion)\n"
        "**Pitfall hit:** [[pitfalls#^s1]]\n"
    )
    assert not check(write(tmp_path, text, name="2026-10-14-guide-v1.4.0.md"))


def test_sop_line_from_capture_step_3c_passes(tmp_path):
    """capture step 3c point 4 adds `**SOP:** [[<slug>-sop]]` to the log, once per SOP."""
    text = GOOD + "**SOP:** [[ai-dotfiles-release-sop]]\n**SOP:** [[backup-sop]]\n"
    assert not check(write(tmp_path, text))


def test_duplicate_section(tmp_path):
    """Duplicate section."""
    fails = check(write(tmp_path, GOOD + "**Follow-ups:** more\n"))
    assert "section: 'Follow-ups' appears 2 times in 'Fix the merge guard'" in fails


def test_folder_link(tmp_path):
    """Folder link."""
    fails = check(write(tmp_path, GOOD + "See [[notion-pilot/CONTEXT]] and [[pitfalls.md]].\n"))
    assert any("folder link: [[notion-pilot/CONTEXT]]" in f for f in fails)
    assert any("folder link: [[pitfalls.md]]" in f for f in fails)


def test_broken_link_only_with_vault(tmp_path):
    """Broken link only with vault."""
    path = write(tmp_path, GOOD + "See [[no-such-note|alias]] and [[hidden-note]].\n")
    assert not check(path)
    fails = check(path, make_vault(tmp_path))
    assert any("broken link: [[no-such-note]]" in f for f in fails)
    assert any("broken link: [[hidden-note]]" in f for f in fails)


def test_code_is_ignored(tmp_path):
    """Code is ignored."""
    text = GOOD + "Run `[[a/b]]` and `**Fake:**`.\n\n```\n**Decisions:** x\n[[c/d]]\n```\n"
    assert not check(write(tmp_path, text))


def test_main_exit_codes(tmp_path, capsys):
    """Main exit codes."""
    assert main([str(write(tmp_path, GOOD))]) == 0
    assert capsys.readouterr().out.strip() == "OK"
    bad = write(tmp_path, GOOD + "**Decisions:** x\n", name="2026-10-15-bad.md")
    assert main([str(bad)]) == 1
    assert capsys.readouterr().out.startswith("FAIL extra section:")
    assert main([str(tmp_path / "missing.md")]) == 2


HARNESS = """## Add a merge guard

**Owner recall:** merges were unsafe; a hook now blocks them.
**Goal:** stop bad merges.
**Changes:** hook added.
**Follow-ups:** none
**Ontologie:** none (checked: bash)
**Harness changes:**
- `.claude/hooks/merge-guard.sh` · block data-only merges · expected: fewer refusals · check: merge-guard refusals
- `skills/capture/SKILL.md` · add metrics label · expected: Metrics line in logs · check: grep '**Metrics:**' inbox/daily
**Metrics:** 1a2b3c4d · 42 min · 12 tool calls
"""


def test_harness_changes_and_metrics_labels_ok(tmp_path):
    """Harness changes and metrics labels ok."""
    assert not check(write(tmp_path, HARNESS))


def test_labels_order(tmp_path):
    """Labels order."""
    text = "## t\n\n**Goal:** g\n**Metrics:** 1a2b3c4d\n**Changes:** c\n**Follow-ups:** none\n"
    fails = check(write(tmp_path, text))
    assert any(f.startswith("order:") for f in fails)


def test_lookup_only_still_ok(tmp_path):
    """Lookup only still ok."""
    assert not check(write(tmp_path, "Lookup/Q&A only. No files modified.\n"))


def test_bad_harness_row_fails(tmp_path):
    """Bad harness row fails."""
    text = HARNESS.replace(
        "\n**Metrics:** 1a", "\n- component · change · check: c\n**Metrics:** 1a"
    )
    fails = check(write(tmp_path, text))
    assert fails == ["harness row: Add a merge guard: line 11"]


def test_harness_row_with_dot_and_verdict_ok(tmp_path):
    """Harness row with dot and verdict ok."""
    text = HARNESS.replace(
        "\n**Metrics:** 1a",
        "\n- a · b · c · expected: e · f · check: c · verdict: helped (1 vs 2, 2026-01-01)\n"
        "**Metrics:** 1a",
    )
    assert not check(write(tmp_path, text))


COVERAGE = "**Coverage:** note=2 live/code=3 wrong=1 vault=2 repo=1\n"
METRICS = "**Metrics:** abcd1234 2026-11-24 homelab 10min $? turns=1 ok\n"


def test_coverage_line_valid(tmp_path):
    """Coverage line valid."""
    assert not check(write(tmp_path, GOOD + COVERAGE + METRICS))


def test_coverage_line_bad_format(tmp_path):
    """Coverage line bad format."""
    fails = check(write(tmp_path, GOOD + "**Coverage:** 3 faits\n"))
    assert any(f.startswith("coverage:") for f in fails), fails


def test_coverage_optional(tmp_path):
    """Coverage optional."""
    assert not check(write(tmp_path, GOOD + METRICS))


def test_coverage_order(tmp_path):
    """Coverage order."""
    fails = check(write(tmp_path, GOOD + METRICS + COVERAGE))
    assert any(f.startswith("order:") for f in fails), fails


def test_coverage_in_code_fence_is_ignored(tmp_path):
    """Coverage in code fence is ignored."""
    log = GOOD + "\n```\n**Coverage:** <optional; note=<n>>\n```\n"
    assert not check(write(tmp_path, log))


def test_coverage_with_qualifier_is_validated(tmp_path):
    """Coverage with qualifier is validated."""
    fails = check(write(tmp_path, GOOD + "**Coverage (homelab):** 3 faits\n"))
    assert any(f.startswith("coverage:") for f in fails), fails


def test_capture_requires_the_ontologie_line(tmp_path):
    """Capture requires the ontologie line."""
    # Capture step 3 "Ontologie" must leave a trace: the elements added or proposed,
    # or none with the list checked.
    fails = check(
        write(tmp_path, GOOD.replace("**Ontologie:** none (checked: python, pytest)\n", ""))
    )
    assert "section: 'Ontologie' appears 0 times in 'Fix the merge guard'" in fails


def test_capture_rejects_an_empty_ontologie_line(tmp_path):
    """Capture rejects an empty ontologie line."""
    fails = check(
        write(
            tmp_path,
            GOOD.replace("**Ontologie:** none (checked: python, pytest)", "**Ontologie:**"),
        )
    )
    assert (
        "ontologie: empty in 'Fix the merge guard'; list the elements or write none (checked: ...)"
        in fails
    )


def test_ontologie_comes_after_follow_ups(tmp_path):
    """Ontologie comes after follow ups."""
    text = GOOD.replace("**Ontologie:** none (checked: python, pytest)\n", "").replace(
        "**Goal:**", "**Ontologie:** [[pytest]]\n**Goal:**"
    )
    fails = check(write(tmp_path, text))
    assert any(f.startswith("order: 'Fix the merge guard'") for f in fails)


def test_missing_owner_recall(tmp_path):
    """Missing owner recall."""
    fails = check(
        write(
            tmp_path,
            GOOD.replace(
                "**Owner recall:** the guard blocked data-only commands; it now passes them.\n", ""
            ),
        )
    )
    assert "section: 'Owner recall' appears 0 times in 'Fix the merge guard'" in fails


def test_empty_owner_recall(tmp_path):
    """Empty owner recall."""
    text = GOOD.replace(
        "**Owner recall:** the guard blocked data-only commands; it now passes them.",
        "**Owner recall:**",
    )
    assert (
        "owner recall: empty in 'Fix the merge guard'; paste the owner's lines from step 0"
        in check(write(tmp_path, text))
    )


def test_owner_recall_on_following_lines_passes(tmp_path):
    """Owner recall on following lines passes."""
    text = GOOD.replace(
        "**Owner recall:** the guard blocked data-only commands; it now passes them.",
        "**Owner recall:**\n- the guard blocked data-only commands\n- it now passes them",
    )
    assert not check(write(tmp_path, text), make_vault(tmp_path))
