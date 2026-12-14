#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["ruamel.yaml==0.19.1", "loguru==0.7.3", "pydantic==2.14.4", "pydantic-settings==2.7.1"]
# ///
"""pattern-drift.py: keep the rule ids of the vault pattern notes consistent.

  check [--vault V] [--rules R]
      print FAIL <file>: <reason> per problem (exit 1), or OK <n> rules (exit 0)
  scan [--vault V] [--lab-root L]
      open or close a migration task in the ROADMAP.md of each active repo, print a summary

V defaults to $BRAIN_PATH.
R defaults to skills/brain-audit/reference/pitfall-rules.md (the declared letters).

A rule is a bullet at column 0, outside a code fence,
under `## Rules` and its `###` subsections.
It ends with its id (`^p4`). A link `[[note#^v5]]` is not an id.
`→ ^p9` after the id says a rule of a `-superseded` note moved to the active rule `^p9`.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
from typing import Literal

from loguru import logger
from pydantic import BaseModel, ValidationError, model_validator
from pydantic_settings import BaseSettings
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

PATTERNS = "resources/knowledge/patterns"
SUPERSEDED = "-superseded"
ID = re.compile(r"(?<![#\w])\^([a-z])(\d+)\b")
TARGET = re.compile(r"→\s*\^([a-z]\d+)\b")
LETTER = re.compile(r"`([a-z])` [\w-]+")
FENCE = re.compile(r"^\s*(```|~~~)")
H2 = re.compile(r"^## (.*?)\s*$")
SUPERSEDED_BULLET = re.compile(
    r"^- ~~(.*)~~ → \^([a-z]\d+) \((\d{4}-\d{2}-\d{2}), (.*)\) \^([a-z]\d+)\s*$"
)
IGNORED_DIRS = {".git", ".venv", "node_modules"}
AST_GREP = "ast-grep"  # never `sg`: /usr/bin/sg is shadow-utils


class Settings(BaseSettings):
    """Settings read from the environment."""

    brain_path: Path | None = None
    lab_root: Path = Path.home() / "lab_perso"
    active_days: int = 60
    rules_file: Path = Path.home() / "ai-dotfiles/skills/brain-audit/reference/pitfall-rules.md"


@dataclass
class Rule:
    """One rule bullet of a pattern note."""

    id: str
    note: Path
    line: int
    text: str
    superseded: bool
    target: str | None = None


def parse_rules(note: Path) -> tuple[list[Rule], list[str]]:
    """The rules of one pattern note, and the FAIL lines for its structure."""
    fails: list[str] = []
    rules: list[Rule] = []
    superseded = note.stem.endswith(SUPERSEDED)
    in_rules = has_rules = False
    sections = {"Rules", "Superseded"} if superseded else {"Rules"}
    fence_line = 0
    for number, line in enumerate(note.read_text(encoding="utf-8").splitlines(), 1):
        if FENCE.match(line):
            fence_line = 0 if fence_line else number
            continue
        if fence_line:
            continue
        heading = H2.match(line)
        if heading:
            in_rules = heading.group(1) in sections
            has_rules = has_rules or in_rules
            continue
        if not (in_rules and line.startswith("- ")):
            continue
        target = TARGET.search(line)
        own = list(ID.finditer(TARGET.sub("", line)))
        if not own:
            fails.append(f"FAIL {note.name}: rule without id at line {number}")
            continue
        rules.append(
            Rule(
                f"{own[-1].group(1)}{own[-1].group(2)}",
                note,
                number,
                line[2:].strip(),
                superseded,
                target.group(1) if target else None,
            )
        )
    if fence_line:
        fails.append(f"FAIL {note.name}: unclosed code fence at line {fence_line}")
    if not has_rules:
        fails.append(f"FAIL {note.name}: no {'## Superseded' if superseded else '## Rules'}")
    return rules, fails


class TomlCond(BaseModel):
    """One condition on a TOML key: its value, or its absence."""

    key: str
    equals: str | None = None
    absent: bool = False


class Detect(BaseModel):
    """How to find the old form of a superseded rule in a repo."""

    lang: Literal["python", "toml"]
    files: list[str]
    rule: str | None = None
    absent_in_repo: str | None = None
    all: list[TomlCond] | None = None

    @model_validator(mode="after")
    def _toml_needs_conditions(self) -> "Detect":
        if self.lang == "toml" and not self.all:
            raise ValueError("a toml detect needs at least one condition in `all`")
        return self


@dataclass
class Superseded:
    """One superseded rule, with its optional detect block."""

    id: str
    by: str
    date: str
    reason: str
    detect: Detect | None
    note: Path
    # set when a detect block exists but is invalid (detect is then None)
    detect_error: str | None = None


@dataclass
class Outcome:
    """The result of a detect: match, absent (verified) or incomplete (could not tell)."""

    state: Literal["match", "absent", "incomplete"]
    files: list[str]
    reason: str = ""


def _load_detect(block: list[str]) -> Detect:
    """The YAML of a `detect:` block (lines indented under the bullet)."""
    indent = min(len(line) - len(line.lstrip()) for line in block if line.strip())
    text = "\n".join(line[indent:] for line in block)
    data = YAML(typ="safe").load(StringIO(text))
    if not isinstance(data, dict) or "detect" not in data:
        raise ValueError("expected a `detect:` mapping")
    return Detect.model_validate(data["detect"])


class _SupersededParser:
    """Reads the bullets and the `detect:` blocks of a `## Superseded` section."""

    def __init__(self, note: Path) -> None:
        self.note = note
        self.found: list[Superseded] = []
        self.fails: list[str] = []
        self.current: tuple[int, re.Match[str]] | None = None
        self.block: list[str] = []

    def flush(self) -> None:
        """Store the bullet being read, with its parsed detect block."""
        if self.current is None:
            return
        number, m = self.current
        detect = error = None
        if self.block:
            try:
                detect = _load_detect(self.block)
            except (YAMLError, ValidationError, ValueError) as exc:
                error = " ".join(str(exc).split()) or type(exc).__name__
                self.fails.append(
                    f"FAIL {self.note.name}: invalid detect for ^{m.group(5)}"
                    f" at line {number}: {error}"
                )
        self.found.append(
            Superseded(m.group(5), m.group(2), m.group(3), m.group(4), detect, self.note, error)
        )

    def end_item(self) -> None:
        """Store the bullet being read, then forget it."""
        self.flush()
        self.current, self.block = None, []

    def feed(self, number: int, line: str) -> None:
        """Handle one line of the `## Superseded` section."""
        if line.startswith("- "):
            self.end_item()
            m = SUPERSEDED_BULLET.match(line)
            if m:
                self.current = (number, m)
            elif ID.search(TARGET.sub("", line)):
                self.fails.append(
                    f"FAIL {self.note.name}: malformed superseded bullet at line {number}"
                )
        elif self.current and (line.startswith(" ") or not line.strip()):
            self.block.append(line)


def parse_superseded(note: Path) -> tuple[list[Superseded], list[str]]:
    """The superseded rules of a `-superseded` note, and FAIL lines.

    They are the bullets under `## Superseded`.
    """
    parser = _SupersededParser(note)
    in_section = False
    fence = False
    for number, line in enumerate(note.read_text(encoding="utf-8").splitlines(), 1):
        if FENCE.match(line):
            fence = not fence
            continue
        if fence:
            continue
        heading = H2.match(line)
        if heading:
            parser.end_item()
            in_section = heading.group(1) == "Superseded"
        elif in_section:
            parser.feed(number, line)
    parser.flush()
    return parser.found, parser.fails


def _glob_regex(pattern: str) -> re.Pattern[str]:
    """The regular expression of a glob (`**`, `*` and `?`)."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + r"\Z")


