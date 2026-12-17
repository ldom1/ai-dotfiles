"""The template wires the local-ci merge guard and denies `git push --no-verify` to Claude."""

import json
from pathlib import Path

TPL = Path(__file__).resolve().parents[2] / "settings.json.tpl"


def test_template_denies_no_verify_push():
    """Template denies no verify push."""
    deny = json.loads(TPL.read_text())["permissions"]["deny"]
    assert "Bash(git push --no-verify*)" in deny
    assert "Bash(git push * --no-verify*)" in deny


def test_template_runs_the_merge_guard_on_bash():
    """Template runs the merge guard on bash."""
    pre = json.loads(TPL.read_text())["hooks"]["PreToolUse"]
    cmds = [h["command"] for g in pre if g.get("matcher") == "Bash" for h in g["hooks"]]
    assert "__HOME__/.claude/hooks/local-ci-merge-guard.py" in cmds


def test_template_denies_hook_bypasses_through_git_options():
    """Template denies hook bypasses through git options."""
    deny = json.loads(TPL.read_text())["permissions"]["deny"]
    assert "Bash(git -C * push*--no-verify*)" in deny
    assert "Bash(git -c core.hooksPath*)" in deny


def test_template_denies_no_verify_commit():
    """`git commit --no-verify` (or `-n`) skips the pre-commit secret scan: deny it too."""
    deny = json.loads(TPL.read_text())["permissions"]["deny"]
    for rule in (
        "Bash(git commit --no-verify*)",
        "Bash(git commit * --no-verify*)",
        "Bash(git -C * commit*--no-verify*)",
        "Bash(git commit -n *)",
        "Bash(git commit * -n *)",
    ):
        assert rule in deny, rule
