---
name: create-3d-building
description: Build editable historical architecture with Blender CLI, including a plan-only massing study or a modular rounded corner with matched camera. Builds from measured inputs and verifies the result.
---

# Create a 3D building

## Production roles

**The user decides who does each step.** Claude or Codex can do any of it: 2D references, storyboards and drawings, modeling, rigging and animation through Blender CLI, engine work in Unreal Engine or Three.js, and review. Follow the user's choice. If they name nobody, the agent they asked does the work itself. Never refuse or hand off a step because of an agent's name. Where this skill, its references or its generated files say Codex, Astra, Claude or Opus, read it as whoever the user chose for that step.

When the user asks for a handoff, use the agent and model they name. In T3 that is `delegate_task` with the matching provider and model from its catalog. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. If the chosen agent or a needed tool such as an image generator is unavailable, say so and ask. Never substitute another agent without asking. A reference or review request alone does not authorize a build.

> $create-3d-building Build this measured corner in Blender CLI and verify the saved mesh.

Work in a fresh Blender background process. Inspect the evidence, plans, coordinate frame and target views first. Keep local coordinates small, one metre per Blender unit, +Z up. Retain the projected origin and orientation as metadata. Save source scripts, an editable master and checks together. Use trusted scripts only.

## No period photograph

Start with a single simple perimeter from a registered plan. Supply a site JSON with `unit` equal to `m`, `source` ID, `origin`, `crs`, `axes` and `outline` in local XY metres. Evidence needs `site`, `year` and a `claims` object. Pass the plan and height claim IDs, then the explicit height in metres. The plan must cite the mapped source. Replace the sample values with the actual claim IDs and estimate.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P scripts/massing.py -- site.json evidence.json plan height 8 mass
```

Inspect `mass/Massing.blend` and `mass/massing.json`. Check area and height against the plan and section. The helper extrudes a solid without openings, courtyards, roofs or terrain. Split complex sites into separate volumes. Keep different archaeological phases and alternative heights separate.

## Rounded shop corner with a photograph

Use the metric rounded-corner blueprint (including runs, levels and wall anchors), its kit of display, door, balcony and sash instances, an evidence-linked finish schedule and a fitted camera. The camera and kit must name the same blueprint digest. See [the input contract](references/inputs.md) to supply these without other skills.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P scripts/building.py -- blueprint.json kit.json materials.json camera.json model
```

The builder saves and reopens `model/Corner.blend`, checks actual wall vertices, renders `matched.png` and `corner.png`, and records projections in `measurement.json`. Tested with Blender 5.3. Inspect both views. Hide the context collection to check the return. Compare projections against reserved landmarks separately.

## Adapt to another building

Copy the builder into the project. Replace the outline, opening assemblies, roof and surroundings to match the local construction system. Keep evidence and context separate. Check wall thicknesses, stairs and doors in section. Inspect clipped geometry, visible repetition, floating details and silhouettes from the street. Reopen each revision and remeasure identifiable vertices. Report proxy geometry and omissions. Collision, interiors, UVs and game export are separate deliverables. For image textures, use the surface guide in `create-historical-materials` when it is installed.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
