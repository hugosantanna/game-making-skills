---
name: collect-historical-references
description: Find and inspect real photographs, surveys, excavation plans and maps for a historical site. Use to build a dated, rights-aware source index or verify private reference files before measurement.
---

# Collect historical references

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
