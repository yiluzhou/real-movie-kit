---
name: nature
description: Wild nature for films that look recorded by a real camera. A rainforest gorge with waterfall, pool and diving camera, filmed in 4K in seconds a picture or brought into Blender with wind, moss and light through leaves; how rock, trees, ferns, moss, stones and litter grow and where they stand, with formulas for building other places; which ready code there is for woods, undergrowth, rain, puddles, wet glass, sky, sea, clouds, smoke and snow on the ground. Use when a forest, jungle, creek, waterfall, meadow, rain, fog, storm, sea or sky is needed, when plants look like plastic or like a computer game, when a wood looks planted in rows, when leaves turn white in the sun, or to decide between Blender and browser graphics.
---

# Nature

Wild nature convinces through **order of growth**: the finished rock first, then the roots; large before small; one number, its age, bends, colours and kills a leaf; the dead stays on the plant; one wind for all. And through light: **the sun behind mist**. A hard sun is five to seven stops brighter than the shade and turns leaves white.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show ravine_film          # the manual of a tool; run NAME ... starts it
```

![The same gorge: left filmed from the browser program, right in Blender](references/ravine.jpg)
*"Ravine" by Diffusion Studio Inc. (MIT). Left `ravine_film`, right `ravine_to_blender`.*

## First question: which way

| the shot | way |
|---|---|
| a rainforest gorge, a waterfall, under water, any camera | **film the ready program**: `ravine_film`; 1.3 to 2.4 s a picture in 4K, needs an NVIDIA card |
| the same place at night, in other weather, with things or animals of your own | `ravine_to_blender`: minutes a picture |
| a wood, a verge, undergrowth, a route of hundreds of metres | the flora part of NVlabs' kit: [ready-code](references/ready-code.md) |
| a garden: lawn, leaves at arm's length, a neighbour's tree, fallen leaves, a breeze | skill `places`: `lawn`, `leaves`, `breeze` |
| one plant, trunk or rock within 2 m of the camera | a scan: skill `things`, `library find fern` |
| another wild place (American forest edge, creek, meadow) | grow it by the rules in [how-plants-grow](references/how-plants-grow.md) |
| a real mountain, valley, horizon | skill `places`: `land` |
| rain, puddles, wet glass, sea, clouds from above, smoke, fire | [ready-code](references/ready-code.md) |
| a sky with clouds for your sun | skill `light`: `sky`, `sky_for_sun` |

## Blender or browser graphics?

Both were tried with the same things:

| | Blender (Cycles) | browser graphics (WebGPU) |
|---|---|---|
| a bench with a microscope | 9 of 9 measures as in real photos | 6 of 9: glass, thin metal and dark corners look drawn |
| gorge with 64 million triangles | very good light; water, mist and moss need more work | better: tuned for this one place, water really flows |
| one 4K picture | 1 to 3 minutes | 1.3 to 2.4 s |
| light | comes by itself | every kind has to be arranged by hand |

So: browser graphics for millions of moving leaves, flowing water and long calm shots, **when such a place exists as a program already**. Writing one from nothing is a large project (the gorge is 1 MB of source for a single place). Everything else in Blender. Tools for browser films: skill `browser`.

## Film the gorge

```bash
python kit.py get ravine                                  # 22 MB, MIT; Rust is needed to build it, see: kit.py get cargo
python kit.py run ravine_build page                       # once, 3 minutes
python kit.py run ravine_film skills/nature/examples/ravine_shots/gorge.json OUT.mp4          # also fall.json, under.json; test.json is small
```

Write your own shot by copying one: `way` is a list of [second, x, y, z, yaw, pitch]. Try it small first (`"size": [960, 540], "looks": 2`). It needs 4.5 GB of graphics memory and several GB of main memory: start it alone. No sound comes with it: water, birds and wind from the skill `audio`.

## The gorge in Blender

```bash
python kit.py run ravine_build export                     # once, 1 minute
python kit.py run ravine_build grow RAVINE                # 28 s, writes 1.9 GB; throw it away after the film
python kit.py run ravine_still -- RAVINE OUT.png 960 48   # 1 minute, processor
```

`examples/ravine_still.py` and `ravine_clip.py` show the calls. The functions `leaf`, `bark`, `rock`, `water` and `blow` of `ravine_to_blender` also serve plants of your own.

## What goes wrong

| sign | cause | cure |
|---|---|---|
| only sky, no plants, no error | too little main memory: Blender drops shapes without a word | `FINE`, `OUTSIDE` coarser; look at the first picture |
| leaves white in the sun | hard sun, five to seven stops above the shade; too deep veins | sun behind mist (`rv.light(clouds=.7)`), flat veins |
| a wood like a wall, planted | one density everywhere | a graded edge, clearings and clumps at two sizes |
| the same tree twice side by side | copies at one size and turn | 12 to 24 individuals, turned and scaled, alike ones far apart |
| clean soil, sky between the trunks | nothing dead, no far side | litter, branches, stumps, seedlings; close the far side |
| green like an advertisement | contrast and warm white balance | `greens` (skill `look`) |
| everything wobbles in step | each plant has its own sine | one field of wind for all: `rv.blow`, `breeze.Wind` |
| leaves without motion blur | nodes that read the scene time | shape keys, keyframes or a velocity attribute |
| a hard line at the horizon | a plane as the end of the world | haze in front of the lens: `develop --sight` (skill `look`) |

## Limits

The gorge is one place with one weather. Blender with its plants was only tried on the processor. Woods by NVlabs' kit were read and used in small tests, not in a finished film of ours.

## Pages

[how-plants-grow](references/how-plants-grow.md): rock, plants, where they stand, colours, ten rules, an American forest edge. [ready-code](references/ready-code.md): cards and modules for woods, water, sky, smoke that are worth reading first.

## Sources

"Ravine" by Diffusion Studio Inc. (MIT): name it in the description of every film that shows it or its plants. NVlabs' film kit (Apache 2.0). Outside projects, fire, smoke, trees: [resources/nature.md](../../resources/nature.md).
