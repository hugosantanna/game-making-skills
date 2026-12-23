---
name: create-street-life
description: Populate an existing game street, market, lane or square with trades, believable prop groups, daily activity and night lighting. Generate measured placements, clear passage, three times of day, and optional editable Blender staging. Use for lived-in streets and changing activity along an existing route.
---

# Create Street Life

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

Use the independent [Astra → Claude → Astra workflow](references/production.md). Begin at a real doorway and work out what has just come through it. People, traces and sounds should make that answer legible.

## Astra directs

Walk the site at player height. Record which doors open, where loads arrive, who works there, what the neighbourhood can afford, where the crowd thins and how much space a player or cart needs. Preserve entrances, crossings, quest paths, accessible routes, silhouettes and other contributors’ work.

For each active frontage, name a task, a tool, incoming goods, outgoing waste, a sound and one physical mark that follows from the task. Keep clusters uneven. Put detail near eye level and at meaningful stops. Change occupations, posture, repairs, stock and light together. Aim for different reads at arrival, trade and closing time. Keep some places dark.

From `scripts`, start a writable job outside the skill. Replace the starter’s dimensions and invented occupants using [the staging format](references/street.md).

```sh
python street.py init STREET.json --name "Dyers Row"
python street.py build STREET.json NEW_STAGE
python street.py verify NEW_STAGE
```

Use `index.html` to switch hours. Inspect the explicit omissions and circulation. Discuss two or three composition options where the user has a design choice. Use the measured layout and actual drawings for approval of new work. Reuse approved assets when they fit.

## Claude stages the work

Give Claude Opus 5.6 the approved composition, measured site, catalogue of permitted assets and `staging.json`. Make a separate editable scene per required hour. From `scripts`, use the chosen time and fresh output names.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P blender_street.py -- NEW_STAGE/staging.json MARKET.blend --phase market --render MARKET.png
```

The tool creates proxies for scale and grouping. Match art direction with existing assets or replace the proxies in production. Check eye lines, support, hand contact, wear, fabric thickness, shadow and reflection under the real light. Keep source changes reproducible.

## Astra verifies the street

Inspect actual renders and measurements. Get approval before importing a new model. Use `placements.csv` as a proposal for the project’s placement system. Map item IDs to approved art and the task descriptions to working animation, navigation, sound and schedules. Codex integrates the scene in the engine and checks the protected paths and thresholds.

Repeat the walk in both directions in the game. Check collision and turning room at the busiest hour, night legibility, visible repetition, disappearing stock, cue timing, and performance. Keep static placement tests distinct from live pathfinding and behaviour. Report anything omitted and the reason. Stop at the requested deliverable.
