# Unreal visual inspection

## Use the correct route

For an existing production project, read its generator, level, coordinate conventions, light controls and import rules. Use that pipeline for any approved change. Do not use this commandlet on a game. Run this optional test on synthetic samples or an already approved model only.

The portable preview is a separate local comparison. It cannot prove traversal, collision, frame time, dynamic weather or compatibility with the target level. The supplied helper targets an Unreal Engine 5.9 Windows editor with rendering, Python scripting, editor scripting utilities, FBX import and Radiance HDR cubemap import available. Use a fresh scratch folder outside any game. The default project needs no compiled game module.

## Export from the reviewed Blender master

Run from the skill folder. Replace JOB and EDITOR locally. Each output path must be new. Keep jobs and source files together until the inspection finishes.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P scripts/blender_exchange.py -- JOB/wet.blend JOB/import-set --detail-ratio 0.2
python scripts/unreal_study.py JOB/import-set JOB/look --version 5.9 --width 1280
```

The exporter opens the saved master with script execution disabled. It extracts the original packed ground textures, exports meshes with metre-to-centimetre metadata, and records the matched cameras and file hashes. The optional detail ratio (0.05 through 1) simplifies only the copies of small props sent to the staging FBX. Compare their contact, silhouette, normals and UVs at the intended distance. Use 1 for the full set. Review achieved counts and any retained full objects under `detail_budget` in `inspection.json`. The original Blender scene remains intact.

The temporary set includes the ground, loose details and, if present, the detachable study backdrop. Use `--no-backdrop` to omit the latter. External street-life walls and people remain in the Blender comparison. The exchange does not move them into Unreal. The palette uses vertex RGB for colour and alpha for roughness. The ground uses its original texture maps. The FBX uses the original UVs on the ground. Vertex-coloured inspection copies get fresh per-triangle UVs and tangents after simplification. Keep the original Blender UVs for textured props. The commandlet generates its own small overcast sky texture for reflections. The lighting rig, vertex colours, shadows and missing Blender micro-bump can change the look.

## Run the inspection

On Windows, set `$Editor` to the absolute path to `UnrealEditor-Cmd.exe` and `$Job` to the absolute job path. Run from the skill folder. Close other GPU-heavy tasks when convenient. If the project has a render lock, follow it.

```powershell
$Project = Join-Path $Job 'look/StreetWeatherStudy.uproject'
$Script = (Resolve-Path -LiteralPath 'scripts/unreal_weather.py').Path
& $Editor $Project -unattended -NoP4 -NoSound -NoSplash -NoPause -NoLiveCoding -NoRestoreOpenAssets -NoSaveConfig -AllowCommandletRendering -RenderOffscreen -NoAsyncShaderCompile '-ini:Engine:[DevOptions.Shaders]:bAllowAsynchronousShaderCompiling=False' -run=pythonscript "-script=`"$Script`""
if ($LASTEXITCODE) { throw 'Check the Unreal log before continuing.' }
Get-Content (Join-Path $Job 'look/Frames/inspection-result.json')
```

Allow time for first-run shader compilation. Use rendering for all visual tests. A null renderer cannot compile the preview materials. The commandlet checks the project filename and marker, project and exchange digests, camera names, and the absence of existing game assets before it imports. After an interrupted or failed import, use `unreal_study.py` on the unchanged exchange with a new project path. Keep earlier evidence.

Check `Frames/player.png`, `reverse.png`, `low.png` and any close views. The Blender helper includes the grate and stable cameras when their matching details are present. A court with no grates or manure needs neither camera. The commandlet checks image dimensions and rejects duplicate frames. The report includes the source identity, dimensions in centimetres, camera settings and hashes. The test writes a private `/Game/Study/Comparison` level. Reopen it separately if investigating a discrepancy. Check Y orientation against a known grate or shop. Check specular changes with matched sun, camera and exposure. A successful process exit alone is insufficient.

## Approved game integration

1. Keep a baseline with the exact cameras, build and time of day. Identify existing materials, drains, channels, baked lighting, terrain, curbs, crossings, resident stops and cleanup cycle.
2. Preserve the measured grade and local axis conventions. Use `elevation.f32` only for an approved change to the actual solid ground. A visual water layer must not raise gameplay collision. Respect the full footprint of each reserve. Fade out weathering through `access.png` red when reusing the underlying paving.
3. Sample albedo in sRGB, masks as linear data and normals as normal maps. Flip the OpenGL normal’s green channel once. Invert neither the roughness nor the water mask. Avoid duplicate darkening. Check the UV origin, texture density, streaming and mip settings in the target build.
4. Use the user-approved kit. Reuse and vary the appropriate details, prune distant clutter and measure cost. The high-density Blender master is for inspection. Choose instancing, LODs, simplified variants or Nanite according to the project’s own constraints. Disable small-prop collision. Test sliding shadows and coplanar flicker in motion.
5. Inspect the actual game on foot in both directions, through all doors, across the pedestrian path and at service stops. Check collision and navigation, the busiest weather state, shade and night. Verify the changes survive a fresh rebuild. Compare measured costs with the baseline. Report any omitted details and limitations honestly.
