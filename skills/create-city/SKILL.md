---
name: create-city
description: Design and build a playable game city, district, neighbourhood or street from a brief or existing site. Produce an editable street network, protected sites, building plots, a player-height route and an optional Blender blockout. Use for urban layout and growing an approved street into a district.
---

# Create City

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

Run the **Astra → Claude → Astra** process in [Production](references/production.md). This skill works independently. Start with what the player does, then design the shape of the place around it.

## Astra establishes the street

Read any supplied plans and project generators first. Identify the existing movement network, slopes, water, property lines, protected sites, player scale and expected frame budget. Record which parts are known, inferred or invented. Preserve existing placements. For a new fictional city, establish a reason for the settlement, a route that predates it, what people trade and which part has changed hands.

Decide how an arrival, a goal and a return view differ. Make two or three alternatives for a real design choice, keeping scale and cameras comparable. An unresolved destination stays open until the user chooses. Give each district a mix of uses, roof shapes, plot sizes and heights. Place service routes behind businesses and quieter stretches between intense ones. Fit the roads to the terrain and movement before dressing them.

Create a separate JSON brief per option and edit it using [the site format](references/layout.md). Run each command from `scripts`, with paths to a writable workspace outside the skill.

```sh
python city.py init SITE.json --name "Lantern Quay" --seed 21
python city.py build SITE.json NEW_PLAN
python city.py verify NEW_PLAN
```

Open `index.html` locally. Inspect the plot map, entrances, route, exclusions and camera table. Show the user the alternatives. Develop the chosen plan into checked, dimensioned drawings. Get approval before production modelling. The starter is an invented neighbourhood. Replace its geometry for a real site.

## Claude builds the blockout

Give Claude Opus 5.6 the chosen `plan.json`, the drawings, protected boundaries and the actual project coordinate convention. Use the Blender CLI helper for a first editable massing study.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P blender_city.py -- NEW_PLAN/plan.json DISTRICT.blend --render OVERVIEW.png
```

Check the reopened scene, human scale, roofline, thresholds and lines of sight. Use project geometry where the planar site approximation would be wrong. Keep the blockout separate from finished buildings.

## Astra proves one walk

Compare the massing and measured design. Get user approval of the model before engine import. Walk the grey layout in the intended engine with people for scale. Check the route against the approved map before committing to a finished stretch.

Finish a representative corner first, often 60–100 m. Compare shade, dusk and night from the same stops in `walk.json`. Check what the player can reach, collisions, steps and frame times. Resolve problems on the pilot corner before spreading its kit and honour any additional project approvals. Then reuse structural pieces, vary repairs and occupancies, and hand-place transitions where people stop. Report which parts are playable, which are skyline and which tests remain. Keep generated plans and user decisions in the local job folder.
