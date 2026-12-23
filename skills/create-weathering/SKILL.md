---
name: create-weathering
description: Build and inspect ground wear for game streets, courtyards and service lanes. Use for mud, puddles, gutters, stagnant runoff, cart ruts, footprints, hooves, manure, litter, worn thresholds, cracked paving, moss, trade stains and dry or rainy variants in Blender or Unreal. Use on its own or with a street-life brief. For street layout or casting a crowd, use the appropriate design workflow.
---

# Create weathering

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

Give marks a cause, keep the route usable and show the result from the player’s eye level. Work locally. This skill includes all its own generation scripts.

## 1. Read the place

- Locate the actual project, level, editable generator, materials, terrain and reference build. Capture a repeatable approach, its reverse and a low detail view. Read the local historical and art documents when the setting calls for it. Separate evidence, reconstruction and invented activity.
- Trace a person or a load from its source to its destination. Check the actual stopping point. Mark the dry path, doors, crossings, carts, animals, crew, props and surfaces that must be left alone. Check the grade, high edge, water source, low points, drains and outlet. A working fountain with a sound rim needs a splash or handling story to explain water outside it.
- Write down who cleans the space, how often and where the last rain would linger. A maintained court can read through a single worn repair under a carrier’s usual stop. Save deep mud and coarse refuse for sites with an actual source. Change material response, edge wear and plant growth with use and season.
- On an existing landmark, retain the original geometry, hydrology, named materials, resident schedule and collision. Use its own coordinate system. The rectangular street study is optional. Transfer only the approved marks through the project’s editable sources.

## 2. Direct the art

Follow [the production handoff](references/production.md) for authored assets. Codex directs and draws alternatives, Claude Opus 5.6 models and Astra verifies. Show the user two or three actual sketches of different solutions. Wait for a choice. Develop and check measured drawings. Wait for drawing approval before producing the model. Wait for model approval before any import. Codex implements the surrounding scene and verifies the result in the engine. Use the existing project record if present. Preserve user decisions, critique and revisions. The scripts below also work on an independent test fixture. They do not grant production approval.

## 3. Generate a study when useful

Run from the skill folder. Use Python 3.10+ with NumPy for baking. Blender’s bundled Python also works. Choose a different writable output directory for each revision and keep it outside the skill. Replace JOB with that directory.

```sh
python scripts/weather.py init JOB/lane.json --preset market --seed 73 --season autumn
python scripts/weather.py build JOB/lane.json JOB/maps
python scripts/weather.py verify JOB/maps
```

Automatic resolution keeps longer streets within the texture budget. For a small test, `--ppm 96` requests 96 pixels per metre. Before building, edit the measurements, occupations and traffic. Use `--from-street PATH/staging.json --phase market` on `init` to keep a street-life scene’s reserved positions. A plain street brief also works. Standalone presets are `court`, `avenue`, `market` and `alley`. The market is a fictional test setup. Read [ground controls and channel packing](references/ground.md) before adjusting the masks, scale or drainage.

Open `JOB/maps/index.html` offline. Check dry, rain and drying at matching scale. Inspect the track and grime layers, trade residue and protection mask. Check omissions. The clear strip excludes physical clutter. Footprints, water and residue may cross it. To keep a mosaic or ceremonial route clean and dry, add a protected rectangle and preserve the original material wherever the red access channel is masked. Read shaded relief and specular response in 3D.

## 4. Make the Blender pass

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P scripts/blender_weather.py -- JOB/maps JOB/wet.blend --state rain --view player --render JOB/wet.png
```

Choose `--view reverse`, `low`, `drain`, `stable` or `plan` for further passes. Drain and stable require a matching prop. Use `--bare` to omit mock buildings or `--street PATH/market.blend` with a matching staging input. The helper writes a new master. Inspect the packed maps and geometry again after reopening. Compare the same camera in each state. For a separate Unreal visual check or an approved integration, follow [the engine guide](references/unreal.md).

## 5. Verify and deliver

- Inspect native pixels and the full frame. Confirm a coherent water line, settled props and varied edges. Check at least one trade source, the quietest patch and the transition to existing paving. Fix floating leaves and repeated stamps. Keep the middle clear of solid clutter. A roughness change alone cannot make an uphill puddle plausible.
- Check access on foot and at night in the target game when in scope. Keep the ground collision separate from decorative water. Do not add collision to litter. Measure triangle, texture and frame budgets before scaling up. Compare the same views after reload.
- Deliver the brief, original local outputs, before/after views, checks and omissions. Identify any untested layer. The generated weather states are static studies. Dynamic rain, gameplay effects, collision changes and population behaviour require separate implementation and checks.
