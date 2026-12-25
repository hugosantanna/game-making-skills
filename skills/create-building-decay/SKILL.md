---
name: create-building-decay
description: Age game architecture with persistent facade stains, penetrating damp, flaking paint, cracks and localized repairs. Use for walls, storefronts and historic exteriors. Ground wear belongs to create-weathering and rain transitions to create-dynamic-weather.
---

# Create building decay

## Production roles

**The user decides who does each step.** Claude or Codex can do any of it: 2D references, storyboards and drawings, modeling, rigging and animation through Blender CLI, engine work in Unreal Engine or Three.js, and review. Follow the user's choice. If they name nobody, the agent they asked does the work itself. Never refuse or hand off a step because of an agent's name. Where this skill, its references or its generated files say Codex, Astra, Claude or Opus, read it as whoever the user chose for that step.

When the user asks for a handoff, use the agent and model they name. In T3 that is `delegate_task` with the matching provider and model from its catalog. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. If the chosen agent or a needed tool such as an image generator is unavailable, say so and ask. Never substitute another agent without asking. A reference or review request alone does not authorize a build.

Identify the date, finish, maintenance, exposure and camera distance. Start from a measured elevation and a clean material. Trace each proposed mark to a cause such as a leaking joint, splash from paving or a repair. Separate observed damage from plausible additions. For maintained buildings start with a few localized marks. Keep original glazing, signs, trim, access and collision. Review any requested structural damage separately.

## Bake a plaster or painted wall

Run from this folder with Python 3.10+, NumPy and Pillow 9.1+. Choose fresh output paths outside the skill. The first command makes an editable fictional example. Copy its wall.json, edit the measurements and run the second command.

```sh
python scripts/decay.py JOB/sample
python scripts/decay.py JOB/revision --brief JOB/my-wall.json
```

- One planar wall per file. Measure in metres from the lower left as seen from outside. U runs right and V runs up. The first PNG row is the top. Set width_m, height_m, integer seed and ppm (pixels per metre). Lower ppm if the bake exceeds four megapixels.
- Set wear between 0 and 1. Use six-digit hex paint and substrate colors. Keep the seed and resolution fixed for comparisons.
- openings, protected, repairs and shelter are arrays of [left, bottom, width, height]. Openings remove the wall, protected areas preserve the original finish, repairs interrupt old damage and shelter excludes current direct rain. Permanent damp can persist below an awning. Empty arrays are valid.
- leaks contain [x, height, radius] points. Streaks descend until a protected region or opening. cracks are polylines of [x, height] points. Draw only supported cracks. For stone or brick use the masks selectively on the real material and follow mortar joints.

## Use and verify

Load albedo.png as sRGB. Load other PNGs as linear data. damage.png packs stain, paint loss and cracks into RGB. surface.png packs direct rain exposure, repair, editable wall and solid wall into RGBA. roughness.png is a scalar. Use the blue surface channel as the blend weight over the original finish. Keep the original mesh cutouts. The albedo already includes the baked damage.

Inspect at player height and close up. Align openings with the actual elevation, check a protected patch and confirm that leaks start under real sources. Avoid visible seams across corners. Keep the clean master and the exported wall.json with the maps. For an animated shower, pass the folder as --facade to create-dynamic-weather. Never rebake permanent marks every frame.
