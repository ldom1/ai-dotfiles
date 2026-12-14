"""harness-metrics.py: session transcript -> one record; append replaces the line per session id."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "harness-metrics.py"
FIXTURE = Path(__file__).parent / "fixtures" / "harness-metrics" / "session.jsonl"
REPO, VAULT = "/home/u/ai-dotfiles", "/home/u/brain"

spec = importlib.util.spec_from_file_location("harness_metrics", SCRIPT)
assert spec is not None and spec.loader is not None
hm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hm)


# private helper under test
review_questions = hm._review_questions  # pylint: disable=protected-access


@pytest.fixture(autouse=True)
def roots(monkeypatch):
    """Point the repo and vault roots to fake paths for every test."""
    monkeypatch.setenv("AI_DOTFILES", REPO)
    monkeypatch.setenv("BRAIN_PATH", VAULT)


def use(name, n=0, **inp):
    """A transcript record of an assistant turn with one tool use."""
    return {
        "type": "assistant",
        "sessionId": "sid-1",
        "timestamp": "2026-10-20T10:00:00Z",
        "cwd": "/home/u/proj",
        "message": {
            "id": f"m{n}",
            "content": [{"type": "tool_use", "id": f"t{n}", "name": name, "input": inp}],
        },
    }


def refusal(text):
    """A transcript record of a tool result that is an error with the given text."""
    return {
        "type": "user",
        "message": {"content": [{"type": "tool_result", "is_error": True, "content": text}]},
    }


def transcript(tmp_path, *records, name="sid-1"):
    """Write records as a JSONL transcript in tmp_path and return its path."""
    path = tmp_path / f"{name}.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records))
    return path


def test_counts_from_real_fixture():
    """The parser counts skills, tools, agents, turns, cost and tokens of a real session."""
    rec = hm.parse_session(FIXTURE)
    assert rec["session_id"] == "16b04768-1bfb-4120-9057-8e6dc9c6dab7"
    assert (rec["project"], rec["tool"], rec["reason"]) == ("proj", "claude-code", None)
    assert sum(rec["skills"].values()) == 8 and rec["skills"]["git-promotion"] == 1
    assert rec["mcp"] == {"qmd": 2}
    assert rec["agents"] == {"general-purpose": 24, "reviewer": 7}
    assert rec["hook_refusals"] == {"merge-guard": 2}
    assert rec["permission_refusals"] == 2
    assert rec["user_turns"] == 58
    assert rec["tools"]["Bash"] == 155
    assert rec["duration_s"] == 94038 and rec["cost_usd"] == pytest.approx(39.1399, abs=1e-3)
    assert rec["tokens"]["claude-opus-5-5"] == 23078 + 170031
    assert rec["captured"] is True  # the session wrote an implementation log
    assert rec["rules_added"] == ["g17"]
    assert "resources/knowledge/patterns/git-patterns.md" in rec["harness_edits"]
    assert rec["metrics_status"] == "partial"  # the fixture ends with a truncated line
    assert set(rec) == {
        "session_id",
        "date",
        "project",
        "host",
        "tool",
        "duration_s",
        "user_turns",
        "cost_usd",
        "tokens",
        "skills",
        "mcp",
        "agents",
        "tools",
        "subagent_tools",
        "hook_refusals",
        "permission_refusals",
        "captured",
        "harness_edits",
        "rules_added",
        "reason",
        "metrics_status",
    }


def test_guard_names_never_store_text(tmp_path):
    """Refusals are stored by guard name only, never by their text."""
    pre = "PreToolUse:Bash hook error: "
    t = transcript(
        tmp_path,
        refusal(pre + "local-ci merge guard: run gh pr merge from /tmp/secret-client"),
        refusal(pre + 'Commit message format invalid: "fix secret thing"'),
        refusal(pre + 'Scope "x" is not in the locked list for project type "client-y"'),
        refusal(pre + "hardline-check rm-rf: wipe /tmp/secret-client."),
        refusal(pre + "some unknown hook said /tmp/secret-client"),
        refusal("Permission to use Bash with command S=/tmp/secret-client/run.sh"),
    )
    rec = hm.parse_session(t)
    assert rec["hook_refusals"] == {"merge-guard": 1, "commit-scope": 2, "hardline": 1, "other": 1}
    assert rec["permission_refusals"] == 1
    blob = json.dumps(rec)
    assert "/tmp/" not in blob and "secret" not in blob and "client" not in blob


def test_captured(tmp_path):
    """A session counts as captured when it runs `capture` or writes an implementation log."""
    assert hm.parse_session(transcript(tmp_path, use("Skill", skill="capture")))["captured"] is True
    log = f"{VAULT}/inbox/daily/implementation/p/2026-10-20-x.md"
    assert hm.parse_session(transcript(tmp_path, use("Write", file_path=log)))["captured"] is True
    other = transcript(
        tmp_path, use("Skill", skill="git-commit"), use("Edit", 1, file_path=f"{REPO}/README.md")
    )
    assert hm.parse_session(other)["captured"] is False


def typed(cmd):
    """A transcript record of a user-typed slash command."""
    # Shape of a user-typed slash command, copied from a real transcript (Claude Code 2.1.310).
    return {
        "type": "user",
        "message": {
            "role": "user",
            "content": (
                f"<command-message>{cmd}</command-message>\n<command-name>/{cmd}</command-name>"
            ),
        },
    }


def test_typed_slash_command_counts_as_skill(tmp_path):
    """A typed slash command counts as a skill when it is in the skill listing."""
    listing = {
        "type": "attachment",
        "attachment": {"type": "skill_listing", "names": ["capture", "brain-search"]},
    }
    rec = hm.parse_session(
        transcript(tmp_path, listing, typed("capture"), typed("brain-search"), typed("compact"))
    )
    assert rec["skills"] == {"capture": 1, "brain-search": 1}  # /compact is a built-in, not a skill
    assert rec["captured"] is True


def test_user_turns_skip_injected_messages(tmp_path):
    """Injected skill bodies and task notifications are not user turns."""
    # Shapes copied from real transcripts (Claude Code 2.1.310): a typed prompt, an injected skill
    # body, a background-task notification. Only the first is a user turn.
    prompt = {
        "type": "user",
        "origin": {"kind": "human"},
        "promptSource": "typed",
        "message": {"role": "user", "content": "cherche dans le brain"},
    }
    skill_body = {
        "type": "user",
        "isMeta": True,
        "message": {
            "role": "user",
            "content": [{"type": "text", "text": "Base directory for this skill: x"}],
        },
    }
    notification = {
        "type": "user",
        "origin": {"kind": "task-notification", "producer": "session-task"},
        "promptSource": "system",
        "message": {"role": "user", "content": "<task-notification>x"},
    }
    rec = hm.parse_session(transcript(tmp_path, prompt, skill_body, notification, typed("capture")))
    assert rec["user_turns"] == 2  # the prompt and the typed /capture


def test_rules_added(tmp_path):
    """A new `^id` in a pitfalls.md edit counts as an added rule, and a Write does not."""
    pit = f"{VAULT}/resources/operational/ai-agents/pitfalls.md"
    t = transcript(
        tmp_path, use("Edit", file_path=pit, old_string="- a ^v1", new_string="- a ^v1\n- b ^v13")
    )
    rec = hm.parse_session(t)
    assert rec["rules_added"] == ["v13"]
    assert rec["harness_edits"] == ["resources/operational/ai-agents/pitfalls.md"]
    t = transcript(tmp_path, use("Write", file_path=pit, content="- a ^v1 ^v99"), name="sid-2")
    rec = hm.parse_session(t)
    assert rec["rules_added"] == [] and rec["harness_edits"] == [
        "resources/operational/ai-agents/pitfalls.md"
    ]


def test_rules_added_counts_definitions_only(tmp_path):
    """Only rule definitions count as added, not references or retired-id lines."""
    pit = f"{VAULT}/resources/operational/ai-agents/pitfalls.md"
    new = "- a ^v1\n- see [[pitfalls#^v5]]\n- ^v7→^v2"
    t = transcript(tmp_path, use("Edit", file_path=pit, old_string="- a ^v1", new_string=new))
    assert hm.parse_session(t)["rules_added"] == []
    t = transcript(
        tmp_path,
        use("Edit", file_path=pit, old_string="- a ^v1", new_string=new + "\n- New rule. ^v13"),
        name="sid-2",
    )
    assert hm.parse_session(t)["rules_added"] == ["v13"]


def test_harness_edits_paths_relative(tmp_path):
    """Harness edits are listed as paths relative to the repo or the vault."""
    t = transcript(
        tmp_path,
        use("Edit", 0, file_path=f"{REPO}/skills/capture/SKILL.md", old_string="", new_string=""),
        use(
            "Edit",
            1,
            file_path=f"{VAULT}/resources/knowledge/patterns/git-patterns.md",
            old_string="",
            new_string="",
        ),
        use("Edit", 2, file_path=f"{VAULT}/projects/p.md", old_string="", new_string=""),
        use("Edit", 3, file_path="/home/u/other/file.py", old_string="", new_string=""),
        use("Read", 4, file_path=f"{REPO}/README.md"),
    )
    assert hm.parse_session(t)["harness_edits"] == [
        "resources/knowledge/patterns/git-patterns.md",
        "skills/capture/SKILL.md",
    ]


def test_subagent_tools_folded(tmp_path):
    """Tool uses from subagent transcripts count apart from the main tools."""
    main = transcript(tmp_path, use("Read"))
    sub = tmp_path / "sid-1" / "subagents"
    sub.mkdir(parents=True)
    (sub / "a.jsonl").write_text(
        "".join(
            json.dumps(r) + "\n"
            for r in (
                use("Read", 1),
                use("Read", 2),
                use("Edit", 3, file_path=f"{REPO}/skills/x/SKILL.md"),
            )
        )
    )
    rec = hm.parse_session(main)
    assert rec["subagent_tools"] == {"Read": 2, "Edit": 1}
    assert rec["tools"] == {"Read": 1}
    assert rec["harness_edits"] == ["skills/x/SKILL.md"]


def test_streamed_block_counted_once(tmp_path):
    """A streamed block that appears twice counts once."""
    dup = use("Skill", skill="git-commit")
    assert hm.parse_session(transcript(tmp_path, dup, dup))["skills"] == {"git-commit": 1}


def test_failed_transcript(tmp_path):
    """A missing transcript gives a record with status `failed`."""
    rec = hm.parse_session(tmp_path / "ghost-id.jsonl")
    assert rec["session_id"] == "ghost-id" and rec["metrics_status"] == "failed"


def test_empty_last_line_is_partial(tmp_path):
    """An empty last line marks the record as partial."""
    path = transcript(tmp_path, use("Skill", skill="x"))
    path.write_text(path.read_text() + "\n")
    rec = hm.parse_session(path)
    assert rec["metrics_status"] == "partial" and rec["skills"] == {"x": 1}


def rec_with(**kw):
    """A minimal session record with the given fields overridden."""
    return {"session_id": "sid-1", "date": "2026-10-20T10:00:00Z", "skills": {}, **kw}


def test_append_replaces_same_id(tmp_path):
    """Appending a record replaces the line with the same session id."""
    hm.append_record(rec_with(skills={"a": 1}), tmp_path, "h")
    hm.append_record({**rec_with(), "session_id": "other"}, tmp_path, "h")
    path = hm.append_record(rec_with(skills={"b": 2}), tmp_path, "h")
    assert path == tmp_path / "meta" / "harness-sessions" / "2026-10-h.jsonl"
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert [r["session_id"] for r in rows] == ["sid-1", "other"]
    assert rows[0]["skills"] == {"b": 2}


def test_append_atomic(tmp_path, monkeypatch):
    """A failed replace keeps the old file and leaves no temp file."""
    path = hm.append_record(rec_with(skills={"a": 1}), tmp_path, "h")
    before = path.read_text()

    def boom(*a):
        raise OSError("disk")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        hm.append_record(rec_with(skills={"b": 2}), tmp_path, "h")
    assert path.read_text() == before
    assert [p.name for p in path.parent.iterdir()] == [path.name]


def test_append_closes_temp_before_replace(tmp_path, monkeypatch):
    """The temp file is closed before the replace."""
    real_ntf, real_replace, handles, states = tempfile.NamedTemporaryFile, os.replace, [], []

    def spy_ntf(*a, **k):
        handles.append(real_ntf(*a, **k))  # pylint: disable=consider-using-with  # the spy returns the open handle
        return handles[-1]

    def spy_replace(src, dst):
        states.append(handles[-1].closed)  # NTFS (drvfs) cannot rename an open file
        real_replace(src, dst)

    monkeypatch.setattr(hm.tempfile, "NamedTemporaryFile", spy_ntf)
    monkeypatch.setattr(os, "replace", spy_replace)
    hm.append_record(rec_with(), tmp_path, "h")
    assert states == [True]


def test_append_write_failure_leaves_no_temp(tmp_path, monkeypatch):
    """A failed write keeps the old file and leaves no temp file."""
    path = hm.append_record(rec_with(skills={"a": 1}), tmp_path, "h")
    before = path.read_text()

    real_ntf = tempfile.NamedTemporaryFile

    class Boom:
        """A stand-in for NamedTemporaryFile whose write fails."""

        def __init__(self, *a, **k):
            self.real = real_ntf(*a, **k)  # pylint: disable=consider-using-with  # closed in __exit__
            self.name = self.real.name

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.real.close()

        def write(self, _):
            """Fail as a full disk would."""
            raise OSError("disk full")

    monkeypatch.setattr(hm.tempfile, "NamedTemporaryFile", Boom)
    with pytest.raises(OSError):
        hm.append_record(rec_with(skills={"b": 2}), tmp_path, "h")
    assert path.read_text() == before
    assert [p.name for p in path.parent.iterdir()] == [path.name]


def test_compact_one_line():
    """The compact form of a record is one line that starts with the session id."""
    line = hm.compact(hm.parse_session(FIXTURE))
    assert "\n" not in line and line.startswith("16b04768")


def run(*args, env=None):
    """Run harness-metrics.py in isolated mode and return the process."""
    return subprocess.run(
        ["python3", "-I", str(SCRIPT), *args],
        capture_output=True,
        text=True,
        env={**os.environ, **(env or {})},
        check=False,
    )


def test_cli_session_by_id_and_append(tmp_path):
    """The CLI finds a session by id, and `append` writes the record to the vault."""
    proj = tmp_path / "projects" / "p"
    proj.mkdir(parents=True)
    (proj / "sid-1.jsonl").write_text(FIXTURE.read_text())
    env = {"CLAUDE_PROJECTS_DIR": str(tmp_path / "projects")}
    out = run("session", "--id", "sid-1", "--compact", env=env)
    assert out.returncode == 0 and out.stdout.startswith("16b04768") and out.stdout.count("\n") == 1
    assert run("session", "--id", "nope", env=env).returncode == 2
    vault = tmp_path / "vault"
    done = run(
        "append",
        str(proj / "sid-1.jsonl"),
        "--vault",
        str(vault),
        "--host",
        "h",
        "--reason",
        "clear",
    )
    assert done.returncode == 0 and done.stdout == ""
    row = json.loads((vault / "meta/harness-sessions/2026-10-h.jsonl").read_text())
    assert row["reason"] == "clear" and row["host"] == "h"


# --- history ---


def at(day, *records):
    """Set the timestamp of each record to the given day."""
    return [{**r, "timestamp": f"{day}T10:00:00Z"} for r in records]


def git(vault, *args, day="2026-10-21"):
    """Run git in the vault with a fixed identity and commit date."""
    env = {
        **os.environ,
        "GIT_AUTHOR_DATE": f"{day}T10:00:00",
        "GIT_COMMITTER_DATE": f"{day}T10:00:00",
    }
    subprocess.run(
        ["git", "-C", str(vault), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
        env=env,
    )


def commit_pitfalls(vault, text, day="2026-10-21"):
    """Commit a pitfalls.md with the given text in the vault."""
    f = vault / "resources/operational/ai-agents/pitfalls.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text)
    git(vault, "add", "-A", day=day)
    git(vault, "commit", "-m", "x", day=day)


@pytest.fixture(name="world")
def fixture_world(tmp_path, monkeypatch):
    """Two main transcripts (one captures), one subagent transcript, a skill log, a git vault."""
    proj = tmp_path / "projects" / "p"
    (proj / "a" / "subagents").mkdir(parents=True)
    transcript(
        proj,
        *at("2026-10-20", use("Skill", skill="capture"), use("Agent", 1, subagent_type="reviewer")),
        name="a",
    )
    transcript(
        proj,
        *at(
            "2026-10-22",
            use("Skill", skill="git-commit"),
            refusal("PreToolUse:Bash hook error: local-ci merge guard: x"),
        ),
        name="b",
    )
    (proj / "a" / "subagents" / "agent-1.jsonl").write_text(json.dumps(use("Read", 2)) + "\n")
    log = tmp_path / "skill-usage.log"
    log.write_text(
        "2026-09-30T09:00:00+01:00 old-skill\n2026-10-21T09:00:00+01:00 capture claude:Skill\n"
        + "2026-10-21T10:00:00+01:00 brain-load claude:sessionEnd\n" * 10
    )
    vault = tmp_path / "vault"
    vault.mkdir()
    git(vault, "init", "-q")
    monkeypatch.setattr(hm, "REPO_DIR", tmp_path / "repo")
    (tmp_path / "repo" / ".claude").mkdir(parents=True)
    return tmp_path / "projects", log, vault


def test_capture_rate_same_population(world):
    """The capture rate uses the same sessions as the other counts."""
    projects, log, vault = world
    h = hm.history(projects, log, vault)
    assert h["sessions"]["count"]["value"] == 2  # subagent transcript is not a session
    assert (
        h["capture_rate"]["value"] == 0.5 and h["capture_rate"]["label"] == "incomplet"
    )  # Bash-written logs unseen
    assert h["skills"]["total"]["label"] == "mesuré"
    assert (
        h["skill_log"]["by_source"]["value"]["claude:sessionEnd"] == 10
    )  # the log never feeds the rate
    assert h["skills"]["by_name"]["value"] == {"capture": 1, "git-commit": 1}
    assert h["agents"]["by_name"]["value"] == {"reviewer": 1}
    assert h["hook_refusals"]["by_guard"]["value"] == {"merge-guard": 1}


def test_window_reported(world):
    """The history reports the window of the sessions and the range of the skill log."""
    projects, log, vault = world
    h = hm.history(projects, log, vault)
    assert h["window"] == {"from": "2026-10-20", "to": "2026-10-22"}
    assert h["skill_log"]["range"] == {
        "from": "2026-09-30",
        "to": "2026-10-21",
    }  # its own full range
    assert h["skill_log"]["total"]["value"] == 12 and h["skill_log"]["in_window"]["value"] == 11
    assert h["skill_log"]["by_month"]["value"] == {"2026-09": 1, "2026-10": 11}


def test_rules_from_git(world):
    """Added and removed rules come from the vault git history."""
    projects, log, vault = world
    commit_pitfalls(vault, "- rule one ^v1\n")
    commit_pitfalls(vault, "- rule two ^v2\n")
    h = hm.history(projects, log, vault)
    assert (h["rules"]["added"]["value"], h["rules"]["removed"]["value"]) == (2, 1)
    assert (
        h["rules"]["added"]["label"] == "mesuré"
        and "definitions only" in h["rules"]["added"]["source"]
    )
    assert h["rules"]["added_in_window"]["value"] == 2
    commit_pitfalls(vault, "- rule two ^v2\n- three ^v3\n", day="2026-12-01")  # outside the window
    h = hm.history(projects, log, vault)
    assert h["rules"]["added"]["value"] == 3 and h["rules"]["added_in_window"]["value"] == 2


def test_rules_without_git_is_incomplete(world, tmp_path):
    """Rule counts are labeled incomplete when the vault has no git history."""
    projects, log, _ = world
    h = hm.history(projects, log, tmp_path / "nogit")
    assert h["rules"]["added"]["label"] == "incomplet"


def test_sensors_promoted_needs_shipped_status_and_an_existing_file(world, tmp_path):
    """A sensor draft counts as promoted only when it is shipped and its file exists."""
    projects, log, vault = world
    (vault / "inbox/sensors").mkdir(parents=True)
    hook = tmp_path / "hooks/x.sh"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\n")
    drafts = {
        "shipped_file": f"**Installs at:** `{hook}`\n**Status:** shipped (v1)\n",
        "extends_file": f"**Installs at:** `{hook}`\n**Status:** draft\n",
        "no_status_file": f"**Installs at:** `{hook}`\n",
        "shipped_missing": f"**Installs at:** `{tmp_path}/hooks/missing.sh`\n**Status:** shipped\n",
    }
    for name, body in drafts.items():
        (vault / f"inbox/sensors/{name}.md").write_text(f"# d\n**Kind:** hook\n{body}")
    (tmp_path / "repo/.claude/settings.json.tpl").write_text(
        '{"hooks": [{\n  "command": "x",\n  "type": "command"\n}]}'
    )
    s = hm.history(projects, log, vault)["sensors"]
    assert (s["drafts"]["value"], s["promoted"]["value"], s["hook_commands"]["value"]) == (4, 1, 1)
    assert (
        s["promoted"]["source"]
        == "inbox/sensors/* with **Status:** shipped and an existing **Installs at:** file"
    )
    assert "installed" not in s


def _promoted(world, tmp_path, monkeypatch, cwd, targets):
    """`promoted` for one draft per target.

    REPO_DIR (tmp/repo) holds a file and a dir; HOME (tmp/home) holds a file.
    """
    projects, log, vault = world
    (vault / "inbox/sensors").mkdir(parents=True)
    repo, home = tmp_path / "repo", tmp_path / "home"
    (repo / ".claude/hooks").mkdir()
    (repo / ".claude/hooks/rel.py").write_text("x\n")
    (home / "bin").mkdir(parents=True)
    (home / "bin/tilde.sh").write_text("x\n")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(cwd or vault)
    for i, t in enumerate(targets):
        (vault / f"inbox/sensors/d{i}.md").write_text(
            f"# d\n**Installs at:** `{t}`\n**Status:** shipped\n"
        )
    return hm.history(projects, log, vault)["sensors"]["promoted"]["value"]


def test_sensors_promoted_resolves_relative_path_against_repo_not_cwd(world, tmp_path, monkeypatch):
    """A relative `Installs at` path is resolved against the repo, not the cwd."""
    assert (
        _promoted(world, tmp_path, monkeypatch, None, [".claude/hooks/rel.py"]) == 1
    )  # cwd is the vault


def test_sensors_promoted_expands_home(world, tmp_path, monkeypatch):
    """An `Installs at` path starting with `~` is expanded against HOME."""
    assert (
        _promoted(world, tmp_path, monkeypatch, None, ["~/bin/tilde.sh", "~/bin/missing.sh"]) == 1
    )


def test_sensors_promoted_needs_a_file_not_a_directory(world, tmp_path, monkeypatch):
    """A directory or a missing path does not count as an installed sensor."""
    targets = [
        f"{tmp_path}/repo/.claude/hooks/",
        ".claude/hooks",
        "~/bin",
        "n/a",
        ".claude/hooks/gone.py",
    ]
    assert _promoted(world, tmp_path, monkeypatch, tmp_path / "repo", targets) == 0


def test_session_logs_and_harness_sessions(world):
    """The history counts session logs, pitfall hits by rule and harness session rows."""
    projects, log, vault = world
    d = vault / "inbox/daily/implementation/proj"
    d.mkdir(parents=True)
    (d / "2026-10-21-a.md").write_text(
        "## x\n**Pitfall hit:** [[pitfalls#^v5]]\n"
        "**Pitfall hit:** [[pitfalls#^v5]] [[pitfalls#^c1]]\n"
    )
    (d / "2026-08-01-old.md").write_text("**Pitfall hit:** [[pitfalls#^v9]]\n")
    (vault / "meta/harness-sessions").mkdir(parents=True)
    (vault / "meta/harness-sessions/2026-10-h.jsonl").write_text('{"a": 1}\n{"a": 2}\n')
    h = hm.history(projects, log, vault)
    assert (
        h["session_logs"]["files"]["value"] == 1 and h["session_logs"]["pitfall_hits"]["value"] == 2
    )
    assert h["session_logs"]["hits_by_rule"]["value"] == {"v5": 2, "c1": 1}
    assert h["harness_sessions"]["value"] == 2


def test_empty_world_does_not_crash(tmp_path, monkeypatch):
    """The history of an empty world has zero sessions and no capture rate."""
    monkeypatch.setattr(hm, "REPO_DIR", tmp_path)
    h = hm.history(tmp_path / "none", tmp_path / "none.log", tmp_path / "vault")
    assert h["sessions"]["count"]["value"] == 0 and h["capture_rate"]["value"] is None


def test_cli_history_prints_json(world):
    """The `history` command prints JSON with all top-level keys in order."""
    projects, log, vault = world
    out = run(
        "history",
        "--vault",
        str(vault),
        "--projects",
        str(projects),
        "--skill-log",
        str(log),
        "--check-log",
        str(log.parent / "none.log"),
    )
    assert out.returncode == 0
    assert list(json.loads(out.stdout)) == [
        "window",
        "sessions",
        "capture_rate",
        "skills",
        "mcp",
        "agents",
        "hook_refusals",
        "skill_log",
        "session_logs",
        "rules",
        "sensors",
        "harness_sessions",
        "review_questions",
    ]


def _check_log(path, rows):
    """Write a check log from rows (day, seconds into the day, session, kind, ask).

    One TSV line per transition, epochs in UTC.
    """

    def epoch(day, sec):
        return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp()) + sec

    path.write_text(
        "".join(f"{epoch(d, t)}\t{sid}\t{kind}\t{ask}\n" for d, t, sid, kind, ask in rows)
    )
    return path


ANY_WINDOW = {"from": None, "to": None}


def test_review_questions_from_check_log(tmp_path):
    """Review question counts and the median response time come from the check log."""
    log = _check_log(
        tmp_path / "check.log",
        [
            ("2026-10-20", 100, "s1", "enter", "tool"),
            ("2026-10-20", 160, "s1", "leave", "tool"),
            ("2026-10-20", 500, "s2", "enter", "prose"),
            ("2026-10-20", 620, "s2", "leave", "prose"),
            ("2026-10-21", 100, "s1", "enter", "permission"),
            ("2026-10-21", 700, "s1", "leave", "permission"),
            ("2026-10-21", 900, "s3", "enter", "prose"),
        ],
    )
    rq = review_questions(log, ANY_WINDOW)
    assert {k: v["value"] for k, v in rq.items()} == {
        "count": 4,
        "active_days": 2,
        "per_active_day": 2.0,
        "median_response_s": 120,
        "unanswered": 1,
    }
    assert all(v["label"] == "mesuré" and v["source"] == "aif-check.log" for v in rq.values())


def test_unanswered_question_counts_but_not_in_median(tmp_path):
    """An unanswered question counts but is left out of the median."""
    log = _check_log(
        tmp_path / "check.log",
        [
            ("2026-10-20", 100, "s1", "enter", "tool"),
            ("2026-10-20", 130, "s1", "leave", "tool"),
            ("2026-10-20", 200, "s2", "enter", "prose"),
        ],
    )
    rq = {k: v["value"] for k, v in review_questions(log, ANY_WINDOW).items()}
    assert rq["count"] == 2 and rq["unanswered"] == 1 and rq["median_response_s"] == 30


def test_leave_pairs_with_its_own_session(tmp_path):
    """A leave event pairs with the enter event of the same session."""
    log = _check_log(
        tmp_path / "check.log",
        [
            ("2026-10-20", 100, "s1", "enter", "tool"),
            ("2026-10-20", 110, "s2", "enter", "tool"),
            ("2026-10-20", 150, "s2", "leave", "tool"),
            ("2026-10-20", 400, "s1", "leave", "tool"),
        ],
    )
    rq = {k: v["value"] for k, v in review_questions(log, ANY_WINDOW).items()}
    assert rq["median_response_s"] == 170 and rq["unanswered"] == 0  # median of 300 and 40


def test_review_questions_window_filters_on_enter_day(tmp_path):
    """The window filters review questions by the day they were asked."""
    log = _check_log(
        tmp_path / "check.log",
        [
            ("2026-10-19", 100, "s1", "enter", "tool"),
            ("2026-10-19", 160, "s1", "leave", "tool"),
            ("2026-10-21", 100, "s1", "enter", "tool"),
            ("2026-10-21", 400, "s1", "leave", "tool"),
        ],
    )
    rq = {
        k: v["value"]
        for k, v in review_questions(log, {"from": "2026-10-20", "to": "2026-10-22"}).items()
    }
    assert rq["count"] == 1 and rq["median_response_s"] == 300


def test_missing_check_log_is_absent_not_zero(tmp_path):
    """A missing check log gives absent values, not zero."""
    rq = review_questions(tmp_path / "none.log", ANY_WINDOW)
    assert set(rq) == {"count", "active_days", "per_active_day", "median_response_s", "unanswered"}
    assert all(v["label"] == "absent" and v["value"] is None for v in rq.values())


def test_empty_check_log_has_no_median(tmp_path):
    """An empty check log has a zero count and no median."""
    (tmp_path / "check.log").write_text("")
    rq = {k: v["value"] for k, v in review_questions(tmp_path / "check.log", ANY_WINDOW).items()}
    assert rq["count"] == 0 and rq["per_active_day"] is None and rq["median_response_s"] is None


def test_garbled_check_log_lines_are_skipped(tmp_path):
    """Garbled check log lines are skipped."""
    log = tmp_path / "check.log"
    log.write_text("garbage\nx\ty\tenter\ttool\n\n")
    assert review_questions(log, ANY_WINDOW)["count"]["value"] == 0


def test_history_reports_review_questions(world, tmp_path):
    """The history includes the review question figures."""
    projects, log, vault = world
    check = _check_log(
        tmp_path / "check.log",
        [("2026-10-21", 100, "s1", "enter", "tool"), ("2026-10-21", 160, "s1", "leave", "tool")],
    )
    h = hm.history(projects, log, vault, check)
    assert h["review_questions"]["count"]["value"] == 1
    assert h["review_questions"]["median_response_s"]["value"] == 60


def test_cli_history_check_log_option(world, tmp_path):
    """The `--check-log` option feeds the review question figures."""
    projects, log, vault = world
    check = _check_log(tmp_path / "check.log", [("2026-10-21", 100, "s1", "enter", "tool")])
    out = run(
        "history",
        "--vault",
        str(vault),
        "--projects",
        str(projects),
        "--skill-log",
        str(log),
        "--check-log",
        str(check),
    )
    assert json.loads(out.stdout)["review_questions"]["unanswered"]["value"] == 1


def test_rule_references_do_not_count(world):
    """Rule references and retired-id lines do not count as added or removed rules."""
    projects, log, vault = world
    commit_pitfalls(
        vault, "- rule one ^v1\n- see [[pitfalls#^v5]]\n## Retired ids\n^v2→^v1 ^v8→^v5\n"
    )
    commit_pitfalls(
        vault,
        "- rule one ^v1\n- see [[pitfalls#^v7]] and ^v9 too.\n## Retired ids\n^v2→^v1 ^v3→^v7\n",
    )
    h = hm.history(projects, log, vault)
    assert (h["rules"]["added"]["value"], h["rules"]["removed"]["value"]) == (1, 0)


def test_retiring_a_rule_counts_as_removed(world):
    """Moving a rule to the retired section counts it as removed."""
    projects, log, vault = world
    commit_pitfalls(vault, "- one ^v1\n- two ^v2\n## Retired ids\n")
    commit_pitfalls(vault, "- one ^v1\n## Retired ids\n^v2→^v1\n")
    h = hm.history(projects, log, vault)
    assert (h["rules"]["added"]["value"], h["rules"]["removed"]["value"]) == (2, 1)


def test_unreadable_transcript_degrades_labels(world):
    """An unreadable transcript downgrades the affected figures to incomplete."""
    projects, log, vault = world
    (projects / "p" / "empty.jsonl").write_text("")
    h = hm.history(projects, log, vault)
    assert h["sessions"]["unreadable"]["value"] == 1 and h["sessions"]["count"]["value"] == 2
    for leaf in (
        h["sessions"]["count"],
        h["skills"]["total"],
        h["mcp"]["total"],
        h["agents"]["by_name"],
        h["hook_refusals"]["by_guard"],
        h["capture_rate"],
    ):
        assert leaf["label"] == "incomplet"


def test_partial_transcript_degrades_labels(world):
    """A partial transcript downgrades the affected figures to incomplete."""
    projects, log, vault = world
    with open(projects / "p" / "b.jsonl", "a", encoding="utf-8") as f:
        f.write('{"type": "assis')
    h = hm.history(projects, log, vault)
    assert h["sessions"]["partial"]["value"] == 1 and h["sessions"]["unreadable"]["value"] == 0
    assert h["skills"]["total"]["label"] == h["sessions"]["count"]["label"] == "incomplet"


def test_missing_skill_log_is_incomplete(world, tmp_path):
    """A missing skill log is labeled incomplete with a zero total."""
    projects, _, vault = world
    h = hm.history(projects, tmp_path / "absent.log", vault)
    assert h["skill_log"]["total"]["label"] == "incomplet" and h["skill_log"]["total"]["value"] == 0


def test_arrow_in_definition_prose_counts(world):
    """An arrow in the prose of a rule does not stop it from counting as a definition."""
    projects, log, vault = world
    commit_pitfalls(vault, "- Link `a` → `b`. ^g9\n## Retired ids\n^v2→^v1 ^g4→^g2\n")
    h = hm.history(projects, log, vault)
    assert (h["rules"]["added"]["value"], h["rules"]["removed"]["value"]) == (1, 0)


def days_ago(n):
    """The UTC date of the day that was `n` days ago."""
    return (datetime.now(timezone.utc) - timedelta(days=n)).strftime("%Y-%m-%d")


def write_log(vault, n, *rows, slug="proj"):
    """Write an implementation log with the given harness change rows, dated `n` days ago."""
    d = vault / "inbox/daily/implementation" / slug
    d.mkdir(parents=True, exist_ok=True)
    body = (
        "**Goal:** g\n**Changes:**\n- not a harness row\n**Harness changes:** <optional>\n"
        + "".join(f"- {r}\n" for r in rows)
    )
    (d / f"{days_ago(n)}-topic.md").write_text(body + "**Metrics:** x\n")


def test_pending_changes_age_and_verdict(tmp_path):
    """Pending changes list only old rows without a verdict."""
    row = "skill capture · add step · expected: fewer misses · check: skills.capture"
    write_log(tmp_path, 10, row)
    write_log(tmp_path, 10, f"{row} · verdict: helped (3 vs 5, {days_ago(1)})", slug="other")
    write_log(tmp_path, 2, row, slug="recent")
    got = hm.pending_changes(tmp_path)
    assert [
        (g["date"], g["line"], g["component"], g["change"], g["expected"], g["check"]) for g in got
    ] == [(days_ago(10), 5, "skill capture", "add step", "fewer misses", "skills.capture")]
    assert got[0]["log"].endswith(f"proj/{days_ago(10)}-topic.md")


def test_pending_changes_bad_row_flagged(tmp_path):
    """A malformed row is flagged whatever its age."""
    write_log(tmp_path, 10, "skill capture · add step · check: skills.capture", "just text")
    write_log(tmp_path, 1, "bad young row", slug="recent")  # malformed rows ignore the age filter
    got = hm.pending_changes(tmp_path)
    assert [(g["line"], g.get("malformed")) for g in got] == [(5, True), (6, True), (5, True)]
    assert all(set(g) == {"log", "line", "malformed"} for g in got)


def test_pending_changes_dot_in_text_and_blank_line(tmp_path):
    """A dot in a row and a blank line do not break the row parser."""
    d = tmp_path / "inbox/daily/implementation/proj"
    d.mkdir(parents=True)
    (d / f"{days_ago(10)}-topic.md").write_text(
        "**Harness changes:**\n- hook a · fix x · y · expected: e · f · check: c\n\n"
        "- hook b · tweak · expected: e · check: c · verdict: helped (1 vs 2, 2026-01-01)\n"
        "**Metrics:** x\n- not a row\n"
    )
    got = hm.pending_changes(tmp_path)
    assert len(got) == 1 and got[0]["change"] == "fix x · y" and got[0]["expected"] == "e · f"
    assert got[0]["check"] == "c" and got[0]["line"] == 2


def test_cli_changes_prints_json(tmp_path):
    """The `changes` command prints the pending changes as JSON."""
    write_log(tmp_path, 10, "hook x · tweak · expected: e · check: c")
    out = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "changes", "--vault", str(tmp_path), "--days", "7"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert json.loads(out)[0]["component"] == "hook x"
