# Test a hinged prop

Use this for a lid, shutter, door or other single rigid joint with fixed travel. The test uses the model saved by Claude. The HTML contains evaluated triangles, normals, material colors, a pivot, a rotation axis and travel limits. It works locally without a server. The viewer changes the rotation of one assembly directly in WebGL. The master stays editable in Blender.

## Prepare two poses

1. Put the origin at the center of the pin, in the same units as the model. Leave the fixed half with the body. Parent every moving attachment to the same hinge. Model the opening, inside face, lip and exposed joint. Do not fake an opening with a dark disk.
2. Key the resting pose and one reachable open pose on separate frames. Use one fixed axis and a travel greater than 1° and at most 180°. Avoid overshoot, animated scale, mesh deformation or a separate moving latch in this single-hinge test. Preserve a clear control in the master.
3. Inspect the actual travel in Blender CLI, including the seat, half-open pose, fully open pose and any tight clearance. Check for intersections along the path. In the model review include the same camera at both endpoints. For a lamp photographed from above use `--views front right top hero --state alternate 24 top` if frame 24 is open.
4. If the source supplies no opening angle, document the range as a modeling choice. The exporter checks object transforms at up to nine poses and tests surface intersections at thirteen evenly spaced angles. Look at `surface_samples` in the output JSON. Inspect flagged pairs and distinguish intentional hinge contact from the lid cutting through a wall. A discrete surface check can miss a fully enclosed piece or a collision between samples.
5. Test the control itself in a fresh process. Temporarily detach the animation in memory, try angles past each stop and check the evaluated matrix. A local rotation limit needs a meaningful parent space. Use a common root for the body, cutters and hinge. Move the whole assembly together. Verify what the interaction reveals. For a lid, cast a ray through the mouth when open and verify the shell intercepts the same ray when shut. Leave the keyed master untouched.

## Export and try it

Replace `HINGE` with `scripts/hinge_test.py` in the installed skill. Choose a fresh path and the actual frame numbers.

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P HINGE -- Master.blend Hinge.html --closed 1 --open 24
```

Use `--collection NAME` when the model is outside `PROP`. Use `--name "Bronze oil lamp"` for a label. The default shader uses base colors. For aged bronze only, `--finish bronze` adds a procedural preview finish. Optionally add `--occlusion` for contact shading. This traces nearby surfaces separately in the moving and fixed groups during export so a raised lid leaves no baked shadow over the hole. The renderer approximates surface appearance, so use the Blender renders for final material review.

Open `Hinge.html` in a recent WebGL 2 browser. Drag the lid toward the open position. Reverse without releasing, stop midway, release and confirm the pose holds. Grab it again and close it. Confirm the body stays still. Turn the body, try the detail view and repeat. Check touch where available. The range control, arrow keys, Home and End offer alternatives. A working file includes all geometry inline. Send it only when sharing the underlying model is permitted.

Keep the adjacent JSON with the model. It records the source and viewer hashes, fixed and moving objects, pivot in meters, axis, sampled angles and triangle count. After edits regenerate both files from the new master. For linked mechanisms, sliding parts or flexible objects use a dedicated interaction test that preserves their motion.
