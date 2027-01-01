---
name: people
description: Puts invented people into a film scene so that they pass for filmed at middle distance. Every age, dressed, walking, standing, sitting, talking, drinking, carrying, kneeling, opening a door or gate; clothes that really fold; flags, curtains, tablecloths. Use when somebody shall walk through a scene, sit at a table or a bar, reach for a handle; when people look like dolls, slide over the floor, sink into a chair or wear clothes that look painted on; when a movement is needed that no library has. Also when a face, hands or a talking person close up is wanted: that does not come from code, and this page says what to do instead. Dogs and fur are in the skill animals.
---

# People

A person in a picture is believed for three reasons: **recorded movement** with feet that stand still on the ground, **distance** (seen while doing something, not studied), and **cloth that moves by itself**. Bodies, clothes and hair come from MakeHuman (CC0), movement from recordings of real persons or from key poses, cloth from a real solver. Faces and hands close up do not come out of code: say so before planning.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show moves          # the manual of a tool
python "$KIT/kit.py" get nanolize mpfb                                    # people and their movement, 380 MB; shows licences, --yes after the user agreed
python "$KIT/kit.py" get physika                                          # clothes that fold, 11 MB
```

## How near may the camera come?

Looked at in full size, honestly:

| height of the person in a 1080p picture | what one sees |
|---|---|
| up to 250 pixels (a passer-by, 9 m away with 35 mm) | a real person, also in motion |
| 250 to 600 pixels (4 to 5 m) | believable while they move and are not the subject; in a still one sees the plain face |
| larger; faces, hands, somebody who talks to us | **no** |

In 4K the same number of pixels is reached twice as far away. A dim room is kinder than sunshine: five people 6 to 8 m away in a bar look right, the same people 3 to 5 m away in a sunny restaurant look like a game. In bright daylight keep them 6 m away.

![Two people in a garden, 4 to 5 m away](references/garden.jpg)

*The limit: from here on one sees plain faces and smooth shirts. People: MakeHuman (CC0); surfaces and sky: Poly Haven and ambientCG (CC0).*

**Faces and hands close up, what to do instead:**
1. **Tell it without them.** Backs, shadows, voices, feet, a hand that leaves the picture. Who talks with the back to us needs no lips.
2. **Film somebody**, in their own place or for ours (skill `footage`; `camera_from_picture` in the skill `camera` finds the matching camera).
3. **An AI video generator** for that one shot: see [the outside projects](../../resources/ai-video.md).
4. **A memory or an old newsreel:** under `old_camera` (skill `look`) these people hold up to half the picture height, faces included. Soft on purpose: show the user a clip first.

## Order of work

1. **Does the shot need a person in view?** If yes: how large, from which side, doing what? From behind or half from behind, busy with something, is the strongest.
2. **Make the person first.** The size decides how high a handle sits and how large the steps are.
3. **Movement:** a recording if there is one (`walk`, `act`), one of the ready movements (`made`), or a new one from key poses (`movements`).
4. **Things follow the hand**, not the other way round: key the door on the hand, move the chair under the person. Then `grip`, `above`, `hold`, `keep_off`.
5. **Clothes:** whoever walks or stands near gets `cloth.sew`, after the movement is final.
6. **Measure, then look:** `touch` (skill `places`) finds what sticks in what; then a row of pictures, then the moving clip.

```python
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, people, moves, cloth        # in a Blender script
joe = people.make("Joe", years=74, sex="m", clothes="male_casualsuit02", shirt="sage", trousers="khaki")    # same call = same person
moves.walk(joe, [(3.6, -1.2), (.2, -1.35)], frame=-29, pace=.88, phase=.2)     # metres; begins a second before the film
s = cloth.sew(joe, -29, 192, "FILM/joe.npz"); cloth.solve(s, card=True)        # clothes that fall; the folds lie beside the .npz
mei = people.make("Mei", years=30, sex="f", look="asian", at=(-1.75, -.75, 0), turn=48)
people.stand(mei, frames=192)                                                  # weight on one leg, breathes, looks about
```

## Which tool

| you want | use |
|---|---|
| a person of any age and build, dressed, with a skeleton | `people` |
| walk any path, sit, take a cup, hold a rail, lay a hand on a table | `moves` |
| a movement that no library has: open this gate, sit exactly there | `movements` (Kimodo), or your own poses with `keyposes` |
| a recording of your own (BVH) | `soma_to_kit`, then `moves.act` |
| a movement as one picture before it goes into the film | `move_preview` |
| shirt, trousers, flag, curtain, tablecloth that move by themselves | `cloth`, `cloth_solve`; if it says LOOK: `cloth_look` |
| whether somebody sticks in a table, a chair, a door | `touch` (skill `places`) |
| complete scenes to copy from | `garden_people`, `open_gate`; five people in a bar: `lounge` (skill `places`) |

## Somebody sits at a table and drinks

```python
m = moves.made(p, "listen_at_table", at=(x, y, 0), turn=t)      # talk_at_table, _2 (made for a man, size 1.0), listen_at_table, _2 (size .935),
                                                                # drink_at_bar (stool .86 m, size .938), wipe_counter
