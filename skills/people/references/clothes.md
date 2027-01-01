# Clothes and other cloth

Marks: no mark = measured or seen here; *read* = on the maker's pages, not tried.

![Painted on the body, and falling by itself](clothes.jpg)

*Left as the wardrobe has it, right after `cloth.sew`. People and clothes: MakeHuman (CC0). Cloth: Physika.*

**What one gains:** walking people win most. Hems swing over the shoe, trousers fold behind the knee, the shirt hangs from the shoulders and moves. Sitting people seen from behind in a dim room: little.

```python
s = cloth.sew(p, 1, 192, "FILM/tom.npz", on=[chair])                          # sitting; about 10 s, processor
s = cloth.sew(p, -29, 192, "FILM/max.npz")                                    # walking: moves.walk(..., frame=-29); right from picture -17 on
f = cloth.drape(flag, 1, 192, "FILM/flag.npz", wind=cloth.gusts(6))           # vertex group "Held" = 1 is held; touch=[table]
cloth.solve(s, card=True)                                                     # then save the .blend and render
```

| RTX 3090 | points | a picture |
|---|---|---|
| T-shirt and jeans, walking | 9,400 to 12,000 | .27 to .45 s: 8 s of film in 1 to 2 minutes |
| sitting on a chair | 9,600 to 13,500 | .4 to .6 s |
| flag 1.0 x 0.7 m; tablecloth 1.35 m | 3,600; 9,400 | .09 s; .18 s |
| the same on the processor | | touching nothing 4 to 16 s, clothes 10 to 60 s |

## Read the last line

`ALL RIGHT`, or what to look at. "Not solved exactly" in a few pictures and up to 100 pairs "into the body" sit in the creases of the lap and are not seen. "Snaps" means: look at that picture. To find the cause: `cloth_solve FILE.npz --keep 6`, then `cloth_look`.

## The graphics card

Once a run that had got stuck filled the whole card for two and a half minutes, and two other renders stood still. Since then `cloth_solve` watches the card's memory and every step has a clock. So: one run at a time, not beside a long render, **never killed from outside**. After the first run of a new kind of scene look into the system's log for messages of the driver (Windows: `nvlddmkm`).

## Cut and fabric

- **Without extra cloth nothing can fold.** The wardrobe's shirts are cut like a diving suit (100 cm at the chest, 92 at the waist). `sew` cuts them anew: `cut`, `ease` (T-shirts .06 to .12, shirts .10 to .16), `sleeve`.
- **The right fabric decides.** Jeans of 350 g/m2 swing; the same jeans in shirt cotton of 81 g flutter like a scarf. Chosen by the colour of the trousers: `denim`, `chino`; T-shirt `jersey`, blouse `shirt`.
- **How fine must the mesh be?** Folds show if a face is no longer than 1.3 times the length at which the fabric bends under its own weight, at 2.4 times they do not (*read*). Worked out from Physika's numbers: jersey 10 mm, silk 18, cotton 22, chino 23, denim 26, leather 35.
- Refused in plain words: suits in one piece (`male_casualsuit01`), shirts open in front (`03`), a jacket over a shirt (`05`). Take `parts=("trousers",)`. Skirts are not tested; Physika's maker says they fail when somebody sits down.

## What stopped it

| what | sign | cure in `cloth.py` |
|---|---|---|
| needle-thin triangles in the armpit (.09 mm) | 50 times slower, no solution | an even mesh is computed, what one sees rides on it |
| collar and waistband nailed to the skin | 76 unsolved pictures | springs of 400 N/m: one unsolved picture |
| swinging hands pinch the trousers | cloth is dragged along | hands do not count |
| cloth slips into an open arm | the shirt hops up over the belly | lids on every opening |
| skin sinks into skin (armpit, lap) | cloth is jammed | the skin gives way, the deepest crease is bridged |
| the walk starts from standstill in one picture | cloth is left behind | a run-up; begin the walk a second early |
| the chair stands there while the person still stands | it cuts through the legs | the seat grows into place, or closes in from outside when it surrounds the hips; the tool chooses and says which |
| cloth and skin .3 mm thick, as in reality | contact cannot be solved | 2 and 3 mm count; nobody sees it |

Several people: `sew` each, then `cloth_solve` once for each file, one after the other.

## Blender's own cloth

Good enough for a curtain or a flag without any download; on a seated person's T-shirt it failed here (the shirt crept up the back).

- **It falls too slowly at 24 pictures a second:** .72 m in half a second instead of 1.23. Speed Multiplier 1.32 (31.6 / pictures a second) gives 1.24.
- **It gets heavier with a finer mesh:** 60 cm of cotton weigh 36, 132, 504 kg with 10, 20, 40 faces to a side. Divide the weight by the points.
- *Read:* mesh in triangles, self collision on, distances 2 mm instead of 15; quality 5 for a curtain, 8 for a tablecloth, 15 for a T-shirt on somebody who walks. Its result depends on the number of threads: same `-t` for preview and final, and keep the baked pictures. Give force fields a seed yourself, otherwise every build gets another wind.
- *Read:* a soft thing that keeps its shape is Cloth with Pressure, not Soft Body.

## Physika itself

Used: only its cloth library (`physika_cloth.py`, `physika_fabrics.py` and one library file, MIT or Apache 2.0). Not used: its Blender add-on (GPL-3). Falling was checked: 1.226 m in half a second, as in reality. Version 0.5.0 exists (*read*): same calls, hair clips less, results may differ; do not change the version in the middle of a film. Its own limits (*read*): creases do not stay after sitting, thin silk hangs a little too stiff, cloth does not push rigid bodies.
