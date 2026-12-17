#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["ruamel.yaml==0.19.1", "loguru==0.7.3", "pydantic-settings==2.7.1"]
# ///
"""ontologie.py: keep the `ontologie/` folder of the Local Brain consistent.

  activity [VAULT]
      write `project_activity: YYYY-MM` on each technologie and sujet
  check [VAULT]
      print FAIL <file>: <reason> per problem (exit 1), WARN lines, or OK <n> elements (exit 0)
  mentions [VAULT]
      write the last section `## Dans le vault` of each element
  map [VAULT]
      print the ontology of the project $ONTOLOGIE_PROJECT: its elements by level, with titles,
      and the concepts they reach
  maps [VAULT]
      write that map for every project to meta/ontologie-maps/<project>-ontologie.md, read by the
      SessionStart hook ontologie-map.sh (one file: the vault can sit on a slow disk)

VAULT defaults to $BRAIN_PATH.
$ONTOLOGIE_SHOWN sets how many notes a group of `## Dans le vault` shows (10).
$ONTOLOGIE_MAP_MAX_BYTES caps the output of `map` in bytes, whole lines (4000).

A project uses an element when the last section `## Ontologie` of its note in `projects/`
links it.
`project_activity` is the month of the latest session log
(`inbox/daily/implementation/<project>/YYYY-MM-DD-*.md`) among those projects.
It is a proxy: the log can be about another element. A project with no log gives no date.
The script never writes `level`: only the owner states a level of mastery.

`## Dans le vault` lists the projects that use the element, then the notes that name it,
by group.
A concept takes the projects of its technologies and sujets.
A note names an element when its text holds the title or an alias as a whole word
(case ignored), or a link to the element.
The property `match` (a list of regular expressions, case kept) replaces the title
and the aliases.
A link to another note is not a mention.
Each group shows the ten notes with the most matches.
The section is derived: the command writes it again on each run;
write your own text above it.
"""

import io
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from loguru import logger
from pydantic_settings import BaseSettings
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

LEVELS = ("concepts", "sujets", "technologies")
MAPS_DIR = Path("meta/ontologie-maps")
MAP_HEADER = (
    "<!-- Généré par ontologie.py maps depuis projects/*.md et ontologie/. Ne pas éditer. -->\n"
)
ASKED_BY = ("moi", "clients", "prospects")
MASTERY = ("maîtrise", "pratique", "notion")
FRONTMATTER = re.compile(r"\A---\n(.*?\n)---\n", re.DOTALL)
WIKILINK = re.compile(r"\[\[([^\]|#]+)")
SECTION = re.compile(r"^## Ontologie[ \t]*\n(.*?)(?=^## |\Z)", re.DOTALL | re.MULTILINE)
LOG_MONTH = re.compile(r"(\d{4}-\d{2})-\d{2}")
SKIPPED_DIRS = {".git", ".obsidian", ".trash", "archive"}
ANY_LINK = re.compile(r"\[\[[^\]]*\]\]")
VAULT_SECTION = re.compile(r"\n*^## Dans le vault[ \t]*\n.*\Z", re.DOTALL | re.MULTILINE)
GROUPS = (
    ("Notes d'implémentation", ("inbox/daily/implementation",)),
    ("Specs et plans", ("inbox/daily/specs", "inbox/daily/plans")),
    ("Ressources", ("resources",)),
)


class Settings(BaseSettings):
    """Settings read from the environment."""

    brain_path: Path | None = None
    ontologie_shown: int = 10
    ontologie_project: str | None = None
    ontologie_map_max_bytes: int = 4000


def _yaml() -> YAML:
    """Round-trip YAML that writes a note header back as Obsidian and the generator wrote it."""
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.width = 4096
    yaml.indent(mapping=2, sequence=4, offset=2)
    return yaml


def frontmatter(text: str) -> dict | None:
    """The header of a note as a mapping, or None when the note has no valid header."""
    match = FRONTMATTER.match(text)
    if not match:
        return None
    try:
        data = _yaml().load(match.group(1))
    except YAMLError:
        return None
    return data if isinstance(data, dict) else None


