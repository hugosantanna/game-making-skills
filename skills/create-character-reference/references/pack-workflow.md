# Pack workflow

Do this work for the user. Place each new character in its own project output directory. Keep private sources and rejected attempts outside the deliverable. The helper reads local files only. It never generates images, installs packages or sends data.

## Prepare

After the style is settled, write a UTF-8 JSON brief. Replace every example value with the actual design. Use a short name for an unnamed character. The style kind is `ultra-realistic` or `artistic`. Record the concrete direction in either case.

```json
{
  "name": "Pip",
  "description": "An adult canal courier with a broad rain cape, short boots and a small waxed pouch.",
  "style": {"kind": "artistic", "direction": "Ink outlines and flat gouache shapes in moss green and brick red."},
  "identity": ["Wide triangular cape", "Red pouch at the character's left hip", "Round face and close dark curls"],
  "generator": "OpenAI built-in image generator",
  "height_cm": null,
  "assumptions": ["Cape closure and boots are design choices."],
  "limitations": []
}
```

Use the actual generator name or state that generation is pending. If the user supplies a height or requests a chosen design height, set `height_cm` and give its origin in `height_basis`. Never estimate real-world height from pixel counts. Update the brief with checked details and limitations as work progresses. Keep the exact prompt for each earlier image.

## Plan

In these commands, replace `TOOL` with the path to this skill's `scripts/reference_pack.py`, and `PACK` with a **new folder**. Run with Python 3.10 or later. Quote paths containing spaces.

```text
python TOOL init PACK --brief brief.json --set full
python TOOL plan PACK
python TOOL prompt PACK head-front
```

| Preset | Coverage |
| --- | --- |
| `portrait` | 5 head views, front and both three-quarter and profile sides |
| `study` | 7 views, face and body front and right profile, body back, hand detail and walking contact |
| `full` | 27 views, including the nape, both body sides, costume, hands, footwear, expressions, gait and interactions |

Edit `PACK/shots.json` to fit the brief before recording the affected views. Keep the requested scope, even when it is one shot. Each entry has a unique lowercase hyphenated `id`, a `group`, a specific `guide` and an ordered `references` list of earlier IDs. Optionally add a `framing` string to override the group camera instructions, especially for nonhuman subjects. Remove unused dependencies when trimming a set. The group choices are Source, Head, Body, Detail, Expression and Motion.

For an approved supplied portrait, record it as `head-front` with `--provided`. For another included source, prepend a Source entry and add its ID to the views that actually use it. State its role explicitly in those prompts. Keep credit and permission notes in the source description. If a source cannot travel, keep the working pack private. Describe any omitted external source and the resulting reproducibility limit in the authorized handoff.

For a plan-only request, return the output of `plan` as UTF-8 JSON, labeled as proposed prompts. No generated views or completed gallery are implied.

## Generate and record

1. Read the guide and use `prompt` as a starting point. Attach the originals from `PACK/images` in the order declared for the shot. Use the host image tool. Preserve the user's style and revise the text to suit the specific view.
2. Inspect the actual image. Retry defects with the approved sources. Accept only a reviewed result. Save the exact final prompt in a UTF-8 text file. Keep credentials, private paths and unrelated chat out of prompts and notes.
3. Record that original. The helper copies the bytes without resampling. Give one concrete observation or caveat for each view.

```text
python TOOL record PACK head-front portrait.png --prompt-file front.txt --note "Both ears visible. Use this for eye spacing."
python TOOL record PACK body-front body.png --prompt-file body.txt --note "The pouch sits on the left hip. Keep the right hand clear."
```

Instead of `--prompt-file`, use `--suggested` only when the proposed prompt was used verbatim, or `--provided "source and usage note"` for an existing image. PNG works with standard Python. JPEG and WebP need Pillow in the checking environment. Use single images, with orientation baked in. Where scripts are unavailable, preserve the same records manually and disclose which checks could not run.

A reviewed shot retains its guide and the hashes of the references it used. Use a fresh revision folder if a reviewed source changes. Reuse only unaffected views with their original records and inputs. Preserve earlier work.

## Deliver

```text
python TOOL build PACK
python TOOL verify PACK
```

Use `--partial` on **both** commands to show an unfinished set. The output lists missing views. With no accepted image, deliver a plan. Rebuild after updating notes. Verify again after transfer.

- Open `index.html` locally. Choose a group, pin a view, open a second and pan at shared zoom. Use the caption links for the original pixels. Arrow keys switch views and Escape closes comparison.
- Give the user the pack folder, the gallery and `HANDOFF.md`. Keep `brief.json`, `shots.json`, `records/` and `images/` alongside them. Review the files for anything private before sharing. Publishing is a separate user decision.
- A downstream model can read `manifest.json` schema 1. Read `status` and `missing`, then `brief` and ordered `views`. Each view has a relative `file`, pixel `width` and `height`, `sha256`, `shot` with its guide and ordered references, input hashes, a `prompt` or `source` and a review `note`. Complete means all planned files are present. Image quality still needs judgment.

### Optional Blender board

When useful for a Blender handoff, run this with a complete verified PNG pack in a **fresh background process**. Replace `BOARD` with `scripts/blender_board.py` and choose a new output path outside the pack.

```text
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P BOARD -- PACK/manifest.json references.blend
```

This creates named image empties grouped by purpose, with originals packed for offline review. Open Front Orthographic and frame all if needed. The layout is a reference board. Reconcile scale and camera differences before modeling. A general pack does not require Blender.
