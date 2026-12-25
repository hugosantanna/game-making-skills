# Game Making Skills

## Production roles

You decide who does each step. Every skill installs for both Claude and Codex, and either can draw, build in Blender, work in the engine or review. If you name nobody, the agent you ask does the work. The names in the examples below show who made them.

Reusable skills for taking game characters, [props](#create-prop-reference) and places from an idea to production. Each skill lives in its own folder and works independently.

**[Explore the 25 skills](Skill-Dictionary.html)** · [Try Edda’s performance](examples/edda-motion/README.md) · [Drag the lamp lid](examples/bronze-lamp-3d/README.md) · [Rebuild the Rio corner](examples/rio-1959/README.md)

Download the repository and open `Skill-Dictionary.html` locally to browse by subject and see the inputs, example prompts, outputs and review checks. The examples are separate from the installable skills.

## Start here: Master Build

Not sure which skill you need? [Master Build](skills/master-build/SKILL.md) asks **“What do you want to build today?”**, studies your project and picks the skills. You choose who does each step and at what effort. It prepares a project folder that Claude and Codex share, with one set of rules, the chosen skills, a start-up hook and a live `PROJECT-SCOPE.md`. It then draws a flowchart and starts the work, stopping only where you need to decide.

```sh
python install.py master-build --claude
python install.py master-build
```

Install the other skills you want it to use as well. Start it with `/master-build` in Claude Code or `$master-build` in Codex.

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

## Rigged characters and animation

[![Edda looks from side to side in Unreal Engine](examples/edda-motion/head-turn.gif)](examples/edda-motion/README.md)

[Create 3D Character](skills/create-3d-character/SKILL.md) turns the approved character views into a skinned model with an editable rig. For close-ups, its [head, eyelids and hair guide](skills/create-3d-character/references/face.md) starts from a head with working expressions, proves that the eyes close and judges the hair without the face. For a rigged character, choose the animation step you need.

| Skill | Owner | Delivers |
|---|---|---|
| [animate-reference](skills/animate-reference/SKILL.md) | Codex | 2D storyboards, contact poses, scale and timing |
| [animate-model](skills/animate-model/SKILL.md) | Claude Opus 5.6 | Editable Blender actions, exported clips and a motion report via Blender CLI |
| [animate-implement](skills/animate-implement/SKILL.md) | Codex | Unreal or Three.js playback, controls, engine tests and an offline film with chapter controls |

Run `python install.py NAME` for each skill you need. Add `--claude` for the Blender builder’s installation. Follow [Edda’s motion study](examples/edda-motion/README.md) from the first pose sheet to the [Unreal showcase](examples/edda-motion/unreal/README.md). It opens with facial acting, then turns the whole figure and the portrait through 360°. A separate Three.js viewer lets you inspect the rig.

## Create 3D Prop

[Create 3D Prop](skills/create-3d-prop/SKILL.md) is the Blender step for Claude Code. Codex prepares the art, original photographs and dimensioned drawing with [Create Prop Reference](skills/create-prop-reference/SKILL.md). Give Claude the resulting folder. It models the object in Blender CLI, reopens the editable master, measures the evaluated geometry and compares renders against the art.

```sh
python install.py create-3d-prop --claude
```

In a fresh Claude Code session, point the command at your reference pack.

```text
/create-3d-prop examples/bronze-lamp — Model the lamp at its documented size. Build the hinged shell lid and let me drag it open and closed.
```

[Try the bronze lamp](examples/bronze-lamp-3d/README.md) · [Read the Blender CLI workflow](skills/create-3d-prop/references/blender.md) · [Test a moving part](skills/create-3d-prop/references/hinge.md)

The skill works from a local reference pack. With an explicit request it can also start from loose photos and measurements. Blender 5.3 and Python 3.10 or later were used for the examples. Run `python tests/check_3d_prop.py blender` for the CLI checks. Run `python tests/check_hinge.py examples/bronze-lamp-3d/hinge.html` with Playwright and Chromium for the interaction checks.

## Get started with character references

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

## Review Art

[Review a building or prop](skills/review-art/SKILL.md) with Codex. Compare the supplied work with drawings, photographs, renders or game captures. The result lists visible issues, details to keep and a way to check each correction. The review leaves assets and approval records unchanged.

```text
$review-art Compare the bronze lamp with its reference. Does the lid clear the rim as it opens? Show what you can verify and what you still need to see.
```

Install with `python install.py review-art`. The [critique guide](skills/review-art/references/critique.md) covers optional comparisons and boards. Pillow and NumPy are only needed for image studies.

## Cities, streets and weathering

These three skills work independently. Each includes a local generator, an offline design page and a Blender CLI helper. Their production instructions use Astra (Codex) for direction and final verification, and Claude Opus 5.6 for Blender. You choose a direction and approve the measured design and model before game import. The examples below are fictional.

| Skill | Example request | Output |
|---|---|---|
| [Create City](skills/create-city/SKILL.md) | `$create-city Lay out a hilly port around an older market road. Keep the cistern clear.` | Street graph, measured plots, walk cameras, map and editable massing |
| [Create Street Life](skills/create-street-life/SKILL.md) | `$create-street-life Stage a dyer’s street at delivery, market time and night.` | Three arrangements with clear doorways, world transforms, work cues and omitted items |
| [Create Weathering](skills/create-weathering/SKILL.md) | `$create-weathering Show rain, ruts and trade waste on a muddy lane while keeping the crossing clear.` | Editable brief, three weather states, drainage and traffic masks, Blender details and a separate Unreal inspection |

Install only the skill you want. For example, run `python install.py create-city`. The city and street-life generators use the Python standard library. Create Weathering also needs NumPy for baking. You can run its scripts with Blender’s bundled Python. Try the included briefs from the repository root with Python 3.10 or later. Each build uses a fresh directory.

```sh
python skills/create-city/scripts/city.py build examples/lantern-quay/brief.json output/quay
python skills/create-city/scripts/city.py verify output/quay
python skills/create-street-life/scripts/street.py build examples/dyers-row/brief.json output/row
python skills/create-street-life/scripts/street.py verify output/row
python skills/create-weathering/scripts/weather.py build examples/tanners-bend/brief.json output/weather
python skills/create-weathering/scripts/weather.py verify output/weather
```

For a lane with existing market activity, create its weather brief from the generated stage. Edit the brief to fit your site before baking. The linked [ground guide](skills/create-weathering/references/ground.md) explains protected surfaces, shop waste and traffic. Use `--preset court` for a swept pedestrian approach. Run `python tests/check_weathering.py blender output/weather-test --repeat --render --exchange` to save, reopen and compare two generated Blender studies. The [Unreal check](skills/create-weathering/references/unreal.md) requires a separate disposable project.

```sh
python skills/create-weathering/scripts/weather.py init output/row-weather.json --from-street output/row/staging.json --phase market
python skills/create-weathering/scripts/weather.py build output/row-weather.json output/row-wet --only rain
```

Open `index.html` in any generated folder. A working copy of a brief can be edited freely. Keep old output for comparison and build another directory for the next revision. The offline models provide design studies and simulations. In-game traversal, collision and combat require testing in your own project. See the individual skill for Blender commands, production roles and approval records.

### Characters with combat roles

Use the same character workflow for a player, bystander, ally, rival or creature. Add the [optional encounter study](skills/create-character-reference/references/encounter.md) when a character needs readable attacks. For example, ask `$create-character-reference Design a stylized creature guarding a flooded ferry crossing. Show its silhouette, first warning and recovery pose.`

Try the Reedmaw example from the repository root. These commands make design sheets and test the timing offline. A 3D handoff uses `create-3d-character`, followed by the three [animation steps](#rigged-characters-and-animation).

```sh
python skills/create-character-reference/scripts/encounters/enemy.py concepts examples/reedmaw/brief.json output/options
python skills/create-character-reference/scripts/encounters/enemy.py verify output/options
python skills/create-character-reference/scripts/encounters/enemy.py build output/options/A-stalker.json output/creature
python skills/create-character-reference/scripts/encounters/enemy.py verify output/creature
```

To rebuild the seven sample scenes with Blender on your path, use `python tests/check_blender_skills.py blender output/prototypes`. Choose a new output folder. Add `--only enemy` to run just the creature examples. Add `--repeat` to compare each monster’s measurements across two Blender processes. Each rig includes a reach and timing report and a check of framing and ground penetration on every frame.

### Building decay and dynamic weather

[Create Building Decay](skills/create-building-decay/SKILL.md) bakes persistent damage, repair and rain exposure maps for a measured facade. It requires NumPy and Pillow 9.1 or later. [Create Dynamic Weather](skills/create-dynamic-weather/SKILL.md) compiles a timed shower into an offline preview, a Three.js material adapter and portable curves using the Python standard library. Each skill runs independently.

```sh
python skills/create-building-decay/scripts/decay.py output/wall
python skills/create-dynamic-weather/scripts/weather.py output/shower --facade output/wall
python tests/test_decay_weather.py
```

Open `output/shower/index.html` and scrub past the rain to inspect drying. Edit copies of `wall.json` and `cues.json` for your own site. Add `--street output/weather` to the shower command to include the ground maps generated above. For the default shower, run `python tests/check_weather_runtime.py output/shower PATH/three.min.js` with Playwright, Chromium and a classic Three.js r160 bundle to check replay and protected areas in WebGL.

## Historical reconstruction

Start with a real place and a date. [Ten independent skills](examples/rio-1959/README.md#the-ten-skills) take a site from archival records and a measured plan to an editable Blender study. A plan alone can supply the first volume. A period photograph adds a camera and testable points.

[![Model of the rounded corner by Praça do Lido, Copacabana](examples/rio-1959/corner.png)](examples/rio-1959/README.md)

**[Rebuild the Copacabana corner](examples/rio-1959/README.md)** · [Dimensioned drawing](examples/rio-1959/blueprint.svg) · [Matched view](examples/rio-1959/matched.png)

## Repair a street

[Urban Fabric](skills/urban-fabric/SKILL.md) traces repeated defects in a street or kit. Follow the [self-contained repair example](skills/urban-fabric/references/inputs.md#try-the-repair-loop) with NumPy and Shapely 2. Project-specific adapters require their original source exports.

## Contribute

Add each new skill under `skills/<skill-name>/` with its own `SKILL.md`. Include a short invocation, output expectations and a reproducible check. Keep examples outside the installable folder. Use `output/` or a separate workspace for local experiments.

```sh
python -m unittest discover -s tests -v
```

To exercise gallery controls, run the following with Playwright and Chromium. Set `CHROMIUM_BIN` if needed.

```sh
python tests/check_gallery.py examples/martim-anes/index.html
python tests/check_gallery.py examples/edda-vale/index.html
```

## License

The [MIT license](LICENSE) covers the skill instructions, documentation, prompt text and code. AI-generated example images are included for demonstration and are outside this license. The bronze lamp photographs come from [The Metropolitan Museum of Art](https://www.metmuseum.org/art/collection/search/468205) under its [Open Access program (CC0)](https://www.metmuseum.org/hubs/open-access). The license does not grant rights to user-supplied references or other artwork.
