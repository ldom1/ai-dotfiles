"""Skill files must keep matching frontmatter names and descriptions."""

import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def _clean(value: str) -> str:
    """Strip quotes and spaces around a front matter value."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1].strip()
    return value


def _frontmatter(path: Path) -> dict[str, str] | None:
    """Front matter keys and values of a skill file."""
    lines = path.read_text().splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    try:
        end = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration:
        return None
    meta: dict[str, str] = {}
    for line in lines[1:end]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = _clean(value)
    return meta


def _skill_files(root: Path) -> list[Path]:
    """Paths of the SKILL.md files, from git when the root is a repo, else from disk."""
    git = root / ".git"
    if git.exists():
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files", ":(glob)skills/*/SKILL.md"],
            check=True,
            capture_output=True,
            text=True,
        )
        return [root / p for p in proc.stdout.splitlines() if p]
    return list((root / "skills").glob("*/SKILL.md"))


def bad_skills(root: Path) -> list[str]:
    """Skills whose front matter is missing, has the wrong name or has no description."""
    bad = []
    for skill in _skill_files(root):
        name = skill.parent.name
        if name.startswith("coe-"):
            continue
        meta = _frontmatter(skill)
        if meta is None or meta.get("name") != name or not meta.get("description"):
            bad.append(name)
    return sorted(bad)


def test_repo_skills_have_matching_frontmatter():
    """Repo skills have matching frontmatter."""
    assert bad_skills(REPO) == []


def test_mismatch_is_reported(tmp_path: Path):
    """Mismatch is reported."""
    skills = tmp_path / "skills"
    (skills / "good").mkdir(parents=True)
    (skills / "bad").mkdir(parents=True)
    (skills / "empty").mkdir(parents=True)
    (skills / "good" / "SKILL.md").write_text("---\nname: good\ndescription: ok\n---\nbody\n")
    (skills / "bad" / "SKILL.md").write_text("---\nname: other\ndescription: ok\n---\nbody\n")
    (skills / "empty" / "SKILL.md").write_text("---\nname: empty\ndescription:\n---\nbody\n")
    subprocess.run(["git", "-C", str(tmp_path), "init"], check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "skills"], check=True, capture_output=True, text=True
    )
    assert bad_skills(tmp_path) == ["bad", "empty"]
