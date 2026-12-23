---
name: reconstruct-historical-map
description: Register a historical map, excavation plan or later survey to a metric grid and trace a local footprint. Use for scale, street alignment, coordinate frames and registration checks before modeling.
---

# Reconstruct a historical map

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

> $reconstruct-historical-map Register this scanned sheet and recover the corner footprint in metres.

Identify the actual sheet, edition, survey year, grid, orientation and unit. Look for a printed grid, benchmarks or measured baselines. Convert feet or other units to metres with a recorded factor. Use a local metric site grid for an excavation. Never feed geographic degrees to the affine fit.

1. Mark well-separated grid intersections around the site. Reserve at least one independently read point before fitting. Decide the maximum acceptable error from scale, line weight and scan quality.
2. Trace the target phase in perimeter order. Avoid mixing a modern setback with an older frontage. When using a later proxy, label it and explain the features assumed stable. Compare against another record where possible.
3. Place the origin at a recoverable point. For a rounded block use the intersection of the extended street walls and mark the far end of the frontage as `along`. Local +X follows this line, +Y is left, +Z up.

## Fit and inspect

Use NumPy. Supply a source index keyed by ID with `kind` set to `map` and `years`. In the survey JSON give `source` (ID), `crs`, `page_units` including page origin, `control` and `checks` (arrays of [[page x, page y], [east m, north m]]), `tolerance_m`, page points `origin` and `along`, an array of page points `trace` and text `assumptions`.

```sh
python scripts/survey.py survey.json sources.json site.json
```

Inspect the affine transform, local outline, span and residuals (controls then checks). Back-project a corner onto the original. A small grid error says nothing about a guessed rear wall. Split a warped sheet into local fits when needed. Keep unscaled illustrations qualitative.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
