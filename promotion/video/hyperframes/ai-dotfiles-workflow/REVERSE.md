# Reverse notes

Source: `docs/media/ai-dotfiles-workflow.mp4` (v0.17.0, 1920x1080, 30 fps, 46.4 s, silent). Rebuilt in `index.html`, then edited to the 8 beats of `BRIEF.md` (50 s).

Rebuilt in HTML (no sub-asset cut from the original, no person on screen):

- Title card, caption style, progress bar, backdrop glow.
- Obsidian mock-ups (vault scene and split-screen scene), SessionStart terminal, `/capture` terminal, loop diagram.

New or changed against the original:

- Beat 3: `--- DOMAIN MAP: api ---` and one map line after the pitfalls.
- Beat 4: Orca mock-up replaces ai-dotdeck (text only, no logo).
- Beat 5: new "Steer, then check" terminal.
- Beat 7: `ai-dotdeck` node is `Orca`, sub-text `Claude · Cursor · Vibe`.
- Beat 8: new end card with the install command.

Approximate:

- The reverse-any-video session was not signed in to HyperFrames Pro, so `reverse start` printed only the probe. The frame-by-frame diff (`diff`, `cloud render`) was not run. Checked by eye against frames cut from the original with ffmpeg (same timestamps) and `snapshot`.
- `measure cuts` found no hard cut: scenes fade through the backdrop, rebuilt as 0.3 s fades.
- Fonts: Inter and JetBrains Mono (bundled) for the original's two faces. Glyphs such as the spinner dots of the original tmux sidebar are drawn as plain dots.
- Mock-up sizes, tree rows and colours are measured from original frames to a few pixels, not to the pixel.
- No sound, like the original.
