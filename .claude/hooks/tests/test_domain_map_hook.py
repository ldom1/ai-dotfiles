"""domain-map.sh: SessionStart injects the domain map when the project note has `domain:`.

The map is resources/knowledge/<domain>/map.md.
"""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HOOK = ROOT / ".claude/hooks/domain-map.sh"
MAP = "# homelab — carte\n\n- **Host** : Disks? → [[hp-elite-server]]\n"


OVERVIEW = "flowchart LR\n  a[host] --> b[nginx]\n"


def run_hook(
    tmp_path: Path,
    frontmatter: str,
    map_text: str | None = MAP,
    extra_env: dict | None = None,
    overview: str | None = None,
) -> str:
    """Run the domain-map hook against a fake vault and repo and return its stdout."""
    vault = tmp_path / "vault"
    (vault / "projects").mkdir(parents=True)
    (vault / "projects/homelab.md").write_text(
        f"---\ntitle: homelab\n{frontmatter}---\n\n# homelab\n"
    )
    if map_text is not None:
        (vault / "resources/knowledge/homelab").mkdir(parents=True)
        (vault / "resources/knowledge/homelab/map.md").write_text(map_text)
    if overview is not None:
        (vault / "resources/knowledge/homelab/architecture").mkdir(parents=True)
        (vault / "resources/knowledge/homelab/architecture/overview.mmd").write_text(overview)
    env_file = tmp_path / "brain.env"
    env_file.write_text(
        f"BRAIN_PATH={vault}\n"
        f'LAB_ROOT="${{LAB_ROOT:-{tmp_path}/lab}}"\n'
        "export BRAIN_PATH LAB_ROOT\n"
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / ".brain-project").write_text("homelab\n")
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path),
        "AI_DOTFILES": str(ROOT),
        "BRAIN_ENV_FILE": str(env_file),
    }
    out = subprocess.run(
        ["bash", str(HOOK)],
        cwd=repo,
        input="{}",
        env=env | (extra_env or {}),
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout


def test_injects_the_map_of_the_note_domain(tmp_path):
    """The hook injects the map of the domain named in the project note."""
    out = run_hook(tmp_path, "domain: homelab\n")
    assert f"--- DOMAIN MAP: homelab (LAB_ROOT={tmp_path}/lab) ---" in out
    assert "- **Host** : Disks? → [[hp-elite-server]]" in out
    assert "/domain-brief <sujet>" in out


def test_prints_nothing_without_domain(tmp_path):
    """The hook prints nothing when the note has no `domain:` key."""
    assert run_hook(tmp_path, "") == ""


def test_points_to_domain_py_when_map_md_is_missing(tmp_path):
    """A missing map.md gives a hint to run `domain.py map`."""
    out = run_hook(tmp_path, "domain: homelab\n", map_text=None)
    assert "no map.md: run uv run ~/ai-dotfiles/scripts/domain.py map homelab" in out


def test_cuts_a_long_map_at_the_byte_cap(tmp_path):
    """A long map is cut at the byte cap with a truncation note."""
    long_map = "".join(f"- topic {i} line of the map\n" for i in range(500))
    out = run_hook(tmp_path, "domain: homelab\n", long_map, {"DOMAIN_MAP_MAX_BYTES": "300"})
    assert "[domain-map] truncated:" in out
    assert len(out.encode()) < 600


def test_skips_a_frontmatter_block(tmp_path):
    """A frontmatter block in map.md is not injected."""
    out = run_hook(tmp_path, "domain: homelab\n", "---\ntitle: x\n---\n" + MAP)
    assert "title: x" not in out and "[[hp-elite-server]]" in out


def test_prints_domain_overview_after_map(tmp_path):
    """The domain architecture overview is printed after the map."""
    out = run_hook(tmp_path, "domain: homelab\n", overview=OVERVIEW)
    header = (
        "--- DOMAIN ARCHITECTURE: homelab "
        "(resources/knowledge/homelab/architecture/overview.mmd) ---"
    )
    assert (
        header in out and "a[host] --> b[nginx]" in out and "--- END DOMAIN ARCHITECTURE ---" in out
    )
    assert out.index("--- END DOMAIN MAP ---") < out.index(header)


def test_large_overview_prints_pointer(tmp_path):
    """An overview over the byte cap is replaced by a pointer to read it on demand."""
    out = run_hook(
        tmp_path,
        "domain: homelab\n",
        overview=OVERVIEW,
        extra_env={"ARCH_OVERVIEW_MAX_BYTES": "10"},
    )
    assert f"overview.mmd: {len(OVERVIEW.encode())} B, read it on demand" in out
    assert "flowchart" not in out and "--- END DOMAIN ARCHITECTURE ---" in out


def test_no_overview_prints_no_architecture_block(tmp_path):
    """No overview file means no architecture block."""
    assert "DOMAIN ARCHITECTURE" not in run_hook(tmp_path, "domain: homelab\n")


def test_overview_without_trailing_newline_keeps_end_marker_on_its_own_line(tmp_path):
    """An overview without a final newline still gets its end marker on its own line."""
    out = run_hook(tmp_path, "domain: homelab\n", overview=OVERVIEW.rstrip("\n"))
    assert "\n  a[host] --> b[nginx]\n--- END DOMAIN ARCHITECTURE ---\n" in out


def test_default_caps_keep_a_5000_byte_map_and_a_1800_byte_overview_whole(tmp_path):
    """Default caps: map 6,000 B, overview 2,000 B."""
    long_map = "".join(f"- topic {i:03d} line of the map, padded {'x' * 20}\n" for i in range(100))
    overview = "flowchart LR\n" + "".join(
        f"  n{i:03d}[node {i:03d} label] --> m{i:03d}\n" for i in range(55)
    )
    assert 4500 < len(long_map.encode()) < 6000 and 1500 < len(overview.encode()) < 2000
    out = run_hook(tmp_path, "domain: homelab\n", long_map, overview=overview)
    assert "[domain-map] truncated" not in out and "- topic 099 " in out
    assert "n054[node 054 label]" in out and "read it on demand" not in out
