# From a clip to a film with 3D things in it

For a calm shot of some seconds from nearly one place, filmed by phone, drone or camera. (Somebody walks: find the camera with `scan`, [walks-and-photos.md](walks-and-photos.md), then go on here with step 3.)

![Left: a model of a molecule laid into a finished clip with nothing but the clip. Right: the same model inside the 3D kitchen from which the clip was made](laid_in_and_truth.jpg)

Left the model was laid in knowing only the clip, right it stands in the scene itself: hardly to be told apart. From the clip alone: lens 30.5 mm (true 30.0), path of the camera .6 mm off on a way of 38 cm, table 1 mm off in height. *(Things in the picture: NVIDIA SimReady Assets, CC BY 4.0, changed; Poly Haven, CC0; the rest our own.)*

## The steps

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; K="python $KIT/kit.py run"; D=/full/path/of/the/film/match; mkdir -p "$D"     # Blender wants full paths

$K phone CLIP.mov                                                     # 0  what is in it? HDR or an uneven rate: phone CLIP.mov CLIP.mp4
$K follow CLIP.mp4 $D/spots.npz --from 2 --to 9 --look $D/spots.jpg   # 1  some hundred spots. Look: green tails follow the camera
$K rolling_shutter $D/spots.npz $D/upright.npz                        # 1b only phone clips that turn or shake; then go on with upright.npz
$K solve -- $D/spots.npz $D/camera.json                               # 2  lens, bending, the camera in every picture

$K place edges $D/camera.json $D/edges.png --t 5                      # 3  long straight edges with numbers: choose upright ones
$K place lens  $D/camera.json --t 5 --vertical .. --vertical .. --along .. --along ..        #    only when solve says LENS NOT FIRM
$K place show  $D/camera.json $D/ruled.png --t 5 --points             #    the picture with a ruler: read pixels
$K place set   $D/camera.json $D/place.json --t 5 --vertical .. --vertical .. --vertical .. --ground x0,y0,x1,y1 --tall foot_u,foot_v,top_u,top_v,2.03
$K place boxes $D/place.json $D/check.jpg --box x0,y0,z0,x1,y1,z1     #    do wire boxes stick to the real things, at the start, in the middle, at the end?
$K place map   $D/place.json $D/plan.png --t 5 --area x0,x1,y0,y1     #    the ground as a plan: check the sizes, choose the free spot
$K place sun   $D/place.json --t 5 --shadow foot_u,foot_v,tip_u,tip_v,top_u,top_v

$K over env $D/place.json $D/env.exr --far 2                          # 4  the place as a panorama: soft light and reflections
# 5, 7: the Blender script below                                        5  the stage, two small light-meter pictures      7  the 3D things
$K over learn $D/place.json $D/cg $D/light.json --frame 169 --lit u,v,w,h --shade u,v,w,h --z .78          # 6  the film says how strong and which colour the light is
$K over lay $D/place.json $D/cg OUT.mp4 --still 169 $D/still.png      # 8  one still first, looked at in full size; then without --still the film
```

`python kit.py show follow` (place, over ...) prints every option. Steps 3 without reading pixels: `photo3d place` ([one-photo.md](one-photo.md), NVIDIA card).

Do not go on before the boxes stick. Everything later inherits that error.

```python
# stage.py      B="$(python $KIT/kit.py where blender)"; "$B" -b --factory-startup -P stage.py -- grey      (then: try, film)
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, footage, bpy          # KIT = folder of this kit
what, D = sys.argv[-1], "/full/path/of/the/film/match"
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
shot = footage.stage(bpy.context.scene, D + "/place.json")                            # camera, lens, bending, a key in every picture
shot.floor("Table", (-.6, 1.7, .55, 2.6), z=.78, grey=(.23, .08, .03))                # real surfaces catch the shadow; grey = how light they really are
shot.wall("Wall", (-.86, 2.86), (.72, 2.43), 0, 2.4, grey=.6)                         # `place wall` prints this line
shot.block("Chair", (.2, .8, 0), (.6, 1.2, .95))                                      # a real thing in front that hides ours
shot.light(D + "/env.exr", elevation=24, azimuth=263)                                 # numbers of `place sun`
if what == "grey":
    shot.grey(D + "/cg", frame=169)                                                   # the light meter, then step 6
else:
    shot.use(D + "/light.json")
    shot.sunlit([[(905, 722), (1290, 700), (1130, 752)]], frame=169, z=.78, far=1.7)  # rooms, trees: the sun comes only through these patches
    thing = build_my_thing()
    thing.location = (-.05, 2.0, .78)
    shot.render(D + "/cg", frames=[169] if what == "try" else range(1, 241), samples=64, box=(700, 480, 1260, 900), minutes=8)
