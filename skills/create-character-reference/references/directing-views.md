# Directing the views

## Decide what must match

Think about the character at three distances. From across a room a player sees posture, silhouette and color blocks. At conversational distance they read eyes, jaw, hair and gesture. At close range they see the weave at a cuff, the edge of an eyelid or how a hand grips a tool. Make an individual image for each feature that needs more pixels. These are levels of visual detail, not game mesh LODs.

Write down the few facts another artist would miss. For example, a lamp keeper may have one streak of silver above her right ear, a jacket with four visible center snaps, and dark wear where a lantern handle rests. After the first accepted views, use observed details to refine the brief. A pocket that appears in a later drawing does not silently change the approved design.

- **Ultra-realistic** — Prefer a lived-in, plausible person. Describe the materials, their thickness and where they wear. Use a distant, level camera with restrained perspective, broad diffuse light and a simple ground. Keep eyes, ears and hair readable. Reserve dramatic lighting for a separate beauty shot.
- **Artistic** — Specify the silhouette, head-to-body ratio, edge treatment, material shorthand and palette. A painted character might use five large value groups, dry brush accents and broad mitten-shaped gloves. Preserve those choices in profiles, close-ups and movement. Do not quietly add pores or realistic anatomy.
- **Specific era or culture** — Separate sourced details from plausible additions. Record useful sources and uncertainty. A generated image cannot establish historical accuracy.
- **Unusual anatomy** — Adapt the views to the actual joints and locomotion. For a winged courier include spread and folded spans, roots, the overlap with equipment, landing and weight transfer. Delete irrelevant shots before starting.

## Aim the camera

Name **the character's side**. In a front portrait, the right temple appears on the viewer's left. In a strict right profile, the camera sees the right ear and the nose points to screen right. In a rear view the right shoulder appears on the viewer's right. Describe both the side and screen direction. A mirrored image invents evidence about asymmetry.

| Set | Keep stable | Inspect before accepting |
| --- | --- | --- |
| Neutral face | Same expression, level gaze, distant eye-height camera, complete crown to chin | Front eye spacing and jaw width, profile nose and lip projection, ear and nape, three-quarter cheeks and sockets |
| Neutral body | Low A pose, waist-height camera, constant floor and crown margins | Hands clear of clothing in front and rear, feet supported, height and seam landmarks consistent |
| Construction | One region at a time with an adjoining landmark | Collar and hair clearance, garment layer order, attachment points, knuckles, palm, sole and toe shape |
| Expression | Same neutral portrait camera and light, change one action | Blink closure, jaw travel, cheek compression, continuity of eyelid and lip thickness |
| Movement | Same actor, gear, stride direction and ground | Supporting foot, heel and toe contact, opposing arm swing, weight over base of support, elbow and hip folds |

Use a long lens as a **visual instruction**. Record requested angles as targets. Without measured cameras the images will not line up perfectly. Keep the face authority with the close views, scale and garment widths with the neutral body, and construction with the matching detail. Note exceptions explicitly.

## Fill the gaps that matter in 3D

For a neutral biped, give the head and body their own complete turn. Use eight level views of each, ordered from front toward the character's right, through back, then around the left. Establish the front, profiles and back before relying on rear three-quarter studies. The back of the jaw and the sleeve-to-yoke seam can be invisible in straight silhouettes.

| Additional view | Camera target | Evidence to look for |
| --- | --- | --- |
| Head from above | Front +35° elevation | Top of brow and nose, ears appearing higher than eyes |
| Head from below | Front −25° | Nostril base and underside of the jaw |
| Crown | Directly above +90° | Hair footprint, nose toward bottom and nape toward top of image |
| Body from above | Front +25° | Collar opening, shoulder seams, tops of footwear |
| Body from below | Front −10° | Hem, cuff openings and sole contact |
| Body from above and behind | Rear +25° | Back of collar, shoulder slope and attachments |

A high-angle prompt can return another front portrait with direct eye contact. Name the evidence the new view must expose and retry only that angle. When the head tilts instead of the camera moving, note which surfaces remain useful. Restrict angle metadata to the neutral views. Keep pose and expression references out of geometry measurements.

For an occluded region, request a targeted extra view such as a raised arm showing the sleeve gusset, a bare hand next to its glove, or an isolated bag and attachment. Add intermediate azimuths only where a silhouette remains ambiguous. Many near-duplicates can amplify identity drift.

### Hair for a 3D artist

Hair is hard to build from a portrait alone, because an attractive face draws the eye. When the hair will be modeled, add three studies drawn from the accepted head views.

- **Hair alone.** The same front, side and back views with the face left as a flat grey shape. Keep the hairline, part, loose hairs and ears.
- **Outline.** The outer shape in solid black against a plain background, including the gaps the light passes through.
- **Flow.** The large locks as separate color areas, with an arrow from root to tip in each. Mark the part, the whorl and any braid or tie.

Keep these studies out of the identity chain. They explain the approved hair and must not redesign it.

### Parts used by more than one character

A hairstyle, outfit, pair of shoes or pose can serve several characters. Record each as its own Source view on a plain background, with one item per image, a short description and its origin. Attach it with an explicit role, for example “Image 3 supplies the coat only. Ignore the person wearing it.” Check that the new character keeps their own face, body and height. Reuse only parts you made or may use, and carry the credit with them.

## Use image references deliberately

A useful follow-up prompt identifies the function of each image, the single change, the constants and the visual test. Here is a working prompt.

> Image 1 establishes identity. Image 2 defines proportions and clothing. Show the same keeper from her right, facing screen right. Keep the silver streak above the near ear, the hip-length hem and the dark heel block. Hold the front pose. Show the entire crown and both soles against a grey studio floor. One full-length view.

Attach those images in that order. Add the accepted profile for depth when useful. If a pose source shows a different person, constrain it to weight and gesture. Use a style source for the medium alone. Keep private references local and omit them from shared packs unless the user has authorized sharing.

## Review like a modeler and an animator

1. Pin the front beside a profile. Compare eyes, base of nose, mouth, chin, ear and skull. Check the hair volume separately. A close likeness from one angle can hide a flat profile.
2. Compare neutral bodies at the crown, shoulder, waist, wrist, hem, knee and ground. Trace the stable landmarks before chasing wrinkles. Do not infer covered anatomy from cloth edges or treat photographic shadows as color maps.
3. Magnify the hands and equipment. Count the actual digits. Check thumb side, grip closure, fastening counts and the direction a strap crosses. Identify what is hidden. Request a separate unobstructed detail if that uncertainty would change a joint or seam.
4. Compare movement against neutral. The support foot must meet the floor. Watch for a belt or pouch crossing the wrist, a long hem trapping the thigh or a shoulder moving through a collar. Ask for the actual gameplay motion when available. A pleasant studio walk alone cannot test a sprint or combat stance.
5. Name any unresolved contradiction, which view takes precedence and what to test later. Validate silhouettes in fresh front, side and three-quarter renders. Test joint travel, intersections and timing on the actual rig and target character in the engine. The stills alone prove none of these.
