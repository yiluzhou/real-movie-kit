# After the render: the film as pure light

`record` keeps every picture as light, with distance, camera and what the sun sees. `develop` makes the finished picture of it on the processor, again and again. "Measured" = compared with Blender itself in `test_develop`.

## Air and light beams

A room without air is one of the quiet signs of a 3D picture: nothing glows where the sun comes in, far things are as black as near ones. Blender's own fog costs many samples and stays noisy; here each piece of air is asked once whether the sun reaches it. `record.start` measures strength and colour of sun and soft light, so the glow is right.

**In a room say how bright the beam shall be**, not how thick the air is: `--beam 1` = the sunlit air is at its brightest as bright as middle grey. And give `--room`, the inner corners, otherwise the dust hangs outside as well.

![Left no air, right --beam 1.2 with --room: the beam stands in the room, the garden stays crisp](beam.jpg)

Own render; chair, clock and books: Poly Haven (CC0), photographed surfaces: Poly Haven and ambientCG (CC0).

| place | setting | with |
|---|---|---|
| clean room as a phone films it | leave it out: 3 m of real air show nothing | |
| living room, soft morning | `--beam .2` to `.4 --room ...` | film crews blow a little haze into the room for this |
| workshop, attic, barn, stage | `--beam .6` to `1.2 --room ...` | camera towards the light |
| misty morning, garden or field | `--sight 150` to `600` | `--low 1.5 --clumps .5 --size 4` |
| street of 200 m, hazy summer day | `--sight 8000` to `20000` | |
| mountains, a town from the air | `--sight 40000` to `80000`; very clear 150000 | far shade turns blue, without it a mountain looks like a model on a table |

- Why not metres in a room: the same air is 10 to 50 times brighter when the camera looks towards the sun. A kitchen with sun from the side needs `--sight 60` to be felt, a workshop with the window ahead burns out at 200.
- Start with too little. Compare with `--side`.
- From 5,000 m on the open sky stays as it is; below, mist covers it too.
- A beam is a smooth slab; fine bars are not drawn. Single grains (`motes`, skill `light`) show only in dark rooms (EV 7 to 9) with the camera towards the beam.

## Walls that crawl

The noise filter guesses the soft light anew in every picture: patches of 50 to 100 pixels, half a step of 255. No still shows it, in the film the wall boils. `--calm 4` averages only this soft part over four pictures before and after, fetched at the same place in the room, only where they agree. Fine detail and moving things stay. It also removes a spot of light that is there in one single picture (a glint on a lampshade). Whether the samples suffice: `enough` (skill `check`), soft part below .5 of 255.

## One bad picture

`mend make FOLDER 120` (skill `check`) makes it out of its neighbours: about 1 of 255 off, better than repeating one. Not for more than three in a row, spinning things, water, sparks.

## Habits for long renders

- Every 8th picture, then the ones between: watchable after an eighth of the time, faults show in the first hour. Open the first finished picture at full size: missing photos paint pink or flat without a word in the log.
- More pixels beat more samples at the same cost: the noise filter gets more to hold on to.
- **The slowest shot decides the night, not the average:** one full-size picture of EVERY shot, its seconds times its length.
- A sky made of nodes is worked out again for every ray that bounces. Draw it once as a round picture, let only the camera see the real one (Light Path, Is Camera Ray): 12.2 to 7.0 s in one test.
- Walls in dark rooms that flicker: switch adaptive sampling off for these shots.
- Small glowing surfaces that light nothing: `material.cycles.emission_sampling = 'NONE'` (read, not tested).
- Steam: fine noise, thin parts eaten away by a second noise that drifts along, 12 volume bounces; with 2 its shaded side turns black.
- A fan or wheel turns at most 36 % of the way to its next blade from picture to picture, otherwise it seems to stand or run backwards.
- Feed every check something broken once and see that it complains.
