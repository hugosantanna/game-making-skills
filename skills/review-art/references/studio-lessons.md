# What studios do

The left column reports a source in our own words. The right column is a working rule drawn from it. Studied in December 2026.

## From studios and Epic

| Reported | Working rule |
| --- | --- |
| CD Projekt built small “beautiful corners” near final quality early, to set the bar and win sign-off. [Witcher 3, environment](https://80.lv/articles/world-building-of-witcher-3/) | Finish one stretch of street before widening. New work is compared with that stretch. |
| Novigrad's districts stand for social layers. Each has a backstory and its own shared texture set. Placement avoids a grid on purpose. [Same article](https://80.lv/articles/world-building-of-witcher-3/) | Write one line on who lives in a district. Give it its own plaster, roof, paving and dirt. Reject even spacing. |
| Reuse was accepted. Repeated crates were placed by hand with different things on and beside them. [Witcher 3, level design](https://wccftech.com/the-witcher-3-dev-answers-questions-level-design/amp/) | Reuse the object, change the arrangement. No two groups of props match in one view. |
| Players of Oblivion noticed repeated clutter before repeated architecture. [Bethesda, modular kits](https://www.gamedeveloper.com/design/skyrim-s-modular-approach-to-level-design) | Check chips, pots, awnings and people for repeats before houses. |
| Bethesda tested a kit with rough pieces, made the most-used parts first and left hero pieces for later. Overlapping floors caused flicker. [Same talk](https://www.gamedeveloper.com/design/skyrim-s-modular-approach-to-level-design) | Prove the common house front first. Check shared planes, since they cause flicker. |
| Ubisoft called ambient light the weakest part of earlier Assassin's Creed games. Shaded town streets looked flat and artificial until bounced light varied by direction and place. [Assassin's Creed IV, GDC 2014](https://bartwronski.com/wp-content/uploads/2014/03/ac4_gdc_notes.pdf) | Judge a street by its shade. Stone relief and warm bounce must survive there. |
| In the same game, volumetric fog covered roughly the first 50 m, with separate fog for distance. | Treat near haze and far haze as two decisions. |
| On Assassin's Creed Shadows, reproducing a fault needed the exact weather, time and season. [GDC interview](https://gdconf.com/article/how-ubisoft-brought-feudal-japan-to-life-rendering-assassin-s-creed-shadows-with-nicolas-lopez/) | A view without camera, light and build cannot be reviewed. |
| Epic's City Sample builds each building from hundreds of instances, with a base style and an upper style. Decals and trash are part of the generated city. Daylight is one sun, one sky and glowing materials, with local exposure. [Unreal documentation](https://dev.epicgames.com/documentation/en-us/unreal-engine/city-sample-project-unreal-engine-demonstration) | Vary ground floor and upper floor separately. Generate dirt and clutter with the houses, not afterwards. |
| Epic publishes measured base colours and says metal is normally fully on or off. [Unreal documentation](https://dev.epicgames.com/documentation/en-us/unreal-engine/physically-based-materials-in-unreal-engine) | Check colours in the material, before changing the light to compensate. |

## From individual artists

| Reported | Working rule |
| --- | --- |
| Wear needs a reason: mud at the wall base, knocks on edges that stick out, moss and dust in gaps. Walls had two states and cobbles three. Only the eave tiles were modelled. [Medieval town](https://80.lv/articles/building-a-cozy-sunny-medieval-town-scene-using-custom-modular-assets) | Every mark has a cause. Each common surface has at least two states in view. Spend roof geometry on the edge. |
| Light was set during the rough stage. Foreground in shade, middle in light, distance taken by the sky. Gutters, overhangs and uneven roofs broke the outline. [16th-century building](https://80.lv/articles/learn-how-to-create-a-xvi-century-building-using-unreal-engine-5) | Check the three planes on the rough model. No ruler-straight roof line. |
| About 80% of buildings were aged and 20% fresher. Mortar sat over brick and failed in places. Pots stood in groups, with calm areas between. [Venice view](https://80.lv/articles/a-step-by-step-guide-on-recreating-venice-city-view-in-ue5/) | Mix ages along a street. Group detail and leave rest. Do not spread clutter evenly. |
| Loose stones and decals joined buildings to the ground. World position varied the pattern on repeated stone. [Gothic gate](https://80.lv/articles/making-of-a-modular-gothic-environment-with-procedural-systems-trim-sheets-custom-shaders) | Look for a clean seam at every wall base. Vary instances by position, since painted detail may be lost on them. |

## Limits of this study

- We found no public Ubisoft talk on building the Paris of Assassin's Creed Unity.
- Epic's Medieval Game Environment page and two pages on Kingdom Come: Deliverance II refused to load.
- Three long pages were partly read through an automatic summary. The rules above use points from the parts read directly where that was known.
- These sources give no measured prop count per metre, fog value or exposure value for a whole city. Set those by testing.
