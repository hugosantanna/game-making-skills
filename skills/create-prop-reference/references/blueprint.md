# Drafting the blueprint

Make this part of the art pass. The next artist needs a consistent shape, reliable size and the limits of the evidence. A few well-placed dimensions are more useful than a dense sheet of invented ones.

## Establish the datum

Use the resting object alone. State whether handles, lids and stands are included. Record the width along X, depth along Y and height along Z in `brief.json` as `dimensions_cm`, with the origin of the numbers in `dimension_basis`. If the user specified a different size from the source, use the requested design size and record the source size separately. Never derive real size from pixel count alone.

The drawing uses millimeters. Put the origin halfway across the width and depth at the lowest point of the object. Positive X goes right in the front image, positive Y goes back and positive Z goes up. The origin can differ from the actual support or pivot. All three views use the same scale.

| Projection | Visible extents | Project a point (X,Y,Z) to drawing coordinates |
| --- | --- | --- |
| Front | Width × height | (width / 2 + X, height − Z) |
| Right | Depth × height | (depth / 2 + Y, height − Z) |
| Top | Width × depth | (width / 2 + X, depth / 2 − Y) |

## Draw from the accepted art

Open the strongest views. For each feature compare both neighboring projections, then establish its shared coordinate before drawing the contour. Keep the same profile transitions, rim thickness, axes and openings. Use measured drawings over perspective photos for lengths. Keep a photographed detail over a generated interpretation. Preserve the source images unmodified.

Write `drawing.json` in the pack. Outline the actual object with SVG path data, in local millimeters from the top left of each view. A sketch box is shown below to explain the format. Replace its paths with the prop’s own construction. Use closed paths ending in `Z` for solid shapes. Put cutouts in the same path with a second closed subpath. Use open paths in `details` for seams and fine edges. Supply only path data, with no tags, CSS, fonts, text or image references.

```json
{
  "bounds_mm": {"width": 200, "depth": 120, "height": 100},
  "evidence": {"width": "specified", "depth": "specified", "height": "specified"},
  "views": {
    "front": {
      "basis": "Latch face. The user specified a 10 mm lid.",
      "outline": ["M0 0 H200 V100 H0 Z", "M132 6 H148 V24 H132 Z"],
      "details": ["M0 10 H132 M148 10 H200"]
    },
    "right": {
      "basis": "End view with the lid shut.",
      "outline": ["M0 0 H120 V100 H0 Z"],
      "details": ["M0 10 H120"]
    },
    "top": {
      "basis": "Rear hinges inferred from the open view.",
      "outline": ["M0 0 H200 V120 H0 Z"],
      "details": ["M20 0 V5 H40 V0 M160 0 V5 H180 V0"]
    }
  },
  "features": [
    {"label": "Hinge center", "status": "estimated", "point_mm": [0, 60, 90], "basis": "Back edge, parallel to X."},
    {"label": "Lid thickness", "status": "specified", "value_mm": 10, "basis": "User design."},
    {"label": "Pin diameter", "status": "unknown", "basis": "Pin hidden by the hinge barrel."}
  ]
}
```

Use `documented` for a physical measurement with a source, `specified` for an agreed design dimension, `estimated` for an inference and `unknown` for a missing measurement. An unknown feature carries no numeric value. Give up to six features. If a fit matters, prioritize a pivot axis, join clearance, wall thickness, locating pin or contact patch. Explain how to check each estimate. Put an alternate state on its own image and record travel separately from closed dimensions.

## Verify the handoff

Run `build` as described in [Pack workflow](pack-workflow.md). The helper draws `blueprint.svg` and writes the same data into `blueprint.json`. It rejects mismatched drawing bounds. Compare the rendered sheet with the sources and correct the paths in `drawing.json`. Run `verify PACK --require-blueprint` after the final build. The drawing check tests structure and agreement between files. Inspect the actual contour and label placement yourself.

If one of the sizes is unresolved, omit that axis and the unscaled paths. Build with the reviewed front, right and top images for a **reference layout**. It preserves the original framing and labels missing measurements. With a smaller set, an empty `drawing.json` requests a layout and names missing views. Do not call a layout a dimensioned blueprint. For a concept with no fixed scale, choose a provisional design size only if the brief allows it and label it as an estimate.

For the next stage, give Claude the pack folder. The manifest identifies both blueprint files and their hashes. Claude can read the millimeter values directly, convert to Blender meters and check the model from the same three directions. Camera targets and drawing estimates still require visual review.
