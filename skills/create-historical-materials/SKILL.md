---
name: create-historical-materials
description: Build a source-linked historical material palette for Blender or game assets. Use to distinguish observed material families from guessed colors, convert sRGB swatches to linear values and review surface response. Also use to choose textures for any wall, floor, cloth or prop from photo scans or a generator.
---

# Create historical materials

## Production roles

**The user decides who does each step.** Claude or Codex can do any of it: 2D references, storyboards and drawings, modeling, rigging and animation through Blender CLI, engine work in Unreal Engine or Three.js, and review. Follow the user's choice. If they name nobody, the agent they asked does the work itself. Never refuse or hand off a step because of an agent's name. Where this skill, its references or its generated files say Codex, Astra, Claude or Opus, read it as whoever the user chose for that step.

When the user asks for a handoff, use the agent and model they name. In T3 that is `delegate_task` with the matching provider and model from its catalog. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. If the chosen agent or a needed tool such as an image generator is unavailable, say so and ask. Never substitute another agent without asking. A reference or review request alone does not authorize a build.

> $create-historical-materials Propose finishes for this façade using the black-and-white reference.

Start with what can be observed. Identify substrate, finish, method of construction, exposure and repairs. Look for conservation reports or contemporary specifications before choosing a color. Test a plausible light and dark interpretation when the only image is monochrome. Mark choices as speculative even when the substrate is known.

Separate base finish from later wetness, dirt and decay. State the intended scale of visible grain or joints. Use nonmetallic values for painted surfaces. Give proxy glass or simplified reflections explicit names in the notes. Capture a neutral-light comparison and inspect at player distance when a renderer is available.

## Choose textures

When a surface needs image textures, follow [the surface guide](references/surfaces.md). Start with a CC0 photo scan, use a generator only where it helps, and look at the picture before using it. This part works for modern scenes too and needs no evidence file.

## Compile swatches

Create a JSON array of objects with a unique `id`, surface description in `use`, `claim` pointing into the evidence file's `claims` object, `srgb` as six hex digits without # and numeric `roughness` and `metallic` in [0,1].

```sh
python scripts/materials.py palette.json evidence.json materials.json
```

Check `finishes` by ID, including its attached evidence and `linear` RGB. Compare a known swatch such as 808080 (approximately 0.216 per channel). Feed linear values to shader inputs once. Preserve the source palette and name the lighting and display transform used for review. Texture baking and dynamic weather require their own passes.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
