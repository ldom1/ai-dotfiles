"""tasks-review.py: check review items at write time, print the one-line summary."""

import importlib.util
import os
from datetime import date, timedelta
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "tasks-review.py"
TODAY = date(2026, 11, 6)

spec = importlib.util.spec_from_file_location("tasks_review", SCRIPT)
assert spec is not None and spec.loader is not None
tr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tr)


@pytest.fixture(name="vault")
def fixture_vault(tmp_path):
    """A vault with a project note and an empty review folder."""
    (tmp_path / "projects").mkdir()
    (tmp_path / "projects" / "dombot.md").write_text("# dombot\n")
    (tmp_path / "inbox" / "review").mkdir(parents=True)
    return tmp_path


def item(vault, name, **props):
    """Write a review item with default properties, overridden by the given ones."""
    base = {
        "type": "action",
        "project": '"[[dombot]]"',
        "tool": "claude",
        "session": "s1",
        "status": "ouvert",
        "created": "2026-11-05",
        "why_not_agent": "needs the UI",
    }
    base.update(props)
    lines = [f"{k}: {v}" for k, v in base.items() if v is not None]
    path = vault / "inbox" / "review" / f"{name}.md"
    path.write_text("---\n" + "\n".join(lines) + "\n---\nbody\n")
    return path


def age(path, days):
    """Set the file mtime (the script reads the answer date from it) to `days` before TODAY."""
    ts = (TODAY - timedelta(days=days) - date(1970, 1, 1)).days * 86400 + 12 * 3600
    os.utime(path, (ts, ts))


def rdir(vault):
    """Path of the review folder of the vault, as a string."""
    return str(vault / "inbox" / "review")


def fails(vault):
    """Problems found in all review items of the vault."""
    return [p for i in tr.load_items(vault / "inbox" / "review") for p in tr.problems(i, vault)]


def test_valid_action_and_arbitrage_ok(vault, capsys):
    """Valid action and arbitrage ok."""
    item(vault, "a")
    item(vault, "b", type="arbitrage", why_not_agent=None, options="[A, B]")
    assert tr.main(["check", rdir(vault)]) == 0
    assert capsys.readouterr().out.strip() == "OK 2 items"


def test_action_without_reason_fails(vault, capsys):
    """Action without reason fails."""
    item(vault, "a", why_not_agent=None)
    assert tr.main(["check", rdir(vault)]) == 1
    assert "FAIL a.md: action needs why_not_agent" in capsys.readouterr().out


def test_obsidian_list_and_empty_property(vault, capsys):
    """Obsidian list and empty property."""
    item(vault, "a", type="arbitrage", why_not_agent=None, options="\n  - A\n  - B")
    assert fails(vault) == []
    item(vault, "b", why_not_agent="")
    item(vault, "c", why_not_agent=None)
    item(vault, "d", why_not_agent='"  "')
    assert tr.main(["check", rdir(vault)]) == 1
    out = capsys.readouterr().out
    assert "FAIL b.md: action needs why_not_agent" in out
    assert "FAIL c.md: action needs why_not_agent" in out
    assert "FAIL d.md: action needs why_not_agent" in out
    assert "a.md" not in out


def test_arbitrage_needs_two_options(vault):
    """Arbitrage needs two options."""
    item(vault, "a", type="arbitrage", why_not_agent=None, options="\n  - A")
    assert any("arbitrage needs 2 options" in p for p in fails(vault))


def test_answered_needs_answer(vault, capsys):
    """Answered needs answer."""
    item(vault, "a", status="répondu")
    assert tr.main(["check", rdir(vault)]) == 1
    assert "FAIL a.md: répondu needs answer" in capsys.readouterr().out
    (vault / "inbox" / "review" / "a.md").unlink()
    item(vault, "b", status="répondu", answer="go")
    assert fails(vault) == []


def test_bad_enum_and_path_link(vault):
    """Bad enum and path link."""
    item(vault, "a", status="done")
    msg = " ".join(fails(vault))
    for allowed in ("ouvert", "répondu", "fait", "écarté"):
        assert allowed in msg
    (vault / "inbox" / "review" / "a.md").unlink()
    item(vault, "b", project='"[[projects/dombot]]"')
    assert any("[[slug]]" in p for p in fails(vault))


def test_unknown_project_fails(vault, capsys):
    """Unknown project fails."""
    item(vault, "a", project='"[[dombt]]"')
    assert tr.main(["check", rdir(vault)]) == 1
    assert "FAIL a.md: no projects/dombt.md" in capsys.readouterr().out


def test_missing_dir_ok_zero(tmp_path, capsys):
    """Missing dir ok zero."""
    assert tr.main(["check", str(tmp_path / "nope")]) == 0
    assert capsys.readouterr().out.strip() == "OK 0 items"


def test_created_accepts_date_and_iso_string_rejects_other(vault):
    """Created accepts date and iso string rejects other."""
    item(vault, "a", created="2026-11-05")
    item(vault, "b", created='"2026-11-05"')
    assert fails(vault) == []
    item(vault, "c", created="yesterday")
    assert any("created" in p for p in fails(vault))


def test_no_frontmatter_fails(vault, capsys):
    """No frontmatter fails."""
    (vault / "inbox" / "review" / "x.md").write_text("no frontmatter\n")
    assert tr.main(["check", rdir(vault)]) == 1
    assert "FAIL x.md" in capsys.readouterr().out


