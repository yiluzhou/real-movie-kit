---
name: camera
description: Chooses, moves and checks the camera of a film. Which shot size, angle, lens and move carries a feeling; real cameras and phones with their true sensors; a camera in a person's hand, somebody who walks and looks around, a drone that leans as physics demands, a flight from one place to the next on which nobody loses the way; the camera of a photo found again. Measures a whole Blender film without rendering it and names covered faces, cut-off heads, a camera that is too fast, jump cuts, people or bags that vanish or change sides, a sun that jumps. Use when planning or building shots, when a shot works but feels flat or like a computer game, when the camera looks like a robot, before test pictures and before every long render, after a correction, and to look at the cuts of a finished film.
---

# Camera and cuts

In a film made by script the camera is known in numbers. So framing, speed and continuity can be **set and measured** before anything is rendered. What no number gives is the reason: somebody stands there, for a purpose, with a certain device in the hand. Decide that first.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show handheld          # the manual of a tool; run NAME ... starts it
```

## Order of work

1. **Who films, with what, from where?** A visitor with a phone at 1.45 m, a crew with a tripod, a drone. Lens and height follow from it.
2. **One shot, one thing:** what shall one feel, and what is new in this shot? Two new things are two shots.
3. **Size, angle, place in the frame**, then **one** move or a still camera on purpose: [references/shots.md](references/shots.md). Try it in the grey model (`clay`, skill `start`).
4. **The camera itself:** `real_cameras` for the sensor, then `real_light.camera()` (skill `light`) for exposure, stop and focus, then the hand or the drone on top.
5. **Both sides of every cut**, seven questions: [references/cuts.md](references/cuts.md).
6. **Measure:** `shots_measure`, `shots_check`. Look at every finding before changing anything.
7. After the render: `film_pages`, then the skill `check`.

## Which tool

| you want | use |
|---|---|
| the sensor and lens of an iPhone, a cinema camera, a drone, Super 16 (125 cameras) | `real_cameras` |
| a hand that holds the camera; somebody who walks and looks at things; the hand of a filmed clip | `handheld` |
| a drone with a gimbal, or a racing drone that leans into the curve | `drone` |
| to show where the second place lies, seen from the first | `between` |
| the camera of a photo or video frame | `camera_from_picture`; without known sizes `photo3d` (skill `footage`) |
| to know where detail pays: how near, how large, how long is each thing seen | `screen_time` |
| faults of framing and continuity in a whole film, without rendering | `shots_measure`, then `shots_check --sheet` |
| pages of a finished film: cuts, shots, pieces in full size | `film_pages` |
| endless computed trembling instead of a recorded one | `import objects, tremble` (download `nanolize`): at most 15 pixels in 4K with `preset="handheld"` |

```python
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, real_cameras as rc, real_light as rl, handheld
print(rc.use(cam, "iPhone 17 Pro", "main")["say"])
print(rl.camera(scene, lens=cam.data.lens, f=5.6, ev="meter", kelvin=5200, focus=2.0)["say"])      # last: it measures what stands there
print(handheld.recorded(cam, "closeup", strength=1, frames=240)["say"])                             # after rl.camera: it measures with the lens
```

## Numbers to hold on to

| | |
|---|---|
| speed while something is to be seen in peace | below **0.14 picture widths a second**; 0.33 was felt as far too fast; a look round may be faster for a moment |
| slow push in | the subject grows by 7 to 20 % in 5 s: 0.01 to 0.02 widths a second |
| a walking person | 1.2 to 1.5 m a second, turns at most 90 degrees a second, slightly past the goal and back |
| eye height | standing 1.6 m, sitting 1.2, child 1.0; a camera in the hands about 1.45 |
| distance for a head that fills a share of the picture height | `head height x lens / (share x 20.25)` (36 mm sensor, 16:9): a person, half the height, 50 mm = 1.1 m |
| sharp from front to back | f/8 to f/16 or a wide lens; table in `real-numbers.md` (skill `light`) |
| shutter | 180 degrees (1/48 s at 24 pictures a second): without this blur film looks like a game |
| a flight between two places | one picture width apart 10 s with `between`, two 18 s, four 26 s |

## What goes wrong

| sign | cause | cure |
|---|---|---|
| "like a robot", "like a drone in a game" | camera on a smooth curve, equal speed, no weight | `handheld`, `drone`; ease in and out, last half second at rest |
| the thing one looks at dances in the picture while walking | the camera keeps its angles while it goes up and down | real eyes aim at a **place**: `handheld.walk(looks=...)` |
| the same shake in two shots | nine recordings, 3 to 18 s long | `start_at=`, `mirror=True` |
| everything works, nothing is felt | always eye level, always medium size | look at the columns size and angle of `shots_check`: two or three close-ups, one shot from below, one from above |
| picture smears in a pan | more than 0.14 widths a second | slower, or a cut instead |
| somebody is gone for five seconds, a bag jumps at a cut | the shot was made or corrected alone | `shots_measure --only` the shot **and both neighbours** |
| a place cannot be found again after a dive into detail | straight glide or a jump | `between` |
| the found camera of a photo is 20 cm off | the only near point was marked wrongly | mark two or three near things, `--drop` |
| a phone shot looks like cinema | large sensor, soft background | `real_cameras`, and `small_camera` (skill `look`) |

Whether the background may be blurred is a decision, not a default. A figure also stands out by light, colour, size and empty space, and then everything can stay sharp.

## Limits

`shots_check` judges numbers. It does not see things that go through each other, what a face expresses, small faults in full size, or beauty. Without an armature for the head it cannot judge faces, only speed, focus, sun and direction. Soft transitions are not found by `film_pages`. Sizes of phone sensors are the makers' numbers, the crop of their stabilising is an estimate.

## Pages and sources

[references/shots.md](references/shots.md): framing, feeling, moves, light of a shot, movement with weight. [references/cuts.md](references/cuts.md): seven questions at every cut, the checker, which shots to draw again after a correction.

Recorded shakes: Camera Shakify by Ian Hubert and Nathan Vegdahl (data CC0). Sensors: physicallybased.info (CC0). Shot language and continuity digested from ai-video-prompting, google-flow-scripting-skill (both MIT) and video-director (MIT, references CC BY 4.0, changed). Camera from a picture and "first count how close and how long": gary-hometown-3d (MIT). Flight between two places: van Wijk and Nuij 2003. Outside projects: [resources/camera.md](../../resources/camera.md).
