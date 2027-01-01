# Movement for people

Marks: no mark = tested here; *read* = on a page or in code, not tried.

Order of preference: a **recording** that fits; a **ready movement** of this kit; a **new one** from key poses. All of them go the same way: `movement.bvh` -> `soma_to_kit` (feet pinned) -> `kit_to_mpfb` -> person. `moves` does that by itself.

## 1. Recordings: the CMU library

2,435 recordings of real persons, free for every use. In the description of the film: "Motion data from mocap.cs.cmu.edu, created with funding from NSF EIA-0196217". In the kit: a walk (35_01), `sit`, `turn_and_sit`, `stool`.

`kit.py get cmu-clips` brings the index of all recordings by number and action. A further one is a single file of 0.3 to 4 MB (ask the user first): `data/013/13_23.bvh` of github.com/una-dinosauria/cmu-mocap, put into the folder `cmu-clips` of the store. Then `moves.act(p, "13_23", start=2, seconds=5)`.

| action | numbers out of the index (*read*, except 35_01, 14_32, 14_31, 13_01) |
|---|---|
| walk | 35_01 (feet slid 28 mm, pinned 8), 69_xx |
| sit down, get up | 14_32 (slides at most 3 mm), 14_31 (chair of 45 cm; turns before it sits), 13_04 to 13_06; high stool 13_01 |
| carry | 70_01 to 70_13 (suitcase), 111_36, 113_26, 69_69 (picks up, carries back), 79_89 (a baby) |
| stairs, limping | 83_27 to 83_35, 111_27, 113_19; 77_19 to 77_24, 17_05 |
| at home | 13_07 to 13_09 (drinks), 13_20 (wipes a window), 13_23 (sweeps), 26_09 (bends, picks up) |
| not there | opening a door (only "lift open window", 56_03 to 56_08), old people, children |

For old people and other ways of walking: 100STYLE (CC BY 4.0, *read*), see [resources/people.md](../../../resources/people.md).

## 2. New movements: Kimodo without words

NVIDIA's Kimodo makes up to 10 s of movement in one piece. Its text part needs Meta's Llama 3 with an approved account. This kit leaves it out, as Kimodo foresees (an empty prompt); then a **path on the floor and key poses** say what shall happen. By NVIDIA's own test poses and paths are hit as exactly as with words (*read*); how natural it looks without words is not in that test, so look at the page.

```bash
python "$KIT/kit.py" get kimodo                                                  # program 2 MB, trained file 1.13 GB, environment about 1 GB; licences are shown
python "$KIT/kit.py" run movements OUT open_gate sit_down --samples 8 --steps 50        # add --cpu to leave the card alone
```

Look at `OUT/open_gate.jpg` (every version as a row of stick figures, the best on top), then in Blender `m = moves.made(p, "OUT/open_gate_04.bvh", at=(x, y, 0), turn=180)`. Its room stays exact: `m["where"](x, y, z)` says where in the scene the handle is, `m["k"]` how large this person is.

**Licence of the trained file** (NVIDIA Open Model License) in plain words: also for films that earn money, NVIDIA claims nothing of the movements; keep to its rules for trustworthy AI; who passes the file itself on adds the licence. No credit is demanded; "some movements made with Kimodo (NVIDIA)" is good manners.

- **It only knows what it is shown.** With nothing but a bent pose at the flower pot he walked bent all the way. With an upright pose a second before and after it he walks up, bends down, comes up and walks on.
- A hand on a moving thing (door, gate) needs a point every .3 s. Stand near.
- Make six to eight versions. If many of them lift their feet (`float`), the pose is wrong: hips, knees and soles must fit together to the centimetre, then all are calm.
- Never take the first one unseen. `soma_to_kit check FILE.bvh` names floating and sliding.
- Contact is exact to 2 to 4 cm with Kimodo's own correction, a C++ part that has to be compiled (folder `MotionCorrection` of its repository; took 3 minutes with the Visual Studio build tools). `get kimodo` does not build it. Without it the hands were 6 to 10 cm off in two versions of `open_gate`; the feet are pinned here anyway (7 to 13 mm). `moves.grip` does the rest (0.0 mm afterwards), but look at the arm.
- It knows no door, no box. The thing follows the hand.
- A new scene is a function of a few lines: copy one in `movements.py`.

