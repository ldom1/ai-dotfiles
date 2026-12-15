"""domain.py inventory: the vault inventory of a repo-backed domain, and its `covers:` check.

Spec: 2026-12-15-harness-ai-dotfiles-design (D1, D3, D4).
"""

import importlib.util
import json
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "domain.py"
REPO_ROOT = SCRIPT.parents[1]
spec = importlib.util.spec_from_file_location("domain", SCRIPT)
assert spec is not None and spec.loader is not None
domain = importlib.util.module_from_spec(spec)
spec.loader.exec_module(domain)

INDEX = """---
title: ai-dotfiles
repos:
  - {key: ai-dotfiles, remote: ldom1/ai-dotfiles, branch: main, path: ../ai-dotfiles}
inventory:
  repo: ai-dotfiles
  elements:
    - {kind: skill, glob: "skills/*/SKILL.md"}
    - {kind: hook, glob: ".claude/hooks/*.sh"}
    - {kind: hook, glob: ".claude/hooks/*.py"}
  triggers:
    claude: .claude/settings.json.tpl
    cursor: .cursor/hooks.json
    vibe: .vibe/user-hooks.toml
  overrides: .claude/settings.json
map:
  - topic: Hooks
    question: What runs at SessionStart?
    notes: [hooks-note]
---

# ai-dotfiles
"""

# Shapes copied from the real files of ai-dotfiles v0.30.0.
SETTINGS_TPL = {
    "hooks": {
        "SessionStart": [
            {"hooks": [{"type": "command", "command": "__HOME__/.claude/hooks/domain-map.sh"}]}
        ],
        "PreToolUse": [
            {
                "matcher": "Bash",
                "hooks": [
                    {"type": "command", "command": "__HOME__/.claude/hooks/hardline-check.py"}
                ],
            }
        ],
    }
}
CURSOR_HOOKS = {
    "version": 1,
    "hooks": {"preToolUse": [{"command": "./hooks/log-skill-usage.sh", "matcher": "Read"}]},
}
VIBE_HOOKS = """[[hooks]]
name = "hardline"
type = "pre_tool"
match = "bash"
strict = true
command = "python3 ~/ai-dotfiles/scripts/vibe-claude-hook.py ~/ai-dotfiles/.claude/hooks/hardline-check.py"
"""
OVERRIDES = {"skillOverrides": {"ponytail": "off"}}

REPO_FILES = {
    "skills/capture/SKILL.md": (
        "---\nname: capture\ndescription: End-of-session workflow. Writes the log.\n---\n"
    ),
    "skills/ponytail/SKILL.md": "---\nname: ponytail\ndescription: Lazy senior dev mode.\n---\n",
    "skills/ponytail/.ponytail_version": "v1\n",
    ".claude/hooks/domain-map.sh": (
        "#!/usr/bin/env bash\n# SessionStart: inject the map of the vault domain.\nset -u\n"
    ),
    ".claude/hooks/hardline-check.py": (
        '#!/usr/bin/env python3\n"""Hardline tripwire for Bash calls."""\n'
    ),
    ".claude/settings.json.tpl": json.dumps(SETTINGS_TPL),
    ".cursor/hooks.json": json.dumps(CURSOR_HOOKS),
    ".vibe/user-hooks.toml": VIBE_HOOKS,
    ".claude/settings.json": json.dumps(OVERRIDES),
}

NOTE = "---\ntitle: hooks\ncovers: [hook/domain-map.sh, hook/hardline-check.py]\n---\n# hooks\n"
SKILLS_NOTE = "---\ntitle: skills\ncovers: [skill/capture, skill/ponytail]\n---\n# skills\n"


