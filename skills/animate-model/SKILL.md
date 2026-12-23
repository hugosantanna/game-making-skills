---
name: animate-model
description: Have Claude Opus 5.6 author and revise 3D character animation on an existing rig through Blender CLI. Use for Blender actions, walk cycles, gestures, contact, root motion and animated GLB delivery from a storyboard.
---

# Animate Model

**Claude Opus 5.6 owns this step in Blender CLI.** Codex passes the approved reference and reviews results. For missing geometry or a new rig use `create-3d-character`. For motion planning use `animate-reference`. Engine work belongs to `animate-implement`.

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

## Inspect the inputs

Use the reviewed rig and the supplied storyboard, contact poses, measured objects, camera, time base and travel policy. Compare the planned clip names and durations against the requested performance. Identify missing poses and unsupported controls before starting. Preserve the neutral master. For a creature, use its actual support limbs, joint limits and contact windows.

## Claude authors the motion

Work in a fresh folder. Open trusted .blend files in Blender CLI with factory startup, auto-execution disabled and a nonzero Python exit code on error. Inspect the rig, constraints, action slots, rest orientations, skin weights and required control names. For custom rigs write and retain an asset-specific script. Never coerce an unknown rig by renaming random bones.

- Block the anticipation, transfer of weight, contact and follow-through. Lead with the eyes and head where appropriate. Keep shoulders, elbows, wrists and fingers anatomically related. Compare silhouettes at the intended camera distance. Inspect intermediate frames in both directions.
- For locomotion measure the world displacement of a planted sole after compensating for in-place travel. Keep the swing foot clear. For seating, keep the feet grounded, move the hips back and let the torso counterbalance. Inspect clothing through deep flexion. Preserve prop alignment and ensure both hands have plausible contact.
- Save named actions with their intended duration, first sample, loop policy and travel distance. Preserve editable animation curves. Export only the selected assets and actions. Reopen the saved file, reimport the GLB and compare contact frames, durations, loop seams and bone motion. Return playback and contact limitations.

The supplied Blender 5.3 generator expects a clean `workwear-v2` master from the companion character skill. Omit `--clips` for all six actions, or list a subset such as `--clips FaceStudy HeadTurn`. The Unreal showcase needs both of those actions. Use `--fbx` for additional FBX exports when the target needs them. The example imports the GLB.

| Action | Duration | Check in the reopened performance |
|---|---|---|
| Idle | 3 s | Breathing and blink across the loop |
| Walk | 1 s | Planted boots and in-place travel |
| SitDown | 1.8 s | Feet, hip contact and the final seated pose |
| Wave | 2.4 s | Shoulder lift, wrist and finger clearance |
| HeadTurn | 6 s | Eyes leading the neck, both directions and return to rest |
| FaceStudy | 9.6 s | Complete blinks, brow motion, smile and lip compression |

For facial work, inspect the upper and lower lids at the peak of the blink, both eyes at three-quarter angles and the skin under the chin at each turn. Check that the exported curves move the face and lashes together. These actions are fitted to Edda. Adapt the rig and controls before authoring a different performance.

For the Edda study, read the foot contact and sole penetration measurements in `motion.json`. For SitDown, check seat overlap as well. Compare the side contact frames against the 2D reference. Treat the first Blender frame as time zero when comparing it with storyboard offsets. A joint position alone cannot verify that a boot sole or a jacket clears the surface.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P scripts/animate.py -- JOB/Character.blend JOB/motion --render
```

Return the editable motion master, GLB or requested engine export, timing report and matched views. Record sampled frame times, loop policy, contact error, root behavior, travel per cycle and remaining issues. Send the export to Codex for `animate-implement`.
