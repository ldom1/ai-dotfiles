"""Every vendored skill pin is in the update check.

A `.<x>_version` file under `skills/` marks vendored code. `check-vendored-skill-updates.sh`
reads only `config/vendored-skills.json`: a pin missing there never gets an update alert.
"""

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def test_every_pin_file_under_skills_is_in_the_update_check_list():
    """yt-dlp, obsidian-bases and the 3 Orca skills had pins that no update check read."""
    cfg = json.loads((REPO / "config/vendored-skills.json").read_text(encoding="utf-8"))
    listed = {s["pin_file"] for s in cfg["skills"]}
    pins = {p.relative_to(REPO).as_posix() for p in REPO.glob("skills/**/.*_version")}
    assert sorted(pins - listed) == []
