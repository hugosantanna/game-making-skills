# Direct → build → verify

The user decides who directs, builds and verifies. Astra (Codex) and Claude below are example names for those three jobs. One agent may do them all.

Each installation stands on its own. Use a writable job folder outside the skill. The scripts make local proposals. The director runs the production workflow in T3 and records actual decisions. For a planning-only request, stop at the requested output. A generated file, a tool exit code and a critic’s verdict cannot stand in for a decision.

## Astra directs and draws

Astra is the Codex director. Read the project instructions, brief, site or arena, existing systems and protected work first. Name the editable source, scale, coordinate convention and intended player view. Separate supplied evidence from invention. For a new asset, Codex draws two or three visually distinct original directions. Ask for matching views at the same scale. A layout map, a silhouette or a placement study can set direction. Use original drawn views where the user needs more visual information.

Show the actual options with a short comparison. Wait for the user to choose. Codex develops the selected option into a measured plan, elevations or turnarounds, section or pose details, surface notes and contact points. Review them against one another and their site. A separate Claude reviewer can flag contradictions without changing the design. **Wait for the user’s approval of the measured drawings before production modelling.**

## Claude builds

In T3 use the current thread’s provider catalog under its orchestration rules. Find the enabled Claude provider and the exact Claude Opus 5.6 model. Give a new implementation delegate that provider and model in its target, the approved brief, files, measurements, private work folder and explicit deliverables. Send only the authorized task and relevant references. Never downgrade silently. If unavailable, preserve the handoff and state which stage remains.

Use the Blender helper from this skill as a starting point when useful. Run Blender CLI in a fresh background process. Keep the editable master, script, dependencies and matching renders. Replace proxy shapes with intentional geometry, materials and animation at the quality the user requested. Reopen and check scale, silhouette, pivots, topology, normals, seams, material response, contact and dependencies. Return actual files. Leave the game untouched.

## Astra verifies and integrates

Check the saved model yourself. Compare the same views against the approved sheets, including one player view. Send defects to their owner with a location, proposed correction and acceptance test. Repeat. A changed design needs renewed drawing and model approval. A modelling correction alone keeps valid drawing approval. **Present the actual model and wait for explicit approval before import.**

Astra imports into the intended game level only when in scope. Use the project’s reversible import path and test transforms, access, collision and performance. Preserve the prior working version. Codex handles world integration in Unreal Engine or Three.js, including terrain, paths, placement, lighting and encounter staging. Preserve the approved subject. Astra verifies the final result in the game with matching views and measured tests. Stop at the requested deliverable. Keep publishing and deployment separate.

## The second visual pass

Adapted from [Alex Albert’s production advice](https://x.com/alexalbert__/status/2135109365401309225). For visual production, include this method in the Claude brief and Astra's acceptance checks. Work within the user's deadline and delegated scope. Keep all user decisions above.

1. **Establish a comparison.** Choose real references that clarify structure, movement or materials. State what to compare and which design choices remain fictional. Get a small example through the whole requested stage first. Save the inputs, camera, scale, lighting and initial output.
2. **Look at actual results.** Use inexpensive renders to find the biggest defect. Check the player view and a close detail at native pixels, including edges and background. For motion, scrub consecutive frames around reversals, footfalls and impact. For interactive work, walk or play the actual build when available. A hero still can hide cropping, sliding, collisions and lighting changes.
3. **Request an independent read.** Give a fresh, authorized critic the frames and intended use without the maker’s diagnosis. Have them identify the clearest defects by view and frame, then compare to the approved references. Keep the maker and critic separate. Report missing review capability and perform an explicit self-check if no reviewer is available.
4. **Correct and repeat.** Send confirmed faults to the owner with a concrete retest. Change the geometry, layout or timing at its source if a local tweak fails. Render the same camera and frames again before raising resolution. Check that the fix preserves approved details and does not create a new issue elsewhere.
5. **Inspect delivery quality.** Render the final candidate at the requested quality, open it, and report what is still weak, simulated or untested. Stop when the requested result and its checks hold. Keep the before and after evidence in the job folder.

## Record and resume

Use the established project record if available. Otherwise use `scripts/handoff.py` provided here. One job folder describes one separately approved asset. Keep it distinct from the generated output and from other jobs. Record a step only after looking at the work. Use a unique reference to the actual user message for each decision. The local helper checks order, hashes, roles and stale work. Only the director can determine what the user actually approved.

```text
python handoff.py JOB status
python handoff.py JOB submit directions --agent ARTIST --files OPTION_A OPTION_B --note "Design differences checked"
python handoff.py JOB decide directions-1 --choice A --reply CHOICE_MESSAGE
python handoff.py JOB submit drawings --agent ARTIST --files SHEET.png DIMENSIONS --note "Scale and views agree"
python handoff.py JOB decide drawings-2 --reply DRAWING_APPROVAL_MESSAGE
python handoff.py JOB submit model --agent MODELLER --files MASTER.blend RENDER.png --note "Astra verified the reopened model"
python handoff.py JOB decide model-3 --reply IMPORT_APPROVAL_MESSAGE
```

Use the actual revision ID printed by the tool and replace all example arguments. For later stages, submit `import`, `world` and `final` with actual agent identifiers, captures, editable sources where appropriate and measured notes. Each submit leaves prior decisions intact. If evidence changes or the user requests a revision, run `python handoff.py JOB reopen model --reason "Describe correction"` at the earliest affected stage. Downstream stages return to pending and history remains available. Never approve a test fixture or a guessed reply in a real job.
