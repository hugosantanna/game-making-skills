---
name: animate-reference
description: Create 2D animation references, storyboards, key poses, contact sheets and timing plans for a character, gesture, locomotion cycle or physical interaction. Codex prepares the visual brief before Blender animation.
---

# Animate Reference

**Codex owns this step.** Deliver 2D references and timing. Leave the rig, animation curves and game project unchanged.

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

## Plan the movement

Start with the character design, approved pose references, motion request, target camera, scale and any existing rig report. Reuse supplied references first. For each movement define the intent, start and end poses, speed, handedness and gaze target. For interactions record the object's dimensions, the surface touched and the actor's position relative to it. Mark estimates explicitly. For real people, use only the supplied material covered by the request.

Choose a time base, clip name, duration, loop or one-shot behavior, and whether travel is in place or driven by the root. Use seconds and metres. For an in-place walk, give the intended travel per cycle so the engine can match the feet to the ground. For sitting, mark the seat top, the horizontal offset of the seat center and the first frame on which it supports the actor.

## Draw and check the poses

1. Codex draws the key poses with the same proportions, camera, ground line and scale. Include anticipation, weight transfer, contact and recovery. Include enough intermediate poses to show the path of the movement. Show a second angle where an object or limb hides contact.
2. Label support limbs, intended force, gaze, hand and finger positions, clothing clearance and recovery. Check the line of action, balance and silhouette from the game camera. Separate a reference photograph or style example from a drawing made for the current shot.
3. For a combat action include the visible warning, committed direction, contact window and recovery. Keep the character's established identity. For a cycle, compare both the pose and direction of motion at the seam.
4. Review the storyboard with the user when they request a design decision. A timing plan without artwork is a draft. List missing poses rather than implying that they have been drawn.

## Hand off

Use [the example timing plan](references/performance.json) as a template. From this skill folder, run the following with the job's plan, a folder containing the pose images and a new output folder.

```sh
python scripts/storyboard.py JOB/performance.json JOB/poses JOB/board
```

Inspect the generated HTML and the missing-pose count. Deliver the board, timing, source images and unsolved questions. The helper checks the schedule and assembles existing artwork. Codex draws missing references. If the user also requested a 3D performance, send the reviewed board, character master and rig report to `animate-model`. A reference-only request ends here.
