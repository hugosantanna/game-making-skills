# Bronze oil lamp with a working lid

[Download the interactive study](hinge.html) · [Open the Blender master](Lamp.blend) · [Inspect the hinge measurements](hinge.json)

On GitHub choose **Download raw file** for `hinge.html`. Open the downloaded file in a browser with WebGL 2. The mesh is embedded, so this one file works offline. The animation below records an actual drag in the viewer.

![The shell lid opens, pauses, reverses and closes over the filling hole](hinge.gif)

Drag the shell up or down. Reverse while holding it or release it at any angle. Drag the body to orbit the lamp. Choose **Lid detail** to check the pin and **From above** to see the filling hole. The slider works with the keyboard. With the lamp focused, Home closes the lid and End opens it.

## From a museum object to a moving part

The [reference pack](https://github.com/hugosantanna/game-making-skills/tree/e61f6fabc852bb244b404f0b74b196631fd60e0d/examples/bronze-lamp) includes photographs, generated angles and a [dimensioned drawing](https://github.com/hugosantanna/game-making-skills/blob/e61f6fabc852bb244b404f0b74b196631fd60e0d/examples/bronze-lamp/blueprint.svg). Its source is [The Metropolitan Museum of Art, accession 47.100.43](https://www.metmuseum.org/art/collection/search/468205), Fletcher Fund, 1947. The original photographs are available under [The Met’s Open Access policy](https://www.metmuseum.org/hubs/open-access).

Claude built the lamp from the photographs with Blender CLI. The example fits the traced profiles to the reference envelope, seats the shell against the curved reservoir and parents the hinge and body to one root. The lamp is upright, unlit and off its stand.

| Measurement | Interpretation |
| --- | --- |
| 178 × 78 × 184 mm | Resting width, depth and height. The model uses the complete envelope, including the projecting crest. |
| 18, 0, 76.6 mm | Center of the pin relative to the center of the footprint at floor level. The drawing estimated 15, 0, 77 mm. |
| 0° to 95° | Chosen working range around local +Y. The overhead photographs show both states. The exact upper stop is unknown. |
| 167,018 triangles | Evaluated model in Blender 5.3.1. The shell, knuckle and stop move together. The other 13 meshes stay fixed. |

The camera fit suggested an overall span of about 209 mm when scaled by height. The catalog does not specify the width endpoints. Using 178 mm for the entire profile makes this version shorter than the photographed silhouette. The socket depth, interior, wall thickness, clearances and surface wear remain estimates.

## In Blender

[Get Lamp.blend](Lamp.blend) and scrub frames 1–24. To pose it manually, select `LID_CONTROL` and rotate around local Y. Changing frames replays the keyed poses. Use `LAMP_ROOT` to move the whole prop, including the hidden Boolean cutters.

| Closed | Raised |
| :---: | :---: |
| ![Closed ribbed shell over the reservoir](closed.png) | ![Lid raised and filling hole visible](open.png) |

These are Cycles renders. The viewer uses a lighter procedural bronze shader. This is an editable visual and interaction study. The cast pieces overlap at their joins. Engine delivery still needs a mesh budget, UVs, baked materials, collision and an import test.

## Rebuild and check

Run these commands at the repository root with Blender 5.3 on the path. Use fresh output names. [The builder](build_lamp.py) can run without the pack. A dash starts with an empty metric scene.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P examples/bronze-lamp-3d/build_lamp.py -- - output/lamp/Lamp.blend
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P examples/bronze-lamp-3d/check_lamp.py -- output/lamp/Lamp.blend
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P skills/create-3d-prop/scripts/hinge_test.py -- output/lamp/Lamp.blend output/lamp/hinge.html --closed 1 --open 24 --finish bronze --occlusion --name "Bronze oil lamp"
python tests/check_hinge.py output/lamp/hinge.html
```

[The Blender check](check_lamp.py) reopens the master, measures its geometry, tries both stops and tests surface intersections every degree. It casts a ray through the filling hole in both states. Sampled clearance checks cannot establish a physical fit. The last command uses Python, Playwright and Chromium. Set `CHROMIUM_BIN` to select an installed browser.

### Rebuild from the reference pack

With the folder from [Create Prop Reference](https://github.com/maulmota/game-making-skills/pull/1) at `examples/bronze-lamp`, run this sequence for a matched review. A guide carries the source revision and wire dimensions into the build. The saved lamp has no external image dependencies.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P skills/create-3d-prop/scripts/blender_prop.py -- setup examples/bronze-lamp output/guided/Guide.blend --views front right top hero
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P examples/bronze-lamp-3d/build_lamp.py -- output/guided/Guide.blend output/guided/Lamp.blend
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P skills/create-3d-prop/scripts/blender_prop.py -- review examples/bronze-lamp output/guided/Lamp.blend output/guided/Review --floor --tolerance-percent 0.1 --views front right back top hero bottom --state alternate 24 top --state raised 24 hero --size 768 --samples 12
python -X utf8 skills/create-3d-prop/scripts/prop_inputs.py examples/bronze-lamp --verify output/guided/Lamp.blend output/guided/Review
```

Open `output/guided/Review/index.html` for the comparisons. Use the photographs to check the silhouette and opened shell. The measured dimensions apply to the closed pose.
