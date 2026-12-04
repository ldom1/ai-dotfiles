---
type: architecture
updated:          # last rewrite of this file (any section)
last_verified:    # last check of the views against the code
views:            # folder of the views: architecture, or vault:resources/knowledge/<domain>/architecture
refresh:          # command run from the repo root, or vault:<path>.md runbook Claude follows; empty for hand-written views
source_repos: []  # vault slugs (config/brain-projects.tsv); a cross-repo view lists its peers too
key_files: {}     # per slug: files or folders/ that define the diagram, e.g. {my-repo: [compose.yaml, app/]}
commits: {}       # per slug: 12-char sha from `git rev-parse --short=12 HEAD`, quoted, e.g. {my-repo: "12070d2a4f1e"}
---

# Architecture
<!-- keep this file under ~300 words -->
<!-- one fact per line, ≤ 20 words, active voice -->

<!-- Durable structure only, rewritten in place when it changes. Decisions and their reasons go to DECISIONS.md;
     the short module map for humans lives in AGENTS.md ## Architecture. -->

## Stack
<!-- Languages, frameworks, key dependencies -->

## Key Modules
<!-- Top-level components and their responsibilities -->

## Data Flow
<!-- How data moves through the system -->

## Invariants
<!-- What must stay true (contracts, ordering, security boundaries) -->

## Diagram
<!-- The views are Mermaid files in `views:`: the source Claude reads. The SVGs drawn from them are the docs.
     <view>.mmd: portable syntax only: flowchart, subgraph, [], ([]), [()], |label|, classDef focus on 1-2 nodes.
     No @{ shape }, icons, architecture-beta, C4 or versions (versions go to tables).
     overview.mmd: ≤ 9 nodes. A detail view: ≤ 24 nodes, a hard limit per file; beyond, split it by subgraph into two files, no node lost.
     <view>.svg: drawn by diagram-design in /capture; never edit it by hand.
     List one line per view, then embed the overview SVG. In the vault, the SVG is <slug>-<view>.svg, embedded as ![[<slug>-overview.svg]].
     This section does not count toward the ~300-word budget. -->
- [overview](../../architecture/overview.mmd): <what the view shows>

![overview](../../architecture/overview.svg)
