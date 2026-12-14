"""check-ci-runner-drift.sh reports a newer ubuntu24 runner release and never edits the manifest."""

import os
import stat
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "check-ci-runner-drift.sh"


def run(tmp_path, latest):
    """Run the drift script with a fake `gh` that prints `latest`, and return its stdout."""
    gh = tmp_path / "gh"
    gh.write_text(f"#!/usr/bin/env bash\necho '{latest}'\n")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    before = (REPO / "docker" / "ci-runner.manifest").read_text()
    r = subprocess.run(
        ["bash", str(SCRIPT)],
        capture_output=True,
        text=True,
        env={**os.environ, "LOCAL_CI_GH": str(gh), "LOCAL_CI_HOME": str(tmp_path)},
        check=False,
    )
    assert (REPO / "docker" / "ci-runner.manifest").read_text() == before
    return r.stdout


def test_newer_release_is_reported(tmp_path):
    """A newer runner release is reported with its tag."""
    assert "latest ubuntu24 release is ubuntu24/20261201.30" in run(
        tmp_path, "ubuntu24/20261201.30"
    )


def test_same_release_prints_nothing(tmp_path):
    """The pinned release as the latest one prints nothing."""
    assert run(tmp_path, "ubuntu24/20261122.23") == ""


def test_hanging_gh_is_cut_and_prints_nothing(tmp_path):
    """A `gh` that hangs is cut off, and the script prints nothing."""
    gh = tmp_path / "gh"
    gh.write_text("#!/usr/bin/env bash\nexec sleep 30\n")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    start = time.monotonic()
    r = subprocess.run(
        ["bash", str(SCRIPT)],
        capture_output=True,
        text=True,
        timeout=20,
        env={**os.environ, "LOCAL_CI_GH": str(gh), "LOCAL_CI_HOME": str(tmp_path)},
        check=False,
    )
    assert r.stdout == "" and time.monotonic() - start < 15
