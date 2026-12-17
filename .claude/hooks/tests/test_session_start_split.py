"""SessionStart split in four hooks: the sync marker and ontologie-map.sh.

Spec: 2026-12-17-session-start-split-design. Claude Code runs the hooks of one event in parallel:
brain-session-start.sh pulls the vault and writes a marker; the readers wait for a marker newer
than their own start, at most BRAIN_SYNC_WAIT seconds.
"""

import json
import os
import re
import subprocess
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HOOKS = REPO / ".claude" / "hooks"
LIB = REPO / "scripts" / "brain-context-lib.sh"
SID = "11111111-2222-3333-4444-555555555555"
MAP = (
    "<!-- Généré par ontologie.py maps depuis projects/*.md et ontologie/. Ne pas éditer. -->\n"
    "--- ONTOLOGIE: proj (3 éléments liés) ---\n"
    "- Concepts : Orchestration [[orchestration]]\n"
    "- Sujets : Monte-Carlo ? [[monte-carlo]]\n"
    "- Technologies : Slurm (maîtrise) [[slurm]], Python [[python]]\n"
    "--- END ONTOLOGIE ---\n"
)


def lib(home: Path, script: str, wait: str = "2") -> subprocess.CompletedProcess:
    """Run bash with the context library sourced and HOME set to the fixture."""
    return subprocess.run(
        ["bash", "-c", f'source "{LIB}"; {script}'],
        capture_output=True,
        text=True,
        check=False,
        env={"PATH": "/usr/bin:/bin", "HOME": str(home), "BRAIN_SYNC_WAIT": wait},
    )


def payload(source: str = "startup") -> str:
    """The SessionStart JSON that Claude Code sends on stdin."""
    return json.dumps({"session_id": SID, "source": source})


def test_wait_returns_at_once_when_the_marker_is_newer_than_the_start(tmp_path):
    """A marker written after the reader started ends the wait at once."""
    started = time.monotonic()
    r = lib(
        tmp_path, f"(sleep 0.3; brain_sync_done '{payload()}') & brain_wait_for_sync '{payload()}'"
    )
    assert r.returncode == 0
    assert time.monotonic() - started < 1.5


def test_wait_ignores_a_marker_older_than_the_start(tmp_path):
    """A marker left by an earlier start (resume keeps the session id) does not count."""
    marker = tmp_path / f".claude/cache/brain-sync/{SID}.done"
    marker.parent.mkdir(parents=True)
    marker.write_text("")
    old = time.time() - 60
    os.utime(marker, (old, old))
    started = time.monotonic()
    lib(tmp_path, f"brain_wait_for_sync '{payload()}'", wait="1")
    assert time.monotonic() - started >= 1


def test_wait_gives_up_after_brain_sync_wait_and_returns_0(tmp_path):
    """No marker: the reader waits BRAIN_SYNC_WAIT seconds, then goes on (fail-open)."""
    started = time.monotonic()
    r = lib(tmp_path, f"brain_wait_for_sync '{payload()}'; echo after", wait="1")
    assert r.returncode == 0 and r.stdout == "after\n"
    assert 1 <= time.monotonic() - started < 3


def test_no_session_id_means_no_wait(tmp_path):
    """Input without a session id (manual run): no wait, no marker."""
    started = time.monotonic()
    lib(tmp_path, "brain_wait_for_sync '{}'; brain_sync_done '{}'", wait="5")
    assert time.monotonic() - started < 1
    assert not (tmp_path / ".claude/cache/brain-sync").exists()


