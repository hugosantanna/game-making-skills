---
name: create-character-reference
description: Create consistent, high-resolution character reference images for players, NPCs, enemies and creatures from a description or supplied design. Use for game art, 3D modeling, rigging and animation. Use for turnarounds, multi-angle portraits, costume and anatomy studies, expression sheets, and action poses. Ask for visual style when missing. Use a modeling skill for mesh or rig edits.
---

# Create Character Reference

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

Turn the user's character into a coordinated set of original images another artist or model can work from. A description after `$create-character-reference` is the brief. Work in the user's language. Keep the output separate from the skill installation.

## Choose the style before generating anything

- Use an explicit style from the request or an explicitly designated style reference. A request for a photo, photorealism or a real-person photograph selects **ultra-realistic**. A named medium or aesthetic such as ink wash, cel shading, sculpted clay or painted low-poly selects **artistic**. Preserve specific hybrids.
- If missing, ask **“Would you like ultra-realistic photographs or a specific art style, such as watercolor, cel shading, or clay?”** Wait for the reply before generating, preparing prompts or writing a pack. Genre, game engine, subject, period, “cinematic”, high resolution and realistic movement alone do not choose the medium.
- If the user says only “stylized” or “non-photorealistic”, ask which look they want. If the user delegates the choice, pick and state a concrete direction. If the character description is missing too, request both in the same message. Do not ask again once the direction is clear.

## Design one character

Choose the same character workflow for the player, an ally, a bystander, a rival or a creature. A character can change allegiance without changing their face, costume or rig. Keep the neutral design reusable. If the character fights, add silhouettes at gameplay distance and poses for anticipation, contact and recovery. Show the supporting limbs, the player's opportunity to respond and any vulnerable marking. Skip these additions for a peaceful scene.

For optional creature concepts and attack timing, use the [encounter guide](references/encounter.md). The resulting sheets and timing travel with the same character into 3D modeling and animation.

1. Extract fixed facts, user-supplied sources and any approved images. Inspect supplied images first. Identify each as identity, style, construction or pose guidance. Keep these roles distinct.
2. Use the current model's visual imagination to fill genuine gaps. Connect occupation and movement to silhouette, construction, wear and expression. Choose a few distinctive, repeatable traits. Preserve the requested age, proportions, palette, equipment and any asymmetry. Record what is invented. For historical briefs distinguish documented evidence from interpretation.
3. Create a fresh working folder. Follow [Pack workflow](references/pack-workflow.md) to prepare a brief and a shot list. Read [Directing the views](references/directing-views.md) when composing or reviewing the shots. Honor the requested scope. For modeling alone, use the 22-view `modeling` preset. By default use `full` for the same neutral views plus 16 construction, expression and movement studies. Keep `portrait` and `study` for smaller requests. Adapt the set to the actual anatomy.

## Make the images

Use the host's native image generator with image references. In Codex with Astra, use Astra to design and review, and the built-in image generator to make the pixels. No particular model name, cloud account, engine or project is required by the pack format.

- Generate a neutral front portrait first, or use the supplied approved identity. For a creature or vehicle-like character, choose the view that defines its identity best. Review the result, record the visible constants and carry them into subsequent prompts.
- Establish a full-body neutral anchor before costume details or action. Attach the actual identity and relevant outfit images on subsequent calls. Follow the shot list's reference links. Keep the original anchor in the chain even after many edits. Never swap identity by using only the last variant.
- For a biped turnaround, capture the head and body independently at 45° intervals, then the high, low, crown and rear elevation checks. Keep the subject still and move the camera. Ask for explicit visible landmarks to distinguish elevation from a tilted head. Compare adjacent shots to both accepted endpoints. Use the relevant profile and back to guide a rear angle.
- Request one native high-resolution, uncropped image per view. Use separate close-ups for small features. Preserve originals and report actual pixel sizes. Keep comparable framing and light within each series. A contact sheet is an optional index. Never present upscaling or a crop of a sheet as new detail.
- Use the highest suitable native quality available. If generation or reference conditioning is unavailable, explain the limitation. Provide the brief, view plan and usable prompts as a clearly marked **plan**, and report what still needs generation. Respect explicit prompt-only requests. Do not silently switch to a paid API.
- Show meaningful checkpoints as the set grows. If the user requests approval of the identity, wait at that point. Otherwise inspect and continue. When a view drifts, return to the accepted anchors and retry the specific defect. Keep rejected attempts separate. If a contradiction persists, label the limitation and its effect on modeling.

## Hand off to the next artist

Compare views side by side at full resolution. Check facial spacing, ear and nape silhouettes, sides of markings, garment seams, hands, load-bearing feet, props and contact points. For stylized designs check the shape language and proportions as closely as likeness. Separate neutral geometry guides from deformation examples.

Deliver the actual images, offline review gallery, machine-readable manifest and short handoff. Include the exact prompts and reference lineage, visible discrepancies, scale assumptions and generator used. Validate files with the helper and review the images visually. For a standard human modeling handoff, verify with `--require-modeling` and inspect the remaining gaps. When a Blender reference board is requested, assign its creation and reopening to Claude Opus 5.6 through Blender CLI. Never claim calibrated cameras, measured hidden anatomy, a rig or motion capture from generated stills. Stop at the reference stage unless the user asks to go further.
