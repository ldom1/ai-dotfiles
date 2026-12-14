"""count-pitfall-hits.py: count distinct sessions per pitfall id from '**Pitfall hit:**' lines."""

import subprocess
from datetime import date, timedelta
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parents[3]
    / "skills"
    / "brain-audit"
    / "scripts"
    / "count-pitfall-hits.py"
)
TODAY = date.today()


def day(n: int) -> str:
    """The ISO date of the day that was `n` days ago."""
    return (TODAY - timedelta(days=n)).isoformat()


def log(vault: Path, name: str, *hits: str) -> None:
    """Write an implementation log with one `**Pitfall hit:**` line per hit."""
    f = vault / "inbox/daily/implementation/proj" / f"{name}.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("## t\n\n" + "".join(f"**Pitfall hit:** {h}\n" for h in hits))


def make_vault(tmp_path: Path) -> Path:
    """Build a vault with pitfall rules, a retired id, a pattern note and four session logs."""
    ops = tmp_path / "resources/operational/ai-agents"
    ops.mkdir(parents=True)
    (ops / "pitfalls.md").write_text(
        "## Verification\n- Verify the effect. ^v1\n- Read the skip count. ^v3\n"
        "## Git\n- Pin the branch. ^g2\n\n## Retired ids\n^v2→^v1 ^g4→^g2\n"
    )
    pat = tmp_path / "resources/knowledge/patterns"
    pat.mkdir(parents=True)
    (pat / "git-patterns.md").write_text("## Rules\n- Squash merge. ^g6\n")
    log(tmp_path, f"{day(1)}-a", "[[pitfalls#^v1]]", "[[pitfalls#^v3]]")
    log(tmp_path, f"{day(2)}-b", "[[pitfalls#^v2]]", "[[git-patterns#^g6]]")  # ^v2 retired -> ^v1
    log(
        tmp_path, f"{day(3)}-c", "[[pitfalls#^v3]]", "[[pitfalls#^v3]]"
    )  # repeat in one session counts once
    log(
        tmp_path, f"{day(60)}-old", "[[pitfalls#^g6]]", "[[git-patterns#^g6]]"
    )  # outside the window
    return tmp_path


def run(vault: Path, *args: str) -> str:
    """Run the count script on a vault and return its stdout."""
    return subprocess.run(
        ["python3", str(SCRIPT), str(vault), *args], capture_output=True, text=True, check=True
    ).stdout


def test_two_shared_ids_are_candidates_and_retired_id_maps_to_current(tmp_path):
    """Ids hit in two sessions are candidates, and a retired id counts for its current id."""
    out = run(make_vault(tmp_path))
    assert f"^v1 2 sessions: {day(2)}-b, {day(1)}-a" in out
    assert f"^v3 2 sessions: {day(3)}-c, {day(1)}-a" in out
    assert "^g6 1 session" in out and "candidate" not in out.split("^g6")[1].splitlines()[0]
    assert "^v2" not in out
    assert out.strip().endswith("2 candidates")


def test_log_outside_window_is_ignored(tmp_path):
    """A log older than the window is ignored until `--days` widens it."""
    vault = make_vault(tmp_path)
    assert "^g6 1 session" in run(vault)  # the old log would make it 2
    assert "^g6 2 sessions" in run(vault, "--days", "90")


def test_existing_draft_and_sensor_suffix_are_skipped(tmp_path):
    """An id with a sensor draft or a sensor suffix is skipped, not a candidate."""
    vault = make_vault(tmp_path)
    (vault / "inbox/sensors").mkdir(parents=True)
    (vault / "inbox/sensors/2026-10-01-verify.md").write_text("---\npitfall: ^v1\n---\n")
    p = vault / "resources/operational/ai-agents/pitfalls.md"
    p.write_text(
        p.read_text().replace(
            "Read the skip count. ^v3", "Read the skip count. (sensor: skip-check) ^v3"
        )
    )
    out = run(vault)
    assert "^v1 2 sessions" in out and "skip: draft exists" in out
    assert "skip: has sensor" in out
    assert out.strip().endswith("0 candidates")


