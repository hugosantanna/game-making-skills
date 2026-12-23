# Site brief and field checks

`city.py init` creates a complete editable example. Use local metres with X east, Y north and Z up. For real survey data subtract a local origin first. Keep units and projection in the job notes. Only use the values from a fresh generated example as fictional assumptions.

| Field | Meaning |
|---|---|
| `name`, `seed`, `story`, `evidence` | District identity, integer variation seed, reason for the layout, and which parts are measured or invented |
| `grade` | Array of base elevation, rise per metre east, rise per metre north. At [x,y] floor Z is base + x times east slope + y times north slope |
| `nodes` | Named junctions and terminals mapped to [x,y]. Place new nodes at bends and crossings |
| `streets` | List of [from, to, full width in metres, district]. Include sidewalks in the width. Edges are traversable in either direction |
| `districts` | Per district, the uses list, min/max pairs for frontage, depth and storeys (`floors`), and roof choices `flat`, `gable`, `hip` |
| `sites` | Named axis-aligned rectangles with centre `xy`, full `size`, and kind. A `square` admits a street. A `reserve` is protected. A `landmark` needs a positive `height` |
| `walk` | Ordered node names along connected edges. A reverse camera is added at the finish |
| `destinations` | Optional map from a walking node to a named landmark. It changes that node's camera heading |
| `camera` | Eye height in metres, maximum spacing in metres, lens in millimetres. Keep the same sensor and aspect ratio in subsequent captures |
| `pilot_m` | Desired representative stretch, clipped to the route length |

The generator fits both sides of each road. A road, site or accepted plot excludes new buildings from its footprint. Earlier streets have priority at tight corners. A frontage with insufficient space stays open. Check residual spaces and use a smaller local kit or a deliberate yard where appropriate. Entrance points lie on the road-facing edge. Use real steps, ramps or retaining walls to resolve height differences. Street coverage and camera planning do not prove engine navigation or visibility.

## Reading the pack

- `brief.json` preserves inputs. `manifest.json` identifies the generated files. `verify` regenerates them in memory and detects changed or missing outputs, including the brief. Edit a copy and build to another directory.
- `plan.json` stores the named sites, street surfaces, four-corner plot footprints, entrances, outward bearings, uses and walk. Match final building types to their occupants and economics.
- `walk.json` lists the eye, lens and direction for every view. Bearings start at +X and turn toward +Y. Unreal values reflect Y, multiply translations by 100 and negate yaw. Apply the real level transform once. Match the engine camera sensor size or field of view.
- `index.html` lets the director isolate the walking line and inspect plots. `HANDOFF.md` lists the working mix and what to prove next.

The helper represents one connected, planar street network. Split complex terrain into surveyed patches, or use the project’s terrain and spline tools. Hand-author bridges, tunnels, nonrectangular protected areas and unusual parcels. Keep the final walk continuous across those joins.

## Expanding a city

Choose a seam between neighbourhoods where building age, frontage or trade changes for a reason. Keep one landmark visible, conceal it around a turn and recover its silhouette at a decision point. Check the reverse trip as carefully as the approach. Vary doorway type, gutter line, repair age and roof edges before duplicating a frontage. A kiosk owner, a house above a shop and a service yard should leave different marks. Compare the first street with the next one from fixed player-height cameras. Record the cost of each addition on the same route.
