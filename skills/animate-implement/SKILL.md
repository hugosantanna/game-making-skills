---
name: animate-implement
description: Implement existing character animations in Three.js or Unreal Engine with Codex. Use for importing exported actions, controller state, player interaction, playback, blending, synchronization, contact checks, or an offline motion viewer.
---

# Animate Implement

**Codex owns this step.** Use the exported performance from `animate-model` or a supplied equivalent. Work in the requested engine. Preserve the original asset, skeleton, curves and gameplay bindings. Return defects in the performance or rig to the Blender author.

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

## Establish what was delivered

Read the actual clip names, sample times, loop policy, scale, actor forward axis, skin bindings and root motion. Compare against the storyboard and motion report. Record the revision, verified authorship and target project. Do not assume every rig or export matches the example.

## Connect the performance

- **Three.js.** Load the skinned asset once, retain named actions on one mixer per actor, and advance the mixer from elapsed seconds. Loop locomotion and idle. Handle interruption, replay and the final pose of one-shot gestures explicitly. Keep a seated pose until the requested exit. Blend only poses with compatible contacts.
- **Unreal.** Use the project's established skeletal import route and intended skeleton. Verify scale, root, retargeting and orientation before wiring the clips into the Animation Blueprint, state machine or montage. Drive transitions from gameplay, and synchronize contact events with the approved frames. Check the result in the intended level after reload.
- **Both.** Use exactly one source of world travel. For an in-place walk, the authored speed is travel per cycle divided by duration. Match playback rate to movement. With root motion, avoid moving the actor a second time. Align interactive seats and grips to their measured transforms. For combat, check occlusion, timing, cancellation and one hit per intended target.
- Check first, contact, recovery and final frames, then inspect the transitions at normal speed and in slow motion. Verify input, grounding, body and cloth clearance, direction, loop seams and frame cost. Compare the export with the engine before assigning a defect.

## Deliver an animation study

For a presentation, use the selected engine to render a clean portrait film. Keep debug overlays and guide images in a separate review. Use the actual imported mesh, bones and facial curves. Show a live facial performance first, then a full figure and a closer portrait turn. Distinguish an actor turning on a turntable from a skeletal head turn. Label the actual engine and the source of the motion.

- Reopen the saved level and sample the face at rest, full blink and maximum expression. Compare the engine result with the exported timing. Check the eye reflections and the skin response at full resolution in front, three-quarter and profile views. Keep the iris visible, including on the shadow side.
- Check silhouette, framing, floor coverage, feet and contact shadows throughout each rotation. Render exactly one revolution, leaving the duplicated endpoint out. Verify both sides of every cut. A turntable is a presentation shot and does not establish locomotion or game readiness.
- Keep the editable project, source export and a silent constant-frame-rate H.264 MP4 in yuv420p. Use the film plus a self-contained HTML player as the viewing copy. Supply the exact chapter start frames, including zero. The example below matches a 30 fps, 672-frame edit with cuts at 9.6 and 16 seconds. Choose the actual timings for other performances.

```sh
python scripts/study.py JOB/Study.mp4 JOB/Study.html --name "Edda Vale" --credit "Blender → Unreal Engine 5.9" --chapter 0 "Facial motion" --chapter 288 "Whole character" --chapter 480 "Portrait rotation" --poster 140
```

The packer requires FFmpeg and ffprobe. It validates the stream and embeds the poster, thumbnails and movie locally. Open the HTML offline. Check the chapter buttons, pause, loop, seek, arrow keys and horizontal drag. Compare the embedded film with the approved export before sharing.

## Local Three.js review

The optional viewer uses a local Three.js r187 package. It embeds the GLB and modules in a new offline HTML file. It reads `motion.json` beside the GLB when present. Pass `--report FILE` for another location. Keep verified credits in `--credit`. When allowed, `--reference PACK` includes the front body and head reference images. The review stool is a visual aid for the seated biped test.

```sh
python scripts/viewer.py PATH/node_modules/three JOB/Motion.glb JOB/review.html --title "Character review"
```

For the Edda example, add `--poses PATH/pose-study.png` alongside `--reference PACK` to compare sitting and waving with the storyboard. The optional walk image comes from `images/walk-contact.png`.

Open the file in a WebGL2 browser. Play, pause, rotate and scrub every action. Check the face in portrait view, the planted feet from the side and the hips against the seat. On the same paused frame, alternate between the finished surface and **Skeleton**. Select the relevant joint and step through contact. Joint positions measure exported bone origins in scene units. They do not establish skin contact. For an in-place walk the moving grid follows the travel value in the report, assuming glTF +Z travel. It is a visual guide.

Verify the current clip and time stay fixed across display changes. Where possible, replay the controls with Playwright, capture the same views for each revision and compare them at normal speed. Include the source revision in any footage. A viewer demonstrates playback. Only claim game integration after testing the real controller and project.

## Optional side-by-side review

Use the generated HTML, its matching motion report, Playwright with Chromium and FFmpeg with H.264 support. Choose the exact exported clip name. For a different rig, omit the joint flag or use the actual name in the Skeleton menu.

```sh
python scripts/record_review.py JOB/review.html JOB/walk-check.mp4 --clip Walk --joint Foot.R
```

The two panes sample the same action, camera and times from one GLB. The left pane shows the surface and the right pane exposes the rig. The exporter checks each frame offset. A cycle omits the duplicate endpoint. A one-shot holds its final pose for half a second. This capture shows authored motion and does not measure real-time frame rate or physical balance.

Return the engine changes, bindings, usable review file, test results, unresolved issues and exact source revision. Keep publication and release packaging separate.
