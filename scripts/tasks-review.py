#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml==6.0.2"]
# ///
"""tasks-review.py: check the review items of the Local Brain and print a one-line summary.

  check [DIR]
      print FAIL <file>: <reason> per problem (exit 1), or OK <n> items (exit 0)
  summary --project SLUG [DIR]
      print one line (<= 300 bytes), or nothing when the project has
      no open item and no answer in the last 7 days

DIR defaults to $BRAIN_PATH/inbox/review. The vault is two levels above DIR.
An item is one note with YAML frontmatter. The script reads the frontmatter block only.
It prints names, counts and enum values. It never prints the body of an item.
`done` is the Obsidian checkbox: a ticked item is closed.
A ticked arbitrage still `ouvert` is an answer for the agent
(no `answer` means the first option, the recommended one).
"""

import argparse
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

TYPES = ("action", "arbitrage")
STATUSES = ("ouvert", "répondu", "fait", "écarté")
TOOLS = ("claude", "cursor", "vibe")
REQUIRED = ("type", "project", "tool", "status", "created")
FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
SLUG_LINK = re.compile(r"\A\[\[([^\[\]|#/\\]+)\]\]\Z")
ANSWER_DAYS = 7


def load_items(directory: Path) -> list[dict]:
    """One dict per `*.md` file: the frontmatter keys, plus `_file`, `_mtime`, `_error` on error."""
    items: list[dict] = []
    if not directory.is_dir():
        return items
    for path in sorted(directory.glob("*.md")):
        item: dict = {}
        try:
            match = FRONTMATTER.match(path.read_text(encoding="utf-8"))
            if not match:
                item["_error"] = "no frontmatter block"
            else:
                data = yaml.safe_load(match.group(1))
                if isinstance(data, dict):
                    item.update(data)
                else:
                    item["_error"] = "frontmatter is not a mapping"
        except UnicodeDecodeError:
            item["_error"] = "not UTF-8"
        except (yaml.YAMLError, ValueError):  # a bad date like 2026-13-45 raises ValueError
            item["_error"] = "frontmatter is not valid YAML"
        item["_file"] = path.name
        item["_mtime"] = datetime.fromtimestamp(path.stat().st_mtime).date()
        items.append(item)
    return items


def _text(value: object) -> str:
    """The stripped string, or an empty string when value is not a string."""
    return value.strip() if isinstance(value, str) else ""


def slug_of(item: dict) -> str | None:
    """The slug of `project: "[[slug]]"`, or None when the value is not that form."""
    match = SLUG_LINK.match(_text(item.get("project")))
    return match.group(1) if match else None


def _enum_problems(item: dict) -> list[str]:
    """Problems of the `type`, `status` and `tool` values."""
    out = []
    for key, allowed in (("type", TYPES), ("status", STATUSES), ("tool", TOOLS)):
        value = item.get(key)
        if value not in (None, "") and value not in allowed:
            out.append(f"{key} {value!r} not in {', '.join(allowed)}")
    return out


def _project_problems(item: dict, vault: Path) -> list[str]:
    """Problems of the `project` link."""
    project = item.get("project")
    if project in (None, ""):
        return []
    slug = slug_of(item)
    if isinstance(project, list):
        return ['project must be a quoted link: "[[slug]]"']
    if slug is None:
        return [f'project {project!r} must be "[[slug]]", not a path']
    if not (vault / "projects" / f"{slug}.md").is_file():
        return [f"no projects/{slug}.md"]
    return []


def _created_problems(item: dict) -> list[str]:
    """Problems of the `created` date."""
    created = item.get("created")
    if created in (None, ""):
        return []
    try:
        if not isinstance(created, date):
            date.fromisoformat(str(created))
    except ValueError:
        return [f"created {created!r} is not a date (YYYY-MM-DD)"]
    return []


