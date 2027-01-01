# A place out of photos in which our camera can move

`scan` finds the cameras, `splats` learns the place: hundreds of thousands of soft coloured spots ("Gaussian splats") that look like the photos, also from places between them. Learning and drawing run on the processor; an NVIDIA card is an option.

Two uses: **a filmed place as the set** for our camera, our people and things; and **a finished clip with a slightly different camera move**, without the scene it came from.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; K="python $KIT/kit.py run"; python "$KIT/kit.py" get colmap env-torch       # sizes and licences; --yes after your user's yes
$K scan cams CLIP.mp4 walk                                       # or a folder of photos (--ordered when taken while walking)
$K scan look walk                                                # the way of the camera: look at it, wrong cameras spoil everything
$K splats train walk place.ply --minutes 20                      # processor, 1.5 GB of memory. place_exam.jpg: above photos it never saw, below its own
$K place set walk/camera.json walk/place.json --t 5 ...          # up, ground, metres: lay-in.md, step 3
$K splats metres place.ply walk walk/place.json place_m.ply
$K splats shoot place_m.ply CAMERA.json pictures --width 3840 --exr
```

`CAMERA.json` is the camera of your Blender scene: `import moviekit, splats; splats.camera(scene, "/full/path/CAMERA.json")`. What comes out is like a clip with a known camera: our things, people, animals go on top with `footage` and `over` ([lay-in.md](lay-in.md)). Their shadow falls on the mesh of `scan dense`, used as shadow catcher; `Z` in the EXR says what stands in front.

To show a place to somebody: `$K splats page place_m.ply OUT.html --at 0,0,1.6 --to 0,3,1.5`, one file without internet, on a PC or a phone.

## What came out (processor only)

| exam | result |
|---|---|
| a calm kitchen clip, from end to end: `scan cams`, `train`, another camera move | camera found out of the clip alone (80 of 80 pictures; lens 29.3 mm, true 30.0). 18 minutes at 640 x 360, 2,563 steps, 94,000 spots: photos it never saw are met with **34.1 dB**, likeness .969. A move that nobody filmed, from 7 cm left to 4 cm right of the way and 15 cm nearer than the clip ever came: believable, softer than the clip. 10 cm to the side a chair frays, 15 cm: shreds |
| an empty house, 117 drawn photos 800 pixels wide, cameras known | 15 minutes at 480 x 270, 3,541 steps, 107,000 spots: **27.8 dB**, likeness .901: every thing in its place, clearly softer |
| the same house from places beside the walk | up to .75 m beside it 24.7 dB on average, .8 to 1 m 21 dB, beyond 1.2 m 13 dB: fog |
| pictures for the film | 1280 x 720 in 1.2 to 2.7 s, 4K in 12 s a picture (94,000 spots, 8 threads of a busy PC); no flicker: the brightness changes by .2 of 255 at most from picture to picture |
| the page to walk through | 79,000 spots: one file of 2.3 MB, 60 pictures a second |

(dB: how close the pictures are; above 29 very good, above 25.5 good, above 22 usable near the way, below that weak. 1 likeness = the same.)

## Rules

- **The distance from the filmed way decides everything.** After a walk through a whole room about half a metre is usable. After a clip with one single step of 40 cm only 5 to 7 cm to the side. Keep the new picture inside the filmed one: what no photo shows does not stay empty, it fills with shreds.
- **Always softer than the photos.** More steps make it sharper; the processor makes 2 to 4 a second.
- **The light is baked in.** No lamp of ours changes it, and it takes no shadow by itself. Light our things like the place, never the other way round.
- **Photos close together.** The exam house with every second photo only, 38 cm apart instead of 19: 16.1 dB instead of 20.0 after the same 1,500 steps, nothing but fog. It had learned its own photos by heart and not the place.
- Nothing moves in it. People, leaves, water and cars in the photos become ghosts. Mirrors and glass become holes with something behind.
- A camera finder that fails must stop the work: the trainer refuses cameras that `scan` calls wrong.
- Nearly empty rooms defeat the camera finder, not this tool ([walks-and-photos.md](walks-and-photos.md)).
- The phone changed its exposure while walking: `train --light` evens it out.

## A place that nobody filmed

Programs invent a whole place of splats out of words, a few photos or a panorama. For a film that is a backdrop with real depth: a street at dusk behind a window, a valley behind a terrace. `splats world` brings it into our world: upright, in metres, the floor at 0, a camera at the start.

```bash
$K splats world world.ply place.ply                         # finds the floor; or --floor 1.5, --size .9, --turn 90
$K splats shoot place.ply place_start.json look --width 1280     # what one sees from the start
$K splats shoot place.ply CAMERA.json pictures --width 3840 --exr
```

[Mundus Dev](https://github.com/speridlabs/mundus-dev) by Speridlabs does it on one's own computer (`fast` run by us on 2027-01-01 with a panorama of our own): Linux, an NVIDIA card with 24 GB; `fast` takes a minute and 20 GB of download, `dev` 11 to 15 minutes and 64 GB, and also makes what is hidden from the start. Ask it for `--format ply`. Its rules, in short: pictures and films made with it may be used, also commercially below 5 million dollars of yearly income; the program itself must not be passed on commercially or offered as a service; say that it is made by AI where the law wants it. Its first step, the panorama model iris-360, is only for non-commercial use outside of production: with a panorama of your own (`--panorama`, 2:1, at least 2048 wide) that step is not needed.

**Measured with `fast`** on a room whose true shape we know: a panorama of 4096 x 2048 drawn in Blender went in, six views were compared with the truth. 2 minutes, 13 GB of the card, 3 GB of memory.

| camera | same place | .3 m beside | .6 m | 1 m | .5 m ahead |
|---|---|---|---|---|---|
| against the true view | 25.2 dB | 22.8 | 20.5 | 18.9 | 23.3 |

- **The shape is right:** walls, table and lamp stand where they belong even 1 m beside the start. Its metre was 15 % too short: set `--size` with something whose size you know.
- **The picture is soft, also at the start:** some 580 spots on 90 degrees, made wide at every edge, so bright things get a halo and thin ones (a cable) dissolve. That is not enough for a sharp 4K background. Use it for what lies behind a pane, far away or in motion; for a camera that only turns, the panorama itself is sharper. Its own renderer gives the same picture as `splats shoot` (44 to 49 dB apart), so it is the world, not the drawing.
- **Out of words** it needs more: the panorama step took 18 GB of the card and more than 12 GB of memory. On a PC with 64 GB and other programs open we had to stop it, so its pictures are not judged here.
- **Stay near the start:** .5 to 1.5 m, say its makers; with `fast` .3 m. Farther away gaps and stretched surfaces appear.
- **Keep it behind something real:** own floor, own window, own things in front, lit like the place. The invented part far away and a little out of reach is believed; close up it is a painting.
- It is invented: no measures of a real place, no real address, and nothing in it moves. Water, smoke, leaves and people have to be added.
- Scripts, signs and faces in it are nonsense. Look for them in a large picture before the long render.
- A grey preview of our own set can steer it: render a panorama of the grey model and let an image model paint it (idea of its makers; skill `ai-video`).

## The exam to repeat after every change

`data/exam_workshop` holds 112 drawn photos (480 pixels wide) of the workshop of this kit with their true cameras, and twelve control views from places where the phone never was (2.3 MB). `splat_exam_make` drew them and can make others.

```bash
$K splats train "$KIT/skills/footage/data/exam_workshop" room.ply --width 320 --most 60000 --steps 3500 --minutes 9
$K splat_exam room.ply views.jpg
```

**To beat: 23.5 dB on the photos kept aside, 18.0 dB on the control views** (8 minutes, 3,500 steps, 5 threads). It is a ruler for changes of the program, not an example of quality: one recognises bench, box and window, the walls are still clouds and the lamp is missing. A dense start helps more than true cameras: with cameras and points of WorldMirror 3 the same exam gives 30.1 and 22.0 dB ([walks-and-photos.md](walks-and-photos.md)). With `--steps 3500 --minutes 60` the result no longer depends on the speed of the computer.

`python kit.py test test_splats` checks the calculation itself: pictures against the definition, gradients against trying it out.


## Not tried

Photos of a real phone; the graphics card with the present version of the trainer (earlier, beside two other programs, it made 3 to 7 steps a second). Other ways, read only: Brush (one program for any graphics card, several times faster), three.js and Spark show the PLY files in the browser, SplatTransform cleans them; [resources/footage.md](../../../resources/footage.md).
