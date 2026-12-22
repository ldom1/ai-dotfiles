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
  inventory DOMAIN [--vault VAULT]
      write `resources/knowledge/<domain>/inventory.md` from the repo that the
      `inventory:` header of the index names

VAULT defaults to $BRAIN_PATH. The repo clone is $LAB_ROOT/<path of its `repos:` entry>
(`source ~/ai-dotfiles/config/brain.env` sets both).
Without DOMAIN, the command runs on every domain whose index has a `map:` header.

The header holds one entry per topic: `topic`, `question` and `notes`
(file names, without `[[ ]]`).
`map` writes one line per topic to `map.md`, the small file the SessionStart hook
`domain-map.sh` injects.
`check` fails on a note that has no file in the vault (`archive/` excluded)
and on a `map.md` that differs from the header.

`check` also compares the `commits:` anchors of the domain notes with the clones that `repos:` lists.
It fails on a repo of `source_repos` without a commit, on a repo that `repos:` does not list, and on
a commit that is not in the repo, even after a `git fetch`. It only warns (`WARN`, exit code
unchanged) on a commit that is not on the branch, on a note behind the last fetched branch on its
`key_files`, and on a repo with no clone here.

The `inventory:` header (optional) names a `repo` key of `repos:`, `elements` (one
`{kind, glob}` per file family), `triggers` (Claude Code, Cursor and Vibe hook configs),
and `overrides` (Claude Code `skillOverrides`). A folder with a `.<x>_version` pin file is vendored.
`inventory` writes one row per element: id `<kind>/<name>`, what it does (header line or
SKILL.md description), when it runs, its status, and the domain note whose `covers:` lists it.
For a domain with `inventory:`, `check` also fails on an element that no note covers,
on a `covers:` id that is not in the repo, and on an `inventory.md` that differs from the repo.
A missing clone is not a failure: check prints that the inventory was not checked.
Spec: 2026-12-15-harness-ai-dotfiles-design.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from loguru import logger
from pydantic_settings import BaseSettings
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

KNOWLEDGE = Path("resources/knowledge")
FRONTMATTER = re.compile(r"\A---\n(.*?\n)---\n", re.DOTALL)
SKIPPED_DIRS = {".git", ".obsidian", ".trash", "archive"}
GENERATED = {"index.md", "map.md", "inventory.md"}
PIN_FILE = re.compile(r"\.[\w.-]+_version")
HEADER_NOISE = re.compile(r"^(#!|# shellcheck|set -[a-z]|import |from )")


class Settings(BaseSettings):
    """Settings read from the environment."""

    brain_path: Path | None = None
    lab_root: Path | None = None


def index_path(vault: Path, name: str) -> Path:
    """Path of the index note of a domain."""
    return vault / KNOWLEDGE / name / "index.md"


def map_path(vault: Path, name: str) -> Path:
    """Path of the generated map note of a domain."""
    return vault / KNOWLEDGE / name / "map.md"


def header(text: str) -> dict:
    """The frontmatter of a note as a dict; empty when it is missing or invalid."""
    match = FRONTMATTER.match(text)
    if not match:
        return {}
    try:
        data = YAML(typ="safe").load(match.group(1))
    except YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def topics(text: str) -> list | None:
    """The `map:` value of the index header, or None when there is no header or no `map:` key."""
    return header(text).get("map")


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


def map_fails(vault: Path, name: str) -> tuple[list[str], int]:
    """The problems of one domain map, and its number of topics."""
    entries = topics(index_path(vault, name).read_text(encoding="utf-8"))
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
    return fails, len(entries)


def check(vault: Path, name: str, lab_root: Path | None = None) -> int:
    """Print the problems of one domain (map, inventory, commits). Return 1 when one blocks."""
    fails, count = map_fails(vault, name)
    if inventory_conf(index_path(vault, name).read_text(encoding="utf-8")) is not None:
        fails += inventory_fails(vault, name, lab_root)
    commit_fails, warnings = commit_problems(vault, name, lab_root)
    fails += commit_fails
    rel = index_path(vault, name).relative_to(vault).as_posix()
    if warnings:
        print("\n".join(f"WARN {warning}" for warning in warnings))
    print("\n".join(f"FAIL {rel}: {reason}" for reason in fails) or f"OK {name}: {count} topics")
    return 1 if fails else 0


@dataclass(frozen=True)
class Element:
    """One file of the repo that the inventory lists."""

    id: str
    kind: str
    path: str
    what: str
    when: str = ""
    status: str = ""
    note: str = ""


