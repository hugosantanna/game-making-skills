# Planning and baking a street

## Inputs

A brief is UTF-8 JSON. `weather.py init` writes an editable example without installing anything. The default fictional lane is 26 × 7 m with eight frontages and four possible drains. The test presets change street-use assumptions. Edit the example to fit the real site before baking.

| Preset | Starting condition |
| --- | --- |
| `court` | Swept stone, pedestrian polish, no shop residue, carts, horses, grates or excavated gutter. Existing frontages stay protected when provided. |
| `avenue` | Maintained setts, clear grates, intermittent carts and little tracked soil. The sample frontages still work here. |
| `market` | Broken stone mixed with earth, goods, refuse and animals. Trade conditions vary along the lane. |
| `alley` | Earthen surface, slow drains and high accumulation. |

The lane starts at its centreline. Local +X is forward, +Y is left and +Z is up. All lengths are metres unless marked. A heading rotates the lane counterclockwise about Z before translation by `origin_m`. Blender shows the local study. The CSV gives both local coordinates and Unreal centimetres with reflected Y. A project with different axes must use its own adapter once.

| Field | Meaning |
| --- | --- |
| `version`, `name`, `seed` | Use version 1. Give a printable name and a signed integer seed. Keep them stable when comparing conditions. |
| `length_m`, `width_m`, `clear_m` | Length 3–250, width 2.4–40, clear strip at least 0.8, with at least 0.7 left on either side. Use sections of a curved street as local studies. Do not lay straight meshes over turns. |
| `slope_pct`, `crown_cm`, `gutter_depth_cm` | Positive grade rises along +X. The crown drops toward the edges. Gutter relief defaults to 3 cm and can be zero. Disabling it does not remove explicitly listed grates. |
| `surface`, `season` | Choose `setts`, `mixed` or `earth`. Choose spring, summer, autumn or winter. Season affects vegetation, litter, material choices and drying. Snow, ice and live weather are outside the generator. |
| `upkeep`, `days_since_swept` | 0–1 maintenance and 0–365 days. A swept place still has aged stone. |
| `rain_mm`, `drying_hours` | The design rain ranges from 0 to 120 mm and drying from 0 to 96 hours. The states are dry, rain and drying. Hold time, season and lighting fixed when comparing other inputs. |
| `feet`, `carts`, `horses` | 0–1 independent traffic strengths. Zero removes the corresponding print or track. With no horses the tool omits manure and stable muck. |
| `shops`, `door_width_m` | Each shop has a unique `id`, `side` (left or right), `door` centre X and `trade`. Door width is shared. Use a conservative width or add an extra protected rectangle for wider doors. |
| `drains` | Each entry has `x`, `side` and `flow` from blocked (0) to clear (1). A rejected grate is reported and excluded as an outlet. |
| `crossings`, `quiet` | Lists of `[startX,endX]` spans, clear of loose solids and spill sources. Crossings open the test-set walls. Normal weather continues through these spans. |
| `protected`, `occupied` | Lists of `[startX,endX,minY,maxY]` rectangles. Both exclude loose clutter and trade traces. The first masks surface weathering. The second removes surface relief beneath a staged object while keeping the street’s longitudinal grade. Use the protection channel to retain the actual underlying art. |

The `clear_m` strip excludes physical clutter. Water, traffic wear and traces can cross it. Use `protected` for a clean, dry ceremonial strip. Physical detail circles reserve at least 25 mm of extra clearance. Spill radii describe falloff, not occupied geometry. A stain may extend towards a reserved feature and is masked at its boundary. The generator may omit items if there is no suitable spot. Read the omissions before delivery. Map `trade` to one of the following or put the exact key in the optional `trace` field. A JSON null trace explicitly disables a source. Unknown trades do not get an invented spill.

| Source | Local trace and possible solid detail |
|---|---|
| stable, livery | Manure and dirty straw |
| butcher, slaughterhouse | Restrained blood residue and bones |
| dyer, potter, kiln | Dye or clay with pottery sherds |
| smith, blacksmith, forge, cook | Ash or grease and cinders |
| baker, grain seller, mill | Grain dust and chaff |
| tavern, inn | Grease and kitchen scraps |
| tanner, fishmonger, drain | Effluent at the supplied source, with refuse at shops |

