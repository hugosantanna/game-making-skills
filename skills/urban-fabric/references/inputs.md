# Plan and capture inputs

Run in `scripts`. Use a working directory outside the installed skill. Python 3.10+ supports the F12 manifest with its standard library. Plan checks need Shapely 2.0+ and NumPy. The pixel comparison also needs Pillow. Use an existing project environment where possible.

## From a capture

```sh
python fabric.py photos WORK/poses.json A.png B.png
python fabric.py frames WORK/region.json Enter.png Hold.png Return.png --xywh 400 320 160 90
```

For each Regia image supply the matching same-stem text file beside it. The manifest preserves both hashes, eye position in metres, lens, angle, viewport and context. A supplied frame must match the viewport. A crop without its metadata is a visual reference only. Check the build separately. F12 eye Z differs from a pawn's foot Z. Confirm any offset in that branch before using a walk-test command.

For repeated fixed views, select a stationary region after registering poses. The region uses pixels from the upper left. Values are absolute RGB differences relative to the last image. Examine people, lighting and animation separately. A low difference can also mean a persistent defect. A camera, renderer or resolution change invalidates a comparison.

## Try the repair loop

```sh
python fabric.py init WORK/source
python fabric.py repair WORK/source/plan.json WORK/trial --rules WORK/source/rules.json --require-clear
python fabric.py verify WORK/source/plan.json WORK/trial --rules WORK/source/rules.json --require-clear
```

The invented exercise has a shop overlap, a short approach to a quay and a valid shared wall. Inspect `index.html`, `repairs.json` and the corrected `plan.json`. Verification repeats the calculation from the original inputs and compares every output file. Use a new directory for the next run. Exit 0 means replay succeeded. Inspect `after` for outstanding issues, or use `--require-clear` for exit 2 when they remain. Invalid or changed evidence exits with an error.

## Use a real plan

Read the original create-city v1 `plan.json` directly. Preserve X east, Y north, Z up, metres, planar grade [intercept, east slope, north slope], named nodes and straight rectangular road rings. Each plot requires a stable ID, ring, street pair, entrance XYZ, outward angle in degrees and base Z. Pass a separate measured rules file. Missing rules allow diagnosis only. The supplied fixture from `init` demonstrates every movable field.

| Setting | Meaning |
| --- | --- |
| terminals | Keyed by endpoint. Give a real kind, at [x,y] and an evidence note. Use tolerance_m for the measured join tolerance. A nonzero snap_m permits extending straight to a verified target within that distance. |
| movable | Keyed by plot ID. Each entry gives max_m of sliding along its frontage and a closed parcel outline as an array of XY vertices. List only simple plots free to move with their attached content. |
| party_walls | Pairs of IDs with a confirmed common boundary. Positive-area overlap remains a fault. |
| eaves, roof_gap_m | Horizontal overhang in metres by plot and desired clearance between measured roof edges. Use only for a uniform projection. Missing data tests the footprint alone. A zero gap setting still checks for overlap. |
| gap_m, path_m, max_step_m | Minimum wall gap, door approach width and step tolerance. Defaults 0.15, 0.9 and 0.20 m are test settings. Set these from the project. |
| max_slope, max_entry_m | Maximum rise/run and door-to-pavement reach. Defaults 0.14 and 8 m. |
| layers | Optional integer deck by node. Only give distinct layers where real grade separation exists. Check vertical clearance and ramps in 3D. |

A terminal may be a gate, court, alley, steps, door, quay, yard, square, continuation, turnaround, garden, service, landing or barrier. Mark a barrier only when a deliberate stop is documented. An off-map continuation needs a verified receiving road. Update a known footprint in its generator when a wall, path or property record disagrees.

The solver tries permitted extensions, then moves eligible plots in 5 cm increments up to the declared limit. It follows the grade with the plot and updates the door. A move is accepted only if it clears the affected issues and introduces no new issue IDs in the full plan. It preserves named walk nodes, intentional party walls, unrelated geometry and protected sites. Confirm the result visually and in the parent generator. Keep attachments, resident paths, original survey lines and terrain coordinated there.

These are bounded tests on a simplified plan. Curved roads, multiple entry levels, stepped foundations, balconies, building-specific roof profiles and collision volumes need owner-specific tests. A verified report with outstanding items is an honest partial result.
