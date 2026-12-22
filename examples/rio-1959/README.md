# A street corner in Copacabana

**Palacete Veiga · Praça do Lido · Rio de Janeiro**

A study of Avenida Nossa Senhora de Copacabana at Rua Ronald de Carvalho. The art target is December 1959. A 1950s photograph shows the Perfumaria Carneiro sign, but its exact date and the tenancy that December remain open questions.

![Blender overview of the rounded corner, shop and adjacent blocks](corner.png)

[Open the dimensioned drawing](blueprint.svg) · [Inspect the landmark errors](residuals.json) · [Download the offline comparison](index.html)

## Look through the original camera

Open the local copy of [index.html](index.html) in a browser. On GitHub choose **Download raw file** first. Select **Matched camera**. Red circles mark the manually estimated wall joints, blue crosses the projections from the reopened mesh.

If you have a permitted copy of [photograph 30d](https://blogger.googleusercontent.com/img/b/R29vZ2xl/AVvXsEi-fSLsrI_muid9116lcVmKIvvmXpoAQzJnmQtYYMAsZpXj0Tt5tVw6MTxJosQIoIJxw9Ja64qyAITe-oIgGqsy417sVSfCggCDBaHMBE5ovEH-9RV_RskoldYNV0Do9IRGKoleEffYTdap/s516/a.jpg) from [O Rio de Outrora](https://oriodeoutrora.blogspot.com/2021/02/copacabana-praca-e-praia-do-lido.html), choose **Load original** and drag the slider. The page verifies the exact 516 × 401 image including the black border. A resized or re-encoded copy will fail. The file stays in the browser. The example works without downloading any reference images.

![View through the solved camera](matched.png)

The ten fitted controls gave **1.86 px RMS**. Five other points on the same image gave **2.00 px RMS**, with a maximum of **3.01 px** against an 8 px limit. These are nominal intersections on the main wall. Some must be estimated behind projecting details. They test the camera and saved geometry against this view. The building proportions were themselves informed by the photograph, so the checks cannot establish independent metric accuracy.

The model simplifies the canopy, lettering and window profiles. The lamp, road and rails are approximate. The upper floors, return, rear and neighboring blocks need more evidence. Opaque glazing stands in for interiors. People and vehicles are omitted.

## Rebuild

Run from the repository root with Python 3.10 or later. The full build uses Blender CLI (tested with Blender 5.3.1). Set `BLENDER_BIN` or pass `--blender "/path/to/blender"` if necessary. Each run needs a new folder.

```sh
python -m pip install numpy scipy
python examples/rio-1959/run.py output/rio
```

Open `output/rio/model/Corner.blend` and `output/rio/review/index.html`. The master opens with the Photo camera. Choose Corner for the overview and set the render resolution to 1200 × 920. Hide **Street and conjectural context** to isolate the main building. The native master is generated locally. The checked-in renders and comparison are from a completed run. Hashes identify that run and can change across saves.

For the drawing and camera without Blender, run `python examples/rio-1959/run.py output/plans --prepare-only`. The runner replays the recorded observations and measurements offline. It does not rediscover the references. With Pillow installed, pass `--local PATH` to verify all four originals under the filenames in [sources.json](sources.json). Keep them outside the repository or in ignored output.

## The ten skills

Each folder is independently installable. For example, run `python install.py research-historical-city` for Codex or `python install.py create-3d-building --dest ~/.claude/skills` for Claude Code. Start a fresh session and give the assistant your site and files. The runner uses the checkout by default. Use `--skills PATH` for a parent containing all ten installed folders.

| Skill | Job in this study |
| --- | --- |
| [research-historical-city](../../skills/research-historical-city/SKILL.md) | Define the site, the date and the unanswered questions. |
| [collect-historical-references](../../skills/collect-historical-references/SKILL.md) | Index four inspected sources and optional private originals. |
| [catalog-historical-evidence](../../skills/catalog-historical-evidence/SKILL.md) | Separate observed features from assumptions about 1959. |
| [reconstruct-historical-map](../../skills/reconstruct-historical-map/SKILL.md) | Register the grid and recover a local street frame. |
| [create-building-reference](../../skills/create-building-reference/SKILL.md) | Draw a dimensioned plan and two elevations. |
| [create-architectural-kit](../../skills/create-architectural-kit/SKILL.md) | Schedule 72 placements from 24 module types. |
| [create-historical-materials](../../skills/create-historical-materials/SKILL.md) | Attach evidence to eleven finishes and convert colors to linear RGB. |
| [match-historical-camera](../../skills/match-historical-camera/SKILL.md) | Fit the view using ten points and reserve five. |
| [create-3d-building](../../skills/create-3d-building/SKILL.md) | Build linked bays, save the scene, reopen it and render both views. |
| [validate-historical-reconstruction](../../skills/validate-historical-reconstruction/SKILL.md) | Measure the saved mesh and compare with the original offline. |

## What the sources support

- [Brief](brief.json) and [evidence](claims.json). The [Lido collection](https://oriodeoutrora.blogspot.com/2021/02/copacabana-praca-e-praia-do-lido.html) includes the 1928 construction view 30a, the 1950s shop 30d and the first 30e street view. None identifies December 1959 specifically.
- [Survey](survey.json). [IPP sheet 287-F-I-2](https://apps.data.rio/cartografia/escala1_2000/2013/287F12.pdf#page=1) is based on a 2013 aerial survey, published in a later edition. Four grid intersections set the transform and two check the grid. The extended wall tangents and simplified rear are estimates. The registered grid cannot date a wall.
- [Building](building.json). The 21.20 × 19.25 m envelope, 2.65 m radius and 22.80 m height to the roof slab are modeling choices. The commercial run can include adjacent bays. The [palette](palette.json) is an interpretation of monochrome imagery.
- [Camera](camera.json). The principal point is an estimate near the apparent horizon, allowing for architectural shift. Absolute scale, lens and viewpoint remain coupled. A second calibrated view and a measured elevation would help.

![Dimensioned elevations and plan](blueprint.svg)

## Transfer to another city

For a site without a period photograph, use a dated excavation plan, distinguish surviving masonry from proposed extensions and record the height hypothesis. Try the plan-only path with the Rio survey first.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P skills/create-3d-building/scripts/massing.py -- output/rio/site.json output/rio/evidence.json alignment scale 22.8 output/volume
```

This extrudes the traced quadrilateral and checks the saved vertices. It omits the rounded corner. For a different site, replace the trace, claim IDs and height. Check against independent plans and sections. The rounded shop builder is specific to that building type.

For a later street-weathering pass, preserve the clean model and cameras. Trace the curb, grade, drains, walking routes and sheltered areas under the canopy. Compare dry, rain and drying conditions from the same view. Keep long-term façade decay separate from transient wetness. This example contains no weather simulation.

## Checks

```sh
python -m unittest discover -s tests -v
python tests/check_reconstruction.py examples/rio-1959/index.html
```

The second command needs Playwright and Chromium. Set `CHROMIUM_BIN` if needed. Pass `--original PATH` to test the photo slider with the original. The source links convey no rights to the linked material.
