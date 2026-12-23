# Bronze oil lamp

A sixth-century Byzantine lamp in [The Metropolitan Museum of Art](https://www.metmuseum.org/art/collection/search/468205), Fletcher Fund, 1947, accession 47.100.43. The lamp alone measures 18.4 cm high, 17.8 cm wide and 7.8 cm deep. The stand is a [separate object](https://www.metmuseum.org/art/collection/search/468206).

## Start with the photographs

Twelve [Open Access photographs](https://www.metmuseum.org/hubs/open-access) from The Met fill twelve views directly. The shell lid is shut in the first photograph and raised in the second. Follow the hinge toward the two birds above the ring. The raised lid exposes the circular filling hole.

| Lid shut · Photo | Lid raised · Photo |
| :---: | :---: |
| [![The shell lid and nozzle from above the front left](images/hero.jpg)](images/hero.jpg) | [![The shell lifted toward the openwork crest](images/join.jpg)](images/join.jpg) |

Six generated views fill gaps between the photographs. Select any image to open the original file. The [artist notes](HANDOFF.md) identify the source for each feature. The [manifest](manifest.json) records which photographs went into each generated image, in order, with the prompt and review.

## Modeling blueprint

[![Front, right and top views of the lamp with documented dimensions and a proposed hinge location](blueprint.svg)](blueprint.svg)

All three projections share a scale. The overall dimensions come from the collection record. The outlines, hinge location and wick diameter are interpretations. Socket depth remains unknown. The [drawing source](drawing.json) contains editable vector paths. [Blueprint data](blueprint.json) carries the dimensions and landmarks into Blender.

## Around the lamp

Front means the broadside with the nozzle on the left. Read each row from left to right to turn around the lamp. Watch how the slender brace hides part of the openwork when the ring comes toward you.

| Front · Photo | Front right · Generated | Right · Photo | Rear right · Generated |
| :---: | :---: | :---: | :---: |
| [![Broadside with nozzle left and ring right](images/front.jpg)](images/front.jpg) | [![Ring near the viewer with the nozzle receding left](images/front-right.png)](images/front-right.png) | [![Narrow brace across the birds at the ring end](images/right.jpg)](images/right.jpg) | [![Back of the ring with the nozzle receding right](images/rear-right.png)](images/rear-right.png) |

| Back · Photo | Rear left · Generated | Left · Photo | Front left · Generated |
| :---: | :---: | :---: | :---: |
| [![Opposite broadside with nozzle right](images/back.jpg)](images/back.jpg) | [![Nozzle in the right foreground](images/rear-left.png)](images/rear-left.png) | [![Nozzle end with the two birds facing out](images/left.jpg)](images/left.jpg) | [![Nozzle in the left foreground](images/front-left.png)](images/front-left.png) |

The diagonal views give an impression of depth. Fit the nozzle height, ring width and crest to the four photographs. The camera directions are approximate.

## Above and below

Compare the two overhead photographs to locate the pivot. For the foot, use the photograph of the turned-over lamp to check the socket. The two generated views suggest how the foot and belly meet.

| Closed · Photo | Open · Photo | Underneath · Generated | Low rear right · Generated |
| :---: | :---: | :---: | :---: |
| [![Overhead photograph with the filling hole covered](images/top.jpg)](images/top.jpg) | [![Overhead photograph with the filling hole exposed](images/alternate.jpg)](images/alternate.jpg) | [![Proposed underside with a square recess in the round foot](images/bottom.png)](images/bottom.png) | [![Proposed low angle across the foot to the belly and ring](images/low.png)](images/low.png) |

## Construction and use

| Crest · Photo | Finish · Photo | Foot · Photo | On the stand · Photo |
| :---: | :---: | :---: | :---: |
| [![Incised eyes and beaks in the openwork](images/feature.jpg)](images/feature.jpg) | [![Green patina near the nozzle and a red-brown shoulder](images/surface.jpg)](images/surface.jpg) | [![Lamp turned over to show the socket](images/support.jpg)](images/support.jpg) | [![Lamp mounted on a separate bronze stand](images/in-use.jpg)](images/in-use.jpg) |

## Verify the pack

From the repository root, use Python 3.10 or later with Pillow for the museum JPEGs. For the optional board, put Blender on your path and choose a new output file.

```sh
python skills/create-prop-reference/scripts/reference_pack.py verify examples/bronze-lamp --require-modeling --require-blueprint
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P skills/create-prop-reference/scripts/blender_board.py -- examples/bronze-lamp/manifest.json BronzeLamp.blend
```

In **Prop angles**, enter Camera View and step through frames 1–8 for the turn. Frames 9–12 show the top, high front left, low rear right and bottom. **Prop references** holds all 18 images. Fit the reference images to common landmarks before modeling.

Open [the offline gallery](index.html) locally and choose **Turntable**. Use the arrow keys to step around the lamp. Choose **Sources** to restrict the turn to photographs. To compare the hinge, pin **Top** and open **Alternate**. For a browser check with Playwright and Chromium, run `python tests/check_prop_gallery.py examples/bronze-lamp/index.html`. Set `CHROMIUM_BIN` if needed.
