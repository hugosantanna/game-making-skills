# Bronze oil lamp

A sixth-century Byzantine lamp with a ribbed lid and two birds tucked into the openwork above its finger ring.

Museum photography with soft, even light. Preserve the worn bronze and small deposits of green patina.

At rest — width 17.8 cm · depth 7.8 cm · height 18.4 cm — The Metropolitan Museum of Art, Fletcher Fund, 1947, accession 47.100.43. Lamp only.

## Blueprint

[Open the drawing](blueprint.svg) · [Dimensions and landmarks](blueprint.json)

Drawing status — dimensioned. Values use millimeters. The brief uses centimeters.
Use only documented or specified sizes as firm constraints. Check estimated features separately.

For Claude Code run `/create-3d-prop` with the path to this pack. Keep the original photos, art direction and resting dimensions together through the Blender CLI build.

## Sources

- [hero](images/hero.jpg) · Photo · form · CC0 · [The Met · sf47-100-43s1](<https://www.metmuseum.org/art/collection/search/468205>)
- [front](images/front.jpg) · Photo · form · CC0 · [The Met · sf47-100-43s5](<https://www.metmuseum.org/art/collection/search/468205>)
- [right](images/right.jpg) · Photo · form · CC0 · [The Met · sf47-100-43s6](<https://www.metmuseum.org/art/collection/search/468205>)
- [back](images/back.jpg) · Photo · form · CC0 · [The Met · sf47-100-43s7](<https://www.metmuseum.org/art/collection/search/468205>)
- [left](images/left.jpg) · Photo · form · CC0 · [The Met · sf47-100-43s4](<https://www.metmuseum.org/art/collection/search/468205>)
- [top](images/top.jpg) · Photo · form · CC0 · [The Met · sf47-100-43s9](<https://www.metmuseum.org/art/collection/search/468205>)
- [feature](images/feature.jpg) · Photo · construction · CC0 · [The Met · sf47-100-43d1](<https://www.metmuseum.org/art/collection/search/468205>)
- [join](images/join.jpg) · Photo · construction · CC0 · [The Met · sf47-100-43s2](<https://www.metmuseum.org/art/collection/search/468205>)
- [surface](images/surface.jpg) · Photo · material · CC0 · [The Met · sf47-100-43s8](<https://www.metmuseum.org/art/collection/search/468205>)
- [support](images/support.jpg) · Photo · construction · CC0 · [The Met · sf47-100-43s3](<https://www.metmuseum.org/art/collection/search/468205>)
- [alternate](images/alternate.jpg) · Photo · use · CC0 · [The Met · sf47-100-43s10](<https://www.metmuseum.org/art/collection/search/468205>)
- [in-use](images/in-use.jpg) · Photo · use · CC0 · [The Met · DP147197](<https://www.metmuseum.org/art/collection/search/468205>)

Generator — OpenAI built-in image generator for the six missing directions. All photographs are from The Metropolitan Museum of Art.

## Orientation and function

- Front — Broadside with the nozzle on the left and the ring on the right.
- Rest — Upright, shell lid shut, unlit, off its stand.
- Contact — The rim of the round foot bears on the surface. Leave the recessed socket clear.
- Alternate state — Lid raised toward the crest with the filling hole exposed.

## Keep fixed

- One swelling reservoir leading into a short nozzle with an upturned lip.
- A ribbed shell over the round filling hole, hinged on the ring side.
- A single finger ring, a slender brace, a pierced crest with two bird heads, a cross and a small terminal.
- Flaring foot under the reservoir with a recessed center.

## Design choices

- The broadside names and nominal angles are modeling conventions. The museum photographs retain their original crops and perspective.
- The generated views interpolate the lamp’s present appearance. They do not reconstruct its finish when new.

## Review before modeling

- Fit the silhouette to Front, Back, Left, Right and Top first. The generated angles vary in foreshortening, ring width and patina.
- Use Support and Right to build the socket and rear brace. Inspect the hinge in Join and Alternate before choosing an opening angle.

Use original evidence for observed features. Generated views offer interpretations of hidden geometry. Check fit, travel and clearances on the model.

Open [the gallery](index.html) to compare views. The [manifest](manifest.json) records the prompts, ordered references and original file hashes.

## Camera targets

Nominal directions only. Fit each image to visible landmarks before modeling.
0 front, +90 right, 180 back, −90 left. Name sides as seen in the front image.
0 level, positive above, negative below. In top view the front is at the bottom. In bottom view the front is at the top.
Front camera on −Y, right on +X, up +Z. The prop stays fixed.

Blender frame order — front, front-right, right, rear-right, back, rear-left, left, front-left, top, hero, low, bottom.

All twelve modeling targets represented.

## Form

- [front](images/front.jpg) · Photo · Az +0° · El +0° · 3264 × 2448 · Broadside convention. The spout is on the left. The finger ring, short brace and backward sweep of the crest are clearest here.
- [front-right](images/front-right.png) · Generated · Az +45° · El +0° · 1254 × 1254 · The brace overlaps the birds and the nozzle recedes to the left. The far lip is soft and a little high. Use Front to set the nozzle height.
- [right](images/right.jpg) · Photo · Az +90° · El +0° · 2448 × 3264 · From the ring end the brace cuts across the birds and ends at the cross. The spout is hidden behind the reservoir.
- [rear-right](images/rear-right.png) · Generated · Az +135° · El +0° · 1254 × 1254 · The ring projects in front of the body. Its opening looks narrow here. Use Back for the radius and Right for the centerline of the brace.
- [back](images/back.jpg) · Photo · Az +180° · El +0° · 3264 × 2448 · On the opposite broadside the ring is to the left, the spout to the right. Check the steep rise of the outer lip against this photo.
- [rear-left](images/rear-left.png) · Generated · Az -135° · El +0° · 1254 × 1254 · The near nozzle is on the right and the ring recedes behind the body. Compare Surface for actual wear and Feature for eye spacing.
- [left](images/left.jpg) · Photo · Az -90° · El +0° · 2448 × 3264 · Seen from the nozzle, the flared cross sits above a pair of outward-facing bird heads. The rim overlaps the lower bowl.
- [front-left](images/front-left.png) · Generated · Az -45° · El +0° · 1254 × 1254 · The near spout overlaps the left shoulder of the reservoir. More of the mouth is visible than a level camera should show. Use Left and Front to set the rim.
- [top](images/top.jpg) · Photo · Az +0° · El +90° · 2115 × 1017 · Closed, seen from overhead. The spout, cap hinge and finial lie on a common long axis. Compare with Alternate to locate the filling hole.
- [hero](images/hero.jpg) · Photo · Az -45° · El +30° · 2176 × 1889 · The spout comes toward the left foreground. Use this view for the shell-shaped lid, the transition into the nozzle and the color of the reservoir.
- [low](images/low.png) · Generated · Az +135° · El -25° · 1254 × 1254 · The lip of the foot clears the curved belly. This view suggests the overlap from below. Check the ring attachment in Back before modeling.
- [bottom](images/bottom.png) · Generated · Az +0° · El -90° · 1849 × 851 · The square socket sits inside the round foot. The brace ends at the cross and the triangular opening stays clear. Use Support for the actual socket edge and Right for the brace.

## Detail

- [feature](images/feature.jpg) · Photo · 1920 × 2560 · Check the two incised eyes and the metal between the beaks. The small asymmetries are easier to see in this close-up than in the end views.
- [join](images/join.jpg) · Photo · 2182 × 1857 · The shell pivots toward the crest. Zoom into the opening to see the rim and lid joint. The full photo retains the orientation of the open lid.
- [surface](images/surface.jpg) · Photo · 3264 × 2448 · Zoom into the nozzle rim and shoulder. Light catches the smooth red-brown belly while traces of green collect around the opening and crest.
- [support](images/support.jpg) · Photo · 1984 × 1507 · The turned-over lamp shows a worn circular foot with a squarish socket. Use this photograph for the recess and the way the ring meets the body.

## State

- [alternate](images/alternate.jpg) · Photo · 2162 × 994 · Open lid from above. The aperture is round. Compare with Top to see which parts stay fixed. The angle of travel is unmeasured.

## Use

- [in-use](images/in-use.jpg) · Photo · 3000 × 4000 · The lamp sits above a separate stand. Use the silhouette for placement only. The stand is outside the lamp dimensions.