def links(value: object) -> list[str]:
    """Wikilink targets in a property value (a string, a list of strings, or nothing)."""
    items = value if isinstance(value, list) else [value]
    return [
        target.strip()
        for item in items
        if isinstance(item, str)
        for target in WIKILINK.findall(item)
    ]


def elements(vault: Path) -> dict[str, dict[str, Path]]:
    """For each level, the note of each element by file name."""
    return {
        level: {p.stem: p for p in sorted((vault / "ontologie" / level).glob("*.md"))}
        for level in LEVELS
    }


def project_links(vault: Path) -> dict[str, list[str]]:
    """For each project note, the links of its `## Ontologie` section."""
    found = {}
    for path in sorted((vault / "projects").glob("*.md")):
        section = SECTION.search(path.read_text(encoding="utf-8"))
        if section:
            found[path.stem] = list(
                dict.fromkeys(target.strip() for target in WIKILINK.findall(section.group(1)))
            )
    return found


def unique_names(vault: Path) -> dict[str, list[Path]]:
    """Every note of the vault by file name, outside the skipped folders."""
    names: dict[str, list[Path]] = {}
    for path in vault.rglob("*.md"):
        if not SKIPPED_DIRS & set(path.relative_to(vault).parts):
            names.setdefault(path.stem, []).append(path)
    return names


def as_list(value: object) -> list[str]:
    """The non-empty strings of a property value (a string, a list, or nothing)."""
    return [
        item
        for item in (value if isinstance(value, list) else [value])
        if isinstance(item, str) and item
    ]


def matchers(stem: str, data: dict) -> list[re.Pattern]:
    """The expressions that find an element in a text. Raises re.error on a bad `match` value."""
    custom = as_list(data.get("match"))
    if custom:
        return [re.compile(term) for term in custom]
    terms = as_list(data.get("title")) + as_list(data.get("aliases")) or [stem]
    return [
        re.compile(
            r"(?<!\w)(?:" + "|".join(re.escape(term) for term in terms) + r")(?!\w)", re.IGNORECASE
        )
    ]


def latest_month(vault: Path, project: str) -> str | None:
    """The month of the latest dated session log of a project."""
    months = [
        m.group(1)
        for p in (vault / "inbox/daily/implementation" / project).glob("*.md")
        if (m := LOG_MONTH.match(p.name))
    ]
    return max(months, default=None)


def activity(vault: Path) -> int:
    """Write `project_activity` on each technologie and sujet. Return 0."""
    users: dict[str, list[str]] = {}
    for project, targets in project_links(vault).items():
        for target in targets:
            users.setdefault(target, []).append(project)
    months = {
        project: latest_month(vault, project) for projects in users.values() for project in projects
    }
    notes = [p for level in ("technologies", "sujets") for p in elements(vault)[level].values()]
    changed = 0
    for path in notes:
        text = path.read_text(encoding="utf-8")
        data = frontmatter(text)
        if data is None:
            continue
        month = max((m for p in users.get(path.stem, []) if (m := months[p])), default=None)
        if data.get("project_activity") == month:
            continue
        if month is None:
            del data["project_activity"]
        else:
            data["project_activity"] = month
        header = io.StringIO()
        _yaml().dump(data, header)
        path.write_text(
            "---\n" + header.getvalue() + "---\n" + FRONTMATTER.sub("", text, count=1),
            encoding="utf-8",
        )
        changed += 1
    print(f"OK {len(notes)} notes, {changed} changed")
    return 0


def project_users(vault: Path) -> dict[str, set[str]]:
    """For each linked element, the projects that link it in `## Ontologie`."""
    users: dict[str, set[str]] = {}
    for project, targets in project_links(vault).items():
        for target in targets:
            users.setdefault(target, set()).add(project)
    return users


def attach_concepts(
    users: dict[str, set[str]], by_level: dict[str, dict[str, Path]], data: dict[str, dict]
) -> None:
    """A concept takes the projects of the technologies and sujets attached to it."""
    for level in ("technologies", "sujets"):
        for stem in by_level[level]:
            for concept in links(data[stem].get("concepts")):
                if concept in by_level["concepts"]:
                    users.setdefault(concept, set()).update(users.get(stem, set()))