def inventory_conf(text: str) -> dict | None:
    """The `inventory:` value of the index header, or None."""
    conf = header(text).get("inventory")
    return conf if isinstance(conf, dict) else None


def repo_dir(vault: Path, name: str, lab_root: Path | None) -> Path | None:
    """The clone of the inventory repo, or None when it is not on this machine."""
    head = header(index_path(vault, name).read_text(encoding="utf-8"))
    key = (head.get("inventory") or {}).get("repo")
    entry = next((r for r in head.get("repos") or [] if r.get("key") == key), None)
    return clone(lab_root, entry) if entry is not None else None


def clone(lab_root: Path | None, entry: dict) -> Path | None:
    """The clone of one `repos:` entry, or None when it is not on this machine."""
    if lab_root is None or not entry.get("path"):
        return None
    path = (lab_root / Path(entry["path"]).expanduser()).resolve()
    return path if (path / ".git").exists() else None


def git(repo: Path, *args: str) -> tuple[bool, str]:
    """Run git in a repo; whether it succeeded, and its output."""
    out = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=False
    )
    return out.returncode == 0, out.stdout.strip()


def anchor_problem(repo: Path, branch: str, sha: str, files: list[str]) -> tuple[str, str]:
    """Compare one anchor with the repo: ("fail" or "warn", reason), or ("", "") when current."""
    commit = f"{sha}^{{commit}}"
    if not git(repo, "cat-file", "-e", commit)[0]:
        if not git(repo, "fetch", "-q", "origin")[0]:
            return "warn", f"commit {sha} not checked: not in the clone, and git fetch failed"
        if not git(repo, "cat-file", "-e", commit)[0]:
            return "fail", f"commit {sha} is not in the repo (is the SHA quoted in the header?)"
    ref = f"origin/{branch}"
    if not git(repo, "merge-base", "--is-ancestor", sha, ref)[0]:
        return "warn", f"commit {sha} is not on {ref}"
    ok, count = git(repo, "rev-list", "--count", f"{sha}..{ref}", "--", *files)
    if not ok:
        return "warn", f"commit {sha} not compared with {ref}: git rev-list failed"
    if count != "0":
        scope = "its key files" if files else "the repo"
        return "warn", f"{count} commits behind {ref} on {scope}: re-read the note"
    return "", ""


def note_anchors(head: dict) -> dict[str, tuple[str, list[str]]]:
    """Per repo that a note cites: its commit (empty when missing) and its key files."""
    commits, files = head.get("commits"), head.get("key_files")
    commits = commits if isinstance(commits, dict) else {}
    files = files if isinstance(files, dict) else {}
    keys = dict.fromkeys([*(head.get("source_repos") or []), *commits])
    return {k: (str(commits.get(k) or ""), files.get(k) or []) for k in keys}


def commit_problems(vault: Path, name: str, lab_root: Path | None) -> tuple[list[str], list[str]]:
    """The blocking problems and the warnings of the `commits:` anchors of the domain notes."""
    index = header(index_path(vault, name).read_text(encoding="utf-8"))
    repos = {r.get("key"): r for r in index.get("repos") or []}
    found: dict[str, list[str]] = {"fail": [], "warn": []}
    folder = vault / KNOWLEDGE / name
    for path in sorted(folder.rglob("*.md")):
        if SKIPPED_DIRS & set(path.relative_to(folder).parts):
            continue
        for key, (sha, files) in note_anchors(header(path.read_text(encoding="utf-8"))).items():
            repo = clone(lab_root, repos.get(key) or {})
            if key not in repos:
                level, reason = "fail", "not in repos: of the index"
            elif not sha:
                level, reason = "fail", "no commit in commits:"
            elif repo is None:
                level, reason = "warn", f"not checked, no clone under LAB_ROOT={lab_root}"
            else:
                level, reason = anchor_problem(repo, repos[key].get("branch") or "main", sha, files)
            if level:
                found[level].append(f"[[{path.stem}]] {key}: {reason}")
    return found["fail"], found["warn"]


def first_sentence(text: str) -> str:
    """The first sentence of a text, on one line, at most 140 characters."""
    flat = " ".join(text.split())
    end = flat.find(". ")
    flat = flat[: end + 1] if end != -1 else flat
    return flat if len(flat) <= 140 else flat[:139] + "…"