def write(root: Path, rel: str, text: str) -> Path:
    """Write a text file under root, creating its folders."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def git_repo(root: Path) -> Path:
    """A committed copy of the fixture repo at <root>/ai-dotfiles."""
    repo = root / "ai-dotfiles"
    for rel, text in REPO_FILES.items():
        write(repo, rel, text)
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "init"], check=True)
    return repo


def setup(tmp_path: Path, notes: tuple[str, ...] = (NOTE, SKILLS_NOTE)) -> tuple[Path, Path]:
    """A vault with the ai-dotfiles domain, and LAB_ROOT so that `../ai-dotfiles` is the repo."""
    vault = tmp_path / "vault"
    base = "resources/knowledge/ai-dotfiles"
    write(vault, f"{base}/index.md", INDEX)
    for i, text in enumerate(notes):
        write(vault, f"{base}/components/{'hooks-note' if i == 0 else f'note-{i}'}.md", text)
    git_repo(tmp_path)
    lab = tmp_path / "lab"
    lab.mkdir()
    domain.write_map(vault, "ai-dotfiles")
    return vault, lab


def inventory_text(vault: Path) -> str:
    """The text of the generated inventory note."""
    return (vault / "resources/knowledge/ai-dotfiles/inventory.md").read_text(encoding="utf-8")


def test_inventory_has_one_row_per_file_with_what_from_its_header(tmp_path):
    """D3: one element per matching file; Quoi = SKILL.md description or first header line."""
    vault, lab = setup(tmp_path)
    assert domain.write_inventory(vault, "ai-dotfiles", lab) == 0
    text = inventory_text(vault)
    assert "| `skill/capture` | End-of-session workflow. |" in text
    assert "| `hook/domain-map.sh` | SessionStart: inject the map of the vault domain. |" in text
    assert "| `hook/hardline-check.py` | Hardline tripwire for Bash calls. |" in text
    assert "## hook (2)" in text
    assert "Ne pas éditer" in text


def test_inventory_when_comes_from_the_claude_cursor_and_vibe_hook_configs(tmp_path):
    """Quand: each hook config that runs the file, with its event and matcher."""
    vault, lab = setup(tmp_path)
    domain.write_inventory(vault, "ai-dotfiles", lab)
    text = inventory_text(vault)
    assert "claude:SessionStart" in text
    assert "claude:PreToolUse[Bash], vibe:pre_tool[bash]" in text


def test_inventory_status_marks_vendored_and_claude_off_skills(tmp_path):
    """Statut: vendored from the pin file, off in Claude Code from skillOverrides."""
    vault, lab = setup(tmp_path)
    domain.write_inventory(vault, "ai-dotfiles", lab)
    row = next(r for r in inventory_text(vault).splitlines() if "`skill/ponytail`" in r)
    assert "vendored, off:claude" in row


def test_inventory_names_the_note_that_covers_each_element(tmp_path):
    """D4: the Note column links the note whose `covers:` lists the element."""
    vault, lab = setup(tmp_path)
    domain.write_inventory(vault, "ai-dotfiles", lab)
    row = next(r for r in inventory_text(vault).splitlines() if "`hook/domain-map.sh`" in r)
    assert row.endswith("| [[hooks-note]] |")


def test_check_is_ok_after_map_and_inventory(tmp_path, capsys):
    """`check` passes when every element is covered and inventory.md is current."""
    vault, lab = setup(tmp_path)
    domain.write_inventory(vault, "ai-dotfiles", lab)
    assert domain.check(vault, "ai-dotfiles", lab) == 0
    assert "OK ai-dotfiles" in capsys.readouterr().out


def test_check_fails_on_an_element_that_no_note_covers(tmp_path, capsys):
    """D4: a repo element without a `covers:` entry gives FAIL."""
    vault, lab = setup(tmp_path, notes=(NOTE,))
    domain.write_inventory(vault, "ai-dotfiles", lab)
    assert domain.check(vault, "ai-dotfiles", lab) == 1
    out = capsys.readouterr().out
    assert "skill/capture: no note covers it" in out
    assert "skill/ponytail: no note covers it" in out


def test_check_fails_on_a_covers_entry_that_is_not_in_the_repo(tmp_path, capsys):
    """A `covers:` id with no element (renamed, removed) gives FAIL."""
    gone = NOTE.replace("hardline-check.py]", "hardline-check.py, hook/gone.sh]")
    assert gone != NOTE
    vault, lab = setup(tmp_path, notes=(gone, SKILLS_NOTE))
    domain.write_inventory(vault, "ai-dotfiles", lab)
    assert domain.check(vault, "ai-dotfiles", lab) == 1
    assert "[[hooks-note]] covers hook/gone.sh: not in the repo" in capsys.readouterr().out


def test_check_fails_when_inventory_md_is_stale(tmp_path, capsys):
    """A repo change after the last `inventory` run gives FAIL."""
    vault, lab = setup(tmp_path)
    domain.write_inventory(vault, "ai-dotfiles", lab)
    write(tmp_path, "ai-dotfiles/.claude/hooks/domain-map.sh", "#!/bin/bash\n# Changed.\n")
    assert domain.check(vault, "ai-dotfiles", lab) == 1
    assert (
        "inventory.md differs from the repo: run domain.py inventory ai-dotfiles"
        in capsys.readouterr().out
    )


def test_check_skips_the_inventory_when_the_clone_is_absent(tmp_path, capsys):
    """Clone absent: freshness unknown, not a failure (homelab rule)."""
    vault, lab = setup(tmp_path)
    domain.write_inventory(vault, "ai-dotfiles", lab)
    assert domain.check(vault, "ai-dotfiles", tmp_path / "elsewhere" / "lab") == 0
    assert "inventory not checked: no clone" in capsys.readouterr().out


def test_inventory_of_the_real_repo_lists_every_skill_and_the_session_hooks():
    """Contract over the real ai-dotfiles files: counts are recounted, triggers are found."""
    conf = domain.inventory_conf(INDEX)
    assert conf is not None
    elements = domain.build_inventory(REPO_ROOT, conf, {})
    skills = [e for e in elements if e.kind == "skill"]
    assert len(skills) == len(list(REPO_ROOT.glob("skills/*/SKILL.md")))
    assert all(e.what for e in elements)
    hook = next(e for e in elements if e.id == "hook/domain-map.sh")
    assert "claude:SessionStart" in hook.when


def test_inventory_without_domain_runs_only_on_domains_with_an_inventory_header(
    tmp_path, monkeypatch
):
    """`inventory` with no DOMAIN skips a domain without `inventory:` (homelab)."""
    vault, lab = setup(tmp_path)
    write(
        vault,
        "resources/knowledge/homelab/index.md",
        "---\nmap:\n  - {topic: a, question: b, notes: [x]}\n---\n",
    )
    monkeypatch.setenv("LAB_ROOT", str(lab))
    assert domain.main(["inventory", "--vault", str(vault)]) == 0
    assert (vault / "resources/knowledge/ai-dotfiles/inventory.md").is_file()


def test_inventory_skips_files_that_git_does_not_track(tmp_path):
    """An ignored local file (private `skills/coe-*`, `git-hooks/pre-push`) is not in the repo."""
    vault, lab = setup(tmp_path)
    write(tmp_path, "ai-dotfiles/.gitignore", "skills/coe-*\n")
    write(tmp_path, "ai-dotfiles/skills/coe-private/SKILL.md", "---\ndescription: Private.\n---\n")
    domain.write_inventory(vault, "ai-dotfiles", lab)
    assert "skill/coe-private" not in inventory_text(vault)


def test_inventory_marks_vendored_a_skill_with_a_pin_file_missing_from_the_pin_list(tmp_path):
    """A `.<x>_version` pin file marks the skill vendored, with no entry in the pin list."""
    vault, lab = setup(tmp_path)
    write(tmp_path, "ai-dotfiles/skills/capture/.obsidian-skills_version", "1.2.3\n")
    subprocess.run(["git", "-C", str(tmp_path / "ai-dotfiles"), "add", "-A"], check=True)
    domain.write_inventory(vault, "ai-dotfiles", lab)
    row = next(r for r in inventory_text(vault).splitlines() if "`skill/capture`" in r)
    assert "| vendored |" in row
