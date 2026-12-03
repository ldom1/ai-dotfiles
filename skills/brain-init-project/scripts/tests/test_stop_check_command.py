import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from stop_check_command import main, stop_check_command

SKILL_DIR = Path(__file__).resolve().parents[2]
FILES = "{ git diff --name-only --diff-filter=d HEAD -- '*.py'; git ls-files -o --exclude-standard -- '*.py'; }"
UV_RUN = f"{FILES} | xargs -r uv run ruff check --extend-select C901"
UVX = f"{FILES} | xargs -r uvx ruff check --extend-select C901"


def project(tmp_path: Path, pyproject: str, tests_dir: bool = False) -> Path:
    (tmp_path / "pyproject.toml").write_text(pyproject)
    if tests_dir:
        (tmp_path / "tests").mkdir()
    return tmp_path


def test_ruff_dev_group_uses_uv_run(tmp_path):
    p = project(tmp_path, '[dependency-groups]\ndev = ["ruff>=0.5"]\n')
    assert stop_check_command(p) == UV_RUN


def test_ruff_absent_uses_uvx(tmp_path):
    p = project(tmp_path, '[project]\nname = "x"\ndependencies = ["httpx"]\n')
    assert stop_check_command(p) == UVX


def test_ruff_found_with_extras_markers_case(tmp_path):
    p = project(tmp_path, "[tool.uv]\ndev-dependencies = ['Ruff[x]>=0.5 ; python_version>\"3.9\"']\n")
    assert stop_check_command(p) == UV_RUN


def test_include_group_table_is_skipped(tmp_path):
    p = project(
        tmp_path,
        '[dependency-groups]\nlint = ["ruff"]\ndev = [{include-group = "lint"}]\n',
    )
    assert stop_check_command(p) == UV_RUN


def test_pytest_appended_with_tests_dir(tmp_path):
    p = project(
        tmp_path,
        '[project]\nname = "x"\n[project.optional-dependencies]\ntest = ["pytest>=8"]\n',
        tests_dir=True,
    )
    assert stop_check_command(p) == f"{UVX} && uv run pytest -x -q"


def test_pytest_needs_tests_dir(tmp_path):
    p = project(tmp_path, '[dependency-groups]\ndev = ["pytest", "ruff"]\n')
    assert stop_check_command(p) == UV_RUN


def test_existing_stop_check_untouched(tmp_path):
    p = project(tmp_path, '[dependency-groups]\ndev = ["ruff"]\n')
    (p / ".claude").mkdir()
    (p / ".claude/stop-check").write_text("echo keep")
    assert stop_check_command(p) is None
    assert (p / ".claude/stop-check").read_text() == "echo keep"


def test_no_pyproject_returns_none(tmp_path):
    assert stop_check_command(tmp_path) is None


def test_cli_prints_command_or_exits_1(tmp_path, capsys):
    assert main([str(tmp_path)]) == 1
    assert capsys.readouterr().out == ""
    project(tmp_path, "")
    assert main([str(tmp_path)]) == 0
    assert capsys.readouterr().out.strip() == UVX


COMPLEX = "def f(x):\n" + "".join(f"    if x == {i}:\n        return {i}\n" for i in range(11)) + "    return -1\n"


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=repo, check=True, capture_output=True)


@pytest.mark.skipif(shutil.which("uvx") is None, reason="uvx not on PATH")
def test_command_checks_only_changed_files(tmp_path):
    project(tmp_path, '[project]\nname = "x"\n')
    (tmp_path / "legacy.py").write_text(COMPLEX)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    command = stop_check_command(tmp_path)
    run = lambda: subprocess.run(["bash", "-c", command], cwd=tmp_path, capture_output=True, text=True)

    (tmp_path / "clean.py").write_text("def g():\n    return 1\n")
    assert run().returncode == 0, "untouched legacy code must not block"

    (tmp_path / "new.py").write_text(COMPLEX)
    proc = run()
    assert proc.returncode not in (0, 124), "stop-check.sh blocks on any failure except 124 (timeout)"
    assert "C901" in proc.stdout and "new.py" in proc.stdout and "legacy.py" not in proc.stdout

    (tmp_path / "new.py").unlink()
    (tmp_path / "legacy.py").write_text(COMPLEX + "\n# touched\n")
    assert run().returncode not in (0, 124), "a modified file is checked"


def test_skill_step_3b_runs_the_script():
    text = (SKILL_DIR / "SKILL.md").read_text()
    step = text.split("## 3b")[1].split("\n## ")[0]
    for s in ("stop_check_command.py", ".claude/stop-check", "! stop-check-trust"):
        assert s in step


def test_plugin_version_bumped():
    plugin = json.loads((SKILL_DIR / ".claude-plugin/plugin.json").read_text())
    assert plugin["version"] == "1.1.0"