def _deleted(path: Path) -> bool:
    """A tracked file removed from the work tree. An unreadable parent is not a deletion."""
    try:
        os.lstat(path)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return False


def _candidates(repo: Path) -> tuple[list[str], str]:
    """Repo-relative files git knows (tracked, or untracked and not ignored).

    `.git`, `.venv` and `node_modules` are left out.
    Ignored directories (a root-owned Docker data dir, say) are never visited.
    Second item: error, or "".
    """
    try:
        done = subprocess.run(
            ["git", "-C", str(repo), "ls-files", "-z", "-co", "--exclude-standard"],
            capture_output=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return [], f"git ls-files failed: {exc}"
    # git only warns (exit 0) on a directory it cannot open
    if done.returncode != 0 or done.stderr.strip():
        return [], f"git ls-files failed: {done.stderr.decode(errors='replace').strip()}"
    names = [n for n in done.stdout.decode("utf-8", errors="surrogateescape").split("\0") if n]
    return sorted(
        n for n in names if not IGNORED_DIRS.intersection(n.split("/")) and not _deleted(repo / n)
    ), ""


def _expand(candidates: list[str], patterns: list[str]) -> list[str]:
    """The candidates matching one of the globs."""
    regexes = [_glob_regex(p) for p in patterns]
    return [c for c in candidates if any(r.match(c) for r in regexes)]


def _unreadable(repo: Path, files: list[str]) -> str:
    """First file that cannot be read, as `file: reason`, or ""."""
    for rel in files:
        try:
            with open(repo / rel, "rb") as handle:
                handle.read(1)
        except OSError as exc:
            return f"{rel}: {exc.strerror}"
    return ""


def _ast_grep(repo: Path, args: list[str]) -> list[dict] | None:
    """Parsed JSON hits of an ast-grep call, or None when it fails."""
    try:
        done = subprocess.run(
            [AST_GREP, *args], cwd=repo, capture_output=True, text=True, timeout=300, check=False
        )
        # `run` exits 1 when nothing matches, with `[]` on stdout:
        # only a code above 1 or no JSON is a failure
        if done.returncode > 1 or (done.returncode == 1 and not done.stdout.strip()):
            return None
        data = json.loads(done.stdout or "[]")
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return None
    return data if isinstance(data, list) else None


def _toml_value(doc: dict, key: str) -> tuple[bool, object]:
    """Whether a dotted key is present in a TOML document, and its value."""
    node: object = doc
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return False, None
        node = node[part]
    return True, node


def _evaluate_toml(repo: Path, detect: Detect, files: list[str]) -> Outcome:
    """Find the TOML files that satisfy every condition of the detect."""
    if not detect.all:
        return Outcome("incomplete", [], "toml detect without conditions")
    conds = detect.all
    hits: list[str] = []
    for rel in files:
        try:
            doc = tomllib.loads((repo / rel).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
            return Outcome("incomplete", [], f"{rel}: {exc}")
        ok = True
        for cond in conds:
            present, value = _toml_value(doc, cond.key)
            if cond.absent:
                ok = ok and not present
            else:
                ok = ok and present and (cond.equals is None or value == cond.equals)
        if ok:
            hits.append(rel)
    return Outcome("match" if hits else "absent", hits)


def _python_hits(repo: Path, detect: Detect, files: list[str]) -> tuple[list[str], str]:
    """The files with an ast-grep hit for the detect rule, and an error reason or ""."""
    if not detect.rule:
        return [], "python detect without rule"
    if not shutil.which(AST_GREP):
        return [], f"{AST_GREP} not found in PATH"
    hits = _ast_grep(repo, ["scan", "--inline-rules", detect.rule, "--json=compact", *files])
    if hits is None:
        return [], f"{AST_GREP} scan failed"
    try:
        return sorted({h["file"] for h in hits}), ""
    except (KeyError, TypeError):
        return [], f"{AST_GREP} scan gave unexpected JSON"


def _replacement_present(repo: Path, pattern: str, candidates: list[str]) -> Outcome | None:
    """An outcome when the replacement pattern is in the repo (or cannot be checked), else None."""
    sources = [c for c in candidates if c.endswith(".py")]
    bad = _unreadable(repo, sources)
    if bad:
        return Outcome("incomplete", [], f"unreadable: {bad}")
    for start in range(0, len(sources), 200):
        found = _ast_grep(
            repo,
            ["run", "-p", pattern, "-l", "python", "--json=compact", *sources[start : start + 200]],
        )
        if found is None:
            return Outcome("incomplete", [], f"{AST_GREP} run failed")
        if found:
            return Outcome("absent", [], "replacement pattern present in repo")
    return None


def _evaluate_python(
    repo: Path, detect: Detect, files: list[str], candidates: list[str]
) -> Outcome:
    """Find the files that still hold the old form, unless the replacement is in the repo."""
    matched, error = _python_hits(repo, detect, files)
    if error:
        return Outcome("incomplete", [], error)
    if not matched:
        return Outcome("absent", [])
    if detect.absent_in_repo:
        replaced = _replacement_present(repo, detect.absent_in_repo, candidates)
        if replaced is not None:
            return replaced
    return Outcome("match", matched)


def evaluate(repo: Path, detect: Detect) -> Outcome:
    """Does the old form still exist in the repo?

    match / absent (verified) / incomplete (could not tell).
    """
    candidates, error = _candidates(repo)
    if error:
        return Outcome("incomplete", [], error)
    files = _expand(candidates, detect.files)
    if not files:
        return Outcome("absent", [])
    bad = _unreadable(repo, files)  # ast-grep exits 0 on an unreadable explicit file
    if bad:
        return Outcome("incomplete", [], f"unreadable: {bad}")
    if detect.lang == "toml":
        return _evaluate_toml(repo, detect, files)
    return _evaluate_python(repo, detect, files, candidates)


def declared_letters(rules_file: Path) -> dict[str, str]:
    """Letter -> note name, as written in `pitfall-rules.md` (`p` python-patterns)."""
    text = rules_file.read_text(encoding="utf-8")
    return {m.group(1): m.group(0).split("` ", 1)[1] for m in LETTER.finditer(text)}


def _id_fails(
    rules: list[Rule], letters: dict[str, str], owners: dict, rules_name: str
) -> list[str]:
    """FAIL lines for unknown letters, letters of another note, and duplicate ids."""
    fails: list[str] = []
    seen: dict[str, Rule] = {}
    for rule in rules:
        if rule.id[0] not in letters:
            fails.append(f"FAIL {rule.note.name}: letter {rule.id[0]} not in {rules_name}")
        owner, base = owners.get(rule.id[0]), rule.note.stem.removesuffix(SUPERSEDED)
        if owner and owner != base:
            fails.append(f"FAIL {rule.note.name}: ^{rule.id} uses letter {rule.id[0]} of {owner}")
        if rule.id in seen:
            fails.append(
                f"FAIL {rule.note.name}: duplicate id {rule.id} at line {rule.line}"
                f" (also {seen[rule.id].note.name}:{seen[rule.id].line})"
            )
        seen.setdefault(rule.id, rule)
    return fails


def check(vault: Path, rules_file: Path) -> list[str]:
    """FAIL lines for the pattern notes of the vault. Empty when all is consistent."""
    letters = declared_letters(rules_file)
    fails: list[str] = []
    rules: list[Rule] = []
    for note in sorted((vault / PATTERNS).glob("*.md")):
        found, problems = parse_rules(note)
        rules += found
        fails += problems
        if note.stem.endswith(SUPERSEDED):
            fails += parse_superseded(note)[1]
    stems = [n.stem for n in (vault / PATTERNS).glob("*.md") if not n.stem.endswith(SUPERSEDED)]
    owners = {
        letter: next((s for s in stems if s == name or s.startswith(name + "-")), None)
        for letter, name in letters.items()
    }  # no owner: a `pitfalls.md` letter, kept when a rule moves out
    fails += _id_fails(rules, letters, owners, rules_file.name)
    active = {r.id for r in rules if not r.superseded}
    for rule in rules:
        if rule.target and rule.target not in active:
            fails.append(
                f"FAIL {rule.note.name}: ^{rule.id} supersede target ^{rule.target}"
                f" is not an active rule at line {rule.line}"
            )
    return list(dict.fromkeys(fails))


@dataclass
class Repo:
    """An active project: its note slug and its local clone."""

    slug: str
    path: Path


FRONT = re.compile(r"^(status|path|repo):\s*(.*?)\s*$")
REMOTE = re.compile(r"^(?:[a-z+]+://)?(?:[^@/]+@)?([^/:]+)[:/](.+?)(?:\.git)?/*$")
LOG_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})-")


