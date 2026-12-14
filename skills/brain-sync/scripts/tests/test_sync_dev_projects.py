"""Tests for sync_dev_projects: vault scan, summary extraction and the sync plan."""

import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent.parent))

from sync_dev_projects import (  # pylint: disable=wrong-import-position  # sys.path set above
    Row,
    Scan,
    VaultProject,
    plan_sync,
    scan_vault,
)

# Front matter copied from the real $BRAIN_PATH/projects/ai-dotfiles.md (2026-11-22).
AI_DOTFILES = """---
title: ai-dotfiles
created: 2026-04-02
updated: 2026-11-10
tags: [project, claude-code, cursor, vibe, harness, config, skills, marketplace, local-ci]
caps: "[[developer]]"
status: active
path: "~/ai-dotfiles"
repo: https://github.com/ldom1/ai-dotfiles
---

# ai-dotfiles

> Outer harness for AI coding agents: one repo holds the rules, hooks, skills and vault-backed memory of Claude Code, Cursor and Vibe.

## Idea
Text.
"""
SUMMARY = (
    "Outer harness for AI coding agents: one repo holds the rules, hooks, skills and "
    "vault-backed memory of Claude Code, Cursor and Vibe."
)


def note(dir_: Path, slug: str, text: str) -> None:
    """Write a project note file named slug into dir_."""
    (dir_ / f"{slug}.md").write_text(text, encoding="utf-8")


def fm(title: str, status: str = "active", body: str = "") -> str:
    """Return a note with front matter (title, status), an H1 and body."""
    return f"---\ntitle: {title}\nstatus: {status}\n---\n\n# {title}\n\n{body}"


def test_scan_reads_slug_title_status_and_summary(tmp_path: Path) -> None:
    """Scan reads slug title status and summary."""
    note(tmp_path, "ai-dotfiles", AI_DOTFILES)
    note(tmp_path, "politics", fm("Politics", status="paused"))
    scanned = scan_vault(tmp_path)
    assert scanned.projects["ai-dotfiles"] == VaultProject(
        "ai-dotfiles", "ai-dotfiles", SUMMARY, True
    )
    assert scanned.projects["politics"].active is False
    assert scanned.complete and not scanned.malformed


def test_summary_falls_back_to_first_paragraph_then_empty(tmp_path: Path) -> None:
    """Summary falls back to first paragraph then empty."""
    note(tmp_path, "a", fm("A", body="First paragraph " + "x" * 300 + "\n\nSecond.\n"))
    note(tmp_path, "b", fm("B"))
    scanned = scan_vault(tmp_path)
    assert scanned.projects["a"].summary.startswith("First paragraph ")
    assert len(scanned.projects["a"].summary) == 200
    assert scanned.projects["b"].summary == ""


def test_multiline_quote_is_joined(tmp_path: Path) -> None:
    """Multiline quote is joined."""
    note(tmp_path, "q", fm("Q", body="> line one\n> line two\n\nRest.\n"))
    assert scan_vault(tmp_path).projects["q"].summary == "line one line two"


def test_malformed_note_is_listed_and_skipped(tmp_path: Path) -> None:
    """Malformed note is listed and skipped."""
    note(tmp_path, "nofm", "# No front matter\n")
    note(tmp_path, "datetitle", "---\ntitle: 2026-01-01\nstatus: active\n---\n")
    note(tmp_path, "badyaml", "---\ntitle: [unclosed\n---\n")
    note(tmp_path, "ok", fm("Ok"))
    scanned = scan_vault(tmp_path)
    assert sorted(scanned.malformed) == ["badyaml", "datetitle", "nofm"]
    assert list(scanned.projects) == ["ok"]
    assert scanned.complete


def test_non_md_and_template_files_are_ignored(tmp_path: Path) -> None:
    """Non md and template files are ignored."""
    note(tmp_path, "ok", fm("Ok"))
    (tmp_path / "_template.html").write_text("x")
    (tmp_path / "ok.html").write_text("x")
    (tmp_path / "sub").mkdir()
    note(tmp_path / "sub", "inner", fm("Inner"))
    assert list(scan_vault(tmp_path).projects) == ["ok"]


def test_unreadable_file_makes_the_scan_incomplete(tmp_path: Path) -> None:
    """Unreadable file makes the scan incomplete."""
    note(tmp_path, "ok", fm("Ok"))
    (tmp_path / "broken.md").symlink_to(tmp_path / "missing.md")
    assert scan_vault(tmp_path).complete is False


P_A = VaultProject("a", "A", "sa", True)
P_B = VaultProject("b", "B", "sb", True)


def scan(
    *projects: VaultProject, malformed: list[str] | None = None, complete: bool = True
) -> Scan:
    """Build a Scan from projects, malformed slugs and the complete flag."""
    return Scan({p.slug: p for p in projects}, malformed or [], complete)


def row(p: VaultProject, page_id: str, **change: Any) -> Row:
    """Build the Notion row that matches project p, with fields overridden by change."""
    return replace(Row(page_id, p.slug, p.name, p.summary, p.active), **change)


def test_plan_creates_updates_and_deactivates() -> None:
    """Plan creates updates and deactivates."""
    rows = {"a": row(P_A, "pa", summary="old"), "gone": Row("pg", "gone", "Gone", "", True)}
    assert plan_sync(rows, scan(P_A, P_B)) == [
        ("update", "pa", P_A),
        ("create", P_B),
        ("deactivate", "pg"),
    ]


def test_plan_never_deactivates_after_an_incomplete_scan() -> None:
    """Plan never deactivates after an incomplete scan."""
    rows = {"gone": Row("pg", "gone", "Gone", "", True)}
    assert plan_sync(rows, scan(complete=False)) == []


def test_malformed_note_keeps_its_row_untouched() -> None:
    """Malformed note keeps its row untouched."""
    rows = {"a": row(P_A, "pa")}
    assert plan_sync(rows, scan(malformed=["a"])) == []


def test_already_inactive_absent_row_is_left_alone() -> None:
    """Already inactive absent row is left alone."""
    rows = {"gone": Row("pg", "gone", "Gone", "", False)}
    assert plan_sync(rows, scan()) == []


def test_renamed_note_creates_new_and_deactivates_old() -> None:
    """Renamed note creates new and deactivates old."""
    renamed = VaultProject("a-new", "A", "sa", True)
    assert plan_sync({"a": row(P_A, "pa")}, scan(renamed)) == [
        ("create", renamed),
        ("deactivate", "pa"),
    ]


def test_plan_is_idempotent() -> None:
    """Plan is idempotent."""
    rows = {"a": row(P_A, "pa"), "b": row(P_B, "pb")}
    assert plan_sync(rows, scan(P_A, P_B)) == []


def test_missing_projects_dir_is_an_incomplete_scan(tmp_path: Path) -> None:
    """Missing projects dir is an incomplete scan."""
    assert scan_vault(tmp_path / "nope").complete is False


def test_empty_projects_dir_is_an_incomplete_scan(tmp_path: Path) -> None:
    """Empty projects dir is an incomplete scan."""
    assert scan_vault(tmp_path).complete is False


def test_crlf_and_bom_notes_are_read(tmp_path: Path) -> None:
    """Crlf and bom notes are read."""
    (tmp_path / "crlf.md").write_bytes(fm("Crlf", body="> quoted\n").replace("\n", "\r\n").encode())
    (tmp_path / "bom.md").write_bytes(("﻿" + fm("Bom")).encode())
    scanned = scan_vault(tmp_path)
    assert not scanned.malformed
    assert scanned.projects["crlf"].summary == "quoted"
    assert scanned.projects["bom"].name == "Bom"
