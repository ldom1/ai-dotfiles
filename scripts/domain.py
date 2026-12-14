#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["ruamel.yaml==0.19.1", "loguru==0.7.3", "pydantic-settings==2.7.1"]
# ///
"""domain.py: keep the map of each vault domain consistent with its `index.md`.

The index is `resources/knowledge/<domain>/index.md`. Commands:

  map [DOMAIN] [--vault VAULT]
      write `resources/knowledge/<domain>/map.md` from the `map:` header of the index
  check [DOMAIN] [--vault VAULT]
      print FAIL <file>: <reason> per problem (exit 1), or OK <domain>: <n> topics (exit 0)

VAULT defaults to $BRAIN_PATH.
Without DOMAIN, the command runs on every domain whose index has a `map:` header.

The header holds one entry per topic: `topic`, `question` and `notes`
(file names, without `[[ ]]`).
`map` writes one line per topic to `map.md`, the small file the SessionStart hook
`domain-map.sh` injects.
`check` fails on a note that has no file in the vault (`archive/` excluded)
and on a `map.md` that differs from the header.
The rest of the phase 2 (stale, setup) waits for the measurement gate
of the spec 2026-11-24-harness-domaine-design.
"""

import argparse
import re
import sys
from pathlib import Path

from loguru import logger
from pydantic_settings import BaseSettings
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

KNOWLEDGE = Path("resources/knowledge")
FRONTMATTER = re.compile(r"\A---\n(.*?\n)---\n", re.DOTALL)
SKIPPED_DIRS = {".git", ".obsidian", ".trash", "archive"}


class Settings(BaseSettings):
    """Settings read from the environment."""

    brain_path: Path | None = None


def index_path(vault: Path, name: str) -> Path:
    """Path of the index note of a domain."""
    return vault / KNOWLEDGE / name / "index.md"


def map_path(vault: Path, name: str) -> Path:
    """Path of the generated map note of a domain."""
    return vault / KNOWLEDGE / name / "map.md"


def topics(text: str) -> list | None:
    """The `map:` value of the index header, or None when there is no header or no `map:` key."""
    match = FRONTMATTER.match(text)
    if not match:
        return None
    try:
        data = YAML(typ="safe").load(match.group(1))
    except YAMLError:
        return None
    return data.get("map") if isinstance(data, dict) else None


def valid(entry: object) -> bool:
    """An entry has a non-empty topic and question, and a non-empty list of note names."""
    if not isinstance(entry, dict):
        return False
    notes = entry.get("notes")
    texts = all(isinstance(entry.get(key), str) and entry[key] for key in ("topic", "question"))
    return (
        texts
        and isinstance(notes, list)
        and bool(notes)
        and all(isinstance(n, str) and n for n in notes)
    )


def render(name: str, entries: list) -> str:
    """Build the text of `map.md` from the header entries."""
    lines = [
        f"- **{e['topic']}** : {e['question']} → {', '.join(f'[[{n}]]' for n in e['notes'])}"
        for e in entries
    ]
    head = [
        f"# {name} — carte",
        "",
        f"Générée par `domain.py map {name}` depuis l'en-tête `map:` de `index.md`. Ne pas éditer.",
        (
            f"Registre, ordre d'autorité et trous : `resources/knowledge/{name}/index.md`."
            " Brief : `/domain-brief <sujet>`."
        ),
        "",
    ]
    return "\n".join([*head, *lines]) + "\n"


def domains(vault: Path) -> list[str]:
    """The domains whose index has a `map:` header."""
    found = (vault / KNOWLEDGE).glob("*/index.md")
    return sorted(p.parent.name for p in found if topics(p.read_text(encoding="utf-8")) is not None)


def note_names(vault: Path) -> set[str]:
    """Stems of every note in the vault, skipped folders excluded."""
    return {
        p.stem for p in vault.rglob("*.md") if not SKIPPED_DIRS & set(p.relative_to(vault).parts)
    }


def write_map(vault: Path, name: str) -> int:
    """Write `map.md` for one domain. Return 1 when the header is invalid."""
    path = index_path(vault, name)
    text = path.read_text(encoding="utf-8")
    entries = topics(text)
    if not isinstance(entries, list) or not entries or not all(valid(e) for e in entries):
        logger.error("{}: invalid map header (run check)", path)
        return 1
    out = map_path(vault, name)
    new = render(name, entries)
    if not out.is_file() or out.read_text(encoding="utf-8") != new:
        out.write_text(new, encoding="utf-8")
        print(f"{out.relative_to(vault).as_posix()}: updated")
    return 0


def check(vault: Path, name: str) -> int:
    """Print the problems of one domain map. Return 1 when there is one."""
    path = index_path(vault, name)
    text = path.read_text(encoding="utf-8")
    entries = topics(text)
    fails = []
    if not isinstance(entries, list) or not entries:
        fails.append("map header is not a non-empty list")
        entries = []
    known = note_names(vault)
    for entry in entries:
        label = entry.get("topic") if isinstance(entry, dict) else entry
        if not valid(entry):
            fails.append(f"topic {label!r}: needs topic, question and at least one note")
            continue
        fails += [
            f"topic {label!r}: [[{n}]] has no note in the vault"
            for n in entry["notes"]
            if n not in known
        ]
    out = map_path(vault, name)
    if not out.is_file():
        fails.append(f"no map.md: run domain.py map {name}")
    elif (
        entries
        and all(valid(e) for e in entries)
        and out.read_text(encoding="utf-8") != render(name, entries)
    ):
        fails.append(f"map.md differs from the map: header: run domain.py map {name}")
    rel = path.relative_to(vault).as_posix()
    print(
        "\n".join(f"FAIL {rel}: {reason}" for reason in fails)
        or f"OK {name}: {len(entries)} topics"
    )
    return 1 if fails else 0


def main(argv: list[str] | None = None) -> int:
    """Run the `map` or `check` command on the chosen domains."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("map", "check"))
    parser.add_argument("domain", nargs="?")
    parser.add_argument("--vault", type=Path)
    args = parser.parse_args(argv)
    vault = args.vault or Settings().brain_path
    if vault is None or not vault.is_dir():
        logger.error("no vault (give --vault or set BRAIN_PATH)")
        return 2
    names = [args.domain] if args.domain else domains(vault)
    missing = [n for n in names if not index_path(vault, n).is_file()]
    if missing:
        logger.error("no index.md for domain {}", ", ".join(missing))
        return 2
    run = write_map if args.command == "map" else check
    return max((run(vault, n) for n in names), default=0)


if __name__ == "__main__":
    sys.exit(main())
