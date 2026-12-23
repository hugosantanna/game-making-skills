# Regia repair adapters

Use the actual district and its matching editable exports. Do not modify a running editor, game, saves or release. The Regia adapters use Python 3.10+, NumPy and Shapely 2. The geometry workers also need the project's mapbox-earcut, SciPy, Pillow and OpenCV packages. Use its virtual environment. For a Reach worktree, check the sibling Git checkout's .venv as well. In this example DISTRICT is the directory containing Tools and Art. WORK is a separate writable folder.

## Residential coverage

```sh
python survey.py DISTRICT/Checks/Quarters.json WORK/survey.json --width 0.9 --gap 0.12
```

The survey compares potential wall and roof contacts in intersecting height bands. It checks lane footprints, explicit threshold links and approach width. It records clipped ends with no nearby *other* section for inspection. Use the project planner, roads and placement seeds to repair confirmed issues. A survey is a derived file. Do not write a corrected survey in place. Missing door paths and clipped ends alone do not prove a defect.

## Mese awnings

```sh
python regia.py repair DISTRICT WORK/cloth --photo A.png --photo B.png
python regia.py verify DISTRICT WORK/cloth --photo A.png --photo B.png --rebuild
```

Capture arguments are optional and repeatable. Keep the original order. For an archived export use `--scene DIR` with a matching world.json and Suncloth pieces. The script stages a candidate breeze.py, a relative Git patch, all twelve meshes, placements, camera hashes, measured support curves and a before/after report. It checks a pinned source revision, replays the original to exact mesh bytes, keeps the timber, placements, cloth topology, UVs and dye, replaces the position field and wind weighting, seats the lower stays and adds binding turns. It runs only the identified generation code in a temporary copy. Verification reads the candidate and original meshes. Use `--rebuild` for an independent fresh generation.

Inspect the results against the camera poses. The pixel bounds are projected candidates without occlusion. Pin errors use ideal support radii, including the rail's taper. The clearance bound is above the local datum. Wind samples mirror the known displacement expression. Confirm deformed geometry, actual terrain clearance, through-passage, shadows and display distance in the engine.

### Reproduce the visual check

Use Blender 5.3 or later in a separate background process. Keep the study and HTML in separate paths from the immutable repair. Give the original photo arguments to the page tool only for private review.

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python cloth_compare.py -- --original-dir DISTRICT/Art/Scene --candidate-dir WORK/cloth/Scene --candidate-export WORK/cloth/export.json --cameras WORK/cloth/cameras.json --close-actor Suncloth01 --detail-fov 9 --samples 48 --output WORK/study
python cloth_page.py WORK/cloth WORK/study WORK/compare.html --photo A.png --photo B.png
```

Verify the study's report for camera projection, a saved and reopened master and unchanged inputs. The combined rope and timber checksum should change because the lower stays and bindings changed. Verify unchanged timber separately in the repair checks. Rendered positions and vertex colours come from the actual export. Surface response, lights, posts and ground are simplified. The views show cloth at rest. The optional page embeds the supplied original images with their metadata. Keep private references out of portable skill bundles.

## Civic arcade

```sh
python stoa.py repair DISTRICT WORK/arcade
python stoa.py verify DISTRICT WORK/arcade
```

The pilot matches the four equal-height Augustaion porticoes. It needs the four measured raw exports under Checks/Joins/Raw as well as matching Art/Scene data. It replays the actual forum loop, checks the raw and cleaned versions, stages an arcades.py candidate and a separate patch, and rebuilds each straight shared bearing. The report contains the area of overlapping projected stones per side, core bearing width, centre-line checks, actor references and collision hashes. The original collision files remain in place. The trial excludes corner returns, other orders, the final district cleanup, newly cooked meshes and visual sign-off.

## Integration boundary

The scripts never apply patches to the checkout. Confirm source identity and review the diffs. In an authorized editable checkout first use `git apply --check` on each candidate. Rebuild through the project pipeline, including join cleanup, materials, collision, navigation, source receipts and the packaged replay. Keep distant siblings, corner cases and negative controls in view. Keep pre-cleanup files out of the production scene. If even one identified source differs, inspect its current code, port only the relevant fix, and establish fresh evidence. Do not change a revision hash to silence an error.