def summary(path: Path) -> str:
    """What a file does: its SKILL.md description, or the first line of its header comment."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.name == "SKILL.md":
        return first_sentence(str(header(text).get("description") or ""))
    in_pep723 = False
    for raw in text.splitlines()[:40]:
        line = raw.strip()
        if line.startswith("# ///"):
            in_pep723 = not in_pep723
            continue
        if in_pep723 or not line or HEADER_NOISE.match(line):
            continue
        line = line.strip('"').lstrip("#").strip()
        if line:
            return first_sentence(line)
    return ""


def hook_rows(repo: Path, triggers: dict) -> list[tuple[str, str, str]]:
    """(label, command, config dir) for each hook of the Claude Code, Cursor and Vibe configs."""
    rows = []
    for tool, rel in triggers.items():
        path = repo / rel
        if not path.is_file():
            continue
        base = Path(rel).parent.as_posix()
        if path.suffix == ".toml":
            data = tomllib.loads(path.read_text(encoding="utf-8"))
            rows += [
                (
                    f"{tool}:{h['type']}[{h['match']}]"
                    if h.get("match")
                    else f"{tool}:{h['type']}",
                    h.get("command", ""),
                    base,
                )
                for h in data.get("hooks", [])
            ]
            continue
        for event, groups in json.loads(path.read_text(encoding="utf-8")).get("hooks", {}).items():
            for group in groups:
                matcher = group.get("matcher")
                label = f"{tool}:{event}[{matcher}]" if matcher else f"{tool}:{event}"
                rows += [(label, h.get("command", ""), base) for h in group.get("hooks", [group])]
    return rows


def runs(command: str, base: str, rel: str) -> bool:
    """True when a hook command runs the file at repo path `rel` (`./x` is relative to `base`)."""
    for token in command.split():
        if token.startswith(("./", "../")):
            token = os.path.normpath(f"{base}/{token}")
        if f"/{token}".endswith(f"/{rel}"):
            return True
    return False


def statuses(repo: Path, conf: dict, files: set[str]) -> tuple[set[str], set[str]]:
    """Folders with a pin file `.<x>_version` (vendored), and skills set to off in Claude Code."""
    vendored = {Path(f).parent.as_posix() for f in files if PIN_FILE.fullmatch(Path(f).name)}
    off: set[str] = set()
    if conf.get("overrides") and (repo / conf["overrides"]).is_file():
        data = json.loads((repo / conf["overrides"]).read_text(encoding="utf-8"))
        off = {k for k, v in (data.get("skillOverrides") or {}).items() if v == "off"}
    return vendored, off


def tracked(repo: Path) -> set[str]:
    """Repo-relative paths of the files git tracks, ignored and untracked local files excluded."""
    out = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "-z"], capture_output=True, text=True, check=False
    ).stdout
    return set(filter(None, out.split("\0")))


def build_inventory(repo: Path, conf: dict, covers: dict[str, str]) -> list[Element]:
    """One element per tracked file matched by the `elements:` globs of the inventory header."""
    hooks = hook_rows(repo, conf.get("triggers") or {})
    files = tracked(repo)
    vendored, off = statuses(repo, conf, files)
    found: dict[str, Element] = {}
    for family in conf.get("elements") or []:
        for path in sorted(repo.glob(family["glob"])):
            if path.relative_to(repo).as_posix() not in files:
                continue
            rel = path.relative_to(repo).as_posix()
            name = path.parent.name if path.name == "SKILL.md" else path.name
            ident = f"{family['kind']}/{name}"
            labels = dict.fromkeys(label for label, cmd, base in hooks if runs(cmd, base, rel))
            status = [
                *(["vendored"] if path.parent.relative_to(repo).as_posix() in vendored else []),
                *(["off:claude"] if family["kind"] == "skill" and name in off else []),
            ]
            found.setdefault(
                ident,
                Element(
                    ident,
                    family["kind"],
                    rel,
                    summary(path),
                    ", ".join(labels),
                    ", ".join(status),
                    covers.get(ident, ""),
                ),
            )
    return list(found.values())


def covers_index(vault: Path, name: str) -> dict[str, list[str]]:
    """Element id -> the domain notes whose `covers:` lists it."""
    found: dict[str, list[str]] = {}
    for path in sorted((vault / KNOWLEDGE / name).rglob("*.md")):
        if path.name in GENERATED:
            continue
        ids = header(path.read_text(encoding="utf-8")).get("covers") or []
        for ident in ids if isinstance(ids, list) else []:
            found.setdefault(str(ident), []).append(path.stem)
    return found


def cell(text: str) -> str:
    """Text safe inside a Markdown table cell."""
    return text.replace("|", "\\|")


def render_inventory(name: str, ref: str, elements: list[Element]) -> str:
    """Build the text of `inventory.md`: one table per kind."""
    lines = [
        f"# {name} — inventaire",
        "",
        f"Généré par `domain.py inventory {name}` depuis `{ref}`. Ne pas éditer.",
        "Le pourquoi de chaque élément : la note qui le liste dans `covers:` (colonne Note).",
    ]
    for kind in dict.fromkeys(e.kind for e in elements):
        rows = [e for e in elements if e.kind == kind]
        lines += [
            "",
            f"## {kind} ({len(rows)})",
            "",
            "| Élément | Quoi | Quand | Statut | Note |",
            "|---|---|---|---|---|",
        ]
        lines += [
            f"| `{e.id}` | {cell(e.what)} | {cell(e.when)} | {e.status} | "
            f"{f'[[{e.note}]]' if e.note else ''} |"
            for e in rows
        ]
    return "\n".join(lines) + "\n"


def inventory_text(vault: Path, name: str, repo: Path) -> tuple[str, list[Element], dict]:
    """The rendered inventory, its elements and the `covers:` index."""
    conf = inventory_conf(index_path(vault, name).read_text(encoding="utf-8")) or {}
    covers = covers_index(vault, name)
    elements = build_inventory(repo, conf, {k: v[0] for k, v in covers.items()})
    sha = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--short=12", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    return (
        render_inventory(name, f"{conf.get('repo')}@{sha or 'inconnu'}", elements),
        elements,
        covers,
    )


def write_inventory(vault: Path, name: str, lab_root: Path | None) -> int:
    """Write `inventory.md` for one domain. Return 1 when there is no header or no clone."""
    if inventory_conf(index_path(vault, name).read_text(encoding="utf-8")) is None:
        logger.error("{}: no inventory: header", index_path(vault, name))
        return 1
    repo = repo_dir(vault, name, lab_root)
    if repo is None:
        logger.error("{}: no clone of the inventory repo under LAB_ROOT={}", name, lab_root)
        return 1
    text, _, _ = inventory_text(vault, name, repo)
    out = vault / KNOWLEDGE / name / "inventory.md"
    if not out.is_file() or out.read_text(encoding="utf-8") != text:
        out.write_text(text, encoding="utf-8")
        print(f"{out.relative_to(vault).as_posix()}: updated")
    return 0


def inventory_fails(vault: Path, name: str, lab_root: Path | None) -> list[str]:
    """The `covers:` and freshness problems of a domain inventory."""
    repo = repo_dir(vault, name, lab_root)
    if repo is None:
        print(f"WARN {name}: inventory not checked: no clone under LAB_ROOT={lab_root}")
        return []
    text, elements, covers = inventory_text(vault, name, repo)
    ids = {e.id for e in elements}
    fails = [f"{e.id}: no note covers it" for e in elements if not e.note]
    fails += [
        f"[[{note}]] covers {ident}: not in the repo"
        for ident, notes in covers.items()
        if ident not in ids
        for note in notes
    ]
    out = vault / KNOWLEDGE / name / "inventory.md"
    if not out.is_file() or out.read_text(encoding="utf-8") != text:
        fails.append(f"inventory.md differs from the repo: run domain.py inventory {name}")
    return fails


def main(argv: list[str] | None = None) -> int:
    """Run the `map`, `check` or `inventory` command on the chosen domains."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("map", "check", "inventory"))
    parser.add_argument("domain", nargs="?")
    parser.add_argument("--vault", type=Path)
    args = parser.parse_args(argv)
    settings = Settings()
    vault = args.vault or settings.brain_path
    if vault is None or not vault.is_dir():
        logger.error("no vault (give --vault or set BRAIN_PATH)")
        return 2
    names = [args.domain] if args.domain else domains(vault)
    missing = [n for n in names if not index_path(vault, n).is_file()]
    if missing:
        logger.error("no index.md for domain {}", ", ".join(missing))
        return 2
    if args.command == "map":
        return max((write_map(vault, n) for n in names), default=0)
    if args.command == "check":
        return max((check(vault, n, settings.lab_root) for n in names), default=0)
    if not args.domain:
        names = [
            n for n in names if inventory_conf(index_path(vault, n).read_text(encoding="utf-8"))
        ]
    return max((write_inventory(vault, n, settings.lab_root) for n in names), default=0)


if __name__ == "__main__":
    sys.exit(main())
