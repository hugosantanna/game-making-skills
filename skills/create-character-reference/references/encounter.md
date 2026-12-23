# Optional combat poses and encounter timing

Start with the same character brief, silhouette and identity used for any other role. Add this work only when the player has to read and respond to the character. For a familiar character, preserve the existing appearance and rig. New attack poses can be enough.

## Try the creature example

Run from the character reference skill’s `scripts/encounters` folder. Keep the job in a fresh directory. The example uses a new creature called Reedmaw.

```sh
python enemy.py init IDEA.json --name Reedmaw --seed 21
python enemy.py concepts IDEA.json DIRECTIONS
python enemy.py verify DIRECTIONS
```

Open `DIRECTIONS/index.html` and compare the three silhouettes at the intended camera distance. Use the user's selected design. The example below uses the stalker. Edit a copy of the chosen file to tune the encounter.

```sh
python enemy.py build DIRECTIONS/A-stalker.json ENCOUNTER
python enemy.py verify ENCOUNTER
```

Review the poses, warnings and timing. Draw the neutral and action references for the selected anatomy. Keep `monster.json` and `timing.json` beside the approved reference pack. Codex handles design and gameplay. Claude Opus 5.6 handles 3D work through Blender CLI in `create-3d-character` and `animate-model`.

## Start from an idea

`enemy.py init` creates a complete fictional starter. Change its identity, silhouette, ecology and gameplay before using it. `concepts` keeps the chosen body’s inputs and proposes alternatives with different shape, health, speed, attacks, palette and vulnerable area. It preserves the encounter setting, player stats and seed. Open the three-way comparison locally. For a different body, supply original drawn references and extend the source or have Claude build from the approved sheets directly. The built-in silhouettes vary by family, palette, weak point and seed. A text description alone does not turn them into arbitrary anatomy.

## Tune the selected file

| Field | Purpose |
|---|---|
| `name`, `habitat`, `motif` | Identity, encounter setting, materials and visual idea |
| `body`, `height_m`, `anatomy` | `stalker`, `brute` or `skitter`. Specify height including ornaments, in metres. Define weight, joints, stance, horn or shell clearance |
| `palette` | Three hex colours in order for hide, armour and signal |
| `weak_point`, `weak_multiplier` | `throat`, `back` or `chest`, and the damage factor for an actual hit on that location |
| `role`, `behavior`, `reward` | Tactical purpose, intended movement and consequence of victory |
| `hp`, `speed_mps` | Enemy health and preferred approach speed |
| `behavior_range_m` | Detection and leash distances. Set leash beyond detection and check retreat space |
| `player` | Health, collision radius, reaction delay, walking speed and time required for a response attack |
| `frame_rate` | Simulation sample rate. Use the clip and engine time bases when binding animation events |
| `attacks` | One to twelve hand-authored moves. Use unique lowercase identifiers and a visible or audible tell for each |

An attack carries `id`, `name`, `tell`, `counter`, distances in metres (`reach_m`, `test_distance_m`), full cone width `arc_deg`, one-hit `damage`, and times in seconds. `windup_s` covers warning to impact, `lock_s` is the instant tracking stops relative to the cue, `active_s` is the damage window, `recovery_s` is the committed follow-through, and `cooldown_s` runs from the cue. Do not give a move an invisible extra reach. Show the weight transfer before damage, match the sector to the moving anatomy and leave a readable recovery.

## What the package proves

`timing.json` gives one-based inclusive frame ranges, continuous movement estimates, and discrete standing, retreating and sidestepping trials at the supplied rate. A stationary enemy aims a circular sector along +X in its local frame. The player starts at the given distance on the centreline and moves at constant speed once both the reaction interval and tracking period have elapsed. The helper tests a circular player footprint. A late cue, excessive single-hit damage or short recovery yields a warning. These metrics are design aids. A deliberate high-risk move may rely on a dodge, guard or interruption outside this model. Demonstrate that counter in play.

`brain.py` is a small engine-independent reference. Import it from the skill’s `scripts/encounters` directory alongside `encounter.py`.

```python
import json
from pathlib import Path
from brain import Enemy

enemy = Enemy(json.loads(Path("monster.json").read_text(encoding="utf-8")))
event = enemy.step(2.0, 0.0, sight=True, home_m=3.0)
```

Advance once per fixed tick. Pass the current target offset in world XY metres, actual line of sight, and the enemy's distance from home. Apply returned speed and heading to the host movement system. The reference chooses moves in rotating order when in range and ready. It locks heading, applies damage at most once per move, suppresses hits through lost sight, and stops attacking beyond the leash. `hurt(amount, location)` handles a received hit. The host owns pathfinding, collision, bone traces, animation playback, stagger, effects, networking, return travel and respawning. Test those separately.

## Reconcile the Blender rig

The helper packs a neutral pose, idle and an action per move into a Blender scene. The `Showcase` track has a separate start for each action. Local frame 1 in `timing.json` corresponds to the action’s first frame. A marker called `strike` opens the active window. Check the actual impact inside that window. Do not fire damage during anticipation.

Keep the CLI's `ENEMY_REPORT` with the model. Compare `posed_reach_m` at the striking limb against `specified_reach_m`. Where `travel_needed_m` is positive, supply and test the missing advance with a matching motion in the host, or shorten the design reach and regenerate. The attack poses play in place. Do not extend an invisible hit volume across the gap. Test a target on each side of the reach boundary and a target behind cover. Check foot contact in the neutral pose and throughout the attack.

A JSON file is a design proposal. Keep the original choice and approved revision. Rebuild to a fresh directory after any change and run `verify` on the matching folder. Match the actual Blender poses to the reviewed design and frame events. Describe clearly which clips are present and which still require animation.

## Inspect the moving silhouette

Use `check_motion.py` with the saved prototype, its showcase camera and a fresh report path. The command in the creature section of the 3D character skill checks the full timeline, including gaps between actions. Append `--frames 99 105` to isolate an inclusive range while iterating. Run the full check again before delivery.

The report records the frames where deformed vertices leave the camera frustum or sink below the ground by more than 0.01% of the specified height. A negative screen margin means the silhouette extends past an edge. The script writes the report and exits with an error on either defect. Keep a copy of the earlier report for comparison.

Check the frames around the highest bone-tip speeds in `peaks`. An abrupt change can be deliberate. Inspect the resulting movement and the player's view before editing the keys. The geometric check cannot judge self-occlusion, sliding, the visibility of a tell, animation quality or in-game hit detection. Match any glowing side lobes to the intended weak-point collision shape during integration. The generated socket describes the central target.
