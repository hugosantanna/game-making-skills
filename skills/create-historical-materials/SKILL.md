---
name: create-historical-materials
description: Build a source-linked historical material palette for Blender or game assets. Use to distinguish observed material families from guessed colors, convert sRGB swatches to linear values and review surface response.
---

# Create historical materials

> $create-historical-materials Propose finishes for this façade using the black-and-white reference.

Start with what can be observed. Identify substrate, finish, method of construction, exposure and repairs. Look for conservation reports or contemporary specifications before choosing a color. Test a plausible light and dark interpretation when the only image is monochrome. Mark choices as speculative even when the substrate is known.

Separate base finish from later wetness, dirt and decay. State the intended scale of visible grain or joints. Use nonmetallic values for painted surfaces. Give proxy glass or simplified reflections explicit names in the notes. Capture a neutral-light comparison and inspect at player distance when a renderer is available.

## Compile swatches

Create a JSON array of objects with a unique `id`, surface description in `use`, `claim` pointing into the evidence file's `claims` object, `srgb` as six hex digits without # and numeric `roughness` and `metallic` in [0,1].

```sh
python scripts/materials.py palette.json evidence.json materials.json
```

Check `finishes` by ID, including its attached evidence and `linear` RGB. Compare a known swatch such as 808080 (approximately 0.216 per channel). Feed linear values to shader inputs once. Preserve the source palette and name the lighting and display transform used for review. Texture baking and dynamic weather require their own passes.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
