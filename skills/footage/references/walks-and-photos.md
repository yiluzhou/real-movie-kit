# A walk, or a handful of photos, becomes cameras and a place

`scan` (COLMAP 4.2.1 behind four commands) finds where the camera stood in every picture, and the shape of the place. It is the tool for everything in which somebody WALKS: through a room, round a table, a house, a garden; and for single photos from different places. A calm shot from nearly one place: `follow` and `solve`, [lay-in.md](lay-in.md). One single photo: [one-photo.md](one-photo.md).

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" get colmap               # shows size and licence; with --yes after your user's yes
K="python $KIT/kit.py run"
$K scan cams CLIP.mp4 walk --most 160 [--lens 26]          # 1 to 3 minutes. A folder with photos works too (--ordered when they were taken walking)
$K scan look walk                                          # walk/look.jpg: the way of the camera from above and from the side. LOOK AT IT
$K place set walk/camera.json walk/place.json --t 5 ...    # up, ground, metres: as in lay-in.md, step 3
$K scan dense walk --mesh                                  # the surface as coloured points and as a closed skin (NVIDIA card)
$K scan like walk walk/place.json                          # points and mesh in metres, z up
```

`walk/camera.json` has the same form as that of `solve`: `place`, `over` and `footage` go on from it. In Blender: `import moviekit, scan; scan.points("walk/place_dense.ply", size=.004)`.

**Without a graphics card:** `python kit.py run scan --cpu cams ...` does everything but `dense`.

## Never trust its own marks

In a lounge with equal chairs, tables and stools, when every picture was compared with every other, COLMAP took pictures of different corners for the same corner, put the second half metres away, and still said: 96 of 96 placed, error .59 pixels. So `scan` looks at the WAY: a step more than four times as long as the steps around it is a jump. Then it says THE WAY JUMPS and tries again with neighbouring pictures only. Single photos have no order: there two different methods must agree.
If nothing helps it says `WRONG, do not use` and ends with 2, so that no chain of commands goes on. (Once eight minutes were spent learning a place from wrong cameras.)

## Exams with known truth

| | pictures | lens (true) | way of the camera | direction |
|---|---|---|---|---|
| made-up film, trembling hand, a car drives through | 80, way 1.7 m | 26.01 (26.00) mm | .2 mm off in the middle, .6 at worst | .008 degrees |
| a walk through a furnished lounge, rendered with a known camera | 96, way 16.7 m | 26.00 (26.00) | 1.3 mm in the middle, 3.1 at worst | .010 degrees |
| calm kitchen clip: one slow step, turns only 4 degrees | 80 of 240, way .4 m | 29.68 (30.00); `solve`: 30.5 | not compared | |
| the lounge again, **every picture against every other** | 96 | 26.01 (26.00) | **1.7 m off, 5.9 m at worst** | 31 degrees |
| a nearly empty room, plain walls, photos 20 cm apart, 800 pixels wide | 64, **34 placed** | 24.16 (24.00) | 17 mm in the middle, 43 at worst | .29 degrees |

All of them are computed films; a real walk with a phone is still missing.

## How good is the rebuilt place?

The lounge, `dense --mesh` with the quick setting (800 pixels), against Blender's true distances:

| | | off by (middle) | within 2 cm | 9 of 10 within |
|---|---|---|---|---|
| points, `fused.ply` | 547,919 | **5 mm** | 75 % | 7.5 cm |
| closed skin, `mesh.ply` | 819,391 corners | 16 mm | 54 % | 35 cm |

- **Good for** measuring, for placing things and people, for building the place again in true size, as a rough shape that catches shadows.
- **Not good as a picture:** gaps wherever something is dark, plain, shiny or far (floor, black shelves, ceiling). To look at it from elsewhere: [places-from-photos.md](places-from-photos.md).
- The closed skin fills gaps with invented surface: trust the points, use the mesh only where the points are dense.
- **Time:** 96 pictures in 15 minutes beside two other renders (4 to 5 s a picture and pass, two passes). `--fine` is about eight times slower, not measured to the end.

## Metres

One unit of COLMAP is not a metre: `place set` with one known length, then `scan like`. It compares where the cameras LOOK, not only where they stand: with the places alone a short straight walk came out turned by .4 degrees and its floor 18 mm too high; now 1 to 2 mm.

## What goes wrong

| sign | cause | cure |
|---|---|---|
| only a part of the pictures found its place | plain walls, blur, pictures too far apart | three pictures a second (`--most` higher), full size (`--width 1600`), `--lens MM` if it is known, things with patterns in the room |
| THE WAY JUMPS | a cut or a skipped step in the walk; rooms that look alike | film without a cut; `--from`, `--to` for the good piece; `--near` |
| `the film fell into N pieces` | nothing in common between two parts | one more look from one part into the other |
| THE TWO METHODS DISAGREE | single photos of things that look alike | leave out the photos it names; take more from between |
| the photos have different sizes | two phones, or one held upright and sideways | one phone, one way of holding it |
| everything right, but ten times too large | metres not set | `place set --known`, then `scan like` |

Nothing to hold on to: plain walls, mirrors, glass, water, leaves in the wind, people who move. For plain walls see the next section.

## When `scan` finds nothing: cameras guessed by a network

Neural networks guess all cameras of a place at once, also where walls are plain and pictures few. They are quick and never exact: from some tenths of a degree to some degrees, a centimetre or more, often another lens for every picture. `cameras_in` takes their result over and puts it right with the marks that there are.

```bash
$K cameras_in RESULT walk --pictures PHOTOS --refine       # RESULT: a folder of WorldMirror 3 or Delta3R, or any COLMAP model
$K scan look walk                                          # then on as above: place set, splats train, footage
```

| made wrong on purpose | before | after `--refine` |
|---|---|---|
| a film of 1.7 m way, 27 pictures, enough to hold on to | 1.6 degrees, 37 mm, lens 27.6 | **.02 degrees, .8 mm, lens 25.99** (true 26) |
| a small room with plain walls, 112 photos only 480 pixels wide; `scan` alone placed 7 of them | 1.5 degrees, 9 cm | .6 to 1 degree, 6 to 7 cm |

**A real network, measured** on 2027-01-01 with WorldMirror 3 on the same two places, whose cameras are known (RTX 3090, 9 to 14 GB of it, 9.6 GB of memory):

| photos | time | WorldMirror alone | after `--refine` |
|---|---|---|---|
| room with plain walls, 8 photos, 480 wide | 1.5 minutes | **.31 degrees, 1.9 cm**, lens 24.1 (true 24) | left alone: too few marks |
| the same, 24 photos | 1.5 minutes | .26 degrees, 1.3 cm | left alone |
| the same, 112 photos | 2 minutes | .21 degrees, 1.3 cm | .22 degrees, 1.1 cm: nothing gained |
| the film, 27 pictures, 1120 wide, full of marks | 2 minutes | .05 degrees, 7 mm | **.03 degrees, 3 mm** |

(In the middle; the worst photo was 2 to 4 times as far off. A way of 5 m in the room, of 1.6 m in the film. Most of the time is loading.) So: where photos are large and full of things, `--refine`; in a bare room the network's answer is the better one. With fewer than 40 marks a photo, putting right made every start worse, good or bad, so the tool then leaves the cameras as they are and says so.

**And the place learned from it** (`splats train`, the same 3,500 steps, 320 pixels wide): with WorldMirror's cameras and its dense points the bare room came out far better than with the true cameras and the 2,000 points that COLMAP would give: **30.1 dB against 23.5** on photos kept aside, 22.0 against 18.0 from places beside the walk, in 4 minutes. Walls, shelf and lamp are there instead of fog. With only 2,000 of its points: 26.5 and 18.9. What hardly any photo shows (here the ceiling) stays black.

Two made-up places are not the world: look with `scan look`. Its size is not in metres (here 3.4 to 5.3 times too small): `place set`.

COLMAP's own adjuster pulled the room 5 degrees away from the truth, even when it began with the true cameras: with few marks the wrong ones win. `adjust` takes their weight away and holds every camera near the place it came with. In the second case, 1.5 degrees off at the start, the result is good enough for laying out a room, not for sharp splats.

**Which network?** Most can write a COLMAP model. Look at the licence of the trained file, not only of the code ([resources/footage.md](../../../resources/footage.md)):

- [LingBot-Map](https://github.com/Robbyant/lingbot-map): code and trained files Apache 2.0, for long walks. [Depth Anything 3](https://github.com/ByteDance-Seed/Depth-Anything-3): writes COLMAP; some trained files non-commercial.
- [WorldMirror 3](https://github.com/Wang-pengfei/WorldMirror-3): photos in any order, very good numbers of its makers (1,000 pictures in 4 minutes, 360 degree places). Linux and an NVIDIA card. Its code is Apache 2.0, but **its trained file names no licence** (looked up on 2027-01-01): ask the makers before a film made with it goes online.
- Delta3R, the sister for video in order: its trained file is under a Tencent licence that **does not allow even its results in the EU, the United Kingdom and South Korea**. A film on the internet is seen there: not for films that are published.

Only WorldMirror 3 was run by us, in Ubuntu under Windows (WSL 2): `python -m worldmirror3.pipeline --input PHOTOS --output RESULT --export-format frames ply npz`. It gives the photos numbers in the order of their names; `cameras_in --pictures` finds them again and compares each with the small copy. Of the others the formats are read after their makers' description.

**WSL and memory:** Ubuntu keeps every file it has read in memory and takes it from Windows (29 GB after one download). Windows also sets aside memory for what lies on the card. Beside other work, start such a program with a limit: `systemd-run --user --scope -p MemoryMax=14G -p MemorySwapMax=0 COMMAND`.
