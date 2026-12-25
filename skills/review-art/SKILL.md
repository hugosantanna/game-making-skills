---
name: review-art
description: Review a building or prop against reference images, measured drawings, Blender renders or views from Unreal or Three.js. Use for visual feedback, scale checks, mechanical fit, comparisons and prioritized fixes. The agent you ask performs the review directly.
---

# Review a building or prop

**The agent the user asked does the review.** Inspect the supplied work and give the user a critique. Do not delegate, create or revise an asset, run Blender, import into an engine, start production, or request or record approval. A review ends with findings. Treat any subsequent request to fix them as a separate task.

## Compare the actual work

1. Identify the asset, revision, intended use, scale and camera distance. Locate the reference and the work to review. Reuse existing views. If a comparison is missing, explain which conclusions are still possible.
2. Compare matching views at comparable scale. Inspect silhouettes at the intended gameplay size, then inspect native-resolution details. Separate visible faults from uncertainty about the lens, lighting, pose or an unseen side. Distinguish a measured dimension from an estimate.
3. For a **building**, check the footprint, façade rhythm, openings, floor heights, roofline, wall thickness, street contact, material scale and visibility at walking height. Compare corners from both approaches.
4. For a **prop**, check the outline, thickness, support points, construction, material response and scale beside a hand or its surroundings. For moving parts compare closed, partly open and fully open views. Flag missing evidence of clearance, contact or pivot alignment.
5. Compare source renders with engine captures when available. Report where a defect first appears. Name the exact view, region and revision. If you made the work, identify the review as a self-check.

## Give a useful verdict

Lead with the single most important issue or state that no substantial visual fault is visible in the supplied views. Name what to keep. For each important finding give the evidence, consequence, smallest useful correction and the view that would verify it. List untested features. Avoid invented scores, measurements and assurances.

Example finding for a hinged lamp

> At half travel the lid clips through the rim beside the pin. Check the pivot against the side drawing. Retest from the same angle at 0°, 45° and the open stop. Keep the closed silhouette.

For a marked-up comparison or an existing review board, see [the critique guide](references/critique.md). A normal review needs no record, board or external reviewer.
