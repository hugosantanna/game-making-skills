---
name: match-historical-camera
description: Solve a perspective camera for a historical photograph using measured 3D landmarks and reserved pixel checks. Use for matching a Blender view or diagnosing assumptions about lens, framing and scale.
---

# Match a historical camera

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

> $match-historical-camera Recover this street view and keep five points out of the fit.

Verify image bytes, orientation, border and crop. Work in the original pixel frame, x right and y down from the top left. Do not fit paintings or use a modern photograph as proof of a vanished building. When there is no perspective photograph, report the gap and use plan or section checks.

Pick wall joints or survey marks whose physical depth is known. Avoid shadows, balcony fronts mistaken for wall corners and points concealed by signs. Record estimated intersections as such. Distribute controls across the field and depth. Reserve points before solving. Never optimize against the reserved checks.

## Solve

Use NumPy and SciPy. A blueprint needs `unit` equal to `m` and `anchors` mapping labels to [x,y,z]. A source index keyed by ID needs a `photograph` kind with `sha256` and `size_px` [width,height]. Write camera JSON with:

- `source` ID, `eye_m` [x,y,z], `yaw_pitch_roll_deg` [yaw from +Y toward +X, pitch up, roll about local Z]. Camera looks down local −Z.
- `principal_px` [cx,cy], positive `focal_px`, boolean `solve_focal`, `range_px` [low,high]. Start near the image center unless crop or lens shift is justified. Use fixed focal length for coplanar points. Explain assumed square pixels and unmodeled distortion in `assumptions`.
- `fit` and `check` as disjoint label → [x,y] mappings, at least six and two respectively. Set `fit_limit_px` for control RMS and `check_limit_px` for maximum reserved error before running.

```sh
python scripts/camera.py marks.json blueprint.json sources.json camera.json
```

Check the solved eye height, axes (columns in world space), focal length and fit from several plausible starts. Reject implausible poses. Pass the camera file unchanged to the renderer. Test reserved points on reopened geometry. A single view cannot establish absolute scale.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
