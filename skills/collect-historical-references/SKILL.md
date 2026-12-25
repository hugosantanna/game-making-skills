---
name: collect-historical-references
description: Find and inspect real photographs, surveys, excavation plans and maps for a historical site. Use to build a dated, rights-aware source index or verify private reference files before measurement.
---

# Collect historical references

## Production roles

**The user decides who does each step.** Claude or Codex can do any of it: 2D references, storyboards and drawings, modeling, rigging and animation through Blender CLI, engine work in Unreal Engine or Three.js, and review. Follow the user's choice. If they name nobody, the agent they asked does the work itself. Never refuse or hand off a step because of an agent's name. Where this skill, its references or its generated files say Codex, Astra, Claude or Opus, read it as whoever the user chose for that step.

When the user asks for a handoff, use the agent and model they name. In T3 that is `delegate_task` with the matching provider and model from its catalog. Send the skill, approved inputs, scale, cameras, output paths and acceptance checks. Confirm the executed model. If the chosen agent or a needed tool such as an image generator is unavailable, say so and ask. Never substitute another agent without asking. A reference or review request alone does not authorize a build.

> $collect-historical-references Find the earliest useful views of the corner and keep the originals private.

Seek real evidence first. Look for a plan with a scale or grid, an oblique view spanning two façades and an independent reverse view or section. For ancient sites, prioritize stratigraphic plans, standing remains and measured drawings. Identify the phase and figure number. Keep later interpretations distinct.

- Open each item at the best available resolution. Record its custodian, stable record URL, page, plate or caption number, capture interval, visible facts, missing areas, alterations and rights statement. Check orientation, crops and mirrored reproductions. Do two scans actually show the same negative?
- Keep any authorized downloads private. Preserve original bytes, record pixel dimensions and hash before tracing. Compute SHA-256 with `hashlib.sha256(path.read_bytes()).hexdigest()`. Link uncertain-rights material. Never put credentials or signed URLs in a shared record.
- Return a shortlist by intended use and a separate list of gaps. Exclude uninspected leads from the measured set. Label generated artwork explicitly.

## Index and verify

Supply a JSON array. Each item needs a unique lowercase `id` using letters, digits or hyphens, `kind` (e.g. `map`, `photograph`, `text`, `generated`), `url` (HTTP/S catalog record), `locator`, `credit`, `rights`, `observed`, `limitations` and `years` as [earliest, latest] or null. For private files add a plain `file` name and lowercase `sha256`. Add `size_px` as [width, height] for camera images. Keep offline-only records without public URLs in a separate inventory.

```sh
python scripts/sources.py records.json sources.json --local private
```

Pillow checks image dimensions when supplied. Omit `--local private` for metadata only. Inspect `verified_local` in the output keyed by ID. A digest confirms file identity only.

Run the command with paths relative to this skill or use absolute paths. Keep inputs in your project and choose a fresh output path.