def note_counts(path: Path, find: dict[str, list[re.Pattern]]) -> dict[str, int]:
    """For each element named in a note, the number of links and matches."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    linked = Counter(target.strip() for target in WIKILINK.findall(raw))
    text = ANY_LINK.sub(" ", raw)
    counts = {}
    for stem, patterns in find.items():
        count = linked[stem] + sum(len(rx.findall(text)) for rx in patterns)
        if count:
            counts[stem] = count
    return counts


def scan_mentions(vault: Path, find: dict[str, list[re.Pattern]]) -> dict[str, dict[str, Counter]]:
    """For each element and each group, the notes that name it with their match count."""
    names = unique_names(vault)
    found: dict[str, dict[str, Counter]] = {stem: {} for stem in find}
    for label, folders in GROUPS:
        for folder in folders:
            for path in sorted((vault / folder).rglob("*.md")):
                if (
                    SKIPPED_DIRS & set(path.relative_to(vault).parts)
                    or len(names.get(path.stem, [])) != 1
                ):
                    continue
                for stem, count in note_counts(path, find).items():
                    found[stem].setdefault(label, Counter())[path.stem] = count
    return found


def section_lines(users: set[str] | None, found: dict[str, Counter], shown: int) -> list[str]:
    """The lines of `## Dans le vault` for one element."""
    lines = []
    if users:
        projects = sorted(users)
        lines.append(f"- Projets ({len(projects)}) : " + " · ".join(f"[[{p}]]" for p in projects))
    for label, _ in GROUPS:
        counts = found.get(label)
        if counts:
            ranked = sorted(counts.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)
            best = [name for name, _ in ranked[:shown]]
            more = " · …" if len(counts) > shown else ""
            lines.append(
                f"- {label} ({len(counts)}) : " + " · ".join(f"[[{n}]]" for n in best) + more
            )
    return lines


def with_section(old: str, lines: list[str]) -> str:
    """The note text with its last `## Dans le vault` section replaced by lines."""
    if not lines and not VAULT_SECTION.search(old):
        return old
    new = VAULT_SECTION.sub("", old).rstrip("\n") + "\n"
    if lines:
        new += "\n## Dans le vault\n" + "\n".join(lines) + "\n"
    return new


def mentions(vault: Path, shown: int = 10) -> int:
    """Write the `## Dans le vault` section of each element. Return 0."""
    by_level = elements(vault)
    notes = {stem: path for level in LEVELS for stem, path in by_level[level].items()}
    texts = {stem: path.read_text(encoding="utf-8") for stem, path in notes.items()}
    data = {stem: frontmatter(text) or {} for stem, text in texts.items()}
    users = project_users(vault)
    attach_concepts(users, by_level, data)
    found = scan_mentions(vault, {stem: matchers(stem, data[stem]) for stem in notes})

    changed = 0
    for stem, path in notes.items():
        new = with_section(texts[stem], section_lines(users.get(stem), found[stem], shown))
        if new != texts[stem]:
            path.write_text(new, encoding="utf-8")
            changed += 1
    print(f"OK {len(notes)} notes, {changed} changed")
    return 0


@dataclass
class Report:
    """The problems found by `check` and the elements that something links."""

    vault: Path
    fails: list[str] = field(default_factory=list)
    linked: set[str] = field(default_factory=set)

    def fail(self, path: Path, reason: str) -> None:
        """Record a problem of a note."""
        self.fails.append(f"FAIL {path.relative_to(self.vault).as_posix()}: {reason}")


def check_projects(report: Report, known: set[str]) -> None:
    """Every link of a project `## Ontologie` must point at an element."""
    for project, targets in project_links(report.vault).items():
        report.linked.update(targets)
        for target in targets:
            if target not in known:
                report.fail(
                    report.vault / "projects" / f"{project}.md",
                    f"link [[{target}]] in ## Ontologie has no note in ontologie/",
                )


def check_links(
    report: Report, path: Path, data: dict, by_level: dict[str, dict[str, Path]]
) -> None:
    """The `concepts`, `sujets` and `broader` links must point at the right level."""
    for key, target_level in (
        ("concepts", "concepts"),
        ("sujets", "sujets"),
        ("broader", "concepts"),
    ):
        for target in links(data.get(key)):
            report.linked.add(target)
            if target not in by_level[target_level]:
                report.fail(
                    path, f"{key} link [[{target}]] is not a note in ontologie/{target_level}/"
                )


def check_sujet(report: Report, path: Path, data: dict) -> None:
    """A sujet needs a concept and a valid `asked_by`."""
    if not links(data.get("concepts")):
        report.fail(path, "a sujet needs at least one concept")
    asked = data.get("asked_by") or []
    if not asked:
        report.fail(path, "asked_by is empty")
    for value in asked if isinstance(asked, list) else [asked]:
        if value not in ASKED_BY:
            report.fail(path, f"asked_by value {str(value)!r} is not one of {', '.join(ASKED_BY)}")


def check_values(report: Report, path: Path, data: dict) -> None:
    """The `match` expressions must compile and `level` must be a mastery level."""
    for term in as_list(data.get("match")):
        try:
            re.compile(term)
        except re.error:
            report.fail(path, f"match value {term!r} is not a regular expression")
    if data.get("level") is not None and data["level"] not in MASTERY:
        report.fail(path, f"level value {str(data['level'])!r} is not one of {', '.join(MASTERY)}")


def check_element(
    report: Report, level: str, path: Path, by_level: dict[str, dict[str, Path]], names: dict
) -> None:
    """All the checks of one element note."""
    for other in names.get(path.stem, []):
        if other != path:
            report.fail(
                path, f"file name also exists at {other.relative_to(report.vault).as_posix()}"
            )
    data = frontmatter(path.read_text(encoding="utf-8"))
    if data is None:
        report.fail(path, "no frontmatter block")
        return
    check_links(report, path, data, by_level)
    for key in ("project", "rules"):
        for target in links(data.get(key)):
            if target not in names:
                report.fail(path, f"{key} link [[{target}]] has no note in the vault")
    if level == "sujets":
        check_sujet(report, path, data)
    check_values(report, path, data)


def check(vault: Path) -> int:
    """Print the problems and warnings of the ontologie folder. Return 1 on a problem."""
    by_level = elements(vault)
    names = unique_names(vault)
    known = {stem for level in LEVELS for stem in by_level[level]}
    report = Report(vault)
    check_projects(report, known)
    for level in LEVELS:
        for path in by_level[level].values():
            check_element(report, level, path, by_level, names)
    warns = [
        f"WARN {path.relative_to(vault).as_posix()}: no project and no ontologie note links it"
        for level in LEVELS
        for stem, path in by_level[level].items()
        if stem not in report.linked
    ]
    print(
        "\n".join(
            sorted(report.fails) + warns + ([] if report.fails else [f"OK {len(known)} elements"])
        )
    )
    return 1 if report.fails else 0


COMMANDS = {"activity": activity, "check": check, "mentions": mentions}


def title_of(path: Path, data: dict) -> str:
    """The title of an element, with the owner's level of mastery when set."""
    title = str(data.get("title") or path.stem)
    level = data.get("level")
    return f"{title} ({level})" if level in MASTERY else title


