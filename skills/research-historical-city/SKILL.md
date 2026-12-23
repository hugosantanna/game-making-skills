---
name: research-historical-city
description: Research a specific city, district or street at a chosen date for historical game environments. Use to define a slice, local search terms, change chronology and unanswered questions before collecting references.
---

# Research a historical city

## Production roles

**Codex creates all 2D work** including prototypes, concepts, reference art, storyboards, pose sheets, measured drawings and revisions. Codex directs and reviews. **Claude Opus 5.6 alone sculpts, models, rigs, animates and revises 3D assets through Blender CLI**, including generated geometry and the Blender scripts that build it. **Codex implements in Unreal Engine or Three.js**, including import, placement, scene integration, runtime materials, lighting, gameplay, optimization and tests.

When 3D work is in scope, Codex uses the T3 provider catalog and `delegate_task` with the Claude provider and exact model `claude-opus-5-6`. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. The assigned Opus 5.6 builder works directly and returns the editable master, export and matched views. Codex sends asset defects back to that builder and fixes engine issues itself. If Opus 5.6 is unavailable, report the blocker and preserve the handoff. Never substitute another builder. A reference or review request alone does not authorize a build.

> $research-historical-city Scope one walkable block of the waterfront before the rebuilding.

Start from a place and time. Resolve which settlement, street names and administrative boundaries applied then. If two dates would show materially different skylines, explain the change and ask which state the user wants. Choose a small test area with a recognizable junction and a plausible player viewpoint.

1. Search local-language catalogs and maps. Follow an item to its record and read the caption. Look for renamings, demolitions, reclamation, street widening and building phases. Distinguish construction, opening and later alteration.
2. Record the target year, season if relevant, visible extent and what the player needs to recognize. Identify a source for each dated change. Keep uncertain dates as ranges in the notes. Never convert a publication date into an image date.
3. Deliver a short brief with links, a dated change list and the questions that could most affect the model. When offline, label unrun searches and unverified leads. Hand the source IDs and locators to the reference collector.

## Check the brief

Write a JSON object with strings `city`, `site`, `boundary`, `language`, `purpose`, integer `year` (nonzero), string arrays `aliases`, `search_terms` and `questions`, and a `changes` array. Each change needs an integer `year`, a source ID in `source` and a short `effect`. Use an empty array if no changes are established.

```sh
python scripts/brief.py scope.json brief.json
```

Inspect the sorted events and generated queries. Try a search under each historical alias without the year as well. The helper organizes your research and performs no searches itself.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
