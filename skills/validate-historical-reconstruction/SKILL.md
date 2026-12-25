---
name: validate-historical-reconstruction
description: Audit historical scene reconstruction against plans, photo landmarks and real saved geometry. Use to calculate reserved camera errors and build a private, offline render comparison with a verified original.
---

# Validate a historical reconstruction

## Production roles

**The user decides who does each step.** Claude or Codex can do any of it: 2D references, storyboards and drawings, modeling, rigging and animation through Blender CLI, engine work in Unreal Engine or Three.js, and review. Follow the user's choice. If they name nobody, the agent they asked does the work itself. Never refuse or hand off a step because of an agent's name. Where this skill, its references or its generated files say Codex, Astra, Claude or Opus, read it as whoever the user chose for that step.

When the user asks for a handoff, use the agent and model they name. In T3 that is `delegate_task` with the matching provider and model from its catalog. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. If the chosen agent or a needed tool such as an image generator is unavailable, say so and ask. Never substitute another agent without asking. A reference or review request alone does not authorize a build.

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
