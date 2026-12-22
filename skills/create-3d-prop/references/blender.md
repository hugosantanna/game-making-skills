# Blender workflow

Use Python 3.10+ and Blender with Cycles. Tested in Blender 5.3. Claude runs these commands for the user. Resolve the executable from the project, the user’s path, `BLENDER_BIN` or `blender --version`. In PowerShell use `&` before a quoted executable. Record the exact arguments and exit status. Never continue past a failed process. Replace `INPUT` with the source JSON, `READER` with `scripts/prop_inputs.py` and `TOOL` with `scripts/blender_prop.py` inside this skill. Quote paths. In Claude Code resolve the directory given by the main skill. Choose fresh output names. The tools work offline and do not import code from a pack.

## Read the evidence

```sh
python -X utf8 READER INPUT
```

Start with the `manifest.json` from the previous `create-prop-reference` step. A folder path also resolves to its manifest. Read the adjacent `HANDOFF.md`. The reader checks the file hashes, ordered inputs and original credits. Read each image from the folder containing the JSON. Start with the supplied photographs and drawings. Generated angles can suggest overlaps. Camera targets are estimates. Partial packs keep their omissions. A plan alone has no reviewed views.

For a dimensioned blueprint, inspect all three projections and the construction notes. The reader verifies the SVG and JSON against the manifest and cross-checks millimeters against centimeters. The setup places labeled XYZ landmarks as non-rendering guides. A reference layout has no calibrated outlines. Treat estimates as provisional, test actual fits and record deviations. If an older pack lacks the new drawing, use its documented dimensions and call out any missing information.

Only when explicitly asked to work directly from loose images, make a short UTF-8 brief in the work folder. For example, use the following when the photograph has been inspected.

```json
{
  "name": "Ferry box",
  "references": [
    {"view": "front", "file": "bench.jpg", "kind": "photo", "role": "form",
     "note": "One latch near the right end. Both runners touch the bench.",
     "credit": "User photograph", "rights": "Private modeling study"}
  ],
  "front": "Latch side, with the latch on the right.",
  "rest_state": "Lid closed and latch down.",
  "contact": "Two runners at Z zero.",
  "dimensions_cm": {"width": 28, "height": 13},
  "dimension_basis": "User dimensions with the lid closed."
}
```

Use `view` for a matched camera or `id` for a separate reference. Give each a distinct lowercase hyphenated name. For custom cameras add `"target": {"azimuth_deg": 45, "elevation_deg": 0}`. Use `photo`, `drawing`, `generated` or `other` for kind. Use `role: style` only for the finish. Keep stills inside the input folder. Preserve credit and use terms. For a deliberate description-only pass set `references` to `[]`. Omit unknown dimensions. A dimension chosen for a design needs a basis too.

## Make the master

The optional setup creates an empty `PROP` collection, guide cameras, a metric scene and, when all three dimensions are known, a wire box resting at Z zero. It leaves the images linked. Use `--pack-references` only for images that may travel with the master. For a hanging prop move the guide to the anchor. New models use meters, X width, Y depth and Z height. The front camera looks from −Y and the right camera from +X. A top view puts the front edge at the bottom.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P TOOL -- setup INPUT Guide.blend
```

Build the actual asset with a project-specific script. A typical invocation is below. Have the script read the paths after `--`, open the guide with `bpy.ops.wm.open_mainfile(filepath=..., load_ui=False, use_scripts=False)`, create named parts under `bpy.data.collections["PROP"]`, check its output path and save the new master. A builder can also start in an empty scene.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P build_prop.py -- Guide.blend Master.blend
```

Preserve the generator, source dimensions and material inputs. If a fitted photo profile exceeds a documented dimension, check perspective, orientation and the parts included in the measurement. Keep the agreed bounds and document any change to the profile. Never replace a source dimension with the model's measured size just to pass review.

Keep an existing artist master intact. Link only geometry for the prop into its collection. Exclude stands, image planes, floors, cutters, collision proxies and unrelated scenery. Realize instances in a check copy. Use the same render and viewport subdivision settings. A script passed through `-P` always runs, so use only code you wrote or reviewed.

## Compare and verify

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P TOOL -- review INPUT Master.blend Review --floor --views front right back top hero
python -X utf8 READER INPUT --verify Master.blend Review
```

- Use `--collection NAME` for an existing model, `--frame 1` for the resting pose and `--state alternate 24 top` to pair a view called `alternate` with a render of frame 24 from above. Include `top` in the resting views. Repeat for other states. The review uses the same camera scale and center across poses. Only the resting frame is checked against resting dimensions.
- Use a neutral Form ID or one of `front front-right right rear-right back rear-left left front-left top hero low bottom`. A missing canonical view renders alone. For a custom picture without a known angle, inspect it alongside the closest camera manually. Do not assign a direction to a detail or style photo just to fill a slot.
- For a blockout add `--clay --size 384 --samples 4`. For the finished review show the actual materials. The studio renders use CPU Cycles, a square frame, three area lights and transparent margins. They are rendered from a reopened copy in memory. The original file stays untouched.
- The default size tolerance is one percent on each known dimension. Set `--tolerance-percent` to the agreed value. Use `--floor` for props that touch Z zero. The default contact tolerance is 0.5 mm, adjustable with `--contact-mm`. Use `--max-triangles N` or `--require-uv` when the job calls for it.
- A failed dimension, contact, budget or required UV check leaves a report and returns an error. An empty model, missing image, clipped frame or failed render can stop the run earlier. Resolve the cause. Keep the same acceptance criteria for the retry.

Open `Review/index.html` locally. The left image is the source when one exists. The right is a render. The HTML links to original files on this machine. Check reuse terms before sharing paths or images. Inspect each rendered PNG directly. Read `review.json` for per-part pivots, triangles, UV presence, material slots, open edges, bounds and dependencies. The verification command detects changed files. Independently inspect actual UV coverage, intersections, movement, normals, silhouette, material response and export fidelity.
