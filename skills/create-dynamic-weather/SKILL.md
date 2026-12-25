---
name: create-dynamic-weather
description: Create timed game weather transitions with changing rain, cloud cover, wind, wet walls, pooling and gradual drying. Use for runtime weather, Three.js material response and portable weather curves. Permanent wall decay and ground wear use separate skills.
---

# Create dynamic weather

## Production roles

**The user decides who does each step.** Claude or Codex can do any of it: 2D references, storyboards and drawings, modeling, rigging and animation through Blender CLI, engine work in Unreal Engine or Three.js, and review. Follow the user's choice. If they name nobody, the agent they asked does the work itself. Never refuse or hand off a step because of an agent's name. Where this skill, its references or its generated files say Codex, Astra, Claude or Opus, read it as whoever the user chose for that step.

When the user asks for a handoff, use the agent and model they name. In T3 that is `delegate_task` with the matching provider and model from its catalog. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. If the chosen agent or a needed tool such as an image generator is unavailable, say so and ask. Never substitute another agent without asking. A reference or review request alone does not authorize a build.

Establish the game clock, camera route, prevailing wind, open sky, overhead cover, drains and surfaces that must stay dry. Preserve existing lighting controls, collision and saved state. Decide whether weather is an authored shot, a game event or a repeating cycle. Use the same clock for rendering, particles and sound.

## Build and review

Run with Python 3.10+ from this folder. Use fresh output folders. The sample runs offline without other skills. Edit a copy of cues.json for the real sequence. The optional facade folder is a create-building-decay bake. The optional street folder is a create-weathering bake with dry and rain states.

```sh
python scripts/weather.py JOB/sample
python scripts/weather.py JOB/revision --cues JOB/my-cues.json --facade JOB/wall --street JOB/maps
```

Each cue contains [seconds, rain, cloud, horizontal wind in metres per second]. Start at zero, increase in tenths of a second and end within one hour. Rain and cloud are 0 to 1. Positive wind blows right along the study elevation. The fixed-step model starts dry and interpolates forcing at 10 Hz. Puddles lag surface moisture. Clouds slow drying and wind speeds it up. These are artistic response curves. For a wet opening, start playback after a lead-in shower. Check the last and first values before looping.

Inspect index.html offline. Scrub through onset, peak, cessation and recovery. The wall and ground panels stretch maps independently for inspection. Foreground rain crosses the camera view. Test roof cover and interiors in the actual world.

## Three.js

Load the generated sample.js and three-weather.js as classic scripts. Read weather.json as an array or embed it for offline use. Example for standard materials with UV0 and untouched shader hooks, using raw data textures with the same orientation as each mesh. A wall can use the baked albedo. Keep the original materials to restore and dispose the clones on teardown.

```js
const weather = createWeatherDriver(THREE, frames);
wall.material = weather.material(wall.material, surfaceMap);
street.material = weather.material(street.material, rainPhysicalMap, accessMap);
function updateWeather(gameSeconds) {
  const f = weather.update(gameSeconds);
  sun.intensity = clearSunIntensity * (1 - 0.72 * f.cloud);
  // Feed f.rain and f.wind to the project's outdoor particle and audio systems.
}
```

Use surface.png for surfaceMap, rain/physical.png for rainPhysicalMap and access.png for accessMap. Keep sRGB off for these masks. Use separate clones for walls and roads. Confirm UV alignment on a protected patch and a low point. The adapter changes diffuse color and roughness. The preview draws rain. In a 3D scene, restrict drops to visible outdoor volumes, cut them off at roofs and place splashes on exposed surfaces. Reuse the same sampled values when scrubbing or resuming.

## Unreal handoff and checks

Keep cues.json, weather.csv and the masks together. Map the time column to seconds and the other columns to linear float curves. Drive a Material Parameter Collection and Niagara from the same time. Multiply wall by surface R and B, ground by physical G and access R, and pool by physical B and access R. The CSV is a transfer table and needs conversion to the target project's curve format.

Compare dry, peak and recovery at the same camera. Check interior leaks, sheltered walls, clear routes, puddle boundaries and frame cost. Test a pause, a time jump and a replay. Report which engine integrations actually ran.