def map_env(tmp_path: Path, map_text: str | None, section: bool = True) -> tuple[dict, Path]:
    """Fixture dotfiles (stub load.sh) and vault for ontologie-map.sh."""
    dot, vault = tmp_path / "dot", tmp_path / "vault"
    load = dot / "skills/brain-load/scripts/load.sh"
    load.parent.mkdir(parents=True)
    load.write_text("#!/usr/bin/env bash\necho slug=proj\necho domain=\n")
    load.chmod(0o755)
    (dot / "scripts").mkdir()
    (dot / "scripts/brain-context-lib.sh").symlink_to(LIB)
    (dot / "config").mkdir()
    (dot / "config/brain.env").write_text(f"BRAIN_PATH={vault}\n")
    (vault / "projects").mkdir(parents=True)
    body = "\n## Ontologie\n[[python]]\n" if section else "\n"
    (vault / "projects/proj.md").write_text("---\ntitle: proj\n---\n\n# proj\n" + body)
    if map_text is not None:
        (vault / "meta/ontologie-maps").mkdir(parents=True)
        (vault / "meta/ontologie-maps/proj-ontologie.md").write_text(map_text)
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path / "home"),
        "AI_DOTFILES": str(dot),
        "BRAIN_SYNC_WAIT": "0",
    }
    return env, vault


def run_map_hook(env: dict, extra: dict | None = None) -> str:
    """Run ontologie-map.sh and return its stdout."""
    r = subprocess.run(
        ["bash", str(HOOKS / "ontologie-map.sh")],
        input=payload(),
        capture_output=True,
        text=True,
        check=True,
        env={**env, **(extra or {})},
    )
    return r.stdout


def test_ontologie_hook_prints_the_generated_map_without_its_header(tmp_path):
    """The hook prints the map of the project, without the generated-file comment."""
    env, _ = map_env(tmp_path, MAP)
    assert run_map_hook(env) == MAP.split("\n", 1)[1]


def test_ontologie_hook_cuts_whole_lines_at_its_byte_cap(tmp_path):
    """Over ONTOLOGIE_MAP_MAX_BYTES the hook keeps whole lines and says so."""
    env, _ = map_env(tmp_path, MAP)
    out = run_map_hook(env, {"ONTOLOGIE_MAP_MAX_BYTES": "150"})
    assert len(out.encode()) <= 150 + 80  # the cut marker line comes on top of the cap
    assert out.startswith("--- ONTOLOGIE: proj")
    assert "Technologies" not in out
    assert "[ontologie-map] truncated" in out


def test_ontologie_hook_points_to_the_command_when_the_map_is_missing(tmp_path):
    """A project with a `## Ontologie` section but no map gets one pointer line."""
    env, _ = map_env(tmp_path, None)
    out = run_map_hook(env)
    assert out.startswith("[ontologie-map] no map for proj")
    assert "ontologie.py maps" in out


def test_ontologie_hook_is_silent_for_a_project_without_ontologie(tmp_path):
    """No section and no map: nothing printed."""
    env, _ = map_env(tmp_path, None, section=False)
    assert run_map_hook(env) == ""


def test_template_wires_the_new_hooks_with_room_for_the_wait():
    """settings.json.tpl runs the readers and the puller with a timeout above the wait."""
    tpl = json.loads((REPO / ".claude/settings.json.tpl").read_text())
    commands = {
        h["command"].rsplit("/", 1)[-1]: h.get("timeout", 60)
        for entry in tpl["hooks"]["SessionStart"]
        for h in entry["hooks"]
    }
    wait = int(re.search(r"BRAIN_SYNC_WAIT:-(\d+)", LIB.read_text()).group(1))
    for name in ("pitfalls.sh", "project-note.sh", "ontologie-map.sh", "domain-map.sh"):
        assert commands[name] > wait, name
    assert commands["brain-session-start.sh"] > wait


def test_ontologie_hook_keeps_a_5000_byte_map_whole_by_default(tmp_path):
    """The default cap is 6,000 B: a 5,000 B map prints whole."""
    techs = ", ".join(f"Tech {i:03d} [[tech-{i:03d}]]" for i in range(200))
    big = MAP.replace("Slurm (maîtrise) [[slurm]], Python [[python]]", techs)
    body = big.split("\n", 1)[1]
    assert 4500 < len(body.encode()) < 6000
    env, _ = map_env(tmp_path, big)
    assert run_map_hook(env) == body