def _front(note: Path) -> dict[str, str]:
    """`status:`, `path:` and `repo:` of the frontmatter of a project note."""
    out: dict[str, str] = {}
    lines = note.read_text(encoding="utf-8").splitlines()
    if lines and lines[0].strip() == "---":
        for line in lines[1:]:
            if line.strip() == "---":
                break
            m = FRONT.match(line)
            if m:
                out[m.group(1)] = m.group(2).strip("\"'")
    return out


def _same_remote(path: Path, url: str) -> bool:
    """True when the `origin` of `path` names the same host/owner/repo as `url`.

    Scheme, `.git` and case are ignored.
    """
    try:
        done = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=path,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    a, b = REMOTE.match(done.stdout.strip().lower()), REMOTE.match(url.strip().lower())
    return done.returncode == 0 and a is not None and b is not None and a.groups() == b.groups()


def _recent_log(vault: Path, slug: str, days: int) -> bool:
    """True when a session log of the project is dated within the last `days` days."""
    limit = date.today() - timedelta(days=days)
    for log in (vault / "inbox/daily/implementation" / slug).glob("*.md"):
        m = LOG_DATE.match(log.name)
        if m:
            try:
                if date.fromisoformat(m.group(1)) >= limit:
                    return True
            except ValueError:
                continue
    return False


