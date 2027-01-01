# Is the thing built right? And gates for larger projects

Digested from blender-skills (MIT), img2threejs (Apache 2.0) and sculta (MIT), all three for other programs; what helped became checks of this kit. **(T)** built or tried here, **(S)** only said by them. In the own comparison of blender-skills, six tasks with and without the guides made no clear difference, one ready TOOL was seven times faster. So: a rule that matters becomes a check.

1 Shape - 2 surfaces and light - 3 movement - 4 gates and records - 5 if Blender is updated from 4.5

Finding the cause of a fault: `first-experiment.md` in the skill `start`.

## 1. Shape

- **Glass and liquids** need a closed skin that looks outward; the wall of a hollow inside looks into the hollow: `tells`, line `shell` (T: four of four built-in faults found).
- **Doors, lids, drawers** are tried on their whole way, also just behind the end: `sweep` (T: a door scraped through its own mat from 19 degrees on; shut and open one saw nothing).
- **How many segments does a round edge need?** 3.14 x root of its radius in pixels for half a pixel of error: 100 px 32, 400 px 63, 1600 px 126. For an outline nobody sees, twice as many (table in `first-experiment.md`).
- **Cardboard look:** a part that should have a profile (handle, frame, moulding) but has 10 or fewer different depths looks cut out, however many triangles it has (S).
- Put together like a maker does: a knob sits on a collar with a visible gap; an opening has a rim and a floor of its own; two materials meet at a real edge that catches light. A dark spot is not a hole.
- **Almost touching** is a fault of its own: a gap below 2 % of the smaller part = a handle that misses its mug (S).
- A small unavoidable error always falls on the same harmless side: a rim that always stands a hair proud is fine, one that is sometimes in, sometimes out flickers.
- Left and right hands, wings, shoes are a mirror image, never a half turn.
- Looking through holes at an angle: free width = 2 x radius - thickness x tan(angle). A 3 mm plate with 3 mm holes looks closed from 45 degrees on, and that is right.

## 2. Surfaces and light

- **Two surfaces meet by height, not by a soft mask:** `t = clamp((hB - hA + (2*mask - 1)) * contrast + .5)`, hA and hB = how high each surface is. Then sand, dirt, moss, snow fill the cracks first (S).
- **How fine may grain be?** 100 mm on 500 pixels: a grain of .4 mm is 2 pixels. Finer turns to noise or is wiped away by the noise filter.
- Is the photo of a surface healthy? A non-metal has a middle brightness of 50 to 200 of 255 and no pure black or white; a gloss picture that hardly varies (spread below .02) is dead (S).
- Your own snapshot as a surface: divide by its strongly blurred brightness first (radius = short side / 20, strength .6), or the lamp of the photo stays in it.
- Coloured shiny metal (anodised, candy paint) turns grey blue as pure metal: metal .35 and a clear coat of .6 (S). Painted metal is not metal; only the chips are.
- **Metal and glass are lit by what they mirror:** a wide white panel and a black card; slide the panel until a bright band follows the edge. A shiny part that is a black hole needs something bright to mirror, not more contrast.
- Judge a surface under three lights: soft, hard and low from the side, and the film's own.
- Compare with a photo INSIDE the outline, and only the part of a thing that is really visible. Outline scores gave a figure without a face the same marks as the finished one (S).

## 3. Movement

- Stiff things at a joint (watch, cuff, collar ring) bend like rubber when they follow two bones: tie all their points to the ONE bone nearest to their middle.
- A movement that exists is not one that plays: evaluate the pose at some moments and compare with what the keys ask for.
- Loops: compare two pictures on EACH side of the seam; equal first and last pictures do not show a kink in the speed.
- Something heavy lands: the pose stops for a moment, sparks, dust and sound start exactly there; then small chips, stones, rolling dust, settling grit. Too weak? Take layers away before making it louder.

## 4. Gates and records for a larger project

From the quality gates of 3DWorldBuilding.skill by Newzil (MIT; adapted from 数字生命卡兹克's public Blender worldbuilding workflow article with the original author's permission), shortened. **Compare every major version with the last accepted one, from the same fixed cameras,** never judge it alone.

| gate | look at |
|---|---|
| health of the scene | triangles and how much they grew, shared meshes, largest picture, missing pictures, live simulations, file size, memory, seconds a picture (`scene_check` gives most of it) |
| the picture | proportions, scale of surfaces, contact shadows, reflections, air in the distance, no flicker; the space beside the picture is right too |
| large worlds | parts that can be loaded alone, seams between them, memory in the densest shot |
| things used again | linked, not copied; paths relative; no front without a back unless agreed |
| evidence | for real or past places: each part marked as verified, concluded or invented, with its source |

A record of one version, one short block in the PLAN.md of the film:

    v0.2 (compared with v0.1)
    numbers   412,000 triangles (+18,000), largest picture 4096, nothing missing
    picture   1920 x 1080, 64 samples, 14.2 s, memory 6.8 GB
    look at   renders/v0.2/hero.png, renders/v0.2/overview.png
    open      plants in the courtyard still placeholders
    decided   the user said yes to lights

## 5. If Blender is updated from 4.5 (S)

These names changed and break scripts: `BLENDER_EEVEE_NEXT` becomes `BLENDER_EEVEE`; `action.fcurves` is gone; `scene.node_tree` becomes `scene.compositing_node_group`; `image_settings.media_type` has to be set before `file_format`; passes are called `Depth`, not `Z`; from 5.3 the disc of the sky also gives light (two suns with a sun lamp). Leave out 5.3.0: it reads colour pictures wrongly in Geometry Nodes. Run `kit.py test` before trusting any tool there.
