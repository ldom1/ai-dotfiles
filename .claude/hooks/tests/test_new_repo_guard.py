"""new-repo-guard.py: deny creating a `$LAB_ROOT/*-deployment` repo; existing ones stay usable."""

import json
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "new-repo-guard.py"


@pytest.fixture(name="lab")
def fixture_lab(tmp_path: Path) -> Path:
    """A lab folder with one old deployment repo and the server-setup repo."""
    root = tmp_path / "lab"
    (root / "old-deployment").mkdir(parents=True)
    (root / "server-setup").mkdir()
    return root


def decision(lab: Path, tool: str, tool_input: dict, cwd: Path | None = None) -> str:
    """Run the new-repo guard on a tool call and return its permission decision."""
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": tool_input,
        "cwd": str(cwd or lab.parent),
    }
    out = subprocess.run(
        [str(HOOK)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        check=True,
        env={"PATH": "/usr/bin:/bin", "HOME": str(lab.parent), "LAB_ROOT": str(lab)},
    ).stdout
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out.strip() else "allow"


DENY_BASH = [
    "mkdir ~/lab/wud-deployment",
    "mkdir -p $LAB_ROOT/wud-deployment/roles",
    "cp -r ~/lab/old-deployment ~/lab/wud-deployment",
    "cd ~/lab && cp -r old-deployment ${LAB_ROOT}/new-deployment",
    "git init ~/lab/wud-deployment",
    "git clone https://github.com/x/y ~/lab/y-deployment",
    "gh repo create ldom1/wud-deployment --private --source . --push",
    "cd ~/lab/old-deployment && gh repo create ldom1/old-deployment --private --source . --push",
    "bash -c 'mkdir ~/lab/z-deployment'",
]
ALLOW_BASH = [
    "ls ~/lab/*-deployment",
    "git -C ~/lab/old-deployment log --oneline",
    "rm -rf ~/lab/old-deployment",
    "mkdir ~/lab/new-app",
    "mkdir /tmp/x-deployment",
    "gh repo create ldom1/new-app --private",
    "gh repo archive ldom1/old-deployment --yes",
    "echo wud-deployment",
]


@pytest.mark.parametrize("cmd", DENY_BASH)
def test_bash_creating_deployment_repo_is_denied(lab, cmd):
    """Bash creating deployment repo is denied."""
    assert decision(lab, "Bash", {"command": cmd}) == "deny"


@pytest.mark.parametrize("cmd", ALLOW_BASH)
def test_bash_on_existing_or_unrelated_paths_is_allowed(lab, cmd):
    """Bash on existing or unrelated paths is allowed."""
    assert decision(lab, "Bash", {"command": cmd}) == "allow"


def test_gh_repo_create_from_deployment_cwd_is_denied(lab):
    """Gh repo create from deployment cwd is denied."""
    assert (
        decision(
            lab,
            "Bash",
            {"command": "gh repo create --private --source . --push"},
            cwd=lab / "old-deployment",
        )
        == "deny"
    )


def test_relative_mkdir_from_lab_cwd_is_denied(lab):
    """Relative mkdir from lab cwd is denied."""
    assert decision(lab, "Bash", {"command": "mkdir wud-deployment"}, cwd=lab) == "deny"


def test_write_into_new_deployment_dir_is_denied(lab):
    """Write into new deployment dir is denied."""
    assert (
        decision(
            lab, "Write", {"file_path": str(lab / "wud-deployment" / "deploy.yml"), "content": ""}
        )
        == "deny"
    )


def test_write_into_existing_deployment_dir_is_allowed(lab):
    """Write into existing deployment dir is allowed."""
    assert (
        decision(
            lab, "Write", {"file_path": str(lab / "old-deployment" / "README.md"), "content": ""}
        )
        == "allow"
    )


def test_edit_in_server_setup_is_allowed(lab):
    """Edit in server setup is allowed."""
    assert decision(lab, "Edit", {"file_path": str(lab / "server-setup" / "x.yml")}) == "allow"


def test_reason_points_to_edge_vhosts(lab):
    """Reason points to edge vhosts."""
    event = {
        "tool_name": "Bash",
        "tool_input": {"command": "mkdir ~/lab/a-deployment"},
        "cwd": str(lab),
    }
    out = subprocess.run(
        [str(HOOK)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        check=True,
        env={"PATH": "/usr/bin:/bin", "HOME": str(lab.parent), "LAB_ROOT": str(lab)},
    ).stdout
    assert "edge_vhosts" in json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"]


def test_bad_input_fails_open(lab):
    """Bad input fails open."""
    out = subprocess.run(
        [str(HOOK)],
        input="not json",
        capture_output=True,
        text=True,
        check=True,
        env={"PATH": "/usr/bin:/bin", "HOME": str(lab.parent), "LAB_ROOT": str(lab)},
    ).stdout
    assert out == ""
