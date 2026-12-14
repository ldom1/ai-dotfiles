#!/usr/bin/env python3
"""Backfill an existing memory markdown file with structure added to its template since init.

Usage: merge-memory-md.py <template-path> <dest-path>
Prints "changed" or "unchanged" and writes dest-path in place if changed.
Never touches existing content — only adds a missing frontmatter block, top-level
frontmatter keys present in the template but absent from dest (appended at the end
of the block), and "## Section" headers present in the template but absent from dest.
"""

import re
import sys
from pathlib import Path

FRONTMATTER = re.compile(r"^---\n.*?\n---\n", re.DOTALL)
KEY_RE = re.compile(r"^([A-Za-z_][\w-]*):", re.MULTILINE)
HEADER_RE = re.compile(r"^(## .+)$", re.MULTILINE)


def merge_frontmatter(tpl: str, dest: str) -> tuple[str, bool]:
    """Add the template frontmatter block, or its missing top-level keys, to dest."""
    frontmatter = FRONTMATTER.match(tpl)
    if not frontmatter:
        return dest, False
    if not dest.startswith("---\n"):
        return frontmatter.group(0) + "\n" + dest, True
    dest_fm = FRONTMATTER.match(dest)
    if not dest_fm:
        return dest, False
    have = set(KEY_RE.findall(dest_fm.group(0)))
    new_lines = [
        line
        for line in frontmatter.group(0).splitlines()
        if (m := KEY_RE.match(line)) and m.group(1) not in have
    ]
    if not new_lines:
        return dest, False
    end = dest_fm.end() - len("---\n")
    return dest[:end] + "\n".join(new_lines) + "\n" + dest[end:], True


def merge_headers(tpl: str, dest: str) -> tuple[str, bool]:
    """Append the template "## " headers that dest lacks."""
    dest_headers = set(HEADER_RE.findall(dest))
    missing = [h for h in HEADER_RE.findall(tpl) if h not in dest_headers]
    if not missing:
        return dest, False
    if not dest.endswith("\n"):
        dest += "\n"
    for header in missing:
        dest += f"\n{header}\n<!-- added by ai-dotfiles upgrade -->\n"
    return dest, True


def main(tpl_path: str, dest_path: str) -> None:
    """Merge the template into dest_path and print "changed" or "unchanged"."""
    tpl = Path(tpl_path).read_text(encoding="utf-8")
    dest = Path(dest_path).read_text(encoding="utf-8")
    dest, fm_changed = merge_frontmatter(tpl, dest)
    dest, headers_changed = merge_headers(tpl, dest)
    if fm_changed or headers_changed:
        Path(dest_path).write_text(dest, encoding="utf-8")
        print("changed")
    else:
        print("unchanged")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
