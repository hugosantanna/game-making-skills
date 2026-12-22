# Rill · Three proposed views

```text
$create-character-reference Rill, an adult six-legged marsh courier with an insect-like walk. Hand-cut watercolor paper collage. One torn notch on the right antenna. Plan the main design and the two poses most useful for a walking rig. Prompts only.
```

This example stops before image generation. The [brief](brief.json) proposes the shapes, palette and a waterproof dispatch tube. The [shot list](shots.json) uses an elevated camera so the leg roots and support triangles stay readable.

| View | What to inspect |
| --- | --- |
| Main design | All six pads resting on the ground, the right antenna notch and clearance around the load |
| Forward reach | The first tripod bearing weight just before the other three feet land |
| Mid-swing | The opposite tripod supporting the courier as the free legs pass the tube |

Print the complete proposed prompts from the repository root.

```sh
python skills/create-character-reference/scripts/reference_pack.py plan examples/rill
```

For a new character, initialize a fresh pack and adapt these two JSON files to your own design. The plan uses the accepted main design as the visual reference for both poses. No images have been generated for Rill.
