# Street staging brief

Describe one straight stretch per job. Measure the road from the start at X = 0 to `length_m`. Positive Y is on the left when facing down the street. Ground is Z = 0. Building fronts run along ± half `width_m`. The middle `clear_m` stays free. Preserve any extra turning space with explicit crossings. For bends or changing widths, stage short stretches in their own frames and reconcile seams in the game.

## Edit the starter

- Set `name`, integer `seed`, `story`, the measured extents, `door_width_m`, and the centreline's starting `origin_m` [X,Y,Z]. `heading_deg` is the counterclockwise angle from world +X. An origin of [0,0,0] and heading 0 keep local axes.
- `crossings` and `quiet` contain [from,to] intervals measured along X. Both prevent all placements across the road. Quiet areas mark deliberate breaks in the activity. Crossings also need navigation tests in the engine.
- A `shop` can represent a trade, stall, service point or work yard. Supply a short unique `id`, `side` as `left` or `right`, a `span` [from,to] and the X of the `door` inside that span. A doorway reserves the full approach. Two shops on the same side need distinct spans.
- Write the `trade`, a verb-led `job`, a local `sound`, a cause-specific `wear` note and the main `color` in hex. Use `night` equal to `shut`, `lamp` or `open`. Choose one to eight `goods` entries from `jar`, `cloth`, `crate`, `basket`, `bench`, `sacks`, `barrel` and `anvil`. Put the most recognizable object first. Use the actual project inventory for final placement.

`staging.py` contains editable proxy dimensions and grouping rules. At delivery, an unloading worker arrives with stock. A cart serves selected stops. At market, a worker, service table, stock and customer share a work area. Night keeps only open businesses and marked lamps. Change these rules to reflect the period, available labour and commercial cycle. Keep the sample's assumptions out of historical claims.

## Check the output

Use the layer buttons in `index.html`. Select an item to read its job. `staging.json` lists the placed items per hour, proposed sound and wear cues, and omitted requests. Inspect omissions individually. A missing key worker or table calls for a new arrangement. Never make the player lane narrower just to fit more props.

`placements.csv` has an ID scoped to the phase, local proxy size in metres, and proposed Unreal transforms in centimetres. Coordinates are rotated into the specified world frame and Y is reflected. Yaw assumes an actor faces local +X. Match the pivot, facing, scale and grounding of the real mesh. Each phase is an alternative snapshot. Avoid spawning all phases at once. Actor identity across phases, transitions, navigation, wetness, live audio and player triggers belong to the engine implementation.

For the best comparison keep light and camera fixed while comparing arrangements, then assess each hour under its own light. Check at least one approach, a shop threshold, the shaded side and a reverse walk. Record how the scene reads with the UI hidden and whether the jobs remain legible from a distance.