def test_no_hit_lines_reports_zero_candidates(tmp_path):
    """Logs without hit lines report zero candidates."""
    (tmp_path / "inbox/daily/implementation/proj").mkdir(parents=True)
    assert run(tmp_path).strip().endswith("0 candidates")


def draft(vault: Path, name: str, pitfall: str, *lines: str) -> None:
    """Write a sensor draft note for a pitfall with the given body lines."""
    d = vault / "inbox/sensors"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.md").write_text(
        f"---\ntype: sensor-draft\npitfall: {pitfall}\n---\n\n# Sensor draft\n\n"
        + "".join(l + "\n" for l in lines)
    )


def test_open_drafts_skip_closed_ones_and_label_the_rest(tmp_path):
    """`--open-drafts` skips closed drafts and labels the others open, accepted or reject-only."""
    vault = make_vault(tmp_path)
    p = vault / "resources/operational/ai-agents/pitfalls.md"
    p.write_text(
        p.read_text().replace("Pin the branch. ^g2", "Pin the branch. (sensor: pin-check) ^g2")
    )
    draft(vault, "a-open", "^v1", "**Kind:** pytest")
    draft(vault, "b-shipped", "^v3", "**Kind:** Stop check", "**Status:** shipped (x)")
    draft(vault, "c-sensor-suffix", "^g2", "**Kind:** pytest")
    draft(vault, "d-installed", "^v1", "**Decision:** installed hook.sh 2026-11-11")
    draft(vault, "e-rejected", "^v1", "**Decision:** rejected: noisy 2026-11-11")
    draft(vault, "f-accepted", "^v1", "**Decision:** accepted 2026-11-11")
    draft(
        vault,
        "g-accepted-then-installed",
        "^v1",
        "**Decision:** accepted 2026-11-10",
        "**Decision:** installed h.sh 2026-11-11",
    )
    draft(
        vault, "h-nomech", "^v1", "**Kind:** not mechanizable (judgment)", "**Installs at:** none"
    )
    draft(vault, "i-class", "retry-class", "**Kind:** pytest")  # repo class: no rule id to look up
    out = run(vault, "--open-drafts").splitlines()
    assert out == [
        "a-open.md\topen",
        "f-accepted.md\taccepted",
        "h-nomech.md\treject-only",
        "i-class.md\topen",
        "4 open drafts",
    ]


def test_open_drafts_without_a_sensors_folder(tmp_path):
    """`--open-drafts` reports zero when the vault has no sensors folder."""
    assert run(make_vault(tmp_path), "--open-drafts").strip() == "0 open drafts"


# --unused: active pitfalls.md ids with no hit, and archived ids hit again.

PITFALLS = "resources/operational/ai-agents/pitfalls.md"


def git_commit(vault: Path, iso_date: str) -> None:
    """Commit the whole vault in a fresh git repo with a fixed author and commit date."""
    env = {
        "GIT_AUTHOR_DATE": f"{iso_date}T12:00:00",
        "GIT_COMMITTER_DATE": f"{iso_date}T12:00:00",
        "HOME": str(vault),
        "PATH": "/usr/bin:/bin",
    }
    for cmd in (
        ["git", "init", "-q"],
        ["git", "add", "-A"],
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"],
    ):
        subprocess.run(cmd, cwd=vault, env=env, check=True, capture_output=True)


def test_unused_lists_active_ids_without_hits(tmp_path):
    """`--unused` lists the active ids that have no hit in the window."""
    out = run(make_vault(tmp_path), "--unused", "--days", "30")
    assert "^g2 0 sessions -- added unknown" in out
    assert "^v1 0" not in out and "^v3 0" not in out  # hit in the window
    assert "^v2" not in out and "^g6" not in out  # retired id; pattern note
    assert out.strip().endswith("1 unused · 0 restore candidates")


