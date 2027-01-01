# Before you press start, while it runs, and after

Every rule here cost somebody an hour or a night, or would have been seen in the film. Most faults of long renders have one thing in common: **every single picture looks right**; the fault lies between two of them.

1 before - 2 pictures that depend on the past - 3 the first sixth - 4 while it runs - 5 one card, several programs or agents - 6 after - 7 the list of traps

## 1. Before

Go through this list for every shot. All of it runs on the processor, in minutes.

- [ ] **What does the renderer really get?** `scene_check` (skill `check`): missing pictures (they paint pink), colour pictures used as roughness, live simulations, two suns, a surface 12 cm before the lens, places that are not a number.
- [ ] **What gives it away?** `tells` (skill `check`) on the first, middle and last picture of the shot.
- [ ] **Is somebody missing, does a bag jump at the cut?** `shots_measure`, `shots_check` (skill `camera`).
- [ ] **One picture of every shot at full size**, opened at 100 %, the corners too. What is invisible at 960 pixels: legs through a shell, cut ends of tubes, tubes with 8 sides, a texture that ends, dust grains before the lens that become flat discs.
- [ ] **A tiny moving version of everything** (640 x 360, 12 samples, every picture): jumps, popping, things that slide. Then somebody who has not built it looks at stills of every shot and says what is wrong ([fresh-eyes.md](../../check/references/fresh-eyes.md)). Such fresh eyes found 25 to 40 points a film.
- [ ] **The picture is the same whatever was drawn before** (section 2).
- [ ] **How long?** One typical and the heaviest picture in final quality ([engines-and-time.md](engines-and-time.md), section 1). Is there room on the disk: pictures x size x 1.2?
- [ ] **The scene stands still while it is drawn:** draw from a copy or with `--freeze`. Whoever edits the build script during the night gets two versions in one shot. `render_film` notices and refuses.
- [ ] **Full output paths with a drive letter.** Blender takes a relative path from the root of the system drive.
- [ ] The user has seen the small version with sound and has said yes to the long render.

## 2. Pictures that depend on the past

A long render is stopped, continued and split between programs, so each picture must come out the same wherever and whenever it is drawn. Test: draw five pictures in one program forward, in another backward; they must be equal. What breaks it:

| cause | cure |
|---|---|
| `hash()` of a text differs in every Python process | a number out of the name by your own rule, or `zlib.crc32` |
| Object Info > Random hangs on the object's name, and Blender's running numbers (`leaf.003`) on what was built before | give full names yourself |
| a random generator that runs on from shot to shot | a seed for every shot and thing |
| a simulation that is computed while rendering | bake it, or store it as a mesh cache; the cache carries the name of the scene, or two scenes overwrite each other |
| lamps that one shot switches on stay on in the next | switch the whole group off before every shot; then look at every shot's light again |
| `use_persistent_data` | off ([engines-and-time.md](engines-and-time.md), section 6) |
| mesh caches (.pc2) read picture x scale - start: 60 pictures a second in a scene of 30 need scale 2 and twice the start | compare three moments with the source |
| values that wrap round (0.99 to 0.01) give a wrong picture in between | let them run on |

Hiding or showing a whole set at a distance is a jump one sees: draw about half a second round the switch in both states and dissolve.

## 3. The first sixth

`render_film` and `farm_share` draw every sixth picture of the whole film first. After a sixth of the time:

1. Open the first finished picture at full size before you leave the render alone. Missing photos paint pink or flat without a word in the log.
2. Make a film of what is there (missing pictures: the one before stands still) and look at it: movement, exposure, things in the way, sync with the sound.
3. Look at ten pictures at 100 %. Repairs now cost minutes of card time, later the whole shot.
4. Now the time left is a measurement, not an estimate. Tell the user.

## 4. While it runs

- **Watch the newest picture files, not the log.** A program stood "busy" for 1 h 45 without a picture because a helper thread waited for ever; another crawled for two and a half hours on a full card. `render_film` notices a standstill; `render_film --look` tells anybody how far it is.
- Never edit a shell script while it runs: bash reads it line by line.
- Draw in sections with fresh programs if each shot brings its own set: `--fresh`.
- Finished pictures are never deleted by a script. A render that cannot be continued is built wrong.
- Main memory: keep 6 to 10 GB that can still be reserved. Blender without memory draws an empty world.