def _project_path(front: dict[str, str], slug: str, lab_root: Path) -> tuple[Path, str]:
    """The local path of a project, and the skip label to use when it is missing."""
    if not front.get("path"):
        return lab_root / slug, f"no-path {slug}"
    # `$LAB_ROOT/<dir>` is portable across machines; `~/` and absolute paths still work
    raw = (
        str(front["path"]).replace("${LAB_ROOT}", str(lab_root)).replace("$LAB_ROOT", str(lab_root))
    )
    path = Path(raw).expanduser()
    if not path.is_dir():  # an absolute path may name a clone of another machine
        found = next((c for c in (lab_root / path.name, lab_root / slug) if c.is_dir()), None)
        # a folder with the same name may be another repo:
        # when the note has `repo:`, `origin` must match it
        if found and (not front.get("repo") or _same_remote(found, front["repo"])):
            path = found
    return path, f"not-cloned {slug} {front['path']}"


def _note_repo(
    note: Path, lab_root: Path, skipped: Counter[str], warns: list[str] | None
) -> Repo | None:
    """The cloned repo of an active project note, or None (the reason goes to `skipped`)."""
    slug = note.stem
    try:
        front = _front(note)
    except (OSError, UnicodeDecodeError):
        skipped["unreadable"] += 1
        if warns is not None:
            warns.append(f"WARN unreadable {slug}")
        return None
    if front.get("status") != "active":
        return None
    path, missing = _project_path(front, slug, lab_root)
    if not path.is_dir():
        skipped[missing.split()[0]] += 1
        if warns is not None:
            warns.append(f"WARN {missing}")
        return None
    if not (path / ".git").exists():
        skipped["not-cloned"] += 1
        return None
    return Repo(slug, path)


