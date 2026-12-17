# ai-dotfiles-workflow — brief

**Intent.** Show, in under a minute, what ai-dotfiles does for a developer who runs AI coding agents: the vault memory, the automatic context at session start, Orca as the cockpit, the guards, and `/capture` closing the loop.
**Audience.** Developers who use Claude Code, Cursor or Vibe and read the README on GitHub.
**Where.** README top (GIF, ≤ 5 MB) and `docs/media/ai-dotfiles-workflow.mp4`.
**Reference.** v0.30.0. Replaces the v0.17.0 video (ai-dotdeck, tmux), whose composition was lost: recovered with `reverse-any-video`, then edited.

## Beats

| # | Time | Beat | Change from v0.17.0 |
|---|---|---|---|
| 1 | 0–4 s | Title: `ai-dotfiles` — The outer harness for AI coding agents | same |
| 2 | 4–11 s | Memory lives in an Obsidian vault: project notes, pitfalls | same |
| 3 | 11–19 s | Loaded automatically at session start, one hook per block: pitfalls, project note, ontology, domain map | v0.33.0: one hook per block, ontology line added |
| 4 | 19–28 s | Orca: one workspace per task. See every agent (Claude Code, Cursor, Vibe), its state and its questions | replaces ai-dotdeck (tmux sidebar) |
| 5 | 28–34 s | Steer, then check: commit scope, Stop check, local CI before push | new |
| 6 | 34–42 s | `/capture` writes the session into your vault | same |
| 7 | 42–46 s | Loop: Vault → session start → Orca (Claude · Cursor · Vibe) → /capture | ai-dotdeck node becomes Orca |
| 8 | 46–50 s | Install one skill alone: `/plugin marketplace add ldom1/ai-dotfiles` | new end card |

The Obsidian and terminal screens stay mock-ups: the repo is public, so no real vault screenshot.
