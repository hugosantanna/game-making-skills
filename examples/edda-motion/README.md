# Edda Vale · From reference art to motion

This study starts from the [original reference pack](../edda-vale/HANDOFF.md). Edda is a fictional lighthouse keeper. Her 1.70 m scale is provisional. The script contains fitting decisions for her particular references. For a different subject, start with new fitted geometry and landmarks.

![Edda turning her head in Unreal Engine 5.9](head-turn.gif)

The six-second take above uses the animated neck, eyes and head from Blender. The [Unreal guide](unreal/README.md) also covers the two full rotations and offline player.

## Roles and assets

Codex prepares the handoff and verifies outputs. Assign the character sculpt, skinning, garment fitting, grooming, motion and any builder revisions to Claude Opus 5.6 through Blender CLI. Codex alone implements the character in Three.js or Unreal Engine and tests the result.

Run from the repository root. Use Python 3.10+, Blender 5.3, a fresh output directory per revision and a local copy of the [MakeHuman Community MPFB2 data](https://github.com/makehumancommunity/mpfb2/tree/232321450cb8f1090efb30dd70465c6749dc94d6). The example uses CC0 data at revision 232321450cb8f1090efb30dd70465c6749dc94d6. BODY is a flat local folder with base.obj, rig.game_engine.json, weights.game_engine.json and the required .target.gz files. Preserve the data provenance and terms. The body data is separate from the original Edda images.

## Animate Reference · Codex

The original pack supplies the front view and walking pose. The [2D pose study](pose-study.md) adds lowering, seated and waving targets. The [timing plan](../../skills/animate-reference/references/performance.json) uses frame offsets from zero at 30 fps. Contact times are proposals to compare with the exported motion.

```sh
python skills/animate-reference/scripts/storyboard.py skills/animate-reference/references/performance.json examples output/edda-storyboard
```

Open the generated `index.html` and check the pose references and intended timing. The separate `report.json` lists missing art and image fingerprints.

## Animate Model · Claude Opus 5.6

Check the pack before authoring. The provisional dimensions and visual constraints are recorded in [design.json](design.json).

```sh
python skills/create-character-reference/scripts/reference_pack.py verify examples/edda-vale --require-modeling
```

Run the following stages as the assigned Claude Opus 5.6 modeler. Inspect the reopened model at face and body scale, compare to multiple reference angles and address defects before proceeding to the performance.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P examples/edda-motion/edda.py -- examples/edda-vale examples/edda-motion/design.json output/character --anatomy BODY --render
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P skills/animate-model/scripts/animate.py -- output/character/Character.blend output/performance --render
```

Keep Character.blend in bind pose and use Motion.blend for the performances. Inspect each action before exporting it for a game. Compare the skinned model at contact frames, including the shoulder lift, sitting posture, foot placement and garment clearance. Check the jaw, hair and fingers in close-up.

### Additional facial expressions

The [alternate Blender take](expressions.py) moves from neutral through recognition, irritation, a skeptical half smile, a wink, amusement and concern. Review frames 0, 32, 78, 125, 169, 212 and 250 as offsets from the first frame. The eyelids move independently. The brow lift is shared. This is a separate loop using the same rig. The preview above shows the original head turn.

Run the following as the Blender author. Copy the wrapper into a fresh folder at the indicated depth, so it can find the shared animation script and save beside the copy. Keep the six-action export intact. This alternative exports only FaceStudy. Use the complete six-action file for the full studio build.

```sh
python -c "from pathlib import Path; import shutil; d=Path('output/edda-expressions'); d.mkdir(parents=True); shutil.copy2('examples/edda-motion/expressions.py',d)"
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P output/edda-expressions/expressions.py -- output/character/Character.blend
```

## Animate Implement · Codex

### Unreal Engine showcase

[Build and render the Unreal study](unreal/README.md) with the exported `Motion.glb` and `motion.json`. The facial performance uses `FaceStudy`. The two 360° shots rotate the whole character in Sequencer. A separate take uses `HeadTurn` to show how the eyes, head and neck move together. The offline chapter player contains footage rendered in Unreal Engine.

### Optional Three.js rig inspection

Codex runs these checks with an installed Three.js r187 package, Python Playwright and a Chromium browser. Use --chrome PATH on the last command for a local Chrome executable. The optional --reference flag embeds the two original front images in the offline review. Use --credit to label the actual contributors to the revision shown.

```sh
python skills/animate-implement/scripts/viewer.py PATH/node_modules/three output/performance/Motion.glb output/performance/Edda.html --title "Edda Vale" --reference examples/edda-vale --poses examples/edda-motion/pose-study.png
python tests/check_character_view.py output/performance/Edda.html
```

Open the HTML locally. Choose a performance, scrub the timeline and rotate the model. Pause before switching views to compare the same instant.

- **Reference** shows the 2D targets beside the live character on a wide screen. **Portrait** tracks the head.
- **Skeleton** shows the actual exported bones through the mesh. Pick a joint to read its position in metres. The orange point marks its origin. For a foot, the origin is usually near the ankle. Use the sole itself to judge floor contact.
- Choose **Side** and **Ground** during Walk to compare each boot with the moving guide. The arrows step one frame at a time. Use quarter speed to inspect weight transfer. The stool is a viewer fixture.

In a game, apply the travel value in motion.json along the actor's forward axis to match the in-place walk. The browser test measures loading, controls and timing. Visual acceptance remains a separate decision.