def test_unused_takes_added_date_from_vault_git(tmp_path):
    """`--unused` takes the date a rule was added from the vault git history."""
    vault = make_vault(tmp_path)
    git_commit(vault, "2026-01-05")
    assert "^g2 0 sessions -- added 2026-01-05" in run(vault, "--unused", "--days", "30")


def test_rule_added_inside_window_is_too_new(tmp_path):
    """A rule added inside the window is marked too new."""
    vault = make_vault(tmp_path)
    git_commit(vault, day(5))
    out = run(vault, "--unused", "--days", "30")
    assert f"^g2 0 sessions -- added {day(5)} -- too new" in out
    assert out.strip().endswith("0 unused · 0 restore candidates")


def test_id_age_is_not_taken_from_a_longer_id(tmp_path):
    """The age of `^g2` is not read from the history of `^g20`."""
    vault = make_vault(tmp_path)
    p = vault / PITFALLS
    full = p.read_text()
    p.write_text(full.replace("- Pin the branch. ^g2\n", "- Other. ^g20\n"))
    git_commit(vault, "2026-01-05")
    p.write_text(full.replace("- Pin the branch. ^g2\n", "- Other. ^g20\n- Pin the branch. ^g2\n"))
    git_commit(vault, "2026-02-01")
    out = run(vault, "--unused", "--days", "30")
    assert "^g2 0 sessions -- added 2026-02-01" in out
    assert "^g20 0 sessions -- added 2026-01-05" in out


def test_archived_id_hit_again_is_restore_candidate(tmp_path):
    """An archived id that gets a hit again is a restore candidate."""
    vault = make_vault(tmp_path)
    p = vault / PITFALLS
    p.write_text(p.read_text().replace("^g4→^g2", "^g4→^g2 ^v9→archive"))
    (p.parent / "pitfalls-archive.md").write_text(
        "## Verification\n- Old rule. (archived 2026-11-30) ^v9\n"
    )
    log(vault, f"{day(4)}-d", "[[pitfalls-archive#^v9]]")
    out = run(vault, "--unused", "--days", "30")
    assert f"^v9 1 session: {day(4)}-d -- restore candidate" in out
    assert out.strip().endswith("1 unused · 1 restore candidates")


def test_sensor_rule_is_tagged(tmp_path):
    """A rule with a sensor suffix is tagged `has sensor`."""
    vault = make_vault(tmp_path)
    p = vault / PITFALLS
    p.write_text(p.read_text().replace("Pin the branch. ^g2", "Pin the branch. (sensor: x.py) ^g2"))
    assert "^g2 0 sessions -- added unknown -- has sensor" in run(vault, "--unused", "--days", "30")


def test_uncommitted_rule_is_too_new(tmp_path):
    """A rule not yet committed is dated today and marked too new."""
    # compile or /capture can add a rule in the same session; the vault commits only at SessionEnd.
    vault = make_vault(tmp_path)
    git_commit(vault, "2026-01-05")
    p = vault / PITFALLS
    p.write_text(
        p.read_text().replace(
            "- Pin the branch. ^g2\n", "- Pin the branch. ^g2\n- Fresh rule. ^g7\n"
        )
    )
    out = run(vault, "--unused", "--days", "30")
    assert f"^g7 0 sessions -- added {TODAY.isoformat()} -- too new" in out
    assert "^g2 0 sessions -- added 2026-01-05" in out
    assert out.strip().endswith("1 unused · 0 restore candidates")


def test_unused_without_pitfalls_file_fails(tmp_path):
    """`--unused` without a pitfalls.md file fails with exit code 2."""
    # An empty BRAIN_PATH reads as '.', where no pitfalls.md exists: never report '0 unused'.
    r = subprocess.run(
        ["python3", str(SCRIPT), str(tmp_path), "--unused"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 2
    assert "pitfalls.md" in r.stderr
