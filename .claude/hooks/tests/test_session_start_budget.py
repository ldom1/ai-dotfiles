"""SessionStart output budgets: pitfalls.sh (review line, alerts, pitfalls) and project-note.sh.

pitfalls.sh prints pitfalls.md within PITFALLS_MAX_BYTES (7,000 B) and its whole output within
9,500 B. It drops no pitfalls rule silently. brain-session-start.sh pulls the vault and prints no
pitfalls.

Dependencies of the hook (sync, load, vendored check) are stubs with realistic output sizes
(measured 2026-10-06: project note 2,099 B, vendored warnings 375 B).
"""

import json
import shutil
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HOOK = REPO / ".claude" / "hooks" / "brain-session-start.sh"
NOTE_HOOK = REPO / ".claude" / "hooks" / "project-note.sh"
PITFALLS_HOOK = REPO / ".claude" / "hooks" / "pitfalls.sh"
PITFALLS_CAP = 7000
BUDGET = 9500
E = "\x1b"
EXIT_LOG = (
    "\n".join(
        [f"{E}[1m{E}[0;36m━━━ brain-sync · session end · 2026-10-06T14:26:49 ━━━{E}[0m", ""]
        + [
            (
                f"[sync-project] proj{i}: syncing /home/u/p{i}/.claude/memory ↔ "
                f"/mnt/c/vault/projects/proj{i}"
            )
            for i in range(9)
        ]
        + [f"[sync-project] proj{i}: done." for i in range(9)]
        + [
            f"[sync-project] WARNING: /home/u/lab/gone{i} does not exist, skipping."
            for i in range(7)
        ]
        + [
            f"{E}[0;32m✓{E}[0m brain      committed · 3 file(s) changed",
            f"{E}[0;32m✓{E}[0m brain      pushed → main",
        ]
    )
    + "\n"
)


def pitfalls(target: int) -> str:
    """A pitfalls file of at most `target` bytes, made of 5-rule sections."""
    text, i = "---\ntitle: AI-agent pitfalls\n---\n\nIntro.\n\n", 0
    while True:
        sec = f"## Section {i}\n" + "".join(
            f"- rule {i}.{j} {'r' * 80} ^r{i * 5 + j}\n" for j in range(5)
        )
        if len((text + sec).encode()) > target:
            return text
        text, i = text + sec, i + 1