## 3. A door, a gate

`open_gate` in `examples` is complete. What had to be right:

1. Person first, then the gate: its width and the height of the handle follow from the size.
2. While the hand holds on, the angle of the leaf comes out of `moves.palm`; then it swings on by itself, slower and slower.
3. The leaf must never come nearer than 10 cm to the body: measure hips, chest, knees, feet.
4. Something to see behind it.

**Pushing a door open with a recorded walk** (36 inches, opens away, person of 1.66 m). First try: she walked right through the leaf. What works: hips 46 cm before the door, feet side by side (`phase=.75`), body 11 cm towards the side of the knob; the hand moves the door only through its first 19 degrees in .36 s, then lets go, and the door swings on alone and slows down (88 degrees after 2 s); she starts to walk .2 s after the door. 2 cm of air at the tightest moment. For a step at the sill the whole body rises before the front foot reaches it.

## 4. Coming home and kneeling down to a dog

`come_home`, 9.9 s in one piece: hand on the knob, a push, one step in, down on one knee, both hands at the neck of a small dog.

- She pushes only through the first 26 degrees and gives the door a shove (104 degrees a second). With the hand on it to 58 degrees her own foot stood in the door.
- The front knee 24 degrees outwards, the dog 11 cm to her other side, so that arm and head have room.
- The dog comes first; then `moves.grip` for both hands on places of its coat, picture by picture.
- An upright pose 1 s before the kneeling one. Of six versions the best was the one that reaches for the dog already on the way down.

## 5. Holding a leash, a rail, a bag

`moves.grip(p, "Right", lambda f: Vector(...), range(a, b), blend=0)` keeps the palm at a place (for a leash: hips + 20 cm forward, 25 cm to the side, 1.0 m high); then `people.fist(p, "Right")` closes it with the thumb across the fingers (`hands(p, 1)` stays half open). With a dog: `dog_walk` in the skill `animals`.

`grip` brings the middle of the palm to its place, not the fingers. Close by, measure fingertips and palm against the surface: on a dog's back index fingers were 20 to 35 mm inside, little fingers 35 to 60 mm above it.

## 6. Several things in one shot

Search for ONE recording in which the real person does it all; no joint is as good. Then make the way fit (.8 to 1.25 times as long), add what is missing, lay hands on it last. Before the picture: jolts at the seams, and what goes through what. A second shot may begin in the middle of the same movement.

## 7. The movement of a filmed person (*read*, nothing of it tried)

| tool | what it gives | licence, size |
|---|---|---|
| SAM 3D Body (Meta) through ComfyUI | body and hands from one clip, BVH with 127 joints | SAM licence, films allowed; 4.9 GB |
| GEM-X (NVIDIA) | the same 77 joints as Kimodo, so `soma_to_kit` should read it | NVIDIA Open Model License; about 22 GB with its surroundings |

Missing on our side: `kit_to_mpfb.drive` knows one curl for all fingers. Most other programs of this kind (GVHMR, PromptHMR, everything on SMPL-X) are for research only. Only film persons who agree, and only to move an invented figure.

## Traps between skeletons

- "LeftLeg" is the THIGH in SOMA (Kimodo, GEM-X) and the SHIN in Mixamo and CMU.
- A joint with several children (head with jaw and eyes, hand with five fingers) gives a wrong rest direction: the head hung 31 degrees forward.
- CMU's shoulder bone climbs from the spine: taken as it is, the shoulders stand at the ears.
- Recordings know nothing about toes: `moves` keeps the sole straight when the heel lands and bends it at the ball when the heel lifts.
