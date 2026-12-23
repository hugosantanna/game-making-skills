---
name: create-prop-reference
description: Create consistent multi-angle game prop art and dimensioned blueprints for artists and 3D modeling. Start by offering to use or find a real object, or work from the description alone. Use for object turnarounds, measured projections, material and construction details, working states and Blender reference boards. Use a modeling skill for actual geometry.
---

# Create Prop Reference

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

Treat the text after `$create-prop-reference` as the brief. Work in the user's language. Keep the deliverable outside this skill.

## First, settle the optional real reference

**Always make this the first step.** A real reference is optional. Resolve this choice before designing the prop, preparing prompts or generating images.

If the choice is open, ask **“Do you have a photo or link to a real object, would you like me to find one, or should I work from the description alone?”** Wait for the choice. Include any missing subject and style question in the same turn, reference first. A style image alone leaves the object choice open. Honor a clear answer without asking again.

- **Use theirs.** Open the supplied photos, link or measured drawing. Inspect the actual views. Identify what each establishes. Resolve competing examples only when the difference matters.
- **Find one.** When asked to search or entrusted with the choice, prefer one identifiable object from a museum, maker or archive with useful angles and dimensions. Inspect the images, share the original link and say what will carry over. A related object may guide a single joint or material on an invented prop.
- **Skip it.** When the user chooses the description alone, proceed without a search or upload. Mark invented details as design choices.

Record origin, permitted use, visible features and uncertainty. Distinguish the actual object from an analogy, a style image and a generated reconstruction. If a source is inaccessible, say what is missing and offer a usable alternative. Never claim an unseen side or guessed dimension as observed. For a source search alone, deliver the findings here.

## Choose the visual style

Use an explicit medium or designated style image. A real object can guide form even for a painted prop. If the look is missing ask **“Should the result look like an ultra-realistic photograph or follow a particular art style?”** For “stylized” alone ask which look. If matching the supplied photos is explicit, use that look. If the user delegates style, pick and name one. Settle the look before preparing prompts.

## Establish one prop

1. Define what the player recognizes, how the prop rests, hangs or fits a hand, and what moves. Name the front by a visible feature. Left and right are fixed from the front view. Record the resting state, material boundaries, asymmetric marks, fastening counts and clear space at joints. Label design choices separately from evidence. Use a real dimension only with its basis.
2. Follow [Pack workflow](references/pack-workflow.md) to load the reviewed sources first or record the choice to omit them. A genuine matching photo may fill a planned view directly. Use a related object only for the agreed features. Inspect the shot plan and tailor the angles, contact points, close-ups and states to this prop using [Directing the views](references/directing-views.md).
3. Honor the requested scope. Start from `concept` for one defining view, `study` for a quick check, `modeling` for twelve neutral directions, or `full` by default. Trim redundant views and add missing evidence. A source-only or prompt-only request stops there.

## Produce and review each view

- Use the host image generator with the actual images attached in the planned order. In Codex use the built-in image tool. Start with the approved object or a three-quarter view that establishes it. For a requested approval, show that first design and wait. Otherwise inspect and continue. Do not regenerate usable originals.
- Keep the original visual anchor and the nearest accepted views in the reference chain. Name each input's job. Move the camera around the stationary prop for the neutral turn. Inspect adjacent silhouettes, openings, far-side fittings and repeated marks. Generate a separate native high-resolution image for each angle or detail. Avoid mirrored views, enlarged crops and contact sheets as new evidence.
- Compare changed states against the resting view at the same angle. Check the hinge, threads, grip or support and identify any imagined interior. On drift, return to the strongest originals and retry that defect. Keep rejected attempts out of the pack. Record the exact prompt, references, visible result and limitations.
- If image generation or reference input is unavailable, give a clearly labeled plan with usable prompts and remaining work. Keep any supplied images separate from proposed views. Do not silently switch to a paid service.

## Draw the blueprint

For a full or modeling pack, or when a blueprint is requested, follow [Drafting the blueprint](references/blueprint.md). Draw aligned front, right and top outlines from the accepted art. Use one scale, the same resting state and a shared datum. Mark important pivots, mating faces and supports. Distinguish documented sizes, user or design specifications, estimates and unknowns. Keep the machine-readable dimensions and drawing in sync. Do the drafting yourself.

Open the actual drawing. Compare all three projections to the originals. Fix inconsistent positions and inspect the dimension labels. When scale is unsettled, provide the reference layout and identify the missing measurements. Never invent precision to pass a check.

## Hand off

Deliver the originals, offline comparison gallery, blueprint, manifest and artist notes for the requested scope. Use `--require-modeling` for the twelve-view turn and `--require-blueprint` for a dimensioned sheet. When a Blender handoff is requested and available, build and reopen the optional board. Explain which images are evidence, which are interpretations, what dimensions remain unknown and where a modeler must check fit or movement. For a Claude Opus 5.6 modeling handoff, give the path to the verified pack with its drawing and original views. Stop at references unless the user asks for more.
