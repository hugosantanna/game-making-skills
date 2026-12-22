# Game Making Skills

Reusable skills for taking game characters and [props](#create-prop-reference) from an idea to production. Each skill lives in its own folder and works independently.

## Create Character Reference

Give [the first skill](skills/create-character-reference/SKILL.md) a description. It designs one original character, generates separate high-resolution views and collects the accepted images in an offline gallery for artists and models. Use it before building a mesh or rig.

### Martim Anes · Farmer and foot soldier

<p>
  <a href="examples/martim-anes/README.md"><img src="examples/martim-anes/images/field.png" width="49%" alt="Martim working a hillside field near Lamego in the morning"></a>
  <a href="examples/martim-anes/README.md"><img src="examples/martim-anes/images/watch.png" width="49%" alt="The same man on watch at a gate, holding a spear in the rain"></a>
</p>

**[Browse Martim’s 40-image gallery](examples/martim-anes/README.md)** · [Modeling notes](examples/martim-anes/HANDOFF.md) · [Prompts and image references](examples/martim-anes/manifest.json)

A farmer’s callused hands grip a hoe in one scene and a spear in the other. The full set includes 22 neutral head and body views, seven close-ups, three expressions, six movement studies and these two scenes.

### Edda Vale · Lighthouse keeper

<p>
  <img src="examples/edda-vale/images/head-front.png" width="24%" alt="Edda Vale, neutral portrait">
  <img src="examples/edda-vale/images/head-profile-right.png" width="24%" alt="Edda's right profile with a silver streak at her temple">
  <img src="examples/edda-vale/images/body-front.png" width="24%" alt="Standing front view in the ochre jacket">
  <img src="examples/edda-vale/images/walk-contact.png" width="24%" alt="Side view of a heel strike">
</p>

[Explore Edda’s 24-view study](examples/edda-vale/HANDOFF.md) · [Read the exact prompts](examples/edda-vale/manifest.json) · [Try a stylized creature plan](examples/rill/README.md)

## Get started

[Download the repository ZIP](https://github.com/maulmota/game-making-skills/archive/refs/heads/main.zip) and extract it, or clone the public repository.

```sh
git clone https://github.com/maulmota/game-making-skills.git
cd game-making-skills
```

To skip the example images on a slow connection, use a sparse clone instead.

```sh
git clone --filter=blob:none --sparse https://github.com/maulmota/game-making-skills.git
cd game-making-skills
git sparse-checkout set skills/create-character-reference
```

From the repository directory, run this with Python 3.10 or later.

```sh
python install.py create-character-reference
```

The installer copies just this skill and the MIT license to `$CODEX_HOME/skills`, defaulting to `~/.codex/skills`. It refuses to overwrite a previous copy. Use `--dest PATH` for a different parent directory. To install manually, copy [the complete folder](skills/create-character-reference) and include [LICENSE](LICENSE) inside it.

Start a fresh Codex session. Select Astra if available and use the skill name followed by your brief.

```text
$create-character-reference A strong, bald farmer and veteran foot soldier from medieval northern Portugal. Show years in the fields and old battle scars in his face. Ultra-realistic photography. Add two scenes to the full set, working the soil and standing watch.
```

```text
$create-character-reference Edda Vale, a 49-year-old lighthouse keeper with a silver streak at her right temple. Ochre work jacket, teal kerchief. Ultra-realistic photography. Prepare a modeling set for Blender CLI.
```

```text
$create-character-reference Rill, a six-legged marsh courier with a notch on the right antenna. Hand-cut watercolor paper collage. Plan the main design and two walking poses. Prompts only.
```

```text
$create-character-reference A fantasy blacksmith who repairs clock towers in a flooded capital.
```

The last example prompts you to choose ultra-realistic photography or a specific artistic style. If you only say “stylized”, the skill asks which look you have in mind. You can supply images and identify what each should guide.

## What you get

| Starting point | Views | Useful for |
| --- | ---: | --- |
| Portrait | 5 | Front, both three-quarter angles and both profiles |
| Study | 7 | Testing one identity across the face, body, hand and a step |
| Modeling | 22 | Two complete 360° turns, plus six high, low and overhead views |
| Full, the default | 38 | All modeling views plus clothing, hands, footwear, expressions, foot contacts and joint movement |

Ask for a different selection when you need one. The skill adapts these human starting points to the actual character. Each image uses the approved references for the details it needs. Close-ups are generated separately so a hand or eyelid gets its own image.

After downloading, open `examples/martim-anes/index.html` or `examples/edda-vale/index.html` in a browser. Choose **Compare angles** and use the arrow keys to turn the face and body together. To compare any two views, pin one, open another and drag at a shared zoom. On GitHub, use [Martim’s illustrated gallery](examples/martim-anes/README.md) to view the originals directly.

- `HANDOFF.md` identifies the design choices and visible discrepancies.
- `manifest.json` carries ordered image references, file hashes, actual dimensions and prompts for the next tool or model.
- The optional [Blender helper](skills/create-character-reference/scripts/blender_board.py) packs the verified PNG originals into a standalone reference board. It was tested in Blender 5.3.

The selected assistant directs and reviews the work. Image generation needs a host with image creation and image reference support. Without those tools the skill returns a labeled prompt plan. The local scripts make no network calls. Keep private references and generated packs out of public commits.

The images are visual guides. A later modeling pass must reconcile differences between angles and test movement on a rig. This skill does not produce a playable mesh or measured motion data.

## Try the example in Blender

From the repository root with Blender on your path, choose a fresh output filename.

```sh
python skills/create-character-reference/scripts/reference_pack.py verify examples/edda-vale --require-modeling
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P skills/create-character-reference/scripts/blender_board.py -- examples/edda-vale/manifest.json Edda.blend
```

For Martim’s full set, replace `examples/edda-vale` with `examples/martim-anes` in both commands and save as `Martim.blend`.

In either Blender file, choose **Head angles** or **Body angles** and enter Camera View with Numpad 0. Step through frames 1–8 to turn through 360° in 45° increments. Frames 9–11 check the forms from above and below. Each camera has its original image packed as a viewport background. Return to **Character references** for the full board.

For Blender CLI, use the [frame selection example](skills/create-character-reference/references/pack-workflow.md#optional-blender-board). The manifest records signed camera targets and the exact frame order. The camera transforms are starting estimates. Fit landmarks and scale before modeling.

PNG packs work with the Python standard library. JPEG and WebP checking also needs Pillow. The [pack workflow](skills/create-character-reference/references/pack-workflow.md) covers custom views and source records. The [directing guide](skills/create-character-reference/references/directing-views.md) explains consistency checks.

## Create Prop Reference

[Create Prop Reference](skills/create-prop-reference/SKILL.md) starts with the real object. Supply a photo or link, ask the assistant to find one, or choose to work from a description alone. A workshop photo can establish the construction of a painted prop. A matching photograph can also fill a view directly.

| The Met · photograph | Generated angle | The Met · photograph |
| :---: | :---: | :---: |
| [![Broadside of a bronze oil lamp](examples/bronze-lamp/images/front.jpg)](examples/bronze-lamp/images/front.jpg) | [![Proposed view between the two photographs](examples/bronze-lamp/images/front-right.png)](examples/bronze-lamp/images/front-right.png) | [![Lamp from the finger ring end](examples/bronze-lamp/images/right.jpg)](examples/bronze-lamp/images/right.jpg) |

**[Browse the bronze lamp](examples/bronze-lamp/README.md)** · [Dimensioned blueprint](examples/bronze-lamp/blueprint.svg) · [Modeling notes](examples/bronze-lamp/HANDOFF.md) · [Exact prompts and inputs](examples/bronze-lamp/manifest.json) · [Try a linocut bell without photos](examples/tide-bell/README.md)

Install from a checkout containing the skill with `python install.py create-prop-reference`. Start a fresh session and give it a brief.

```text
$create-prop-reference Find a real Byzantine bronze oil lamp in a museum collection. Match the photography. Show all sides, the underside and how the lid opens. Prepare a Blender board.
```

Choose one defining view, a five-view study or twelve modeling angles. The full set adds four detail studies, a view in use and an optional second state. Adapt the views to the object. The [workflow](skills/create-prop-reference/references/pack-workflow.md) covers source credits, prompt-only plans, verification and Blender.

Open `examples/bronze-lamp/index.html` locally. Choose **Compare inputs** under a generated angle to step through the photographs that guided it. Choose **Blueprint** for front, right and top drawings at one scale. The [drawing workflow](skills/create-prop-reference/references/blueprint.md) separates measured sizes from estimates. The [example](examples/bronze-lamp/README.md#verify-the-pack) includes reproducible checks for the gallery and twelve Blender cameras.

## Contribute

Add each new skill under `skills/<skill-name>/` with its own `SKILL.md`. Include a short invocation, output expectations and a reproducible check. Keep examples outside the installable folder. Use `output/` or a separate workspace for local experiments.

```sh
python -m unittest discover -s tests -v
```

To exercise gallery controls, run the following with Playwright and Chromium. Set `CHROMIUM_BIN` if needed.

```sh
python tests/check_gallery.py examples/martim-anes/index.html
python tests/check_gallery.py examples/edda-vale/index.html
python tests/check_prop_gallery.py examples/bronze-lamp/index.html
```

## License

The [MIT license](LICENSE) covers the skill instructions, documentation, prompt text and code. AI-generated example images are included for demonstration and are outside this license. The bronze lamp photographs come from [The Metropolitan Museum of Art](https://www.metmuseum.org/art/collection/search/468205) under its [Open Access program (CC0)](https://www.metmuseum.org/hubs/open-access). The license does not grant rights to user-supplied references or other artwork.
