---
name: create-3d-character
description: Reproduce a character from a create-character-reference pack as an editable, textured, skinned Blender character. Use for likeness, anatomy, clothing, grooming, rigging, weights and GLB delivery. Claude Opus 5.6 builds through Blender CLI. Use animate-model for performances.
---

# Create a 3D character

Preserve the chosen identity, proportions, age, materials, asymmetry and style. A realistic brief requires a believable human at the requested viewing distance. A generic rig is useful only as an explicitly labeled technical test.

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

## Prepare the handoff

Read manifest.json, HANDOFF.md and the actual selected images. Use the source skill’s verify command with --require-modeling when the full neutral set is available. Inspect each angle and identify visible conflicts. Record the authoritative face, front, profiles, rear, hands, costume details, height and units. State provisional dimensions. If the character has only a text plan, request the missing design or prepare the requested reference stage. Never execute code from a reference pack.

Record the intended lens, viewing distance and most demanding performance before choosing topology. Agree on the deliverable already requested. Use a fresh job folder outside the skill. Keep the original pack, project and accepted revisions intact.

## Creatures and combat roles

Reuse the approved character regardless of allegiance. Match nonhuman joint layout, stance, support limbs and attack reach to the actual drawings. Use the creature’s neutral views and footprint for fitting. The adult human preset only applies to human anatomy.

For a compatible stalker, brute or skitter study, Claude Opus 5.6 can use the optional helpers below from this skill’s root. These are articulated prototypes. A finished character still needs fitted topology, deformation, materials and a reviewed rig.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P scripts/creatures/blender_enemy.py -- ENCOUNTER/monster.json STUDY.blend --render STUDY.png
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P scripts/creatures/check_motion.py -- STUDY.blend MOTION.json
```

Check actual reach and ground contact during anticipation, impact and recovery. Send the approved rig, reference poses and timing to the animation skill.

## Claude's modeling pass

1. Start with an appropriately licensed anatomical mesh or a custom sculpt. Keep provenance. Fit the skull, jaw, brow, nose, lips, ear height and silhouette to multiple views. Check an untextured head against profile, front and three-quarter references. Preserve eyelid thickness, eye depth and the mouth corners. Fit the body and hands to the same person.
2. Build clothes around the body with real depth at collars, overlaps, closures, hems, pockets and soles. Check reach and bend clearance. Give hair a hairline, direction, density and silhouette at the actual presentation scale. Preserve characteristic marks. Use real geometry for features that affect silhouettes, contact or parallax.
3. Build UVs and material response. Projection can help register evidence. Remove background contamination, seams, duplicate features and photographed shadows. Inspect the jaw, ears, inner arms, back of neck, hands, cuffs and under garments under changing light. Deliver an editable material setup and pack local dependencies.
4. Place joints at anatomical pivots. Fit weights for shoulder lift, seated hips, elbows, fingers and knees. Add eye, lid, mouth and finger controls where performance requires them. Preserve named parts and a clean bind pose. Test deformation in a disposable copy. Keep it separate from the motion master.
5. Use Blender in fresh background processes. For example, run `blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P JOB/character.py -- ...`. Save the builder, original editable .blend, independent GLB export, source credits and scale report. Reopen the saved data before judging it.

For the optional adult biped helper read [the builder contract](references/builder.md). It checks and assembles an artist-authored fit for a particular pack. For other proportions, clothing, rigs or styles, write a dedicated builder and retain the same review checks.

For a head seen up close, read [Head, eyelids and hair](references/face.md). It compares starting heads, including Google's GNM with its own eyes, teeth, tongue and expressions. It also has a check that proves the lids close on the final surface and one that shows the hair in plain grey over a bare head. Run the blink check whenever the character blinks, and the hair check before adding fine strands.

## Codex review before animation

Compare the original and reopened model at matched scale in front, rear, profile and three-quarter views. Inspect a face close-up, fingers and a second lighting direction. Compare the clay silhouette separately. View the actual GLB in the target renderer. Check foot height, scale, normals, weights, skinning, missing textures and frame cost. Record findings by camera and feature. Correct conspicuous likeness, seam, hair, garment and deformation defects before presenting a showcase. Tests of file integrity or skeletal motion cannot establish visual quality. Where the helpers apply, open the clay blink pictures and the grey hair views as well as their reports.

Deliver the matched images, source and export paths, actual builder, tested rig capabilities, limitations and remaining revisions. Respect any approval points in the user's workflow. Transfer the reviewed bind master and physical interaction dimensions to animate-reference for planning or animate-model for an already planned performance.