def classify(targets: list[str], by_level: dict[str, dict[str, Path]]) -> dict[str, list[str]]:
    """The targets that have an ontologie note, by level, in the order of the section."""
    return {level: [t for t in targets if t in by_level[level]] for level in LEVELS}


def reach_concepts(
    found: dict[str, list[str]], by_level: dict[str, dict[str, Path]], data: dict[str, dict]
) -> None:
    """Add to found["concepts"] the concepts of the linked sujets and technologies."""
    for level in ("sujets", "technologies"):
        for stem in found[level]:
            for concept in links(data[stem].get("concepts")):
                if concept in by_level["concepts"] and concept not in found["concepts"]:
                    found["concepts"].append(concept)


LEVEL_NAMES = {"concepts": "Concepts", "sujets": "Sujets", "technologies": "Technologies"}


@dataclass
class Ontology:
    """The vault read once: project links, element notes by level and their headers."""

    projects: dict[str, list[str]]
    by_level: dict[str, dict[str, Path]]
    data: dict[str, dict]


def read_ontology(vault: Path) -> Ontology:
    """Read every project section and element header once: the vault can be on a slow disk."""
    by_level = elements(vault)
    data = {
        stem: frontmatter(path.read_text(encoding="utf-8")) or {}
        for level in LEVELS
        for stem, path in by_level[level].items()
    }
    return Ontology(project_links(vault), by_level, data)


