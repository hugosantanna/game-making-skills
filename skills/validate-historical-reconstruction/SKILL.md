---
name: validate-historical-reconstruction
description: Audit historical scene reconstruction against plans, photo landmarks and real saved geometry. Use to calculate reserved camera errors and build a private, offline render comparison with a verified original.
---

# Validate a historical reconstruction

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

> $validate-historical-reconstruction Check this saved building against the original view and list what remains uncertain.

Start with the scope, source dates, control selection and tolerances. Check dimensions, phase and orientation against the plan. For a plan-only model compare vertices, independent spans and sections after reopening. Report photo alignment as unavailable. Never substitute a generated view for a missing photograph.

For a camera study, reopen the model and project real mesh vertices. Measure in original image pixels. Check that control points and reserved landmarks are disjoint. Preserve failed runs. After adjusting geometry from a reserved point, disclose the reuse and seek a fresh test.

## Offline comparison

```sh
python scripts/review.py camera.json model review
```

Supply a camera with `fit` and `check` mappings from landmark IDs to pixel pairs, `fit_rms_px`, `check_limit_px`, `assumptions` and a `photo` record containing `size_px`, `sha256`, `url`, `locator`, `credit` and `limitations`. Use public metadata only. The model folder must contain `Corner.blend`, `matched.png`, `corner.png` and `measurement.json`. Record file digests in `camera_sha256`, `master_sha256` and `images` (matched and corner), and `projected` by ID as [x,y,positive depth].

The helper checks hashes, frame bounds, maximum reserved error and agreement of the two control RMS estimates within 0.05 px. A numeric failure writes a report and exits nonzero. Inspect `review/residuals.json` and open `review/index.html`. Choose **Matched camera**, load the exact original locally, toggle landmarks and sweep opacity. Check roofline, occlusion, storeys, curb, text and materials. Log visible differences even if the numeric result passes.

Report scale uncertainty, omitted features, source dates and whether a second independent view was tested. The page embeds rendered images and source metadata. Keep the original private.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
