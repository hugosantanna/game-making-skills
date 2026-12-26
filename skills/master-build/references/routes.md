# Routes

Each line is the usual full order. Enter where the project already is and stop where the user wants to stop. Use only skills the scan finds. `+` means the steps can run side by side.

| The user wants | Skills, in order |
| --- | --- |
| A character to look at | `create-character-reference` |
| A character in 3D | `create-character-reference` → `create-3d-character` |
| A character that moves | …the 3D character → `animate-reference` → `animate-model` |
| A character in the game | …the moving character → `animate-implement` |
| New movement for a finished character | `animate-reference` → `animate-model` → `animate-implement` |
| A prop | `create-prop-reference` → `create-3d-prop` |
| A prop that a character handles | the prop route + a finished character → `animate-reference` → `animate-model` → `animate-implement` |
| A prop the player picks up, with no hand shown | the prop route → a plain engine step |
| A building with good measurements | `create-building-reference` → `create-architectural-kit` + `create-historical-materials` → `create-3d-building` |
| A real place at a past date | `research-historical-city` → `collect-historical-references` → `catalog-historical-evidence` → `reconstruct-historical-map` → the building line above |
| A 3D scene that matches an old photo | …the building → `match-historical-camera` → `validate-historical-reconstruction` |
| A new street or district | `create-city` → `create-street-life` + `create-weathering` |
| A street that feels lived in | `create-street-life` |
| Dirt, mud and wear on the ground | `create-weathering` |
| Textures for a wall, floor, cloth or prop | `create-historical-materials` |
| Old, damp or cracked walls | `create-building-decay` |
| Rain that starts, stops and dries | `create-dynamic-weather` |
| Something in the city looks broken | `urban-fabric` |
| An opinion on a building or prop | `review-art` |

## Joining routes

- A scene is several routes. Give the place, each character and each prop its own line, then join them in one engine step.
- Settle shared facts first: scale, units, player camera, date and style. Two lines that guess differently will not fit together.
- Contact needs both sides. Finish the seat, piano or door before animating the hand or body that touches it.
- `match-historical-camera` needs measured points, so it can start once the building reference exists. Validation needs the finished model.
- `animate-model` works from an approved storyboard, so put a stop after `animate-reference`.
- A prop to be picked up must be its own object with a sensible pivot. Check that before planning new art, because an existing one may only need separating.
- Several characters can share one line for the first one. Prove it, then repeat it for the rest.

## Not covered

Gameplay code, menus, sound, music, particle effects and engine lighting have no skill here. Make each a plain step with `"skill": null`. Look for an existing tool or a project workflow first.

## Common mistakes

- Starting again from drawings when an approved model exists.
- A step for each skill because it is installed.
- Building a whole district or cast before one example is approved.
- Treating the maker's own message as the check. Someone must open the result.
