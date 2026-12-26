# Choose surface textures

Use this for any wall, floor, ground, cloth or prop surface, old or modern. Three rules decide most cases.

1. **Start with a photo scan.**
2. **Use a generator only where it does something a scan cannot.**
3. **Look at the picture before you use it.** Never trust the name or a score.

The user's or project's own material comes before all of these. Keep approved surfaces as they are.

## 1. Photo scans first

| Library | Rights | Notes |
| --- | --- | --- |
| [Poly Haven](https://polyhaven.com/textures) | CC0. Commercial use, no credit needed | Plaster, wood, fabric, brick, stone, sand and more, many up to 8K. Each page gives the real size. |
| [ambientCG](https://ambientcg.com) | CC0. Commercial use, no credit needed | A second place to look when Poly Haven lacks the surface. |

Record the asset name, link, licence and download date with the project. For any other library, read its licence first.

A modern scan shows how a material looks. It is not evidence that a historical building used it. Take the material and color from the evidence, then choose a scan that fits.

## 2. Where a generator helps

[Matsynth](https://github.com/xirtus/Matsynth) (MPL-2.0, Rust) grows surfaces from math. Tested on 25 December 2026 at commit `43de6b6`. It was one week old then, so check again before relying on this table.

| Job | Result |
| --- | --- |
| Close-up cloth: linen, canvas, wool, rayon | Good threads and loose hairs in its sample pictures |
| Sawn or broken wood | Good. The grain continues through the cut end |
| Bark and rock | Usable. One of each was tried. Up close they still look artificial, as the author says |
| Plaster and stucco presets | Wrong. Three tried: two came out as paving stones, one as big slabs with a cross-shaped joint |
| Cobblestone presets | Wrong. Two tried, and neither shows any stones |
| Sand preset | Wrong. One tried, and it is a carpet of clover leaves |
| Shrinking a scanned stone pavement to a small file | Not tested here. The author says it needs clear stone outlines and does not suit bark or grass |

Know this before choosing it:

- Its command saves texture files only for ground, rock, bark and masonry. Cloth and solid wood exist as Rust and WGSL code, so saving them as textures needs a small exporter.
- It has no Unreal version. Bake textures, or rewrite the shader.
- Read the code, build it in a separate folder and record the commit. If you ship changed Matsynth source files, MPL-2.0 asks you to share those files.

```sh
cargo run --release -- list
cargo run --release -- preset pine_bark --size 2048 --out out/
```

## 3. Look before using

Open the images, not only the file list. Check four things:

- **It is the right thing.** Say what the picture shows before reading its name.
- **Size.** Put one tile beside a door, a hand or a brick at real scale. Use the size the library gives.
- **Repeats.** Lay it at least three by three and view it from the player's distance. Look for one stain or stone that keeps returning.
- **Light.** View it under a low light from the side and under the scene's own light.

When comparing a scan with a generated surface, show both at the same size and under the same light.

## Putting it in the engine

- Color is sRGB. Roughness, height, metallic and normal maps are linear data.
- Three.js, Blender and glTF use OpenGL normals (`nor_gl`). Unreal uses DirectX normals. Poly Haven offers `nor_dx` for that. With only an OpenGL map, flip the green channel once.
- Poly Haven's `arm` file packs ambient occlusion, roughness and metallic in red, green and blue.
- Choose the resolution from how close the player gets, not from the largest file on offer.

## Hand over

Give the surface name, source link, licence, real size, maps used, normal type and one picture in the scene. Name anything generated or adjusted by hand.