def map_lines(onto: Ontology, project: str) -> list[str]:
    """The ontology of one project: one line per level, then the links with no note."""
    targets = onto.projects.get(project)
    if not targets:
        return []
    by_level, data = onto.by_level, onto.data
    found = classify(targets, by_level)
    reach_concepts(found, by_level, data)
    lines = [f"--- ONTOLOGIE: {project} ({len(targets)} éléments liés) ---"]
    lines += [
        f"- {LEVEL_NAMES[level]} : "
        + ", ".join(f"{title_of(by_level[level][s], data[s])} [[{s}]]" for s in found[level])
        for level in LEVELS
        if found[level]
    ]
    known = {stem for level in LEVELS for stem in found[level]}
    if missing := [t for t in targets if t not in known]:
        lines.append("- Sans note : " + " ".join(f"[[{t}]]" for t in missing))
    return lines


def render_map(lines: list[str], max_bytes: int) -> str:
    """The map text in at most max_bytes bytes, whole lines; a cut names what it kept."""
    end = "--- END ONTOLOGIE ---"
    body, used, total = [], 0, len(lines)
    reserve = len(f"{end}\n[ontologie-map] cut: {total} of {total} lines\n".encode())
    for line in lines:
        size = len(f"{line}\n".encode())
        if used + size + reserve > max_bytes:
            break
        body.append(line)
        used += size
    if len(body) < total:
        body.append(f"[ontologie-map] cut: {len(body)} of {total} lines")
    return "\n".join([*body, end]) + "\n"


def ontology_map(vault: Path, project: str, max_bytes: int) -> int:
    """Print the ontology of a project in at most max_bytes bytes, whole lines only."""
    lines = map_lines(read_ontology(vault), project)
    if lines:
        sys.stdout.write(render_map(lines, max_bytes))
    return 0


def write_maps(vault: Path, max_bytes: int) -> int:
    """Write meta/ontologie-maps/<project>-ontologie.md for each project with a section."""
    out_dir = vault / MAPS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    kept = set()
    onto = read_ontology(vault)
    for project in onto.projects:
        lines = map_lines(onto, project)
        if not lines:
            continue
        path = out_dir / f"{project}-ontologie.md"
        text = MAP_HEADER + render_map(lines, max_bytes)
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
        kept.add(path.name)
    for path in out_dir.glob("*-ontologie.md"):
        if path.name not in kept:
            path.unlink()
    print(f"OK {len(kept)} maps")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the activity, check, mentions, map or maps command."""
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] not in (*COMMANDS, "map", "maps") or len(args) > 2:
        print(__doc__, file=sys.stderr)
        return 2
    settings = Settings()
    root = Path(args[1]) if len(args) == 2 else settings.brain_path
    if root is None or not root.is_dir():
        logger.error("no vault (give VAULT or set BRAIN_PATH)")
        return 2
    if not (root / "ontologie").is_dir():
        logger.error("no ontologie/ folder in {}", root)
        return 2
    return run(args[0], root, settings)


def run(command: str, root: Path, settings: Settings) -> int:
    """Run one command on a checked vault."""
    if command == "mentions":
        return mentions(root, settings.ontologie_shown)
    if command == "maps":
        return write_maps(root, settings.ontologie_map_max_bytes)
    if command == "map":
        if not settings.ontologie_project:
            logger.error("map needs ONTOLOGIE_PROJECT")
            return 2
        return ontology_map(root, settings.ontologie_project, settings.ontologie_map_max_bytes)
    return COMMANDS[command](root)


if __name__ == "__main__":
    sys.exit(main())
