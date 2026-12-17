"""bin/vibe-brain, scripts/brain-context.sh and the Cursor prewarm that uses it.

bin/vibe-brain runs sync start, the context file, vibe and sync end. brain-context.sh sets the
size budget. Stubs stand in for sync.sh, brain-context.sh and vibe. HOME is a tmp dir.
"""

import os
import signal
import subprocess
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
VIBE_BRAIN = REPO / "bin" / "vibe-brain"
CONTEXT = REPO / "scripts" / "brain-context.sh"
PREWARM = REPO / "scripts" / "brain-hooks-prewarm.sh"
BUDGET = 9500
STUB_CONTEXT = (
    "echo note; echo '--- AI-AGENTS PITFALLS (constraints) ---'; echo rule; echo '--- END PITFALLS "
    "---'"
)


def exe(path: Path, body: str) -> None:
    """Write an executable bash script."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/usr/bin/env bash\n" + body + "\n")
    path.chmod(0o755)


def setup(tmp_path: Path, sync: str = "", context: str = STUB_CONTEXT, vibe: str = "") -> dict:
    """A fake ai-dotfiles with stub sync.sh and brain-context.sh and a stub `vibe` on PATH.

    Every call is logged.
    """
    dot, home, bin_dir = tmp_path / "dot", tmp_path / "home", tmp_path / "bin"
    home.mkdir()
    log = tmp_path / "log"
    exe(dot / "skills/brain-sync/scripts/sync.sh", f'echo "sync $1" >>{log}\n{sync}')
    exe(dot / "scripts/brain-context.sh", f"echo context >>{log}\n{context}")
    exe(bin_dir / "vibe", f'echo "vibe $*" >>{log}\necho "BRAIN_PATH=$BRAIN_PATH" >>{log}\n{vibe}')
    env_file = tmp_path / "brain.env"
    env_file.write_text("BRAIN_PATH=/the/vault\n")
    return {
        "PATH": f"{bin_dir}:/usr/bin:/bin",
        "HOME": str(home),
        "AI_DOTFILES": str(dot),
        "BRAIN_ENV_FILE": str(env_file),
    }


def run(env: dict, *args: str) -> subprocess.CompletedProcess:
    """Run vibe-brain with arguments and return the process result."""
    return subprocess.run(
        ["bash", str(VIBE_BRAIN), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def log_of(tmp_path: Path) -> list[str]:
    """Lines of the stub call log."""
    return (tmp_path / "log").read_text().splitlines()


def ctx_file(env: dict) -> Path:
    """Path of the Vibe brain context file in the fake home."""
    return Path(env["HOME"]) / ".vibe" / "brain-context.md"


def test_runs_start_context_vibe_end_in_order(tmp_path):
    """Runs start context vibe end in order."""
    env = setup(
        tmp_path, vibe=f'cp "$HOME/.vibe/brain-context.md" {tmp_path}/seen'
    )  # what Vibe can read
    r = run(env, "--resume", "x")
    assert r.returncode == 0, r.stderr
    assert log_of(tmp_path) == [
        "sync start",
        "context",
        "vibe --resume x",
        "BRAIN_PATH=/the/vault",
        "sync end",
    ]
    seen = (tmp_path / "seen").read_text().splitlines()
    assert (
        seen[0] == f"cwd: {os.getcwd()}" and seen[1].startswith("pid: ") and seen[1][5:].isdigit()
    )
    assert "--- AI-AGENTS PITFALLS" in "\n".join(seen)
    assert not ctx_file(env).exists()  # removed at exit: it was this launcher's file


def test_leaves_the_context_file_of_another_launcher(tmp_path):
    """Leaves the context file of another launcher."""
    env = setup(tmp_path, vibe='printf "cwd: /x\\npid: 1\\n" >"$HOME/.vibe/brain-context.md"')
    assert run(env).returncode == 0
    assert ctx_file(env).read_text() == "cwd: /x\npid: 1\n"


def test_runs_end_once_and_returns_vibes_code_on_failure(tmp_path):
    """Runs end once and returns vibes code on failure."""
    r = run(setup(tmp_path, vibe="exit 3"))
    assert r.returncode == 3
    assert log_of(tmp_path).count("sync end") == 1


def test_skips_end_when_start_fails(tmp_path):
    """Skips end when start fails."""
    r = run(setup(tmp_path, sync='[ "$1" = start ] && exit 1\nexit 0', vibe="exit 4"))
    assert r.returncode == 4
    assert any(line.startswith("vibe") for line in log_of(tmp_path))
    assert "sync end" not in log_of(tmp_path)
    assert "sync.sh start" in r.stderr


def test_keeps_no_partial_context(tmp_path):
    """Keeps no partial context."""
    env = setup(tmp_path, context="echo half a block; exit 1")
    r = run(env)
    assert r.returncode == 0
    assert not ctx_file(env).exists()
    assert not list(ctx_file(env).parent.glob("brain-context*"))
    assert any(line.startswith("vibe") for line in log_of(tmp_path))
    assert log_of(tmp_path).count("sync end") == 1


@pytest.mark.parametrize(
    "sig, code", [(signal.SIGTERM, 143), (signal.SIGINT, 130), (signal.SIGHUP, 129)]
)
def test_signal_runs_end_once_and_exits_128_plus_n(tmp_path, sig, code):
    """Signal runs end once and exits 128 plus n."""
    marker = tmp_path / "started"
    env = setup(tmp_path, vibe=f"touch {marker}\nexec sleep 30")
    # pylint: disable-next=consider-using-with  # the test signals the process and waits for it itself
    p = subprocess.Popen(
        ["bash", str(VIBE_BRAIN)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 10
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert marker.exists(), "the stub vibe never started"
        os.killpg(p.pid, sig)  # the whole group, as a terminal does
        assert p.wait(timeout=10) == code
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
    assert log_of(tmp_path).count("sync end") == 1


def test_keeps_vibes_code_when_end_fails(tmp_path):
    """Keeps vibes code when end fails."""
    r = run(setup(tmp_path, sync='[ "$1" = end ] && exit 1\nexit 0'))
    assert r.returncode == 0
    assert "sync.sh end" in r.stderr


def pitfalls(target: int) -> str:
    """Pitfalls note text just over the target size in bytes."""
    text, i = "---\ntitle: pitfalls\n---\n\nIntro.\n\n", 0
    while True:
        sec = f"## Section {i}\n" + "".join(
            f"- rule {i}.{j} {'r' * 80} ^r{i * 5 + j}\n" for j in range(5)
        )
        if len((text + sec).encode()) > target:
            return text
        text, i = text + sec, i + 1


def vault(tmp_path: Path, pitfalls_size: int) -> dict:
    """Create a vault with a project note and a pitfalls note of the given size."""
    v = tmp_path / "vault"
    (v / "projects").mkdir(parents=True)
    (v / "projects/proj.md").write_text(
        "".join(f"note line {i:03d} {'n' * 60}\n" for i in range(100))
    )  # 7.4 KB
    p = v / "resources/operational/ai-agents/pitfalls.md"
    p.parent.mkdir(parents=True)
    p.write_text(pitfalls(pitfalls_size))
    (tmp_path / "proj").mkdir()
    env_file = tmp_path / "brain.env"
    env_file.write_text(f"BRAIN_PATH={v}\n")
    return {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path / "home"),
        "BRAIN_ENV_FILE": str(env_file),
        "AI_DOTFILES": str(REPO),
    }


@pytest.mark.parametrize(
    "size, note_kept", [(1000, True), (6000, True), (7000, True), (8700, True), (12000, True)]
)
def test_brain_context_stays_within_budget_and_pitfalls_win(tmp_path, size, note_kept):
    """Brain context stays within budget and pitfalls win, up to their 7,000 B cap.

    Over the cap, pitfalls are cut to whole sections and the note keeps the room they leave.
    """
    env = vault(tmp_path, size)
    out = subprocess.run(
        ["bash", str(CONTEXT)],
        env=env,
        cwd=tmp_path / "proj",
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert len(out.encode()) <= BUDGET
    assert "--- AI-AGENTS PITFALLS (constraints) ---" in out and "--- END PITFALLS ---" in out
    assert ("note line 000" in out) == note_kept
    if size <= 7000:  # whole up to PITFALLS_MAX_BYTES
        assert "[truncated" not in out
        assert (
            Path(env["BRAIN_ENV_FILE"])
            .parent.joinpath("vault/resources/operational/ai-agents/pitfalls.md")
            .read_text(encoding="utf-8")
            .splitlines()[-1]
            in out
        )


def test_prewarm_injects_pitfalls_inline(tmp_path):
    """Prewarm injects pitfalls inline."""
    env = vault(tmp_path, 3000)
    dot = tmp_path / "dot"
    for rel in (
        "scripts/brain-context.sh",
        "scripts/brain-context-lib.sh",
        "scripts/fit-sections.py",
        ".cursor/hooks/lib-inject-rule.sh",
        "skills/brain-load/scripts/load.sh",
        "skills/brain-load/scripts/_brain_env.sh",
    ):
        (dot / rel).parent.mkdir(parents=True, exist_ok=True)
        (dot / rel).symlink_to(REPO / rel)
    env |= {"AI_DOTFILES": str(dot), "BRAIN_HOOKS_LOG_DIR": str(tmp_path / "logs")}
    subprocess.run(
        ["bash", str(PREWARM)],
        env=env,
        cwd=tmp_path / "proj",
        capture_output=True,
        text=True,
        check=True,
    )
    sidecar = (tmp_path / "logs/brain-hooks-last-context.md").read_text()
    assert "--- AI-AGENTS PITFALLS (constraints) ---" in sidecar
    assert "rule 0.0 " in sidecar
    assert "note line 000" in sidecar
    assert "Read that file" not in sidecar


def test_brain_context_names_the_project_memory_and_a_missing_note(tmp_path):
    """Brain context names the project memory and a missing note."""
    env = vault(tmp_path, 3000)
    (tmp_path / "vault/projects/proj.md").unlink()
    out = subprocess.run(
        ["bash", str(CONTEXT)],
        env=env,
        cwd=tmp_path / "proj",
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert (
        "Project memory: read .claude/memory/OBJECTIVES.md and .claude/memory/CONTEXT.md if "
        "present."
    ) in out
    assert any("PROJECT_NOTE_MISSING" in line for line in out.splitlines())
    assert "--- AI-AGENTS PITFALLS" in out and len(out.encode()) <= BUDGET
