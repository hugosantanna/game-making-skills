# Head, eyelids and hair

Three optional helpers for a head that will be seen up close. They run in Blender 5.3 CLI and use NumPy from Blender. Each writes to a new folder. The two checks change the opened character only in memory and never save it.

In these commands `RUN` stands for `blender -b --factory-startup --disable-autoexec --offline-mode`. Use paths from this skill's root.

## 1. Choose the starting head

Compare the candidates against the approved front and profile before choosing. Keep an approved head. Changing its topology later means a new likeness review.

| Starting head | Good for | Limits |
| --- | --- | --- |
| Google GNM Head 4.0, Apache 2.0 | A realistic adult who blinks, talks or shows teeth. Comes with eyeballs, teeth, tongue and 68 named expressions. | Head and neck only. No hair, lashes or skin textures. Its makers note that the training data does not cover everyone. |
| Blender Studio Human Base Meshes, CC0 | A sculpted likeness with a matching body | Expressions and mouth interior need checking or building |
| MakeHuman MPFB2 data, CC0 | A full body with standard joints | Face needs the most fitting |
| Own sculpt | Stylized or nonhuman faces | Everything is made by hand |

GNM weights are a separate download of 34 MB. Ask before downloading. Keep them outside the skill and the repository, and keep Google's credit and the Apache 2.0 notice with anything built from them.

```sh
curl -L -o gnm_openxr_head.npz https://huggingface.co/google/gnm-v4/resolve/8d61589a34a9d2edbaf29a36bf280421f3aab632/v4_0/gnm_openxr_head.npz
RUN --python-exit-code 1 -P scripts/face/gnm_head.py -- gnm_openxr_head.npz NEW_HEAD --identity person.json
```

The script accepts only the file it was checked with. It makes `Head.blend` in metres, Z up, facing −Y, with separate skin, eye, cornea, teeth and tongue materials, UDIM texture tiles, neck, head and eye bones, and every expression as a shape key at zero. `head.json` records the source and choices. `blink.json` is ready for the next check.

`--identity` is optional and holds values from −3 to 3, such as `{"head_000": 0.8, "head_004": -1.2}`. The numbers have no plain names. Change a few, render the clay head and compare it with the references. Finish the likeness by sculpting on the Basis shape so the expressions still follow. A new face shape can push the eyeball through GNM's closed lid. The script lifts the lid clear and records the distance in `head.json`. Sculpting can bring the fault back, so run the next check after every change to the eyes. The script leaves out GNM's small pose corrections, so check the neck when the head turns far.

Google's GNM Prediction can fit the head to a photograph. It has its own installation and was not tested with this skill. Never send a private photograph to an online demo.

## 2. Prove that the eyes close

A blink can pass on the working mesh and still leave a slit on the finished one. Subdivision rounds the lid edges and pulls them apart, and Blender measures the viewport level unless it is told to use the render level. Lashes and dark paint can hide the slit in a picture. Measure the final surface.

```sh
RUN CHARACTER.blend --python-exit-code 1 -P scripts/face/check_blink.py -- blink.json NEW_FOLDER
```

`blink.json` names the eyeball, anything to ignore, and the closed pose. Use shape keys, bones or both. Bone values are extra degrees about each bone's own X, Y and Z axes.

```json
{
  "eyeball": {"objects": ["Eyeballs"], "materials": []},
  "ignore": {"objects": ["Hair", "Lashes"], "materials": ["Tear line"]},
  "closed": {
    "keys": {"Face": {"eyes_closed_l": 1, "eyes_closed_r": 1}},
    "bones": {"Rig": {"lid_upper.L": [24, 0, 0], "lid_upper.R": [24, 0, 0]}}
  }
}
```

The check looks at each eye from five directions with the lids open, half closed and closed. It passes only when the eyeball shows with the lids open, shows less at half, does not show at all when closed, and never comes through a lid on the way. The report gives the visible area and the tallest opening in millimetres, before and after smoothing. If the eye fails, `closes_at` gives the first stronger pose that shuts it, up to 1.4 times. It stays empty when the eyeball is poking through the lid, because a stronger blink cannot fix that. Correct the closed shape, the lid weights or the depth of the eyeball rather than hiding the fault with lashes.

Then open the six clay pictures, where the eyeball is red. The numbers cannot see lids that cross each other, a crushed lid fold or a lid floating off the eye. Repeat with the eyes looking up, down and sideways if the performance needs it, and once more in the target engine, because an exported mesh may be smoothed differently.

## 3. Judge the hair without the face

A good face makes weak hair look better than it is. Work on the hair over a plain head and judge it there first.

1. Block the outer shape. Match the outline from the front, both sides and the back before adding detail.
2. Divide it into the large locks seen in the reference. Vary their width, direction and depth. Leave dark gaps where the reference has them.
3. Draw a few guide curves per region, from root to tip, and check the flow at the part, temple and nape.
4. Add fine strands and loose hairs last. **More strands do not add volume.** If the hair looks flat or helmet-like, return to steps 1 and 2.

```sh
RUN CHARACTER.blend --python-exit-code 1 -P scripts/face/check_hair.py -- NEW_FOLDER --hair Hair --head Face
```

This makes five plain grey views and five black outlines, lit the same way from every side. The report gives the height of the hair above the head in millimetres every 15 degrees, from the right of the picture (0) over the crown (90) to the left (180). Compare the outlines with the reference at the same angle. Use the numbers to compare two versions of the same character. They do not say whether a hairstyle is right.

Plain grey ignores see-through textures, so hair made of flat cards appears as solid strips and its outline is slightly too large. Use the views to judge the large shapes, then check the cards with their real material in the target engine.

Keep the previous version, and show the reference, the old hair and the new hair side by side in the same light. Accept the new one only if it is closer to the reference.

## 4. Work in rounds

The builder models and renders. The reviewer, or the builder in a separate pass, compares with the reference and returns a short list, each item naming the view, the feature and the size of the difference. The builder corrects and renders the same views again. Change one area at a time and number the rounds. Stop when a round brings no visible gain, and tell the user what is still different. A passing number never replaces looking at the picture.