def _activity(vault: Path, repo: Repo, days: int) -> Literal["active", "dormant", "git-error"]:
    """Whether a repo has a commit or a session log within the last `days` days."""
    try:
        done = subprocess.run(
            ["git", "log", "-1", "--all", "--format=%H", f"--since={days}.days"],
            cwd=repo.path,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "git-error"
    if done.returncode != 0:
        return "git-error"
    if done.stdout.strip() or _recent_log(vault, repo.slug, days):
        return "active"
    return "dormant"


def active_repos(
    vault: Path,
    lab_root: Path,
    days: int,
    dormant: list[Repo] | None = None,
    warns: list[str] | None = None,
) -> tuple[list[Repo], Counter[str]]:
    """Repos of the `status: active` notes that pass the activity rule, and the skipped ones."""
    repos: list[Repo] = []
    skipped: Counter[str] = Counter()
    seen: set[Path] = set()
    for note in sorted((vault / "projects").glob("*.md")):
        repo = _note_repo(note, lab_root, skipped, warns)
        if repo is None:
            continue
        key = repo.path.resolve()
        if key in seen:
            continue
        seen.add(key)
        state = _activity(vault, repo, days)
        if state == "active":
            repos.append(repo)
        elif state == "dormant":
            skipped["dormant"] += 1
            if dormant is not None:
                dormant.append(repo)
        else:
            skipped["git-error"] += 1
    return repos, skipped


MARKER = "<!-- pattern-drift:^{} -->"


def _section(lines: list[bytes]) -> list[str]:
    """The `## ` heading each line sits under ('' before the first)."""
    heading, out = "", []
    for raw in lines:
        m = H2.match(raw.decode("utf-8", "replace").rstrip("\r\n"))
        if m:
            heading = m.group(1)
        out.append(heading)
    return out


def _open_markers(roadmap: Path) -> list[str]:
    """Ids of the `pattern-drift` markers under a `## Next` heading (empty if unreadable)."""
    try:
        lines = roadmap.read_bytes().splitlines(keepends=True)
    except OSError:
        return []
    found = []
    for raw, heading in zip(lines, _section(lines)):
        m = re.search(rb"<!-- pattern-drift:\^(\w+) -->", raw)
        if m and heading == "Next":
            found.append(m.group(1).decode())
    return found


def _close_task(
    roadmap: Path, lines: list[bytes], marked: list[int], sections: list[str]
) -> Literal["closed", "kept", "none"]:
    """Delete the marked lines under `## Next`; keep the file as is when there are none."""
    under_next = [i for i in marked if sections[i] == "Next"]
    if not under_next:
        return "kept" if marked else "none"
    for i in reversed(under_next):
        del lines[i]
    roadmap.write_bytes(b"".join(lines))
    return "closed"


def _task_line(sup: Superseded, outcome: Outcome, eol: bytes) -> bytes:
    """The ROADMAP line that asks to migrate from the superseded rule."""
    reason = sup.reason if len(sup.reason) <= 80 else sup.reason[:79].rstrip() + "…"
    files = ", ".join(f"`{f}`" for f in outcome.files)
    return (
        f"- Migrate: ^{sup.id} → ^{sup.by} ({reason}) in {files} {MARKER.format(sup.id)}".encode()
        + eol
    )


def _insert_task(lines: list[bytes], sections: list[str], task: bytes, eol: bytes) -> None:
    """Add the task at the end of the `## Next` section, which is created when missing."""
    start = next(
        (
            i
            for i, raw in enumerate(lines)
            if H2.match(raw.decode("utf-8", "replace").rstrip("\r\n")) and sections[i] == "Next"
        ),
        None,
    )
    if start is None:
        if lines and not lines[-1].endswith((b"\n", b"\r")):
            lines[-1] += eol
        lines += [eol, b"## Next" + eol, task] if lines else [b"## Next" + eol, task]
        return
    end = start + 1
    while end < len(lines) and sections[end] == "Next":
        end += 1
    while end - 1 > start and not lines[end - 1].strip():
        end -= 1
    if not lines[end - 1].endswith((b"\n", b"\r")):
        lines[end - 1] += eol
    lines.insert(end, task)


def apply_task(
    roadmap: Path, sup: Superseded, outcome: Outcome
) -> Literal["opened", "closed", "kept", "none"]:
    """Open (match) or close (verified absent) the migration line of `sup` in `roadmap`.

    Never rewrites another line.
    """
    data = roadmap.read_bytes()
    lines = data.splitlines(keepends=True)
    marker = MARKER.format(sup.id).encode()
    marked = [i for i, raw in enumerate(lines) if marker in raw]
    sections = _section(lines)
    if outcome.state == "incomplete":
        return "kept" if marked else "none"
    if outcome.state == "absent":
        return _close_task(roadmap, lines, marked, sections)
    if marked:
        return "kept"
    eol = b"\r\n" if b"\r\n" in data else b"\n"
    _insert_task(lines, sections, _task_line(sup, outcome, eol), eol)
    roadmap.write_bytes(b"".join(lines))
    return "opened"


@dataclass
class Tally:
    """Counters of one scan."""

    matches: int = 0
    opened: int = 0
    closed: int = 0
    incomplete: int = 0
    modified: list[str] = field(default_factory=list)


def _outcome(repo: Repo, sup: Superseded) -> Outcome | None:
    """The detect result of a superseded rule in a repo, or None when it has no detect."""
    if sup.detect_error:
        return Outcome("incomplete", [], f"invalid detect: {sup.detect_error}")
    if sup.detect is None:
        return None
    return evaluate(repo.path, sup.detect)


def _scan_repo(repo: Repo, sups: list[Superseded], tally: Tally, skipped: Counter[str]) -> None:
    """Evaluate each superseded rule in one repo and update its ROADMAP.md."""
    roadmap = repo.path / ".claude/memory/ROADMAP.md"
    for sup in sups:
        outcome = _outcome(repo, sup)
        if outcome is None:
            continue
        if outcome.state == "incomplete":
            tally.incomplete += 1
            print(f"incomplete {repo.slug} ^{sup.id} {outcome.reason}")
            continue
        tally.matches += outcome.state == "match"
        if not roadmap.is_file():
            if outcome.state == "match":
                print(f"WARN no ROADMAP {repo.slug} ^{sup.id}")
            continue
        try:
            action = apply_task(roadmap, sup, outcome)
        except OSError as exc:
            print(f"WARN unwritable {repo.slug} ROADMAP.md: {exc.strerror}")
            skipped["unwritable"] += 1
            break
        if action in ("opened", "closed"):
            tally.opened += action == "opened"
            tally.closed += action == "closed"
            print(f"{action} {repo.slug} ^{sup.id}")
            if repo.slug not in tally.modified:
                tally.modified.append(repo.slug)


def _load_superseded(vault: Path) -> list[Superseded]:
    """The superseded rules of every `-superseded` note; unreadable notes give a WARN line."""
    sups: list[Superseded] = []
    for note in sorted((vault / PATTERNS).glob(f"*{SUPERSEDED}.md")):
        try:
            sups += parse_superseded(note)[0]
        except (OSError, UnicodeDecodeError):
            print(f"WARN unreadable {note.name}")
    return sups


def _print_dormant(dormant: list[Repo]) -> None:
    """List the open tasks of dormant repos for the digest (read-only, never closed)."""
    for repo in dormant:
        for line in _open_markers(repo.path / ".claude/memory/ROADMAP.md"):
            print(f"dormant {repo.slug} ^{line}")


def scan(vault: Path, lab_root: Path, days: int) -> str:
    """Open or close the migration tasks of every active repo.

    Print one line per action and return the summary.
    """
    dormant: list[Repo] = []
    warns: list[str] = []
    repos, skipped = active_repos(vault, lab_root, days, dormant, warns)
    if warns:
        print("\n".join(warns))
    sups = _load_superseded(vault)
    tally = Tally()
    for repo in repos:
        _scan_repo(repo, sups, tally, skipped)
    _print_dormant(dormant)
    for slug in tally.modified:
        print(f"modified {slug} (ROADMAP.md, not committed)")
    reasons = ", ".join(f"{k}: {v}" for k, v in sorted(skipped.items()))
    skip = f"skipped {sum(skipped.values())}" + (f" ({reasons})" if reasons else "")
    return (
        f"scanned {len(repos)} repos · {skip} · matches {tally.matches}"
        f" · opened {tally.opened} · closed {tally.closed} · incomplete {tally.incomplete}"
    )


def _parse_options(args: list[str]) -> dict[str, Path] | None:
    """The `--flag value` pairs of a command line, or None when it is not valid."""
    if not args or args[0] not in ("check", "scan"):
        return None
    flags = ("--vault", "--rules") if args[0] == "check" else ("--vault", "--lab-root")
    rest = args[1:]
    options: dict[str, Path] = {}
    while rest:
        if rest[0] not in flags or len(rest) < 2:
            return None
        options[rest[0]] = Path(rest[1])
        rest = rest[2:]
    return options


def _run_check(vault: Path, rules_file: Path) -> int:
    """Print the FAIL lines of `check`, or the number of rules. Return the exit code."""
    if not rules_file.is_file():
        logger.error("no rules file {}", rules_file)
        return 2
    fails = check(vault, rules_file)
    if fails:
        print("\n".join(fails))
        return 1
    total = sum(len(parse_rules(n)[0]) for n in (vault / PATTERNS).glob("*.md"))
    print(f"OK {total} rules")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Run the `check` or `scan` command."""
    args = sys.argv[1:] if argv is None else argv
    options = _parse_options(args)
    if options is None:
        print(__doc__, file=sys.stderr)
        return 2
    settings = Settings()
    vault = options.get("--vault", settings.brain_path)
    if vault is None or not (vault / PATTERNS).is_dir():
        logger.error("no vault with {} (give --vault or set BRAIN_PATH)", PATTERNS)
        return 2
    if args[0] == "scan":
        print(scan(vault, options.get("--lab-root", settings.lab_root), settings.active_days))
        return 0
    return _run_check(vault, options.get("--rules", settings.rules_file))


if __name__ == "__main__":
    sys.exit(main())
