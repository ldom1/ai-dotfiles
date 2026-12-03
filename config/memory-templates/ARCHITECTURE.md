---
type: architecture
updated:          # last rewrite of this file (any section)
last_verified:    # last check of the diagram against the code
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
<!-- One Mermaid flowchart per view. Portable syntax only: flowchart, subgraph, [], ([]), [()], |label|.
     No @{ shape }, icons, architecture-beta or C4. Aim for ≤ 15 nodes; split into views beyond.
     The block does not count toward the ~300-word budget. -->