When supplied, the adapter preserves the street’s declared grade, crown, existing reservations, gutter depth and drains. A supplied `drains: []` leaves the road without grates. A market without a drainage plan gets preliminary sites for inspection. The court preset removes them. For a staged market, the adapter reads the shop wear cue and anchors a trace near the corresponding jar, cloth, anvil, table or sacks. It searches for a free patch within 1.2 m on the same side of the door and omits the mark if none fits. If the active source is absent, it can keep a weaker residue from a working shift. Review the named anchor and wear cue in the inspector. For an authored origin, add `"anchor":{"id":"potters-jar","x":5.9,"y":2.75}` to a shop, inside its frontage. Change the coordinates to the actual site. Rebuild after moving its equipment. Blender checks the bounds of each staged item against its reserved area and checks the current shop anchors before replacing the paving.

A shallow drainage channel and spill trail are visual cues. A functioning sewer, hygiene simulation, changing gameplay traction or particle system needs its own design. Do not conflate decorative water with sewage.

## Build and inspect

```sh
python scripts/weather.py init JOB/row.json --from-street JOB/row/staging.json --phase market
python scripts/weather.py build JOB/row.json JOB/row-rain --only rain --ppm 64
python scripts/weather.py verify JOB/row-rain
```

If the system Python lacks NumPy, prefix the same subcommands with `blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P scripts/weather.py --`. For example, follow the double dash with `build JOB/lane.json JOB/maps`. Use one interpreter and NumPy version for exact regeneration. `verify --quick` checks the inventory and hashes without rebuilding. A manifest detects drift relative to that build. It cannot establish who made an untrusted file.

Texture density is 16–192 pixels per metre, with limits of 8192 pixels per side and five million pixels per map. Start near 48 for layout and 96–160 for a close comparison. Split longer lanes when necessary. The automatic density accounts for footprint. A separate height grid uses up to 20 samples per metre.

### Maps and numerical data

All PNGs have three channels. Use sRGB only for albedo. All other channels are linear data. In every map the first pixel is X = 0, Y = +width/2. The last is X = length, Y = −width/2. UVs run from 0 to 1 over the entire selected segment.

| File | Contents |
|---|---|
| `STATE/albedo.png` | Base colour with moisture darkening. Lighting and sky highlights come from the renderer. |
| `STATE/physical.png` | R roughness, G moisture, B standing-water coverage. |
| `STATE/normal.png` | Tangent normal, OpenGL positive green. In Unreal invert green exactly once. |
| `STATE/traces.png` | R trade residue, G gutter, B spill eligibility. |
| `wear.png` | R exposed earth, G moss, B accumulated grime. Use moisture with earth to distinguish mud. |
| `tracks.png` | R wheel ruts, G shoe prints, B hoofprints. |
| `access.png` | R weathering influence, G spill eligibility, B polished approaches. Preserve the original material where R is zero. |
| `elevation.f32`, `STATE/depth.f32` | Row-major little-endian float32 metres for solid surface and water depth. Read rows, columns and pitch from `weather.json`. Do not add water depth to collision. |
| `STATE/wetness.u8` | Row-major moisture at the geometry vertices. Divide by 255. |

The fill algorithm starts at open street ends and accepted outlets. It finds each depression’s spill elevation, then limits standing depth by rainfall, drain condition and drying. It is an art control with local catchment cues. It does not conserve a simulated water volume. The inspector counts pools deeper than 1 mm and estimates mud area using the soil and moisture masks. Judge the actual highlight in a render.

### Blender details

The packed road material reads colour, roughness and normal. The displayed ground follows elevation plus water. Separate named objects rest on the **solid** elevation, so shallow water can partly cover them. `SW_Details` contains grates, manure, torn refuse, weeds, sherds, chaff, cinders, leaves, gravel and bones as appropriate. Each object retains its source, placement seed and allowed radius. Preserve its local yaw baked into the vertices.

The optional test-set walls, worn sills and lighting are detachable. `--street` accepts a matching project generated by `create-street-life`, checks the phase, length, width and entrances, and trims the original test paving in memory. Use the actual staging file to reserve people and props. The script checks all tagged mesh bounds against those reservations in the loaded Blender scene. A moved jar or stall may invalidate the weather study. Regenerate the brief after a staging change. This path requires a flat grade and a crown of 2 cm or less. Inspect the join to the end paving and thresholds in the copy. For a finished game scene use material layers and the project’s ground tools.
