"""Tests for stop_check_command: the proposed stop-check command and how it behaves."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from stop_check_command import main, stop_check_command  # pylint: disable=wrong-import-position  # sys.path is set above

SKILL_DIR = Path(__file__).resolve().parents[2]
FILES = (
    "{ git diff -z --name-only --diff-filter=d HEAD -- '*.py'; "
    "git ls-files -z -o --exclude-standard -- '*.py'; }"
)
RUFF = "ruff check --force-exclude --extend-select C901"
UV_RUN = f"{FILES} | xargs -0 -r uv run --frozen {RUFF}"
UVX = f"{FILES} | xargs -0 -r uvx {RUFF}"
PYTEST = " && uv run --frozen pytest -x -q"


def project(tmp_path: Path, pyproject: str, lock: bool = True, test_file: bool = False) -> Path:
    """Write a pyproject.toml (plus optional uv.lock and a tests/ file) into tmp_path."""
    (tmp_path / "pyproject.toml").write_text(pyproject)
    if lock:
        (tmp_path / "uv.lock").write_text("version = 1\n")
    if test_file:
        (tmp_path / "tests").mkdir()
        (tmp_path / "tests/test_x.py").write_text("def test_x():\n    pass\n")
    return tmp_path


def test_ruff_dev_group_uses_uv_run(tmp_path):
    """Ruff dev group uses uv run."""
    p = project(tmp_path, '[dependency-groups]\ndev = ["ruff>=0.5"]\n')
    assert stop_check_command(p) == UV_RUN


def test_ruff_absent_uses_uvx(tmp_path):
    """Ruff absent uses uvx."""
    p = project(tmp_path, '[project]\nname = "x"\ndependencies = ["httpx"]\n')
    assert stop_check_command(p) == UVX


def test_ruff_found_with_extras_markers_case(tmp_path):
    """Ruff found with extras markers case."""
    p = project(
        tmp_path, "[tool.uv]\ndev-dependencies = ['Ruff[x]>=0.5 ; python_version>\"3.9\"']\n"
    )
    assert stop_check_command(p) == UV_RUN


def test_include_group_from_dev_is_followed(tmp_path):
    """Include group from dev is followed."""
    p = project(
        tmp_path, '[dependency-groups]\nlint = ["ruff"]\ndev = [{include-group = "lint"}]\n'
    )
    assert stop_check_command(p) == UV_RUN


def test_non_default_group_is_not_installed(tmp_path):
    """Non default group is not installed."""
    p = project(tmp_path, '[dependency-groups]\nlint = ["ruff"]\n')
    assert stop_check_command(p) == UVX


def test_default_groups_setting_is_followed(tmp_path):
    """Default groups setting is followed."""
    p = project(
        tmp_path, '[tool.uv]\ndefault-groups = ["lint"]\n[dependency-groups]\nlint = ["ruff"]\n'
    )
    assert stop_check_command(p) == UV_RUN


def test_optional_extra_is_not_installed(tmp_path):
    """Optional extra is not installed."""
    p = project(
        tmp_path,
        '[project]\nname = "x"\n[project.optional-dependencies]\ntest = ["pytest", "ruff"]\n',
        test_file=True,
    )
    assert stop_check_command(p) == UVX


def test_no_uv_lock_uses_uvx_and_no_pytest(tmp_path):
    """No uv lock uses uvx and no pytest."""
    p = project(
        tmp_path, '[dependency-groups]\ndev = ["ruff", "pytest"]\n', lock=False, test_file=True
    )
    assert stop_check_command(p) == UVX


def test_pytest_appended_with_test_files(tmp_path):
    """Pytest appended with test files."""
    p = project(tmp_path, '[dependency-groups]\ndev = ["pytest"]\n', test_file=True)
    assert stop_check_command(p) == UVX + PYTEST


def test_pytest_needs_tests_dir(tmp_path):
    """Pytest needs tests dir."""
    p = project(tmp_path, '[dependency-groups]\ndev = ["pytest", "ruff"]\n')
    assert stop_check_command(p) == UV_RUN


def test_pytest_needs_a_test_file(tmp_path):
    """Pytest needs a test file."""
    p = project(tmp_path, '[dependency-groups]\ndev = ["pytest"]\n')
    (p / "tests").mkdir()
    (p / "tests/conftest.py").write_text("")
    assert stop_check_command(p) == UVX


def test_existing_stop_check_untouched(tmp_path):
    """Existing stop check untouched."""
    p = project(tmp_path, '[dependency-groups]\ndev = ["ruff"]\n')
    (p / ".claude").mkdir()
    (p / ".claude/stop-check").write_text("echo keep")
    assert stop_check_command(p) is None
    assert (p / ".claude/stop-check").read_text() == "echo keep"


def test_no_pyproject_returns_none(tmp_path):
    """No pyproject returns none."""
    assert stop_check_command(tmp_path) is None


def test_cli_prints_command_or_exits_1(tmp_path, capsys):
    """Cli prints command or exits 1."""
    assert main([str(tmp_path)]) == 1
    assert capsys.readouterr().out == ""
    project(tmp_path, "", lock=False)
    assert main([str(tmp_path)]) == 0
    assert capsys.readouterr().out.strip() == UVX


COMPLEX = (
    "def f(x):\n"
    + "".join(f"    if x == {i}:\n        return {i}\n" for i in range(11))
    + "    return -1\n"
)


def git(repo: Path, *args: str) -> None:
    """Run git in repo with a throwaway identity."""
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def repo_with_legacy(
    tmp_path: Path, pyproject: str = '[project]\nname = "x"\n'
) -> tuple[Path, str]:
    """A committed repo with one complex legacy file; returns (repo, proposed command)."""
    project(tmp_path, pyproject, lock=False)
    (tmp_path / "legacy.py").write_text(COMPLEX)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    command = stop_check_command(tmp_path)
    assert command is not None
    return tmp_path, command


def run(repo: Path, command: str) -> subprocess.CompletedProcess:
    """Run command in a bash shell in repo and return the completed process."""
    return subprocess.run(
        ["bash", "-c", command], cwd=repo, capture_output=True, text=True, check=False
    )


needs_uvx = pytest.mark.skipif(shutil.which("uvx") is None, reason="uvx not on PATH")


@needs_uvx
def test_command_checks_only_changed_files(tmp_path):
    """Command checks only changed files."""
    repo, command = repo_with_legacy(tmp_path)
    (repo / "clean.py").write_text("def g():\n    return 1\n")
    assert run(repo, command).returncode == 0, "untouched legacy code must not block"

    (repo / "new.py").write_text(COMPLEX)
    proc = run(repo, command)
    assert proc.returncode not in (0, 124), (
        "stop-check.sh blocks on any failure except 124 (timeout)"
    )
    assert "C901" in proc.stdout and "new.py" in proc.stdout and "legacy.py" not in proc.stdout

    (repo / "new.py").unlink()
    (repo / "legacy.py").write_text(COMPLEX + "\n# touched\n")
    assert run(repo, command).returncode not in (0, 124), "a modified file is checked"


@needs_uvx
def test_odd_file_names_are_passed_whole(tmp_path):
    """Odd file names are passed whole."""
    repo, command = repo_with_legacy(tmp_path)
    for name in ("my script.py", "café.py", "l'outil.py"):
        (repo / name).write_text("def g():\n    return 1\n")
    proc = run(repo, command)
    assert proc.returncode == 0, proc.stdout + proc.stderr


@needs_uvx
def test_excluded_paths_stay_excluded(tmp_path):
    """Excluded paths stay excluded."""
    repo, command = repo_with_legacy(
        tmp_path, '[project]\nname = "x"\n[tool.ruff]\nextend-exclude = ["vendor"]\n'
    )
    (repo / "vendor").mkdir()
    (repo / "vendor/lib.py").write_text(COMPLEX)
    proc = run(repo, command)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_skill_step_3b_runs_the_script():
    """Skill step 3b runs the script."""
    text = (SKILL_DIR / "SKILL.md").read_text()
    step = text.split("## 3b")[1].split("\n## ")[0]
    for s in ("stop_check_command.py", ".claude/stop-check", "! stop-check-trust"):
        assert s in step


def test_plugin_version_bumped():
    """Plugin version bumped."""
    plugin = json.loads((SKILL_DIR / ".claude-plugin/plugin.json").read_text())
    assert plugin["version"] == "1.1.0"
