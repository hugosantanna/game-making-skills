# Edda Vale in Unreal Engine

The viewing copy is a self-contained film with three chapter buttons. The first 9.6 seconds show the animated face. The whole figure turns once from 9.6 to 16 seconds. The final 6.4 seconds show one turn in close-up. The separate six-second `HeadTurn` take uses the neck and head bones while the body stays in place.

| File | Contents |
|---|---|
| `Edda-Vale.html` | Offline player with a 648 × 864 viewing copy, scrubbing, chapter loop and a save button |
| `Edda-Vale.mp4` | 1080 × 1440 silent film at 30 fps |
| `Head-Turn.mp4` | Skeletal head motion at 30 fps |
| `Portrait-360.gif` | Continuous rotation of the 3D portrait |
| `Portrait-Comparison.gif` | The same rotation beside the original 2D reference |
| `Head-Turn.gif` | The separate left and right head turn |

## Build the scene

Use the Blender export from [Edda’s motion study](../README.md). The Blender author must include `FaceStudy` and `HeadTurn`. The example assumes Edda’s authored scale, material slot names, forward axis, frame rate and fitted camera positions. Different characters need their own settings.

Start from a fresh copy of this example in a local output folder. Running the build in place would put generated Unreal files in the source tree. The following commands use PowerShell from the repository root and an Unreal Engine 5.9 installation with Python scripting, Interchange and Sequencer.

```powershell
$ErrorActionPreference = 'Stop'
$job = Join-Path $PWD 'output/EddaStudio'
$engine = 'C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
if (Test-Path -LiteralPath $job) { throw 'Choose a fresh job folder' }
Copy-Item -LiteralPath 'examples/edda-motion/unreal' -Destination $job -Recurse
New-Item -ItemType Directory -Path "$job/Content","$job/SourceArt" | Out-Null
Copy-Item -LiteralPath 'output/performance/Motion.glb','output/performance/motion.json' -Destination "$job/SourceArt"
& $engine "$job/EddaStudy.uproject" -unattended -nosplash -nosound -NoP4 -RenderOffscreen "-ExecutePythonScript=$job/Scripts/build_study.py"
if ($LASTEXITCODE -or !(Test-Path "$job/Content/Studio/L_Edda.umap")) { throw 'Build failed' }
# Once the level exists, use it on editor startup and in game mode.
$config = "$job/Config/DefaultEngine.ini"
$ini = Get-Content -LiteralPath $config -Raw
$ini.Replace('/Engine/Maps/Entry','/Game/Studio/L_Edda') | Set-Content -LiteralPath $config -NoNewline
```

To watch the loop from the saved project, launch the editor in game mode. The map starts its own Level Sequence. Close the game window before capturing.

```powershell
$editor = Join-Path (Split-Path $engine) 'UnrealEditor.exe'
& $editor "$job/EddaStudy.uproject" /Game/Studio/L_Edda -game -windowed -ResX=648 -ResY=864 -NoSplash -NoScreenMessages -NoTextureStreaming -NoSound -NoP4 -NoRayTracing
```

The project imports the original Blender GLB as native skeletal meshes, textures, morph targets and animation sequences. The studio uses a subsurface skin material, a large window light and a small eye reflection. The floor receives actual lighting plus a soft contact term sized to the stationary boots. It is for this turntable pose only.

Open `/Game/Studio/L_Edda` and inspect `LS_EddaStudy` or `LS_HeadTurn`. The main level sequence has three cameras and animates the presentation turn around the actor. It holds the neutral pose during the two rotations. The face and head movement come from the imported Blender clips. The map is a studio demonstration. Gameplay and locomotion are separate checks.

## Verify and capture

Use the saved level in a second Unreal process. The proof checks the camera cuts, rotation, eyelids, smile, neck motion and floor coverage. Check the proof frames visually before the full render. The scripts reserve distinct output folders and stop if the target already exists.

```powershell
& $engine "$job/EddaStudy.uproject" -unattended -nosplash -nosound -NoP4 -RenderOffscreen "-ExecutePythonScript=$job/Scripts/capture_study.py"
Get-Content "$job/Saved/Proof/capture.log" -Tail 4
```

Look for `CAPTURE COMPLETE`. Inspect the eyes in the frontal view, the scarf and hair at both profiles, and the feet in the full figure. For a fresh final take, pass `-EddaFilm`. Each frame comes from Unreal at 1536 × 2048. The final files are generated with FFmpeg and ffprobe on PATH. The comparison captions use Segoe UI on Windows. Pass `--font` with another local TrueType file if needed.

```powershell
& $engine "$job/EddaStudy.uproject" -unattended -nosplash -nosound -NoP4 -RenderOffscreen -EddaFilm "-ExecutePythonScript=$job/Scripts/capture_study.py"
python examples/edda-motion/unreal/finish.py "$job/Saved/Film" output/Showcase
python tests/check_study_player.py output/Showcase/Edda-Vale-Web.mp4 output/Showcase/Edda-Vale.html
```

The browser check uses Python Playwright and Chromium. Use `--chrome PATH` to choose a local Chrome executable. The player works offline. Select a chapter, drag across the portrait to inspect an angle, or pause and use the arrow keys to step a frame. The embedded copy is smaller than the separate master.