def test_summary_line(vault):
    """Summary line."""
    item(vault, "g1")
    item(vault, "g2")
    item(vault, "a1", type="arbitrage", why_not_agent=None, options="[A, B]")
    age(
        item(
            vault,
            "a2",
            type="arbitrage",
            why_not_agent=None,
            options="[A, B]",
            status="répondu",
            answer="A",
        ),
        2,
    )
    line = tr.summary_line(tr.load_items(vault / "inbox" / "review"), "dombot", TODAY)
    assert (
        line
        == "[review] dombot: 3 ouverts (2 actions, 1 arbitrage), 1 répondu < 7 j → TASKS_REVIEW"
    )
    assert len(line.encode()) <= 300


def test_checked_action_is_closed(vault, capsys):
    """Checked action is closed."""
    item(vault, "a", done="true")
    item(vault, "b", done="false")
    assert tr.main(["check", rdir(vault)]) == 0
    line = tr.summary_line(tr.load_items(vault / "inbox" / "review"), "dombot", TODAY)
    assert line == "[review] dombot: 1 ouvert (1 action) → TASKS_REVIEW"


def test_checked_arbitrage_without_answer_is_an_answer_for_the_agent(vault, capsys):
    """Checked arbitrage without answer is an answer for the agent."""
    age(item(vault, "a", type="arbitrage", why_not_agent=None, options="[A, B]", done="true"), 1)
    assert tr.main(["check", rdir(vault)]) == 0
    line = tr.summary_line(tr.load_items(vault / "inbox" / "review"), "dombot", TODAY)
    assert line == "[review] dombot: 1 répondu < 7 j → TASKS_REVIEW"


def test_checked_arbitrage_the_agent_closed_is_not_counted(vault):
    """Checked arbitrage the agent closed is not counted."""
    item(
        vault,
        "a",
        type="arbitrage",
        why_not_agent=None,
        options="[A, B]",
        done="true",
        status="fait",
    )
    assert tr.summary_line(tr.load_items(vault / "inbox" / "review"), "dombot", TODAY) == ""


def test_done_must_be_a_checkbox(vault, capsys):
    """Done must be a checkbox."""
    item(vault, "a", done="maybe")
    assert tr.main(["check", rdir(vault)]) == 1
    assert "FAIL a.md: done 'maybe' must be true or false" in capsys.readouterr().out


def test_summary_empty_for_unknown_project(vault):
    """Summary empty for unknown project."""
    item(vault, "g1")
    assert tr.summary_line(tr.load_items(vault / "inbox" / "review"), "other", TODAY) == ""


def test_summary_cli_prints_nothing_for_missing_dir(tmp_path, capsys):
    """Summary cli prints nothing for missing dir."""
    assert tr.main(["summary", "--project", "dombot", str(tmp_path / "nope")]) == 0
    assert capsys.readouterr().out == ""


def test_answer_older_than_7_days_not_counted(vault):
    """Answer older than 7 days not counted."""
    age(item(vault, "a", status="répondu", answer="x"), 9)
    assert tr.summary_line(tr.load_items(vault / "inbox" / "review"), "dombot", TODAY) == ""


def test_impossible_date_fails_that_file_only(vault, capsys):
    """Impossible date fails that file only."""
    item(vault, "a", created="2026-13-45")
    item(vault, "b", why_not_agent=None)
    assert tr.main(["check", rdir(vault)]) == 1
    out = capsys.readouterr().out
    assert len([ln for ln in out.splitlines() if ln.startswith("FAIL a.md")]) == 1
    assert "FAIL b.md: action needs why_not_agent" in out


def test_unquoted_link_says_quote_it(vault):
    """Unquoted link says quote it."""
    item(vault, "a", project="[[dombot]]")
    msgs = fails(vault)
    assert msgs == ['project must be a quoted link: "[[slug]]"']


def test_non_utf8_file_fails_that_file_only(vault, capsys):
    """Non utf8 file fails that file only."""
    (vault / "inbox" / "review" / "bad.md").write_bytes(b"---\ntype: action\n---\n\xff\xfe\n")
    item(vault, "b", why_not_agent=None)
    assert tr.main(["check", rdir(vault)]) == 1
    out = capsys.readouterr().out
    assert "FAIL bad.md: not UTF-8" in out
    assert "FAIL b.md: action needs why_not_agent" in out


@pytest.mark.parametrize("argv", [["check"], ["summary", "--project", "dombot"]])
def test_no_dir_and_no_brain_path_exits_2(monkeypatch, capsys, argv):
    """No dir and no brain path exits 2."""
    monkeypatch.delenv("BRAIN_PATH", raising=False)
    assert tr.main(argv) == 2
    cap = capsys.readouterr()
    assert cap.out == ""
    assert "BRAIN_PATH is not set and no DIR given" in cap.err


def test_summary_invalid_type_counts_open_without_empty_parens(vault):
    """Summary invalid type counts open without empty parens."""
    item(vault, "bad", type="bogus")
    line = tr.summary_line(tr.load_items(vault / "inbox" / "review"), "dombot", TODAY)
    assert line == "[review] dombot: 1 ouvert → TASKS_REVIEW"


def test_summary_parens_count_only_valid_types(vault):
    """Summary parens count only valid types."""
    item(vault, "bad", type="bogus")
    item(vault, "g1")
    line = tr.summary_line(tr.load_items(vault / "inbox" / "review"), "dombot", TODAY)
    assert line == "[review] dombot: 2 ouverts (1 action) → TASKS_REVIEW"


def test_check_with_relative_dir_finds_the_vault(vault, monkeypatch, capsys):
    """Check with relative dir finds the vault."""
    item(vault, "a")
    monkeypatch.chdir(vault / "inbox" / "review")
    assert tr.main(["check", "."]) == 0
    assert capsys.readouterr().out == "OK 1 items\n"