moves.above(p, .72, 192)                                        # hands lie ON the table: height, last picture. Before hold
moves.hold(p, ["Glass", "Beer"], 68, 150)                       # takes the glass, drinks, puts it back; on=.73 when it comes from a shelf
```

- **A movement belongs to a seat height AND a size of person.** `moves.size_of(p) * .98` is the `--size` of `movements`. Off by 3 %: 1.5 cm at the seat, nobody sees it.
- These people have longer arms than the figure the movement was made for: without `above` hands lay up to 5 cm deep in the wood (measured).
- In a full room wrap your own loops in `with moves.bones_only():`, ten seconds instead of ten minutes.

## Numbers to hold on to

| | |
|---|---|
| one person | 6 to 10 s to make |
| walk of a grown man | 1.34 m/s at a height of 1.80; old people `pace=.88`; below .85 or above 1.15 it looks like slow or fast motion |
| planted feet move | less than 10 mm from picture to picture, up to 30 mm in a tight bend |
| an arm reaches | .55 m from the shoulder to the wrist, the palm is 8 cm further |
| clothes on an RTX 3090 | .27 to .6 s a picture, 1 GB; on the processor 10 to 60 s |
| new movement of 6 s | 2 to 5 s on the card, 1 minute on the processor |

## What goes wrong

| sign | cause | cure |
|---|---|---|
| two people look copied | same phase of the step | other `phase`, `flip`, `pace` for each |
| walks on the spot at the end | the path is shorter than speed times seconds | `walk` warns: make the path longer |
| looks like a doll, arms away from the body | no movement at all | `stand`, `walk` or `act`; `stand` also breathes |
| shirt like a diving suit, folds painted on | the wardrobe is made for games | `cloth.sew`, or a jacket or denim shirt instead of a T-shirt |
| walks bent like a gorilla (new movement) | only the bent pose was given | an upright pose a second before and after |
| "now at most 40 mm off" from `grip` | the arm is too short | bring the thing nearer, never stretch the arm |
| a free hand goes through a swinging door | nobody told it | `moves.keep_off` |
| hair like a helmet, a hood | long hair seen against the light | `ponytail01`; `bob02` falls over a bowed face, `long01` looks like a hood |
| a dark figure behind glass looks like a burglar | head bowed too far | 15 to 20 degrees, and frame it without the head |
| shoes give a near shot away | all shoes look computed | keep feet out of near shots; `shoes02` have a camouflage pattern |

## Honest limits

Recorded walks are those of young adults: an old person walks slower, not bent; a child gets shorter steps, not a child's bounce. `cloth` refuses suits in one piece, open shirts and jackets over shirts; skirts are not tested. Bent elbows and knees lose 10 to 20 % of their thickness, hardly seen at this distance. All of it was tested with Blender 4.5 LTS on Windows; cloth on Linux and macOS was not tried.

**Invented people only.** No real person's face, body, voice or name is imitated with these tools.

## Pages

- [references/an-invented-head.md](references/an-invented-head.md): what one maker needed for the close-up of an invented face; read, not built by us.
[references/movement.md](references/movement.md): recordings worth fetching, new movements with Kimodo, doors, kneeling, leashes, a filmed person's movement · [references/clothes.md](references/clothes.md): clothes and other cloth, what stopped it, fabrics, Blender's own cloth · [data/clips/ORIGIN.md](data/clips/ORIGIN.md): where the movement files come from

## Sources

MPFB and MakeHuman (program GPL-3, bodies and clothes CC0, nobody has to be named) · CMU Graphics Lab Motion Capture Database (free for every use; **name it:** "created with funding from NSF EIA-0196217") · mocap.py of NVIDIA's nano-code2video kit (Apache 2.0) · Kimodo by NVIDIA (code Apache 2.0, trained file NVIDIA Open Model License) · Physika by voyager-so (cloth library MIT or Apache 2.0). Other projects: [resources/people.md](../../resources/people.md).
