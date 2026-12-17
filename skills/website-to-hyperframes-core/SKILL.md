---
name: website-to-hyperframes-core
description: "Conventions and workflow for the promotional HyperFrames videos of any project (ai-dotfiles, notion-pilot, epidemie-des-mots, clawvis): folder layout, pinned CLI, brief, manifest of scenes to features, check before render, MP4 and GIF delivery, staleness rule and owner review. Use when the user asks to make, update, re-render or check a promo video, a README video or a landing-page film, or when a release changes a feature that a video shows."
user-invocable: true
---

# website-to-hyperframes-core

Make or update a short promotional video with [HyperFrames](https://hyperframes.heygen.com) (HTML compositions rendered to MP4). This skill holds the conventions every project follows. The HyperFrames skills (`hyperframes`, `hyperframes-cli`, `hyperframes-registry`, `media-use`, `reverse-any-video`) hold the authoring rules.

## Prerequisites

- The HyperFrames skills are installed. If not, run `npx hyperframes@<pin> init <scratch> --non-interactive` once: it installs them for every agent on the machine (ai-dotfiles gitignores them).
- Node and `ffmpeg` are on `PATH`.

## Layout (in the project repo)

```
promotion/video/
├── <project>.json              brand profile (palette, typography, tone, CTA)
├── package.json                pins the hyperframes CLI: exact version, no ^ or ~
├── package-lock.json           committed
└── hyperframes/
    ├── _shared/                optional: design system CSS and fonts shared by the films
    ├── sync-shared.sh          optional: copies _shared/ into each film's assets/
    └── <project>-<film>/       one folder per film
        ├── BRIEF.md            intent, audience, beat sheet
        ├── manifest.yaml       reference version, duration, scenes → features, outputs
        ├── index.html          the composition
        ├── hyperframes.json
        ├── meta.json
        └── assets/             logos and media (generated ones are gitignored)
```

Gitignore: `promotion/video/node_modules/`, `out.mp4`, `snapshots/`, and generated `assets/`. The delivered files (MP4, GIF, poster) go where their reader takes them (a README: `docs/media/`; an app: its public folder) and are committed.

## manifest.yaml

```yaml
film: <project>-<film>
hyperframes: 0.10.46          # same as package.json
reference:                    # the release the video shows
  version: v0.30.0
  commit: 185b26238132        # 12-char sha
duration_s: 48
outputs:
  mp4: docs/media/<name>.mp4
  gif: docs/media/<name>.gif   # omit when there is no GIF
  gif_max_mb: 5
scenes:
  - id: <scene-id>
    start_s: 0
    end_s: 4
    shows: "<one line: what the viewer sees>"
    features: [<feature names, as the README or the docs name them>]
    sources: ["README.md#the-loop", "README.md#what-is-inside"]
```

Each scene lists the features it shows and the doc sections that describe them. The staleness rule reads this list.

## Workflow

1. **Brand profile.** Read `promotion/video/<project>.json`. If it is missing, write it first.
2. **Brief.** Write or update `BRIEF.md`: intent, audience, one line per beat. Ask the owner to confirm the beats before the composition.
3. **Composition.**
   - New film from a web page: `/website-to-hyperframes` (capture), then `/hyperframes`.
   - Lost composition, MP4 still delivered: `/reverse-any-video` on the MP4, then edit the scenes that changed. Its scored diff and cloud render need a HyperFrames Pro sign-in (`npx hyperframes auth status`). Without it, rebuild by eye from `ffmpeg` frames of the MP4 at the beat times, compare them with `snapshot` frames, and say so in `REVERSE.md`.
   - Edit: change only the scenes the manifest marks stale.
4. **Check.** From the film folder: `npx hyperframes check`. It must report 0 errors: a lint error switches off the layout and contrast audits, so a run with errors verified nothing. Then `npx hyperframes snapshot --at <beat times>` and look at each beat.
5. **Render.** `npx hyperframes render --quality high --output out.mp4`.
6. **GIF** (when `outputs.gif` is set): `ffmpeg` with a palette (`palettegen`, then `paletteuse`). Start at 12 fps and 960 px wide. If the file is above `gif_max_mb`, lower the fps, then the width, and render the GIF again.
7. **Review.** Do not replace the delivered files yet. Put `out.mp4` and the GIF next to the film folder (gitignored), write a review item in the vault `inbox/review/` with the paths, the manifest diff and the snapshot frames. The owner validates. Then copy the files to `outputs`, update `reference` in the manifest, and commit.

Run the CLI from `promotion/video/` after `npm ci` (`npx` then uses the pinned version in `node_modules/`), never a floating `npx hyperframes@latest`.

## Staleness rule

A video is stale when a release adds, removes or renames a feature listed in a scene's `features`, or changes a section listed in its `sources`.

- Check it at the end of a session that changed such a feature (`/capture` step 3b) and before a release: compare the manifest with the diff since `reference.commit`.
- Report one line: `vidéo : à jour` or `vidéo : périmée (<scene>: <reason>)`.
- A stale video gets a review item, never an automatic render: the owner decides when to re-render.
