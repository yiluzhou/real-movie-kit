---
name: look
description: Turns rendered light into pictures that look recorded, and measures them against real photos. Keeps a film as pure light and develops it later in seconds (exposure, haze, light beams, calm walls, camera look), gives it the colours of a cinema film or another ready look (.cube, LUT), or makes it look like a phone, a doorbell camera, a 1990s tape or a 1920s newsreel. Use when a picture is too green, too pretty, too dark, electronic or "like an advertisement", when walls crawl or blink, when air, fog, colour grading, grain or a film look are wanted, when a flashback shall look old, or when "it looks fake" has to become a number.
---

# Look

Three ideas. **Keep the light, not the picture:** render once, develop as often as you like. **Measure against real photos:** they are darker, paler and more ordinary than one believes. **Ordinary beats pretty:** the greens and the blue sky give a computed garden away before any surface does.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show develop          # the manual of a tool; run NAME ... starts it
```

## Order of work

1. **One test picture** beside 5 to 10 real photos of such a place: `ruler look MINE.png --photos FOLDER`. Correct what it names, light first. Across one shadow edge: `ruler shadow`.
2. **One change at a time**, same camera, same fixed exposure; `row` puts the tries side by side with their numbers. What makes it worse is taken back.
3. Outdoors: `greens PICTURE`. If they are too strong, decide where to correct them (table below).
4. **Render the film as pure light** with `record`, in a script of its own behind the build script. Every 8th picture first.
5. **Develop** one still with and without each extra, look at full size, then the whole film: `develop FOLDER OUT.mp4 --calm 4 --camera`.
6. Special looks (cinema film, small camera, old camera) last, on the whole film or not at all. Show your user a clip with and without, and let them choose.

## Which tool

| you want | use |
|---|---|
| to know what is wrong in numbers; how dark and blue a shadow is | `ruler` |
| to compare several tries in one sheet | `row` |
| to build after a picture: points for every place, the best version kept | `like_picture`; page [after-a-picture.md](../things/references/after-a-picture.md) |
| to keep a film as light, with distance, camera and what the sun sees | `record` (module in Blender) |
| exposure, air, beams, fog, calm walls, slight camera look, film file | `develop` |
| dull greens in a finished picture or film / in the light / in the materials | `greens` / `develop --greens .7` / `ordinary` |
| a pretty scene as an everyday grey day | `ordinary` |
| the colours of cinema film or another ready look (.cube, LUT) | `develop --table LOOK.cube`; `colour_table` says what is in a table; [cinema-film.md](references/cinema-film.md) |
| a phone, action camera, drone, doorbell, dash camera | `small_camera` |
| a home video of the 1990s, a newsreel of the 1920s, and its sound | `old_camera` |
| single glittering grains of dust | `motes` (skill `light`) |
| one spoiled picture made out of its neighbours; how many samples | `mend`, `enough` (skill `check`) |

```python
# film.py, started after the build script: python kit.py run film.py -P build.py
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, record, bpy
scene = bpy.context.scene
record.start(scene, "FOLDER", sun=(26, 250), around=((0, 0, 1.2), 9), moving=["Door"])
record.film(scene, "FOLDER", frames=[f for k in (8, 4, 2, 1) for f in range(1, 241, k)], samples=64, gpu=True)
```

## Recipes that worked

| | `develop` with |
|---|---|
| a room, nothing special | `--calm 4 --camera` |
| a sunbeam one is meant to see (workshop, attic) | `--beam .6 --room x0,y0,z0,x1,y1,z1 --calm 4 --camera` |
| a garden or street in the sun | `--greens .7 --calm 4 --camera` |
| cinema film by day | `--table 250d.cube --coded vlog --greens .9 --calm 4 --camera`; in a room without `--greens` |
| cinema film, a dark room in the evening | the same with `--ev .8` |
| a misty field | `--sight 300 --low 1.5 --clumps .5 --size 4` |

`--camera` = corners a quarter stop darker and very fine grain: hardly seen, missed when it is gone.

## Numbers to hold on to

| | |
|---|---|
| shadow beside its sunlit ground, in reality | .7 to 1.8 stops darker, a little bluer |
| colour strength, middle of a real photo | 15 to 23 % (trees 53 %) |
| greens in real photos | middle .18 to .57, nine tenths below .69; ours without care .60 to .66 and .93 to .95 |
| developed against Blender's own picture | .10 of 255 off on average |
| beam and haze against path-traced fog | 3 % off, without its noise |
| crawling of a wall with `--calm 4` | half; a spot in one single picture 7.6 down to .8 of 255 |
| cost | 4 MB a picture at 1080p, 15 MB in 4K; 1 to 3 s and 5 s to develop |

## What goes wrong

| sign | cause | cure |
|---|---|---|
| lawn like in an advertisement | AgX "Medium High Contrast" and a warm white make greens a third too strong, although the paint is right | keep both, correct only the greens |
| the whole window is a white fog | dust also hangs outside in full sun | `--room`, the inner corners of the room |
| no beam to be seen | the sun stands behind the camera; beams glow towards the light | right as it is, or turn the camera |
| a picture is black, or its lamp dropped out | a render fault | `mend`, or draw this one again |
| two tries look exactly alike | the setting did not arrive (`row` says EQUAL) | change something that must show |
| wall patches boil in the moving film, each still is clean | the noise filter guesses anew in every picture | `--calm 4` is cheaper than twice the samples |
| everything dark, brown, "cinematic" | too little light, grain as a substitute for realism | meter it (`real_light`, skill `light`) |
| a hand-made "35 mm" grade (S-curve, dark corners, coarse grain) | tried whole and piece by piece: a filter every time | a table of a real film (`--table`), where colours change with their brightness |
| scratches on a sharp picture | old film is SOFT first | `old_camera` |

**Haze, grain, glow and film are seasoning.** A viewer who notices the haze has seen an effect.

## Limits

`develop` has no beams from lamps, none in mirrors or behind glass; things named in `moving=` throw no shadow into a beam. Neither film nor camera look saves a plastic surface. The 52 measured photos show one old farm in China: for other places take your own. Measured on few scenes by few eyes; Blender 4.5 LTS, Cycles.

## Pages

- [references/after-the-render.md](references/after-the-render.md): air in rooms and landscapes, calm walls, habits for long renders
- [references/ordinary-not-pretty.md](references/ordinary-not-pretty.md): greens, seven questions for an everyday place, symptom and cure
- [references/real-photo-numbers.md](references/real-photo-numbers.md): what 52 real photos show, place by place
- [references/cinema-film.md](references/cinema-film.md): film colours and other ready looks; [references/old-and-small-cameras.md](references/old-and-small-cameras.md)

## Licence and sources

All code here is MIT. Film stocks are not contained: [spektrafilm](https://github.com/andreavolpato/spektrafilm) by Andrea Volpato (GPL-3.0, a program of its own) writes tables that `develop --table` reads. Do not write names of film makers into a picture or a title.

Photo ruler: "江南老家" by [Gary 曹淦](https://github.com/garycaogan/gary-hometown-3d) (MIT, numbers CC BY 4.0). Ordinary days: [Muse Realism Studio](https://github.com/masonmosen/muse-realism-studio) (MIT). Old cameras: [lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar) by Lemomo (code MIT). Small cameras: [night train](https://github.com/lennystepn-hue/night-train) by Lenny Enderle (MIT). Air as a step after the render: "Backyard POV" by RezAIT00 (idea only).
