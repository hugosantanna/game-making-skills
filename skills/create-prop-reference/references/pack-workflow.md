# Pack workflow

Do the preparation and checks for the user. Work outside the installation. Run Python 3.10 or later with UTF-8, replacing `TOOL` with this skill's `scripts/reference_pack.py` and `PACK` with a fresh folder. The helper reads local files. The assistant handles research, visual checks and image generation.

## Start with the evidence

Resolve the real-reference choice in [the first step](../SKILL.md#first-settle-the-optional-real-reference). Open the actual photos. Write down what each one shows before designing any missing side. For a public source save its canonical page, object or photo identifier and reuse terms. Include images only where appropriate for the intended handoff. Keep restricted originals in a private working pack. A link needs a local image for visual conditioning. If only a text record is available, cite it in the brief, disclose the missing image and avoid claiming visual evidence.

Use UTF-8 JSON. This example expects a reviewed file named `bench.jpg` next to the brief. Replace the values with actual observations. For the description-only route set `"references": []`. An omitted choice prompts a check before any folder is created.

```json
{
  "references": [
    {
      "id": "bench-photo",
      "file": "bench.jpg",
      "kind": "photo",
      "role": "form",
      "credit": "User's workshop photograph",
      "rights": "Private reference for this study",
      "note": "The latch is right of center. The back and the base are hidden."
    }
  ],
  "name": "Toll box",
  "description": "A small oak box for collecting ferry tokens.",
  "style": {"kind": "ultra-realistic", "direction": "Diffuse daylight product photography on pale gray."},
  "front": "The long face with the latch, offset to screen right.",
  "rest_state": "Lid shut with the latch down.",
  "alternate_state": "Latch released, lid raised on the rear hinges.",
  "contact": "Two wooden runners bear the weight. Keep the swinging latch clear of the bench.",
  "identity": ["One offset iron latch", "Dark oak body", "Two transverse runners"],
  "dimensions_cm": {"width": 28},
  "dimension_basis": "Width specified by the user for the game prop.",
  "assumptions": ["The two runners and the rear hinge spacing are proposed."],
  "limitations": ["The underside has no photographic coverage."],
  "generator": "OpenAI built-in image generator"
}
```

- Give each input **either** an `id` for a separate source **or** a `view` for an exact match to a preset slot. For example, replace `"id": "bench-photo"` with `"view": "front"` only if that picture already shows the intended prop square to the front, in the correct style and state. A matching photo fills the slot without a second copy or a generation request. A photo used to design a watercolor prop normally stays a separate source.
- Use `kind` of `photo`, `drawing` or `other` and one primary `role` of `form`, `construction`, `material`, `scale`, `use` or `style`. Include `url` for a public page. Keep names, local paths, private URLs and credentials out of deliverable text. Only the input `file` field is rewritten to a pack-relative path. Originals preserve metadata, including any embedded location data.
- Use a concrete `ultra-realistic` or `artistic` direction. Record the actual generator, or say generation is pending or unnecessary. Omit `alternate_state` on fixed objects. Omit `dimensions_cm` when scale is unknown. Include only supported positive `width`, `depth` and `height` values for the resting state in centimeters. Give the evidence or design decision in `dimension_basis`. Put dimensions for other states in their own guides. Do not scale from image dimensions.
- Use single stills with orientation baked in. PNG uses the standard library. For JPEG and WebP use Python with Pillow. If an original needs conversion, retain the original separately and identify the derivative in its credit.

## Plan the missing views

```sh
python TOOL init PACK --brief brief.json --set full
python TOOL plan PACK
python TOOL prompt PACK hero
```

| Preset | Planned slots | Coverage |
| --- | ---: | --- |
| `concept` | 1 | `hero`, high front-left |
| `study` | 5 | `hero`, `front`, `right`, `back`, `feature` |
| `modeling` | 12 | Eight level angles, `top`, `hero`, `low`, `bottom` |
| `full` | 17 or 18 | Modeling plus `feature`, `join`, `surface`, `support`, `in-use` and optionally `alternate` |

`init` checks and records the source images first. Separate sources add to the file count. A matched slot reduces the number of new images. `plan` prints proposed prompts alongside existing records. An original has a file and no prompt. Skip the `prompt` command for these. For a prompt-only request, use `python TOOL plan PACK > PACK/plan.json` in a UTF-8 shell. Deliver the plan with its adjacent `images/` folder so the ordered source files still resolve.

Edit `PACK/shots.json` **before** recording the affected shots. Choose relevant views, guides, framing and actual attachment order. Remove unneeded slots and their dependencies. For a references-only handoff keep just the imported shots. A custom shot has a distinct lowercase hyphenated `id`, a `group`, a `guide` and a `references` list of distinct earlier IDs. Groups are Form, Detail, State, Use and Source. `framing` overrides the default crop. A neutral Form shot may include a `target` with `azimuth_deg` (−180 through 180) and `elevation_deg` (−90 through 90). See [camera guidance](directing-views.md#move-the-camera).

The initial list favors the first form reference, the defining view and adjacent angles. Inspect it against the actual pictures. Include relevant secondary sources, especially other sides, joins and evidence of hidden surfaces. If the generator cannot accept that many files, choose the most informative subset and revise the list first. Keep the original design in the chain. For a Detail, State or Use shot, set `state` to describe a specific pose such as a latch halfway through its travel. Form shots always show the resting state.

## Generate and record

1. Ask for the individual prompt. Attach the files from `PACK/images` in the order listed for that view. Explain what each picture controls. Use the host image tool and save the exact text actually sent.
2. Check against the real images and adjacent accepted views. Keep one concrete observation or discrepancy for each accepted image. Reject duplicates, flipped details and unsupported changes. Preserve rejected attempts outside the pack.
3. Record the untouched file. For example, with a separate workshop source and a new hero image, run the following.

```sh
python TOOL record PACK hero hero.png --prompt-file hero.txt --note "The latch is right of center. Check the runners against the underside."
python TOOL record PACK front front.png --suggested --note "The left runner sits a little farther inboard."
```

Use `--suggested` only when the printed prompt was sent verbatim. For a later supplied original with no reference dependencies, use `--provided "source and usage credit"`. Put real references in the initial brief whenever possible so their roles and rights travel with the images. Never record a generated result as a photograph. A reviewed image, shot definition and ordered input hashes stay together. Start a fresh revision if a source or design changes.

## Build and verify

For a full or modeling set with settled dimensions, [draft the three projections](blueprint.md) in `PACK/drawing.json` before building. Use the same process for an explicit blueprint request.

```sh
python TOOL build PACK
python TOOL verify PACK --require-modeling --require-blueprint
```

Use plain `verify` for a smaller or custom scope. `--require-modeling` checks all twelve nominal Form targets independently of count or name. `--require-blueprint` checks that all three drawn projections and resting dimensions are present. Use each flag independently. If scale is missing, verify the reference layout without the blueprint flag and name the open decisions. The checks cannot judge the artwork. Use `--partial` on both commands for unfinished work. Without recorded images return a plan.

- Open `index.html` locally. Filter by group and origin. **Compare inputs** keeps one generated view visible while the arrows step through its ordered reference images. **Turntable** steps through the available level angles. **Opposite view** pairs an angle with its reverse when present. Pin any view, open another and drag at shared zoom. Caption links open the originals.
- Open **Blueprint** to check the resting dimensions, landmarks and registered outlines. Keep `blueprint.svg`, `blueprint.json` and the editable `drawing.json` with the pack. The manifest binds both blueprint outputs to this revision.
- Deliver the whole pack. `HANDOFF.md` records the evidence, design choices and limitations. Read `manifest.json` for `status`, `missing`, `brief.references`, `camera_convention`, `coverage.Form` and `views`. Each record carries the shot, file, true size, SHA-256, input hashes, prompt or source, and review note. Follow `shot.references` for input order. Keep `brief.json`, `shots.json`, `images/` and `records/` for reverification.

## Optional Blender board

Use a complete verified pack, a fresh background process and a new file outside the pack. Replace `BOARD` with `scripts/blender_board.py`.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P BOARD -- PACK/manifest.json references.blend
```

**Prop references** groups image empties by purpose. **Prop angles** appears for neutral targets. Use Camera View and step through frames. The first eight standard cameras form the level turn. The others cover the top, high three-quarter, low three-quarter and underside. Each image fits inside a square viewport frame at its own aspect ratio. Set mesh alignment and camera scale per image. The initial orthographic scale is arbitrary. The backgrounds are viewport guides.

For a scripted comparison, read the target frame from the manifest. With the file open and `manifest` loaded, use the following.

```python
scene = bpy.data.scenes["Prop angles"]
frame = manifest["coverage"]["Form"]["camera_frames"].index("right") + 1
scene.frame_set(frame)
assert scene.camera["reference_id"] == "right"
image = scene.camera.data.background_images[0].image
```

The helper reopens the file and checks the packed bytes, image dimensions, camera positions, roll, frame order and background assignments. It does not create the prop mesh.
