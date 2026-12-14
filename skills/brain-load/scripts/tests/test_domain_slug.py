"""load.sh --slug-only prints `domain=<d>` from the project note frontmatter.

The note output carries no domain line.
"""

import subprocess
from pathlib import Path

LOAD = Path(__file__).resolve().parents[1] / "load.sh"
POINTER = "domain=homelab"


def run_load(tmp_path: Path, frontmatter: str, *args: str, extra: str = "") -> str:
    """Build a vault with a homelab note, run load.sh with args and return its stdout."""
    vault = tmp_path / "vault"
    (vault / "projects").mkdir(parents=True)
    body = "\n".join(f"line {i} of the project note" for i in range(40))
    (vault / "projects/homelab.md").write_text(
        f"---\ntitle: homelab\n{frontmatter}---\n\n# homelab\n{extra}{body}\n"
    )
    env_file = tmp_path / "brain.env"
    env_file.write_text(f"BRAIN_PATH={vault}\nexport BRAIN_PATH\n")
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / ".brain-project").write_text("homelab\n")
    out = subprocess.run(
        ["bash", str(LOAD), *args],
        cwd=repo,
        env={
            "PATH": "/usr/bin:/bin",
            "HOME": str(tmp_path),
            "BRAIN_ENV_FILE": str(env_file),
            "BRAIN_LOAD_SKIP_MEMORY": "1",
        },
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout


def test_pointer_printed(tmp_path):
    """--slug-only prints domain=homelab when the frontmatter has domain: homelab."""
    assert POINTER in run_load(tmp_path, "domain: homelab\n", "--slug-only").splitlines()


def test_empty_domain_without_frontmatter_key(tmp_path):
    """--slug-only prints an empty domain= when the frontmatter has no domain key."""
    assert "domain=" in run_load(tmp_path, "", "--slug-only").splitlines()


def test_note_output_has_no_domain_line(tmp_path):
    """The truncated note output carries no domain line."""
    out = run_load(tmp_path, "domain: homelab\n", "--max-bytes", "200")
    assert "note truncated" in out
    assert "[domain]" not in out and POINTER not in out.splitlines()


def test_domain_in_body_is_ignored(tmp_path):
    """A domain: line in the note body does not set the domain."""
    assert (
        "domain=" in run_load(tmp_path, "", "--slug-only", extra="domain: homelab\n").splitlines()
    )


def test_pointer_with_crlf_note(tmp_path):
    """--slug-only still finds the domain in a note with CRLF line endings."""
    run_load(tmp_path, "domain: homelab\n")
    vault_note = tmp_path / "vault/projects/homelab.md"
    vault_note.write_bytes(vault_note.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    out = subprocess.run(
        ["bash", str(LOAD), "--slug-only"],
        cwd=tmp_path / "repo",
        env={
            "PATH": "/usr/bin:/bin",
            "HOME": str(tmp_path),
            "BRAIN_ENV_FILE": str(tmp_path / "brain.env"),
            "BRAIN_LOAD_SKIP_MEMORY": "1",
        },
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert POINTER in out.splitlines()


def test_pointer_with_quoted_domain(tmp_path):
    """--slug-only strips quotes and trailing spaces around the domain value."""
    assert POINTER in run_load(tmp_path, 'domain: "homelab"  \n', "--slug-only").splitlines()
