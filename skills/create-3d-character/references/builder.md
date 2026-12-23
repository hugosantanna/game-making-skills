# Blender helper contract

Run the per-character script with Blender 5.3 CLI. The script imports build from the installed skill's scripts directory and calls `build.main(fit)`. Read the current build.py and pack.py for the exact function signature and design fields. The builder belongs in the job directory, separate from the images. Use only trusted scripts.

The workwear-v2 helper uses metres with Z up and the nose toward negative Y. A 1.70 m reference rig is scaled to height_m. The supplied study is for an adult biped. Check shoulders_m and hips_m as distances between pivots. Set height_basis and a design note. The design name and any known height must agree with the manifest. Use complete schema-1 packs with front, right profile, rear and portrait anchors. Validate relative image paths and reference hashes.

The assigned Blender artist supplies `fit(pack, design, folder, load)`. The inputs are the reference root, checked design, anatomy data directory and image loader. Return a mapping with `parts`, `hair`, `spec`, `bones`, `images` and `coverage`. See the companion example for mesh, joint and image data. Keep the origin between the soles. Preserve the Body and Hair skins, toe pivots and finger names needed by the animation helper.

The helper creates the armature, saves Character.blend, reopens it, checks vertex influences and height, exports Character.glb and records rig.json. Use --render for comparison images. Check the profile before using the motion helper. Other rigs need an explicit retargeting pass.

The companion Edda example in the game-making-skills checkout uses a separate folder of MakeHuman Community MPFB2 data, passed as --anatomy. The input data stays local. Its landmarks are specific to Edda. For another character, derive fresh landmarks and geometry from that person's references. Treat all of the helper's results as pending visual review.
