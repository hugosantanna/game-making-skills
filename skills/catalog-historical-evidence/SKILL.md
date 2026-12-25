---
name: catalog-historical-evidence
description: Classify historical reconstruction claims and trace them to dated sources. Use when deciding which architectural details are documented, inferred or speculative and tracking uncertain phases.
---

# Catalog historical evidence

## Production roles

**The user decides who does each step.** Claude or Codex can do any of it: 2D references, storyboards and drawings, modeling, rigging and animation through Blender CLI, engine work in Unreal Engine or Three.js, and review. Follow the user's choice. If they name nobody, the agent they asked does the work itself. Never refuse or hand off a step because of an agent's name. Where this skill, its references or its generated files say Codex, Astra, Claude or Opus, read it as whoever the user chose for that step.

When the user asks for a handoff, use the agent and model they name. In T3 that is `delegate_task` with the matching provider and model from its catalog. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. If the chosen agent or a needed tool such as an image generator is unavailable, say so and ask. Never substitute another agent without asking. A reference or review request alone does not authorize a build.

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
