---
name: create-architectural-kit
description: Design reusable architectural modules and schedule their placement from a measured building reference. Use for storefronts, windows, repeated arches, balcony bays or other linked components.
---

# Create an architectural kit

> $create-architectural-kit Separate repeated bays from corner pieces and check that each run closes.

Mark architectural repeats in the elevations. Group pieces only when silhouette, structure, width, height and attachment match. Keep terminations, curved pieces and later repairs separate. Preserve visibly irregular spacing.

Define a local pivot and facing direction per family. Start each straight bay at its lower left looking at the front, +X across and −Y out. For a +Y return, place at the far end of the interval and rotate −90° about Z. Check the attachment edge and clearance at each corner. Use linked mesh data so a change to one prototype propagates to its instances.

## Schedule two runs

Use a metric JSON drawing with `unit` equal to `m`, `radius` (zero for straight runs), `front` and `side` width arrays, `heights`, `levels` starting at zero, `runs` with cumulative front and side positions starting at radius, `size` [width,depth,height] and integer `sign_bays`. Minimum module dimensions are 1.8 m.

Supply `layout.front` and `layout.side` as arrays of rows, ground up, one module name per bay. Without layout the helper proposes a shop house with display, door, balcony and sash modules. Replace the proposal when the evidence differs. A new name needs matching geometry in the builder.

```sh
python scripts/kit.py blueprint.json kit.json
```

Read the output types and instances. Count (front bays + side bays) × stories. Verify first and last pivots and run closure, then try the narrowest module next to a corner. The kit is a placement schedule. Render the assemblies before treating the kit as production geometry.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
