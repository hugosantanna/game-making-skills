---
name: catalog-historical-evidence
description: Classify historical reconstruction claims and trace them to dated sources. Use when deciding which architectural details are documented, inferred or speculative and tracking uncertain phases.
---

# Catalog historical evidence

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

> $catalog-historical-evidence Which parts of this waterfront can we defend for the target year?

Break the brief into individual claims a modeler can act on. Separate existence, period, position, dimensions, surface and use. A drawing may establish that a wall survived while saying little about its original finish.

1. Compare independently dated records. Inspect captions, excavation phases, revisions and later repairs. Note when two sources depend on one another. Describe conflicts explicitly.
2. Use **documented** for a directly observed fact supported for the target date, **inferred** for a reasoned transfer or reconstruction, and **speculative** for a design choice. Never promote a render or a convincing camera fit into historical evidence.
3. Record the observation and reasoning separately. For consequential uncertainty give a plausible alternative and say which dimension, mesh or finish would change. Hand off claim IDs to the drawing and material schedules.

## Check the links

Use a brief with `site`, integer `year` and `changes` (each with a `source` ID). Supply a source object keyed by ID with `kind` and `years` ([first, last] or null). Write a JSON array of claims with unique `id`, `statement`, `status`, `sources` (ID array) and `basis` (reasoning). An unsupported design choice may have an empty array.

```sh
python scripts/evidence.py brief.json sources.json claims.json evidence.json
```

The helper conservatively requires a non-generated, exact-year source for documented claims. Keep broader phase assignments inferred in this file and explain stronger archaeological dating in the basis. Inspect the output by claim ID, including date cautions. Human review still has to establish whether each source supports its claim.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