```

`box` draws only the piece of the picture that is touched: many times faster. Long films: `minutes` makes it stop in order, the next start goes on. After every change a new folder; it refuses to mix.

## What decides whether it looks real

1. **It stands on something.** Three points touch; `z` is the measured height. Sink the thing by half a millimetre, never let it hover.
2. **Light from the film, not from taste.** `learn` wants two patches of ONE matt material, one in the sun, one in the shade. A painted wall is best; polished wood misleads, it mirrors. In the kitchen it found by itself that a cloud leaves the sun (sun x 1.9 during the clip).
3. **The sun ends where it ends.** Without `sunlit` a thing in a room is lit everywhere; this was the only visible difference to the truth. Outlines may be rough; `far` = distance to the window frame or the leaves.
4. **No second shadow in a shadow.** A new shadow on ground that already lies in the shade gives it away at once: turn or move the thing until its shadow falls into the light. Cars, trees and people keep throwing theirs into it: `lay --twice LIGHT.json`.
5. **Reflections.** Metal and glass show `env.exr`; what the clip never saw is only a soft colour.
6. **Grain and sharpness** come from the film, measured. A phone sharpens hard: compare an edge at full size; `--soft .6` if ours is crisper, `--grain .2` if it looks speckled like a sponge (a city full of windows hides the true grain).
7. **Haze.** In every drone shot and wide valley the thing needs its share: `--haze .12 --haze_at u,v,w,h` (a far, hazy place of the film).
8. **Grey thing looks tan?** The clip saw little of the sky or the room: `learn --neutral` with patches on asphalt, concrete, white or grey paint.

Check at the end: the whole clip at normal speed, then the contact points at double size, first, middle and last picture; `viewings` (skill `check`) for the subject alone.

## When the solver says something

| it says | do |
|---|---|
| LENS NOT FIRM | normal for short calm shots (27 to 34 mm fitted, the true 30 among them). Heights and sizes are as uncertain. Take the lens from the phone's data (main camera about 24 to 26 mm, 2x 48 to 52), or from right angles: `place lens` (needs a view into a corner, not straight onto a wall); then `solve ... --lens 26 --hold` |
| LITTLE PARALLAX | the camera hardly travelled: another piece of the clip, or `--tripod` (directions only: good for things far away) |
| sizes do not agree | it names the one that is off. **Lengths of cars seen from above are a trap:** the roof makes them look longer, and everything comes out 10 to 15 % too small (measured). Better: a door, a person, the bars of a crosswalk, a lane; three of them |
| WEAK SOLVE | a sharper or shorter piece; `--hide x,y,w,h` over captions, screens, people who fill the picture; `--lens` |
| HARD CUT | one shot, one solve: `--from`, `--to` |
| TOO FEW SPOTS | plain walls, blur, night: marks by hand, [marks-and-scans.md](marks-and-scans.md) |

- Read edges as **long** lines, far apart. An edge that is not upright in reality (a leaning crane leg) spoils "up": the tool names the worst one, leave it out.
- Sizes: three, the middle one wins. The height of a roof or a shelf is never taken from one picture: same corner, two moments (`place pick`).
- Do not make the clip smaller before solving: the tolerance is counted in pixels and becomes looser. Somebody zoomed in the middle of the clip: one solve before, one after (both read in DMap's documents).
- With traffic: look at several moments (`place map`), choose place AND seconds in which nobody drives through.

## Its sound, a second camera, a second microphone

`cutting` (skill `edit`) lays two recordings of one moment together by their sound, gives one camera the colours of the other, takes out hum and hiss. Let them clap once if the microphone stands far away.
**Stabilise only after the camera is solved**, otherwise its path is false.

## How good is it?

![Four steps on the exam film: followed spots, edges found by themselves, a wire box on the table, a laid-in cube](steps.jpg)

The exam (`python kit.py test test_footage`) films a made-up room with a bent phone lens, a shaking hand, noise and a car that drives by itself, and compares every number with the truth: lens 26.02 mm (26.00), corner of a table within 4 mm, sun within 1 degree, a rendered cube within 1.4 pixels of its true spot (picture 1120 wide).

A helper who had never seen these tools needed 16 minutes from an unknown clip to the finished film: a balloon of 6 m on a rope in a flight over a city crossing (the practice clip of Cinematic City Blender, a render). Angles right to .1 degrees, lens to 2 %, sizes 13 % too small, because car lengths were the only measure.

## Limits

- **Not tried yet on a clip of a real phone.** All numbers come from films whose truth is known because a computer drew them. Say so to your user, and check with `boxes` before anything is built on it.
- Things that drive or walk through ours: another moment, or a mask by hand.
- One plane catches the shadow: it does not climb over a cup or a car. (A mesh of `scan dense` can take its place.)
- Light of the 3D thing on the real things (a glowing screen) needs a second render.
- Rolling shutter: step 1b cures the camera's path; the laid-in thing is not yet read row by row. At .1 picture widths a second that is up to 1.6 pixels at the edge of a picture 1920 wide.
- `--neutral`, `--twice`, `--haze` are measured in the test, but nobody has looked at them in a really filmed clip.
