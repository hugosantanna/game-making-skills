---
name: create-building-reference
description: Create a dimensioned architectural reference from site measurements and evidence before building a mesh. Use for plans, elevations, corner radii, bay dimensions, story levels and named camera anchors.
---

# Create a building reference

## Production roles

**The user decides who does each step.** Claude or Codex can do any of it: 2D references, storyboards and drawings, modeling, rigging and animation through Blender CLI, engine work in Unreal Engine or Three.js, and review. Follow the user's choice. If they name nobody, the agent they asked does the work itself. Never refuse or hand off a step because of an agent's name. Where this skill, its references or its generated files say Codex, Astra, Claude or Opus, read it as whoever the user chose for that step.

When the user asks for a handoff, use the agent and model they name. In T3 that is `delegate_task` with the matching provider and model from its catalog. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. If the chosen agent or a needed tool such as an image generator is unavailable, say so and ask. Never substitute another agent without asking. A reference or review request alone does not authorize a build.

> $create-building-reference Draw both façades and a plan, and flag dimensions we can only estimate.

Read real plans, sections and photographs first. Set the scale from a measured baseline. Reconcile floor lines and wall returns across views. Distinguish the physical wall from projecting awnings, cornices and balconies. Keep source IDs beside dimensions, mark inferred extents and preserve conflicting options.

Deliver a legible plan, elevations, datums, units, key dimensions and a machine-readable schedule. For a vault or irregular site, draw its actual footprint and sections, including springing heights and thicknesses. Use a project-specific drawing script when the helper geometry differs. Never invent a rounded frontage to satisfy the template.

## Rounded corner helper

Use a registered site with `unit` in metres, `source`, `span_m` and local `outline` pairs. The front occupies +X and the return +Y from the virtual intersection. The evidence object needs `year` and `claims` keyed by ID with source lists.

Write building JSON with `name`, `year`, `notes`, `radius` (≥1 m), `front` and `side` (straight bay widths from the tangencies) and `heights` (floor-to-floor rises from ground up). Each entry must be at least 1.8 m. Include `span_tolerance_m`, `sign` text, integer `sign_bays` and a `claims` mapping from plan, corner, sign, heights and road to evidence IDs. The plan must cite the mapped source.

```sh
python scripts/drawing.py building.json site.json evidence.json draw
```

Open `draw/blueprint.svg`. Check radius plus bay widths against each extent and sum the levels. Window symbols are schematic. In `blueprint.json`, `front.i.j` and `side.i.j` are wall joints at run index i and level j, starting at zero. `curve.j` is the arc midpoint. Pass the same JSON bytes to the kit and camera steps.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
