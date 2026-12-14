"""docker/ci-runner.manifest drives the Dockerfile build args and the build-time version checks."""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
MANIFEST = REPO / "docker" / "ci-runner.manifest"
DOCKERFILE = REPO / "docker" / "ci-runner.Dockerfile"
BUILD = REPO / "scripts" / "build-ci-runner.sh"


def manifest():
    """Parse the runner manifest into a dict of key to value, skipping comments."""
    return dict(
        l.split("=", 1) for l in MANIFEST.read_text().splitlines() if l and not l.startswith("#")
    )


def test_manifest_pins_the_reference_runner_image():
    """The manifest pins the reference runner image and the exact tool versions."""
    m = manifest()
    assert m["RUNNER_IMAGE_TAG"] == "ubuntu24/20261122.23"
    assert m == {
        "RUNNER_IMAGE_TAG": "ubuntu24/20261122.23",
        "NODE_VERSION": "22.23.5",
        "GIT_VERSION": "2.56.1",
        "GIT_LFS_VERSION": "3.8.1",
        "GH_VERSION": "2.105.0",
        "JQ_VERSION": "1.7",
        "PYTHON_VERSION": "3.12.3",
        "SHELLCHECK_VERSION": "0.9.0",
    }


def test_every_dockerfile_arg_is_in_the_manifest():
    """Every ARG of the Dockerfile has a key in the manifest."""
    args = re.findall(r"^ARG (\w+)", DOCKERFILE.read_text(), re.MULTILINE)
    assert args and set(args) <= set(manifest())


def test_build_script_checks_every_tool_version():
    """The build script checks the version of every tool pinned in the manifest."""
    body = BUILD.read_text()
    for key in (
        "NODE_VERSION",
        "GIT_VERSION",
        "GIT_LFS_VERSION",
        "GH_VERSION",
        "JQ_VERSION",
        "PYTHON_VERSION",
        "SHELLCHECK_VERSION",
    ):
        assert f"${key}" in body or f"${{{key}}}" in body, key
    assert "id -u" in body and "sudo -n true" in body
    assert (
        "apt-get install -s shellcheck" in body
    )  # apt lists kept: CI installs without `apt-get update`
