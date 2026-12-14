"""AGENTS.md rule ^p42: Ruff C901 is configured, not only described, and checked in session."""

from pathlib import Path

AGENTS = Path(__file__).resolve().parents[3] / "AGENTS.md"


def rule_line() -> str:
    """The (^p42) rule line of the Python section of AGENTS.md."""
    python = AGENTS.read_text().split("## Python")[1].split("\n## ")[0]
    return next(line for line in python.splitlines() if "(^p42)" in line)


def test_rule_names_the_config_hook_ci_and_sensor():
    """Rule names the config hook ci and sensor."""
    line = rule_line()
    for s in (
        "[tool.ruff.lint]",
        'extend-select = ["C901"]',
        "ruff-check",
        "CI",
        ".claude/stop-check",
        "# noqa: C901",
    ):
        assert s in line


def test_rule_does_not_rely_on_the_formatter():
    """Rule does not rely on the formatter."""
    assert "ruff-format" not in rule_line()
