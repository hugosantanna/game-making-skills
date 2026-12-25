---
name: urban-fabric
description: Repair existing game cities and repeated asset defects from screenshots, F12 camera records, survey data, Blender meshes or Unreal generators. Use for glued houses, roads to nowhere, blocked entries, broken paving, intersecting arches and columns, detached awnings, stretched cloth, and fixes that must reach a whole kit.
---

# Urban Fabric

## Production roles

**The user decides who does each step.** Claude or Codex can do any of it: 2D references, storyboards and drawings, modeling, rigging and animation through Blender CLI, engine work in Unreal Engine or Three.js, and review. Follow the user's choice. If they name nobody, the agent they asked does the work itself. Never refuse or hand off a step because of an agent's name. Where this skill, its references or its generated files say Codex, Astra, Claude or Opus, read it as whoever the user chose for that step.

When the user asks for a handoff, use the agent and model they name. In T3 that is `delegate_task` with the matching provider and model from its catalog. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. If the chosen agent or a needed tool such as an image generator is unavailable, say so and ask. Never substitute another agent without asking. A reference or review request alone does not authorize a build.

Repair the source of a visible problem. Return actual staged edits, before and after evidence and the limits of the tests. Keep working saves, other contributors’ changes, historical plans and original images intact. A defect list alone is incomplete when an authorized repair is possible.

## Astra locates the fault

1. Inspect the user's frames at full size. Find the matching camera sidecars, build, map, settings, ground level and exact owner. Preserve originals. Match a crop by multiple distinctive features. A likely family is sufficient to test a hypothesis. Do not assign an exact address from a crop alone.
2. Check project instructions, sources and historical evidence. Trace each visible piece through placement, kit, generator, export, collision, material, animation and final render. Inventory every dependent placement. Separate a common defect from an authored exception like a party wall, an alley serving one door or a deliberately worn hem.
3. Reproduce one case. Compare arrival, a held camera, the reverse and a fresh approach. If the object finishes loading while the camera is still, investigate visibility, streaming, alternate meshes and bounds. If the defect is in the source triangles, fix that geometry. When both occur, track two issues.

## Make a repair

Read [the repair guide](references/repairs.md) for the applicable checks. Fix the smallest owning source, then regenerate into a fresh directory. For a repeated defect, prove one occurrence, then recheck the full dependent set and unaffected controls. Use the project's native workflow for uncovered formats. Keep the original as a rollback. Preserve intentional asymmetry, wear, materials, scale, random seeds, transforms, interaction points and protected parcels.

Run from this skill's `scripts` directory using Python 3.10+ and absolute work paths. Read [the inputs and commands](references/inputs.md) first for dependencies, supported shapes and exit codes.

* Use `fabric.py photos` to match Regia F12 pairs and `fabric.py frames` to compare fixed regions.
* For a create-city plan, use `fabric.py repair PLAN NEW --rules RULES` then `fabric.py verify PLAN NEW --rules RULES`. Open the generated comparison. Without measured permissions the tool reports remaining decisions. Do not fabricate a permission, access route or local history to force a pass.
* For the Regia district read [the Regia adapters](references/regia.md). Use `survey.py` to check a residential survey, `regia.py` to repair the Mese awnings and `stoa.py` to repair the four measured civic arcades. Use the matching revision or port the repair deliberately. Keep private game exports separate from this skill.
* For a different project, establish the same failure in its editable source, add a regression test, and run its generator in isolation. A tool that cannot interpret the input must report the missing evidence.

## Claude reproduces the 3D result

Use the Astra → Claude → Astra workflow for Blender work. Give Claude Opus 5.6 the inputs, tested sample, camera records, bounds, protected attachments and acceptance checks. Ask for actual geometry in matched views from the front, reverse and below, plus motion samples where relevant. Use private working files. If unavailable, preserve the handoff and identify the missing visual check. Continue independent tests.

For an authored redesign, Codex draws two or three directions. Get the user's choice, develop measured drawings, and obtain drawing approval before production modelling. Show the actual Blender model and wait for explicit approval before Unreal import. A technical replay of existing triangles requires no new design decision.

## Astra verifies and hands back

Inspect the images before the maker's explanation. Reopen saved outputs and rerun checks independently. Compare contacts, walkable routes, collision, lighting, triangle and draw budgets, motion and downstream effects. Reject or revise regressions. Retest the exact original cameras, related uses and a negative control. A passed plan or source export still needs a separate game test. When an approved change includes world integration, Codex implements the surrounding paths, terrain and props in Unreal Engine or Three.js and verifies the result.

Return the locations, observed cause, changed artifacts, measured before and after, remaining exceptions and rollback. Say explicitly whether the user can see it in the running game. Do not publish or alter shared builds as part of a private trial.