## 5. One card, several programs or agents

- **Look first, start second, in two commands.** `nvidia-smi` shows who is there. Start only if 3 GB more are free than your job needs (a 4K Blender takes 3 to 5, a speech or music model 5 to 10).
- **Never end programs you did not start.** Ask whoever owns them. `render_film` frees the card after the present picture when a file `pause` appears and goes on when it is gone: agree on that.
- **Do not end a program in the middle of its work on the card.** Twice a driver error (Windows event log, nvlddmkm 153 and 13) hit other programs in the very second. Let it end by itself: a stop file, a time limit it keeps itself.
- Give every job a memory limit and a time limit of its own (PyTorch: `torch.cuda.set_per_process_memory_fraction`), add up the limits before starting another one, and prefer one program that handles 16 things at once to several copies.
- A new program can fill a card although it normally takes 1 GB. First runs only when nobody else draws.
- Short requests of others get a yes: a job under an hour costs less than two films that crawl together.
- To keep a job off the card: `CUDA_VISIBLE_DEVICES=-1`, or `kit.py run NAME --cpu`.
- A ready queue for many small jobs: `tools/q.py` of [headless-cinema](https://github.com/Zgh332358/headless-cinema) (MIT): one job at a time for the card, waits for free memory, stops all sub-programs when the time is over. It knows only jobs that were started through it.

## 6. After

1. `picture_gate` (runs by itself at the end): single pictures with a lamp that dropped out, a missing copy, a half written file. `--aside` and the same command again draws them anew. In one scene 4 to 6 % of the pictures had lost a lamp at random (Blender 4.5, several programs, light linking and without).
2. **Jumps that stay** (from one picture on something is gone for good) slip through every test of single pictures. `viewings` (skill `check`) and your eyes at half speed.
3. Never say "no picture is missing" from a sheet with every hundredth picture.
4. Look at the finished 4K pictures at full size scene by scene; then at the film itself, with sound ([find-glitches.md](../../check/references/find-glitches.md)).
5. One bad picture that cannot be drawn again: `mend` (skill `check`) makes it out of its neighbours.
6. The film file: `crf` alone has no ceiling. Fine threads in motion took 940 Mbit/s for some seconds, and no player shows that smoothly. Give the heavy pieces a maximum of about 220 Mbit/s in 4K, keep the uncut one for the upload. An mp4 that is still being written has no index; every check on it fails.
7. The same grain in all three colours leaves coloured rings in smooth sky or water: brightness and colour get a grain of their own (`develop --camera` does).

## 7. The list of traps

| sign | cause | cure |
|---|---|---|
| single copies (leaves, cups, people) blink | persistent data with geometry-nodes copies | switch it off |
| a lamp is missing in one picture | happens at random, more often with light linking | `picture_gate`, draw again |
| a thing that comes to rest turns black for one picture | on the card, when no mesh changes any more | let it move by a hair's breadth, invisibly |
| letters that glide shimmer | they are set to whole pixels | place them at fractions of a pixel |
| a glow vanishes when the camera comes close | the camera is inside its sphere, only front faces are drawn | keep the camera outside for the whole shot |
| smoke looks like a ball of wool | the limit of transparent layers | fewer puffs, limit above 100 |
| far layers of cloud black inside | 2 volume bounces | 12 |
| a wall flickers in a dark room | adaptive sampling | off for this shot |
| patches crawl over a calm wall | too few samples for the soft light | `enough`, `develop --calm 4` |
| a wheel seems to stand or run backwards | it moves more than a third of the way to its next spoke from picture to picture | slower, or more motion blur |
| the edge of a fast thing is doubled | two versions dissolved over each other | match both shapes first |
| highlights look dull | `sample_clamp_direct` too low | 10 |
| a mesh dips through another one in ten pictures only | nobody looked there | `sweep`, `touch` (skills `things`, `places`) before the render |

Two results that are exactly equal? Then the change did not arrive: old file, another object, outside the frame. And feed every check something broken once, to see that it complains.