def exe(path: Path, body: str) -> None:
    """Write an executable bash script."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/usr/bin/env bash\n" + body + "\n")
    path.chmod(0o755)


ITEM = """---
type: action
project: "[[proj]]"
tool: claude
status: ouvert
created: 2026-11-06
why_not_agent: needs the owner's login
---
Body.
"""
REVIEW_LINE = "[review] proj: 1 ouvert (1 action) → TASKS_REVIEW"
UV = shutil.which("uv")


def uv_env() -> dict:
    """Lets `uv run --script` resolve pyyaml from the real cache, offline, with a fake HOME."""
    assert UV is not None
    cache = subprocess.run(
        [UV, "cache", "dir"], capture_output=True, text=True, check=True
    ).stdout.strip()
    py = subprocess.run(
        [UV, "python", "dir"], capture_output=True, text=True, check=True
    ).stdout.strip()
    return {
        "PATH": f"/usr/bin:/bin:{Path(UV).parent}",
        "UV_CACHE_DIR": cache,
        "UV_PYTHON_INSTALL_DIR": py,
        "UV_OFFLINE": "1",
    }


def env_for(
    tmp_path: Path, pitfalls_text: str, exit_log: str | None, review: str | None = None
) -> dict:
    """Create stub dotfiles, vault and home and return the hook environment."""
    dot, vault, home = tmp_path / "dot", tmp_path / "vault", tmp_path / "home"
    exe(dot / "skills/brain-sync/scripts/sync.sh", "exit 0")
    note = "\n".join(f"note line {i:02d} " + "n" * 56 for i in range(30))
    exe(
        dot / "skills/brain-load/scripts/load.sh",
        (
            f"[[ \"${{1:-}}\" == --slug-only ]] && {{ echo slug=proj; exit 0; }}\ncat <<'EOF'\n"
            f"{note}\nEOF"
        ),
    )
    exe(dot / "scripts/log-skill-usage.sh", "exit 0")
    exe(dot / "scripts/check-vendored-skill-updates.sh", "printf 'w%.0s' {1..374}; echo")
    for name in (
        "summarize-sync-log.py",
        "fit-sections.py",
        "tasks-review.py",
        "brain-context-lib.sh",
    ):
        (dot / "scripts" / name).symlink_to(REPO / "scripts" / name)
    (dot / "config").mkdir()
    (dot / "config" / "brain.env").write_text(f"BRAIN_PATH={vault}\n")
    p = vault / "resources/operational/ai-agents/pitfalls.md"
    p.parent.mkdir(parents=True)
    p.write_text(pitfalls_text)
    if review is not None:
        (vault / "inbox/review").mkdir(parents=True)
        if review:
            (vault / "inbox/review/2026-11-06-proj-login.md").write_text(review)
    if exit_log is not None:
        log = home / ".claude/logs/brain-sync-end.log"
        log.parent.mkdir(parents=True)
        log.write_text(exit_log)
    return {**uv_env(), "HOME": str(home), "AI_DOTFILES": str(dot), "BRAIN_MAINT_DAY": "all"}


def run_hook(env: dict, source: str = "startup", cwd: Path | None = None, hook: Path = HOOK) -> str:
    """Run a SessionStart hook (default: brain-session-start.sh) and return its stdout."""
    return subprocess.run(
        ["bash", str(hook)],
        input=json.dumps({"source": source}),
        capture_output=True,
        text=True,
        check=True,
        env=env,
        cwd=cwd,
    ).stdout


def run_real_load(
    tmp_path: Path,
    note: bytes | None,
    pitfalls_text: str | None = None,
    exit_log: str | None = None,
    review: str | None = None,
    **opts: object,
) -> str:
    """Runs a hook (default: project-note.sh) with the REAL load.sh on a fixture vault.

    `projects/proj.md` holds `note` (none: no note file). The cwd is `proj/`.
    Options: `hook` (a Path), `note_max` (PROJECT_NOTE_MAX_BYTES; the tests below were written
    for a 3,000 B cap, the default here).
    """
    hook = opts.get("hook", NOTE_HOOK)
    note_max = opts.get("note_max", 3000)
    assert isinstance(hook, Path) and isinstance(note_max, int)
    env = env_for(tmp_path, pitfalls_text or pitfalls(1000), exit_log, review)
    scripts = Path(env["AI_DOTFILES"]) / "skills/brain-load/scripts"
    (scripts / "load.sh").unlink()
    for name in ("load.sh", "_brain_env.sh"):
        (scripts / name).symlink_to(REPO / "skills/brain-load/scripts" / name)
    (tmp_path / "vault/projects").mkdir()
    if note is not None:
        (tmp_path / "vault/projects/proj.md").write_bytes(note)
    (tmp_path / "proj").mkdir()
    env = {**env, "PROJECT_NOTE_MAX_BYTES": str(note_max), "BRAIN_SYNC_WAIT": "0"}
    return run_hook(env, cwd=tmp_path / "proj", hook=hook)


def note_text(out: str) -> str:
    """The injected project note: between the header and the footer, without the cut marker."""
    body = out.split("--- PROJECT NOTE: proj ---\n", 1)[1].split("--- END NOTE ---", 1)[0]
    return "".join(
        line for line in body.splitlines(keepends=True) if "[brain-load] note truncated" not in line
    )


def test_note_cut_by_bytes_not_lines(tmp_path):
    """Note cut by bytes not lines."""
    note = "".join(f"line {i:03d} ".ljust(39, "x") + "\n" for i in range(1, 101))
    assert len(note.encode()) == 4000
    out = run_real_load(tmp_path, note.encode())
    assert "line 050 " in out and "line 075 " in out
    assert "line 076 " not in out
    assert "note truncated: 3000 of 4000 B" in out
    assert len(note_text(out).encode()) == 3000


def test_short_note_passes_unchanged(tmp_path):
    """Short note passes unchanged."""
    note = "".join(f"line {i:02d}\n" for i in range(10))
    out = run_real_load(tmp_path, note.encode())
    assert note_text(out) == note
    assert "truncated" not in out


def test_cut_never_splits_utf8(tmp_path):
    """Cut never splits utf8."""
    out = run_real_load(
        tmp_path, ("é" * 30 + "\n").encode() * 80
    )  # 61 B per line: 49 lines fit in 3,000 B
    lines = note_text(out).splitlines(keepends=True)
    assert lines == ["é" * 30 + "\n"] * 49
    assert "note truncated: 2989 of 4880 B" in out


def test_empty_note_prints_nothing(tmp_path):
    """Empty note prints nothing."""
    out = run_real_load(tmp_path, b"")
    assert note_text(out) == ""
    assert "truncated" not in out


def test_last_line_without_newline(tmp_path):
    """Last line without newline."""
    note = "".join(f"line {i:02d} ".ljust(99, "x") + "\n" for i in range(29)) + "last".ljust(
        90, "y"
    )
    assert len(note.encode()) == 2990 and not note.endswith("\n")
    out = run_real_load(tmp_path, note.encode())
    assert note_text(out) == note + "\n"
    assert "truncated" not in out


def test_full_budget_case_fits_without_truncation(tmp_path):
    """Pitfalls at the 7,000 B cap, the review line and the alerts fit without truncation."""
    text = pitfalls(PITFALLS_CAP)
    assert len(text.encode()) > PITFALLS_CAP - 500
    out = run_hook(env_for(tmp_path, text, EXIT_LOG, review=ITEM), hook=PITFALLS_HOOK)
    assert len(out.encode()) < BUDGET
    assert REVIEW_LINE in out and "w" * 374 in out
    assert "[truncated" not in out
    assert text.rstrip().splitlines()[-1] in out
    assert "--- END PITFALLS ---" in out


def test_exit_log_is_one_status_line_and_kept_as_prev(tmp_path):
    """Exit log is one status line and kept as prev."""
    env = env_for(tmp_path, pitfalls(1000), EXIT_LOG)
    out = run_hook(env)
    assert (
        "[last exit] brain: committed · 3 file(s) changed · pushed → main | projects: 9 "
        "synced, 7 missing"
    ) in out
    assert "syncing /home/u/p0" not in out
    logs = Path(env["HOME"]) / ".claude/logs"
    assert not (logs / "brain-sync-end.log").exists()
    assert (logs / "brain-sync-end.log.prev").read_text() == EXIT_LOG


def test_non_startup_source_leaves_the_exit_log(tmp_path):
    """Non startup source leaves the exit log."""
    env = env_for(tmp_path, pitfalls(1000), EXIT_LOG)
    out = run_hook(env, source="clear")
    assert "[last exit]" not in out
    assert (Path(env["HOME"]) / ".claude/logs/brain-sync-end.log").exists()


def test_oversized_pitfalls_names_dropped_sections_and_keeps_whole_rules(tmp_path):
    """Oversized pitfalls names dropped sections and keeps whole rules."""
    out = run_hook(env_for(tmp_path, pitfalls(12_000), EXIT_LOG), hook=PITFALLS_HOOK)
    assert len(out.encode()) < BUDGET
    assert len(pitfalls_block(out).encode()) <= PITFALLS_CAP
    note = [line for line in out.splitlines() if line.startswith("[truncated:")]
    assert len(note) == 1 and "sections dropped: Section" in note[0]
    printed = out.split("--- AI-AGENTS PITFALLS (constraints) ---", 1)[1]
    for sec in printed.split("## Section ")[1:]:
        assert sec.count("\n- rule ") == 5  # no section is cut in the middle


def test_review_line_printed_before_pitfalls(tmp_path):
    """Review line printed before pitfalls."""
    out = run_hook(env_for(tmp_path, pitfalls(1000), EXIT_LOG, review=ITEM), hook=PITFALLS_HOOK)
    assert out.count(REVIEW_LINE) == 1
    assert out.index(REVIEW_LINE) < out.index("--- AI-AGENTS PITFALLS")


def test_no_review_dir_output_unchanged(tmp_path):
    """No review dir output unchanged."""
    missing = run_hook(
        env_for(tmp_path / "a", pitfalls(1000), EXIT_LOG), hook=PITFALLS_HOOK
    ).replace(str(tmp_path / "a"), "T")
    empty = run_hook(
        env_for(tmp_path / "b", pitfalls(1000), EXIT_LOG, review=""), hook=PITFALLS_HOOK
    ).replace(str(tmp_path / "b"), "T")
    assert "[review]" not in missing
    assert missing == empty


def test_failing_review_script_adds_no_line_and_logs_stderr(tmp_path):
    """Failing review script adds no line and logs stderr."""
    env = env_for(tmp_path, pitfalls(1000), EXIT_LOG, review=ITEM)
    script = Path(env["AI_DOTFILES"]) / "scripts/tasks-review.py"
    script.unlink()
    script.write_text("import sys\nprint('boom', file=sys.stderr)\nsys.exit(2)\n")
    out = run_hook(env, hook=PITFALLS_HOOK)
    assert "[review]" not in out and "--- END PITFALLS ---" in out
    assert "boom" in (Path(env["AI_DOTFILES"]) / ".claude/logs/brain-load.log").read_text()


def real_size_pitfalls() -> str:
    """The real vault pitfalls.md is 5,987 B: pad the last section so the fixture matches."""
    base = pitfalls(6000)
    return base + "## Pad\n- " + "p" * (5987 - len(base.encode()) - len("## Pad\n- \n")) + "\n"


def test_missing_note_exits_2_inside_the_hook(tmp_path):
    """Missing note: load.sh exits 2, the note hook prints no note and still exits 0."""
    out = run_real_load(tmp_path, None)
    assert "--- PROJECT NOTE" not in out


def test_pitfalls_hook_prints_no_note_and_keeps_real_size_pitfalls_whole(tmp_path):
    """The note has its own hook: pitfalls.sh prints the pitfalls whole, no note."""
    text = real_size_pitfalls()
    note = ("".join(f"line {i:02d} ".ljust(59, "x") + "\n" for i in range(51))).encode()
    out = run_real_load(tmp_path, note, text, EXIT_LOG, ITEM, hook=PITFALLS_HOOK)
    assert "--- PROJECT NOTE" not in out
    assert pitfalls_block(out) == text
    assert REVIEW_LINE in out
    assert len(out.encode()) <= BUDGET


def test_note_hook_default_cap_is_6000_bytes(tmp_path):
    """The note hook keeps a 5,500 B note whole and cuts a 7,000 B note at 6,000 B."""
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    mid = "".join(f"line {i:03d} ".ljust(49, "x") + "\n" for i in range(110))
    big = "".join(f"line {i:03d} ".ljust(49, "x") + "\n" for i in range(140))
    assert len(mid.encode()) == 5500 and len(big.encode()) == 7000
    assert note_text(run_real_load(tmp_path / "a", mid.encode(), note_max=6000)) == mid
    out = run_real_load(tmp_path / "b", big.encode(), note_max=6000)
    assert "note truncated: 6000 of 7000 B" in out
    assert "PROJECT_NOTE_MAX_BYTES:-6000" in NOTE_HOOK.read_text()
    tpl = (REPO / ".claude/settings.json.tpl").read_text()
    assert "project-note.sh" in tpl and "ontologie-map.sh" in tpl


def test_note_hook_slim_mode_skips_the_note(tmp_path):
    """BRAIN_LOAD_SLIM=1 skips the note."""
    env = env_for(tmp_path, pitfalls(1000), None)
    out = run_hook({**env, "BRAIN_LOAD_SLIM": "1", "BRAIN_SYNC_WAIT": "0"}, hook=NOTE_HOOK)
    assert "slim mode" in out and "note line" not in out


def test_load_rejects_an_unknown_option(tmp_path):
    """Load rejects an unknown option."""
    (tmp_path / "vault/projects").mkdir(parents=True)
    (tmp_path / "brain.env").write_text(f"BRAIN_PATH={tmp_path / 'vault'}\n")
    r = subprocess.run(
        ["bash", str(REPO / "skills/brain-load/scripts/load.sh"), "--max-byte", "3000"],
        capture_output=True,
        text=True,
        env={**uv_env(), "BRAIN_ENV_FILE": str(tmp_path / "brain.env")},
        cwd=tmp_path,
        check=False,
    )
    assert r.returncode == 64
    assert "usage:" in r.stderr and "--max-bytes" in r.stderr
    assert r.stdout == ""


def pitfalls_block(out: str) -> str:
    """The pitfalls block of the hook output, between its start and end markers."""
    return out.split("--- AI-AGENTS PITFALLS (constraints) ---\n", 1)[1].split(
        "--- END PITFALLS ---", 1
    )[0]


def test_maintenance_alerts_wait_for_their_weekday(tmp_path):
    """Maintenance alerts wait for their weekday."""
    env = env_for(tmp_path, pitfalls(1000), None)
    today = int(subprocess.run(["date", "+%u"], capture_output=True, text=True, check=True).stdout)
    assert "w" * 374 in run_hook({**env, "BRAIN_MAINT_DAY": str(today)}, hook=PITFALLS_HOOK)
    other = run_hook({**env, "BRAIN_MAINT_DAY": str(today % 7 + 1)}, hook=PITFALLS_HOOK)
    assert "w" * 374 not in other
    assert "maintenance due" not in other


def test_session_start_hook_writes_the_sync_marker_for_the_reader_hooks(tmp_path):
    """brain-session-start.sh touches the session marker that the reader hooks wait for."""
    env = env_for(tmp_path, pitfalls(1000), None)
    sid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    for source in ("startup", "clear"):
        marker = Path(env["HOME"]) / f".claude/cache/brain-sync/{sid}.done"
        marker.unlink(missing_ok=True)
        subprocess.run(
            ["bash", str(HOOK)],
            input=json.dumps({"source": source, "session_id": sid}),
            capture_output=True,
            text=True,
            check=True,
            env=env,
        )
        assert marker.exists(), source


def test_session_start_hook_prints_brain_path_and_no_pitfalls_review_or_alerts(tmp_path):
    """brain-session-start.sh pulls and prints BRAIN_PATH: the pitfalls hook prints the rest."""
    env = env_for(tmp_path, pitfalls(1000), EXIT_LOG, review=ITEM)
    out = run_hook(env)
    assert f"BRAIN_PATH={tmp_path / 'vault'}" in out
    assert "[last exit]" in out
    for absent in ("--- AI-AGENTS PITFALLS", "[review]", "w" * 374):
        assert absent not in out, absent


def test_pitfalls_max_bytes_sets_the_cap(tmp_path):
    """PITFALLS_MAX_BYTES lowers the cap: whole sections are dropped and named."""
    env = env_for(tmp_path, pitfalls(PITFALLS_CAP), None)
    out = run_hook({**env, "PITFALLS_MAX_BYTES": "2000"}, hook=PITFALLS_HOOK)
    assert len(pitfalls_block(out).encode()) <= 2000
    assert "sections dropped: Section" in out
