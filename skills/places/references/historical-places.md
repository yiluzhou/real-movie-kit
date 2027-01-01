# How it was: rebuilding a place of the past honestly

> Adapted from 数字生命卡兹克's public Blender worldbuilding workflow article with the original author's permission. Organized, engineered, and maintained as `3DWorldBuilding.skill` by Newzil.

That skill (MIT, Copyright (c) 2026 Newzil, https://github.com/Newzil-git/3DWorldBuilding.skill) is digested here in our own words; the article describes a reconstruction of the Old Summer Palace. Read and used for planning, not tested on a film of ours.

**The point:** a picture that looks filmed makes viewers believe every detail of it. A good render never turns a guess into a fact. So every part of the place carries a mark that says how sure it is.

## Three degrees of sureness

| mark | means | write down |
|---|---|---|
| **known** | measured drawings, surviving walls, excavations, photographs of the time, accounts of the builders | the source itself, and what exactly it shows |
| **concluded** | from building rules of the time, the mirrored wing that still stands, a sister building | the indirect evidence AND the step from it to the detail |
| **imagined** | filled in because the camera needs it: plants, wear, furniture, the far background | that it is imagined; never call it researched |

Mark districts, buildings and every thing in the foreground. Put the mark on the objects in Blender too (a custom property `sure = known / concluded / imagined`), then a picture in three colours shows at once what the shot rests on.

## List of sources

One line each: title, author or archive, address, date read, what it proves (plan, height, colour, date), which objects follow from it, its degree. **Two good sources disagree** on a plan, a roof, a colour or a year: write both down and let the user choose. Never decide silently.

## Order of work

1. **Say which year and season.** Places change; a drawing of 1750 and a photo of 1860 may not show the same building.
2. **Collect first, build later:** plans, maps, paintings, excavation reports, photographs of ruins. Ruins give the sizes, paintings the colours (careful: painters beautify), building manuals the rules.
3. **Divide the place** into districts and list the things that repeat (column, tile, railing, tree): build each once, place it often.
4. **One small sample piece** completely finished, seen from several sides, with its evidence and its open questions. Show it. Only after a yes the rest.
5. **Independent of one camera:** no fronts without backs, unless one shot is all that will ever be needed.
6. **Three steps of drawing:** grey for size and camera; quick engine for material and mood; full light for what is certain. Compare every new version with the last accepted one from the same fixed cameras, and write down triangles, memory and time a picture beside it.
7. **Stop and ask** before the size grows, before the direction changes, before a render of many hours or anything that costs money.

## Before the long render: freeze

Blender version; view transform; samples and noise limit; seeds; every simulation as stored data; every picture file present. Try one simple, one medium and the heaviest picture, then ten in a row.

## Telling the viewers

One sentence in the film or its description is enough: what is known, what is concluded, what is imagined. In the picture itself a slow change from today's ruin to the rebuilt hall says it better than words. Invented people do not speak invented quotations.

## Numbers that helped

Previews of a scene with 60 trees at 960 x 540 on a busy RTX 3090: Workbench .5 s a picture, EEVEE .9 s, Cycles with 12 samples 5.5 s. EEVEE came close to Cycles in light and colour; its first picture takes 16 to 48 s. Workbench ignores cut-out leaves: trees become stacks of cards.

`polygons` of an object counts without modifiers and copies. The true load:

```python
dg = bpy.context.evaluated_depsgraph_get(); print(sum(len(i.object.data.polygons) for i in dg.object_instances if i.object.type == "MESH"))
```
