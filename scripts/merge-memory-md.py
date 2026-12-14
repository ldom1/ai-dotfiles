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

tpl_path, dest_path = sys.argv[1], sys.argv[2]
tpl = open(tpl_path).read()
dest = open(dest_path).read()
changed = False

frontmatter = re.match(r"^---\n.*?\n---\n", tpl, re.DOTALL)
if frontmatter and not dest.startswith("---\n"):
    dest = frontmatter.group(0) + "\n" + dest
    changed = True
elif frontmatter:
    dest_fm = re.match(r"^---\n.*?\n---\n", dest, re.DOTALL)
    if dest_fm:
        key_re = re.compile(r"^([A-Za-z_][\w-]*):", re.MULTILINE)
        have = set(key_re.findall(dest_fm.group(0)))
        new_lines = [
            line
            for line in frontmatter.group(0).splitlines()
            if (m := key_re.match(line)) and m.group(1) not in have
        ]
        if new_lines:
            end = dest_fm.end() - len("---\n")
            dest = dest[:end] + "\n".join(new_lines) + "\n" + dest[end:]
            changed = True

tpl_headers = re.findall(r"^(## .+)$", tpl, re.MULTILINE)
dest_headers = set(re.findall(r"^(## .+)$", dest, re.MULTILINE))
missing = [h for h in tpl_headers if h not in dest_headers]
if missing:
    if not dest.endswith("\n"):
        dest += "\n"
    for header in missing:
        dest += f"\n{header}\n<!-- added by ai-dotfiles upgrade -->\n"
    changed = True

if changed:
    open(dest_path, "w").write(dest)
    print("changed")
else:
    print("unchanged")
