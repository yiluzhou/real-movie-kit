---
name: footage
description: Works with REALLY filmed video and photos in Blender. Use when 3D things (a molecule, a character, a machine, a title in space) shall stand in a clip from a phone, a drone or a stock site with matching light, shadow and grain; when the camera, lens, sizes or sun of a clip have to be found (matchmove, camera tracking); when a filmed room, shop or garden shall become a model in true size, or a place in which another camera can move (Gaussian splats); when there is only one photo and the camera shall move in it, or something in it has to be measured; when a 3D scan or LiDAR file comes in; when phone clips look pale (HDR); when free real footage is wanted; or when somebody asks how to film for all this. Also for "cut this person out and put them into our place".
---

# Real footage

The surest way to a film that looks recorded by a camera is to record it: the place is real, and only the thing that does not exist is 3D. Everything here follows from one idea: **find out where the camera stood in every picture.** Then a 3D thing, its shadow and its light can be put into the clip, or the place can be taken out of it. All tools work without a graphics card, except where it says so.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; K="python $KIT/kit.py run"; python "$KIT/kit.py" show solve          # the manual of a tool
```

## What do you have in your hand?

| | do this | page |
|---|---|---|
| **nothing filmed yet** | tell your user how to film: five minutes that decide everything | [how-to-film.md](references/how-to-film.md) |
| **a clip of a phone** | first `$K phone CLIP.mov`: HDR, uneven rate, lying on its side? It makes an ordinary clip | [how-to-film.md](references/how-to-film.md) |
| **a calm shot** of some seconds, and something 3D shall stand in it | `follow`, `solve`, `place`, `over`, `footage` | [lay-in.md](references/lay-in.md) |
| **a walk** through a room, round a house or a table | `scan cams`, then as above; `scan dense` for its shape | [walks-and-photos.md](references/walks-and-photos.md) |
| **a handful of photos** of one place | the same with a folder instead of the clip | [walks-and-photos.md](references/walks-and-photos.md) |
| a walk or photos, and **another camera shall move there** | `scan cams`, `splats train`, `splats shoot` | [places-from-photos.md](references/places-from-photos.md) |
| photos in which `scan` finds nothing (**plain walls**, few pictures), and cameras that another program has guessed | `cameras_in RESULT OUT --refine` | [walks-and-photos.md](references/walks-and-photos.md) |
| **no place at all, only words or one photo**: a place generated from text, a world that a program invents, as a background | `splats world` | [places-from-photos.md](references/places-from-photos.md) |
| **somebody talks** in the clip, and it has to become shorter | `talk`, skill `edit` | [filmed-talk.md](../edit/references/filmed-talk.md) |
| a finished clip that wants a slightly different camera move | the same | [places-from-photos.md](references/places-from-photos.md) |
| **one photo**: the camera shall move in it, or one wants distances | `photo3d`, `photo_in_blender` (NVIDIA card) | [one-photo.md](references/one-photo.md) |
| **a 3D scan** (LiDAR, photogrammetry), or a clip that no tool can follow | marks by hand, scans as a ruler | [marks-and-scans.md](references/marks-and-scans.md) |
| a filmed room that shall be **built again** in Blender | measure, evidence table, build | [marks-and-scans.md](references/marks-and-scans.md) |
| nobody can film it: **free footage** from the net | `$K find_footage WORDS` (searches, downloads nothing) | [free-footage.md](references/free-footage.md) |
| **a filmed person** for a place of ours | read, not tried: what exists, how to film for it | [filmed-person.md](references/filmed-person.md) |
| our own camera shall tremble like that of a real clip | `handheld.like_clip(cam, "CAMERA.json")`, skill `camera` | |

Two recordings of one moment (second camera, second microphone), hum and hiss: `cutting`, skill `edit`.

## The way everything takes

1. **Look at the clip** in full size, and ask what stands still, what moves by itself, where the light comes from. One thing of known size?
2. **Camera:** `follow` + `solve` (calm shot) or `scan cams` (walk, photos). Both write the same `camera.json`.
3. **Up, ground, metres:** `place set` out of upright edges, a ground box and one known length. Writes `place.json`: metres, z up, ground at 0. Every other tool reads it.
4. **The test that counts:** `place boxes` draws wire boxes over the clip. Do they stick to the real things at the start, in the middle AND at the end? If not, go back. Nothing later can repair it.
5. Only then light, 3D things, splats.

A solver's own error says little. It fell for twelve equal chairs, put half a room metres away, and reported .59 pixels. Look at the way of the camera (`scan look`), and at the boxes.

## Numbers to hold on to

| | |
|---|---|
| lens of a phone, as on 36 mm | main 24 to 26, wide 13 to 14, 2x 48 to 52; drone 24 |
| known lengths | door 2.03 m; letter paper 216 x 279 mm, A4 210 x 297; counter .91; person 1.7; lane 3.0 to 3.7; outlet plate .114 |
| a calm shot, camera found out of the clip alone | lens 30.5 mm (true 30.0), path .6 mm off on 38 cm, table 1 mm off in height |
| a walk of 16.7 m, 96 pictures | lens 26.00 (26.00), path 1.3 mm off, direction .01 degrees |
| one photo | shape right to 1 to 3 %, size up to a quarter off until one length is told, lens always guessed 9 to 25 % too wide |
| a place out of photos (splats) | usable within half a metre of the filmed way, beyond a metre fog |
| a phone reads its picture in | 8 to 30 ms, row by row: everything askew while it turns |
| enlarging old film, modern video, photos | 2.5 times, 1.5 times, not at all (read) |

## What goes wrong

| sign | cause | cure |
|---|---|---|
| the thing slides over the floor | wrong camera, or metres that do not fit | `place boxes` at three moments; three sizes instead of one |
| it floats | `z` guessed, no contact shadow | measured height of the ground box; sink it half a millimetre |
| everything comes out 10 to 15 % too small | length of a car seen from above as the ruler | a door, a person, the bars of a crosswalk |
| LENS NOT FIRM | the camera went straight without turning | lens from the phone's data or `place lens`, then `solve ... --hold` |
| the clip is pale and dark | HDR opened as an ordinary clip | `phone CLIP.mov CLIP.mp4` |
| the thing is lit where the sun does not come | no edge of the sun told | `shot.sunlit`, outlines read from the clip |
| a shadow inside a shadow | the thing stands in the shade | move it, or `over lay --twice` |
| only half of the photos found their place | plain walls, a cut in the walk | [walks-and-photos.md](references/walks-and-photos.md), last table; `cameras_in` |
| shreds and spikes in a place of splats | our camera left the filmed way | keep the new picture inside the filmed one |
| path of the camera false after stabilising | the clip was stabilised first | solve first, stabilise last |

## Limits

- **Not tried yet on a clip of a real phone.** The exams are films whose truth is known because a computer drew them; only the tools for one photo have seen real photos. Say so to your user, and check with `boxes`.
- People close up come for free when somebody films them; putting them into another place is not built.
- Light of a real day stays that of the day: our things must be lit like the clip, never the other way round.
- A person's face, body and actions in a clip stay as they are. Nothing of a private home goes online without a yes.

## Tests

`python kit.py test footage`: nine files, without a graphics card, about 15 minutes (`--quick`: 4). `splat_exam`: how good is the trainer, against a room whose truth is known.

## Sources

`follow` and `place` are partly adapted from the matchmove tools of Cinematic City Blender by Prithvi-Web (MIT), the page of `splats` from splat by Kevin Kwok (MIT). Programs behind the tools: Blender's solver libmv, COLMAP (BSD-3), MoGe-3 by Microsoft Research (code MIT, trained file CC BY-NC-SA 4.0). Ideas and numbers: blender-anything by TiElixir, Nerfstudio, EffectCraft, DMap, video-use, cinecode. All of them with addresses in the kit's CREDITS. Outside projects for footage: [resources/footage.md](../../resources/footage.md).