def _type_problems(item: dict) -> list[str]:
    """Problems of the fields that depend on the item type or status."""
    out = []
    if item.get("type") == "action" and not _text(item.get("why_not_agent")):
        out.append("action needs why_not_agent")
    if item.get("type") == "arbitrage":
        options = item.get("options")
        if not isinstance(options, list) or len([o for o in options if o not in (None, "")]) < 2:
            out.append("arbitrage needs 2 options")
    if item.get("status") == "répondu" and not _text(item.get("answer")):
        out.append("répondu needs answer")
    if "done" in item and not isinstance(item["done"], bool):
        out.append(f"done {item['done']!r} must be true or false")
    return out


def problems(item: dict, vault: Path) -> list[str]:
    """The reasons why an item is invalid, in report order."""
    if "_error" in item:
        return [item["_error"]]
    out = [f"missing {key}" for key in REQUIRED if item.get(key) in (None, "")]
    return (
        out
        + _enum_problems(item)
        + _project_problems(item, vault)
        + _created_problems(item)
        + _type_problems(item)
    )


def is_open(item: dict) -> bool:
    """Open: `status: ouvert` and the `done` checkbox not ticked."""
    return item.get("status") == "ouvert" and item.get("done") is not True


def is_answer(item: dict) -> bool:
    """An answer for the agent: `répondu`, or a ticked arbitrage still `ouvert`.

    No `answer` on the ticked arbitrage means the first option, the recommended one.
    """
    if item.get("status") == "répondu":
        return True
    return (
        item.get("type") == "arbitrage"
        and item.get("status") == "ouvert"
        and item.get("done") is True
    )


def summary_line(items: list[dict], slug: str, today: date) -> str:
    """The one-line review summary of project slug, or an empty string."""
    mine = [i for i in items if "_error" not in i and slug_of(i) == slug]
    opened = [i for i in mine if is_open(i)]
    cutoff = today - timedelta(days=ANSWER_DAYS)
    answered = [i for i in mine if is_answer(i) and i["_mtime"] > cutoff]
    parts = []
    if opened:
        actions = sum(i.get("type") == "action" for i in opened)
        arbitrages = sum(i.get("type") == "arbitrage" for i in opened)
        kinds = []
        if actions:
            kinds.append(f"{actions} action{'s' if actions > 1 else ''}")
        if arbitrages:
            kinds.append(f"{arbitrages} arbitrage{'s' if arbitrages > 1 else ''}")
        kinds_text = (
            f" ({', '.join(kinds)})" if kinds else ""
        )  # an invalid type is counted, not itemised
        parts.append(f"{len(opened)} ouvert{'s' if len(opened) > 1 else ''}{kinds_text}")
    if answered:
        parts.append(f"{len(answered)} répondu{'s' if len(answered) > 1 else ''} < {ANSWER_DAYS} j")
    if not parts:
        return ""
    return f"[review] {slug}: {', '.join(parts)} → TASKS_REVIEW"


def default_dir() -> Path | None:
    """The review folder under $BRAIN_PATH, or None when it is not set."""
    brain = os.environ.get("BRAIN_PATH")
    return Path(brain) / "inbox" / "review" if brain else None


def main(argv: list[str] | None = None) -> int:
    """Run the `check` or `summary` command."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("check")
    check.add_argument("dir", nargs="?", type=Path)
    summary = sub.add_parser("summary")
    summary.add_argument("--project", required=True)
    summary.add_argument("dir", nargs="?", type=Path)
    args = parser.parse_args(argv)
    directory = args.dir or default_dir()
    if directory is None:
        print("BRAIN_PATH is not set and no DIR given", file=sys.stderr)
        return 2
    items = load_items(directory)
    if args.cmd == "check":
        vault = directory.resolve().parent.parent
        found = [(i["_file"], reason) for i in items for reason in problems(i, vault)]
        for name, reason in found:
            print(f"FAIL {name}: {reason}")
        if found:
            return 1
        print(f"OK {len(items)} items")
        return 0
    line = summary_line(items, args.project, date.today())
    if line:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
