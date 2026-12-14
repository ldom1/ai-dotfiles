#!/usr/bin/env python3
"""Check a /capture session log against the capture skill format.

Usage: check_log.py <log.md> [--vault <BRAIN_PATH>]
Prints one `FAIL <check>: <detail>` line per problem, or `OK`.
Exit 0 = OK, 1 = at least one FAIL, 2 = usage error.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

LOOKUP_ONLY = "Lookup/Q&A only. No files modified."
ORDER = [
    "Owner recall",
    "Goal",
    "Changes",
    "Commands/tests",
    "Follow-ups",
    "Ontologie",
    "Coverage",
    "Harness changes",
    "Metrics",
]
# Ontologie: the capture step "Ontologie" is never skipped; the line names the elements,
# or none with the list checked.
# Owner recall: the owner's own lines from capture step 0 (memory of the session, written
# without rereading).
REQUIRED = {"Owner recall", "Changes", "Follow-ups", "Ontologie"}
# SOP: capture step 3c links each SOP the session created or updated, one line per SOP.
REPEATABLE = {"Pitfall hit", "SOP"}
NAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9.]+(?:-[a-z0-9.]+)*\.md$")
LABEL_RE = re.compile(r"^\*\*([^*]+?):\*\*")
QUALIFIER_RE = re.compile(r"\s*\(.*\)$")
LINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
FENCE_RE = re.compile(r"^```.*?^```", re.MULTILINE | re.DOTALL)
CODE_RE = re.compile(r"`[^`\n]*`")
# Same row regex as scripts/harness-metrics.py (separate plugins, no shared import):
# keep both in sync.
COVERAGE_LABEL_RE = re.compile(r"^\*\*Coverage\b[^*]*:\*\*")
COVERAGE_RE = re.compile(r"^\*\*Coverage:\*\* note=\d+ live/code=\d+ wrong=\d+ vault=\d+ repo=\d+$")
ROW_RE = re.compile(r"^- (.+?) · (.+?) · expected: (.+?) · check: (.+?)(?: · (verdict: .+))?$")


def vault_stems(vault: Path) -> set[str]:
    """Return the file stems of every .md note in the vault, skipping hidden folders."""
    stems: set[str] = set()
    for _root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        stems.update(f[:-3] for f in files if f.endswith(".md"))
    return stems


def bad_harness_rows(text: str) -> list[str]:
    """FAIL lines for `- ` rows under `**Harness changes:**` that harness-metrics cannot parse."""
    fails, topic, in_rows, fenced = [], "", False, False
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("```"):
            fenced = not fenced
        elif fenced:
            continue
        elif line.startswith("## "):
            topic, in_rows = line[3:].strip(), False
        elif line.startswith("**Harness changes:**"):
            in_rows = True
        elif LABEL_RE.match(line):
            in_rows = False
        elif in_rows and line.startswith("- ") and not ROW_RE.match(line):
            fails.append(f"harness row: {topic}: line {n}")
    return fails


def recall_text(block: str) -> str:
    """Text after `**Owner recall:**`, on its line and the following lines up to the next label."""
    lines = block.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("**Owner recall:**"))
    text = [lines[start].removeprefix("**Owner recall:**")]
    for line in lines[start + 1 :]:
        if LABEL_RE.match(line):
            break
        text.append(line)
    return "".join(text).strip()


def _section_count_fails(found: list[str], topic: str) -> list[str]:
    """FAIL lines for a section that repeats or a required section that is missing."""
    fails = []
    for label in ORDER:
        count = found.count(label)
        if count > 1 or (count == 0 and label in REQUIRED):
            fails.append(f"section: '{label}' appears {count} times in '{topic}'")
    return fails


def _block_fails(block: str) -> list[str]:
    """FAIL lines for one `## <topic>` block: labels, required sections, recall, order."""
    topic = block.splitlines()[0].strip()
    labels = [
        QUALIFIER_RE.sub("", m.group(1).strip())
        for line in block.splitlines()
        if (m := LABEL_RE.match(line))
    ]
    fails = [
        f"extra section: '{label}' in '{topic}'"
        for label in labels
        if label not in ORDER and label not in REPEATABLE
    ]
    found = [label for label in labels if label in ORDER]
    fails.extend(_section_count_fails(found, topic))
    if "Owner recall" in found and not recall_text(block):
        fails.append(f"owner recall: empty in '{topic}'; paste the owner's lines from step 0")
    if any(re.fullmatch(r"\*\*Ontologie:\*\*\s*", line) for line in block.splitlines()):
        fails.append(
            f"ontologie: empty in '{topic}'; list the elements or write none (checked: ...)"
        )
    if found != sorted(found, key=ORDER.index):
        fails.append(f"order: '{topic}' has {', '.join(found)}; expected order {', '.join(ORDER)}")
    return fails


def _link_fails(prose: str, vault: Path | None) -> list[str]:
    """FAIL lines for wikilinks that carry a path, or (with a vault) match no note."""
    stems = vault_stems(vault) if vault else None
    fails = []
    for target in (t.strip() for t in LINK_RE.findall(prose)):
        if "/" in target or target.endswith(".md"):
            fails.append(f"folder link: [[{target}]]; use [[<filename>]]")
        elif stems is not None and target not in stems:
            fails.append(f"broken link: [[{target}]] matches no vault note")
    return fails


def check(path: Path, vault: Path | None = None) -> list[str]:
    """Return one FAIL detail per format problem in the session log; empty when it passes."""
    fails: list[str] = []
    if not NAME_RE.match(path.name):
        fails.append(f"filename: {path.name} is not YYYY-MM-DD-<topic>.md")
    text = path.read_text(encoding="utf-8")
    if text.strip() == LOOKUP_ONLY:
        return fails
    prose = CODE_RE.sub("", FENCE_RE.sub("", text))
    blocks = re.split(r"^## ", prose, flags=re.MULTILINE)[1:]
    if not blocks:
        fails.append("structure: no '## <topic>' block")
    for block in blocks:
        fails.extend(_block_fails(block))
    coverage = "'**Coverage:** note=<n> live/code=<n> wrong=<n> vault=<n> repo=<n>'"
    fails.extend(
        f"coverage: '{line}' is not {coverage}"
        for line in FENCE_RE.sub("", text).splitlines()
        if COVERAGE_LABEL_RE.match(line) and not COVERAGE_RE.match(line)
    )
    fails.extend(bad_harness_rows(text))
    fails.extend(_link_fails(prose, vault))
    return list(dict.fromkeys(fails))


def main(argv: list[str] | None = None) -> int:
    """Check the log named on the command line, print FAIL lines or OK and return the exit code."""
    parser = argparse.ArgumentParser(description="Check a capture session log.")
    parser.add_argument("log", type=Path)
    parser.add_argument("--vault", type=Path, help="vault root: also check that wikilinks resolve")
    args = parser.parse_args(argv)
    if not args.log.is_file():
        print(f"error: {args.log} is not a file", file=sys.stderr)
        return 2
    if args.vault and not args.vault.is_dir():
        print(f"error: {args.vault} is not a directory", file=sys.stderr)
        return 2
    fails = check(args.log, args.vault)
    for fail in fails:
        print(f"FAIL {fail}")
    if not fails:
        print("OK")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
