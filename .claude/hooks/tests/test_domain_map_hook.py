"""domain-map.sh: SessionStart injects resources/knowledge/<domain>/map.md when the project note has `domain:`."""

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
        f'BRAIN_PATH={vault}\nLAB_ROOT="${{LAB_ROOT:-{tmp_path}/lab}}"\nexport BRAIN_PATH LAB_ROOT\n'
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
    out = run_hook(tmp_path, "domain: homelab\n")
    assert f"--- DOMAIN MAP: homelab (LAB_ROOT={tmp_path}/lab) ---" in out
    assert "- **Host** : Disks? → [[hp-elite-server]]" in out
    assert "/domain-brief <sujet>" in out


def test_prints_nothing_without_domain(tmp_path):
    assert run_hook(tmp_path, "") == ""


def test_points_to_domain_py_when_map_md_is_missing(tmp_path):
    out = run_hook(tmp_path, "domain: homelab\n", map_text=None)
    assert "no map.md: run uv run ~/ai-dotfiles/scripts/domain.py map homelab" in out


def test_cuts_a_long_map_at_the_byte_cap(tmp_path):
    long_map = "".join(f"- topic {i} line of the map\n" for i in range(500))
    out = run_hook(tmp_path, "domain: homelab\n", long_map, {"DOMAIN_MAP_MAX_BYTES": "300"})
    assert "[domain-map] truncated:" in out
    assert len(out.encode()) < 600


def test_skips_a_frontmatter_block(tmp_path):
    out = run_hook(tmp_path, "domain: homelab\n", "---\ntitle: x\n---\n" + MAP)
    assert "title: x" not in out and "[[hp-elite-server]]" in out


def test_prints_domain_overview_after_map(tmp_path):
    out = run_hook(tmp_path, "domain: homelab\n", overview=OVERVIEW)
    header = "--- DOMAIN ARCHITECTURE: homelab (resources/knowledge/homelab/architecture/overview.mmd) ---"
    assert (
        header in out and "a[host] --> b[nginx]" in out and "--- END DOMAIN ARCHITECTURE ---" in out
    )
    assert out.index("--- END DOMAIN MAP ---") < out.index(header)


def test_large_overview_prints_pointer(tmp_path):
    out = run_hook(
        tmp_path,
        "domain: homelab\n",
        overview=OVERVIEW,
        extra_env={"ARCH_OVERVIEW_MAX_BYTES": "10"},
    )
    assert f"overview.mmd: {len(OVERVIEW.encode())} B, read it on demand" in out
    assert "flowchart" not in out and "--- END DOMAIN ARCHITECTURE ---" in out


def test_no_overview_prints_no_architecture_block(tmp_path):
    assert "DOMAIN ARCHITECTURE" not in run_hook(tmp_path, "domain: homelab\n")


def test_overview_without_trailing_newline_keeps_end_marker_on_its_own_line(tmp_path):
    out = run_hook(tmp_path, "domain: homelab\n", overview=OVERVIEW.rstrip("\n"))
    assert "\n  a[host] --> b[nginx]\n--- END DOMAIN ARCHITECTURE ---\n" in out
