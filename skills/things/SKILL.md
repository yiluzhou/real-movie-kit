---
name: things
description: Objects, surfaces and everything that moves by its own weight for film scenes in Blender. Finds and fetches free scanned objects, photographed surfaces and skies (Poly Haven, ambientCG, NVIDIA SimReady) and says whose name must stand in the credits; measured materials (metal, glass, drinks, skin); things that really fall, swing on a hinge, ring or tip over; drying, soaking and spreading; phones, monitors and lit signs with a film on them; a check whether a door hits something on its way. Use when a scene needs a prop, furniture, food, tools or a real surface, when something "looks like plastic", too clean or too new, when a lid, lamp, gate or bell shall move, when somebody reads a message on a screen, or before publishing to list the makers.
---

# Things

What was scanned, simulated or measured holds in a film picture; what was drawn by hand as a line or a small bump gives it away first. So: **look for the scanned thing, give it a past, let it move by its weight.** Model by hand only what is missing.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show library          # the manual of a tool; run NAME ... starts it
```

## Order of work

1. **List the things** of the shot in the words of somebody who lives there. Ask of each: why does it stand here, who used it last?
2. **Search:** `library find mug`. Look at the picture it draws and choose by eye. Real size comes with the thing: put a person of 1.75 m beside it once.
3. **Fetch** after the yes of your user (`library get`): 1 to 400 MB each. At most about 15 kinds close to the camera; few kinds, many copies.
4. **Surfaces:** a photo carries only colour. Gloss that varies by .1 to .2, edges rounded by 1 to 2 mm and dirt with a cause come on top: [surfaces-and-wear](references/surfaces-and-wear.md).
5. **Movement:** let it fall (`objects.fall`), swing (`swing`), solve it from the equations (`motion-physics`). Never by eye.
6. **Check:** `sweep` for everything that turns or slides; the skill `check` for what floats, cuts or has sharp edges.
7. **Before publishing:** `library credits FILM.blend` and the credit lines of rooms, people and animals.

## Which tool

| you want | use |
|---|---|
| objects, surfaces, skies: find, fetch, credit | `library` |
| to put them into a scene; to let them fall, bounce, come to rest | `objects` (module) |
| a metal, a glass, a drink, a stone with measured values; tea or juice by its colour; glass that lets the sun through | `real_materials` |
| a lamp on a cord, a gate, a lid, a bell | `swing` (module) |
| cars on springs, waves in a cup, rods that bend, coins that rattle | the download `motion-physics` (one file, MIT) |
| a door or drawer that must not hit anything on its way | `sweep` |
| something that dries, soaks, rusts, burns or is eaten away, with an exact share | `front` |
| a phone, a laboratory computer, a terminal, a lit sign | `screen_film`, then `screens`, then `screen_lay` |
| a part with exact dimensions (machine, lens, laboratory) | CadQuery: copy from `examples/cadquery_part.py` |
| dirt, finger marks, chipped paint on any material | `dirt` (skill `places`) |

```python
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, objects as lib, swing
glass = lib.model("nv_labware_beaker_500ml_a01")[0]; glass.location = (.1, 0, .75)          # origin under it; many calls share one mesh
lib.assign(table, lib.pbr("TABLE_oak", "oak_veneer_01", scale_m=.9))                         # a surface in real size, needs no UV map
book, *rest = lib.model("book_encyclopedia_set_01")                                          # a set comes as several objects: remove what you do not need
still = lib.fall([glass], [table], first=10)                                                 # falls, bounces, rests; plain keyframes
k = swing.hinge(lid, "X", start=70, down=-90, length=.21, stops=[(0, .25)], first=30)        # k["hits"]: second and speed of each hit, for the sound
```

## What the library holds

NVIDIA, 3,285 objects: food and groceries 657, tools and car parts about 700, kitchen about 470, boxes and storage about 470, signs 75, hospital and laboratory 75, stationery 55, toys 17. Poly Haven: 522 objects (plants, rocks, trees, furniture, tools, old instruments, a chemistry set, an industrial microscope), 878 surfaces, 1,087 skies. ambientCG: surfaces, leaf sheets, finger marks, scratches, asked live. No people, animals or organs. (Counted in December 2026; `library update` counts anew.)

## Rules that save trouble

- **Whose is it?** Poly Haven and ambientCG: CC0, nobody has to be named. NVIDIA's things: CC BY 4.0, the description of the film must name them.
- **Names and signs of real makers** sit on some things (a ball, a laboratory table, food labels). Look at the thing in full size; turn it away, paint over it or take another one.
- **Right country?** Many of NVIDIA's things come from factories in Asia. Signs, sockets, plates: compare with the real ones of the place first.
- **Sharpness:** what fills the picture needs `res=4k`. A photographed sky is light and reflection (`backdrop_strength=0`): as a visible background it is soft in 4K. The visible sky: skill `light`.
- **Fetched files never run their own scripts** (`--disable-autoexec` is set everywhere here).
- **Other sites:** many models that look free are not. Read the licence on the maker's page; list of checked projects: [resources/things.md](../../resources/things.md).

## What goes wrong

| sign | cause | cure |
|---|---|---|
| it looks like plastic | one gloss everywhere, sharp edges | vary roughness by .1 to .2, bevel 1 to 2 mm; metal is 1 or 0, never half |
| glass arrives black or like plastic wrap | its surface description was not understood | look at the preview picture; repair `nv_convert`, not the film |
| a fallen thing rights itself like a tumbler toy | Blender takes the origin for the centre of mass | `objects.fall` moves it to the true middle |
| falling into a bowl takes minutes | every triangle is tried with every point | start before the shot (`first=-150, seconds=4`) or do it once and write the resting places down |
| a lid floats | `down` is missing: it does not know where its weight pulls | `swing.hinge(..., down=-90)` |
| hits sound alike | a soft hit is not only quieter, it is duller | `swing.loud`: half the speed = 5 dB less below, 9 dB less above 1.2 kHz |
| the door is fine open and shut, and scrapes in between | only the ends were looked at | `sweep`, 25 positions and 2 degrees beyond the end |
| burning paper looks like a graphic | real paper curls | `front` only as the mask of a shape that curls |
| a screen looks painted on | too bright or too dark for the room, no reflections | nits from the head of `screens`, real glass in front |

## Limits

`fall` is for a handful of things, not for heaps. `swing` knows hinges, cords and one kind of bell. Screens cannot be read from 1.5 m away in a hand: show them large once. The library needs the program `curl` and 17 MB of NVlabs' film kit.

## Pages

- [references/after-a-picture.md](references/after-a-picture.md): a thing or figure that shall look like this drawing or photo: camera first, one change, points, going back.
[surfaces-and-wear](references/surfaces-and-wear.md): wear with a cause, shape, metal and glass, numbers. [screens](references/screens.md): what the small text files for phones, computers and signs say.

## Sources

Poly Haven and ambientCG (CC0), NVIDIA SimReady (CC BY 4.0), loader of NVlabs' film kit (Apache 2.0), values of physicallybased.info (CC0), ideas of pixelfx, sculta, cult-ui (MIT) and Astra 3D Studio (no licence, ideas only). Who gave what stands in `CREDITS.md` of the kit.
