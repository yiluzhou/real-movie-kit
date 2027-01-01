---
name: render
description: Gets a long film drawn in Blender without waste and without faults. Every sixth picture first, goes on after a crash or a stop, pauses when somebody else needs the graphics card, says when it will be ready, finds single faulty pictures, shares the work with other computers in the house. Use when a render takes too long or was interrupted, when somebody asks how long the film will take, before pressing start on anything above an hour, when choosing between Cycles and EEVEE, samples, denoising or portals, when pictures flash, a lamp drops out or things blink in one frame, when memory or the card is full, when several programs or agents want one card, or when an old second PC, a render farm or a GTX 1080 shall help.
---

# Render

A long render is a night's work for a machine and a minute's work for you, if three things are right. **Measure before you promise:** one picture in final quality, the heaviest one. **Draw so that you can look early:** every sixth picture of the whole film first, so faults show after a sixth of the time. **Draw so that any picture can be made again, alone:** then nothing is lost by a crash, a pause or a second computer.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show render_film          # the manual of a tool; run NAME ... starts it
```

## Order of work

1. **How long?** One typical and the heaviest picture of every shot at full size with the final samples ([references/engines-and-time.md](references/engines-and-time.md)). Seconds x pictures. Tell the user before the yes to the long render, not after.
2. **Make it cheaper where nobody sees it:** samples with `enough` (skill `check`), portals in small windows, no shadow linking, skies as pictures. Same page.
3. **Check the scene:** the list in [references/long-render-rules.md](references/long-render-rules.md), section 1. `scene_check` and `tells` (skill `check`) run on the processor in minutes.
4. **Is the card free?** `nvidia-smi`, in a command of its own. Somebody else's program there: ask, never end it.
5. **Start in the background:** `render_film`, as pure light (`--light`) for films. It looks after itself.
6. **After the first picture** open it at full size. **After the first sixth** look at the film that is there: this is the cheapest moment to correct anything.
7. **At the end** read what `picture_gate` says, look at the places, draw faulty pictures again. Then `develop` (skill `look`), `viewings` (skill `check`).
8. More computers in the house: [references/farm.md](references/farm.md).

## Which tool

| you want | use |
|---|---|
| a whole film drawn on this computer, with everything that goes wrong at night taken care of | `render_film` |
| to know how far a render is, also one that somebody else has started | `render_film --look FOLDER` |
| single faulty pictures in a film found, and drawn again | `picture_gate FOLDER --aside`, then the render command again |
| to know whether two cards, versions or settings give the same picture | `picture_gate --same A B` |
| a command on another computer of the house: send, run, look, stop, fetch | `farm` |
| one film drawn by several computers | `farm_share` |
| noise cleaned on another card than the one that draws | `farm_raw_layers` with any loop, then `farm_clean` |
| a scene's files listed, its paths turned on another computer | `farm_remap` (farm_share does it) |

```bash
python "$KIT/kit.py" run render_film build.py OUT/shot1 --gpu --size 3840x2160 --samples 64 --light 26,250,0,0,1.2,9
# 21:04:11 12 of 240 pictures, 41 s each, ready about 23:40 (in 156 min)
python "$KIT/kit.py" run render_film --look OUT/shot1              # from any other window or agent
# an empty file OUT/shot1/pause frees the card after the present picture; delete it and it goes on; stop ends it
```

In a loop of your own: `from render_film import turns`: `for f in turns(frames, folder, "%04d.png", until=..., room=6): ...` keeps the same rules (pause, stop, time, memory, one program a picture).

## Numbers to hold on to

| | |
|---|---|
| pictures in a minute of film | 1440 at 24 a second |
| a furnished room, 1080p, 128 samples, RTX 3090 | 10 s a picture |
| 4K with furry figures, 12 samples, RTX 3090 | 11 s; the same with two GTX 1080 Ti: 50 s |
| cleaning a 4K picture | 1.5 s on a card, 25 to 76 s on a processor |
| memory of one 4K Blender | 3 to 5 GB of the card, 4 to 9 GB of main memory |
| pure light, 4K | 15 MB a picture |
| largest soft difference between two cards | below 0.5 of 255 usual, 1.5 still fine in noisy fur, 3 to 5 at a glass edge: do not mix |
| lamps that drop out at random | up to 4 to 6 % of the pictures in some scenes |

## What goes wrong

| sign | cause | cure |
|---|---|---|
| it takes twice as long as promised | measured at the beginning of the shot, in small, or with the card shared | the heaviest picture, full size, alone |
| everything crawls, no error | the card is full: too many programs | at most four in 4K on 24 GB; `--card-free` |
| empty world, shapes missing, no error | main memory short | `--memory 6`, smaller textures, fewer programs |
| copies blink in single pictures | persistent data | leave `--persist` off |
| one picture darker than its neighbours | a lamp dropped out | `picture_gate --aside`, draw again |
| a colour or a leaf changes in the middle of a shot | the render was continued; something hangs on what was built before | long-render-rules.md, section 2 |
| two versions in one shot | the script was edited while it was drawn | `--freeze`; `render_film` refuses a changed scene |
| walls crawl although every still is clean | too few samples for the soft light | `enough`, `develop --calm 4` |
| a dark wall flickers | adaptive sampling | off for this shot |
| the edge of a glass shimmers in a shared film | two cards draw it differently | `--shots`, or one card for this scene |
| "busy" for an hour without a picture | nobody looked at the files | `render_film` notices; for other programs look at the newest file |

## Limits

`render_film` is tested on the processor with small scenes and everything that can go wrong done to it on purpose; its switches for the card come from loops that drew our films with OptiX (CUDA, HIP, Metal, oneAPI: written, not tried). `picture_gate` finds most faults, not all: 92 to 99 % of lamps that drop out, 68 to 88 % of missing things. The farm was tested with a made-up second computer; what that means stands in farm.md, section 9. Scenes that a script of your own moves while they are drawn can be drawn here, but not frozen and not shared.

## Tests

`python kit.py test render`: render_film (1 min), picture_gate (20 s), farm_clean (1 min), farm (3 min); all on the processor.

## Sources

Own measurements and the experience of some long films. Every sixth picture first, portals: "gary-hometown-3d" by Gary Cao (code MIT, texts CC BY 4.0). Freezing, a queue for the card, waiting for memory: headless-cinema by Zgh332358 (MIT). Noise filter: Open Image Denoise by Intel (Apache 2.0), the one inside Blender. Outside projects: [resources/render.md](../../resources/render.md).
