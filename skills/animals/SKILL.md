---
name: animals
description: Puts a furry dog into a film scene that can be taken for filmed at middle distance. It walks, trots and gallops along any path on a leash, sits, lies down, lays its head on its paws, sighs, sleeps, wakes up, runs to its person, looks up and wags; a hand that strokes it presses the fur down. Also real hairs for any other animal model. Use when a dog or another animal shall appear in a film, when an animal looks like a plush toy, a porcelain figure or a cartoon, when its paws slide, when fur has bald patches or goes through a hand, or when a collar and a leash are needed.
---

# Animals

An animal is believed when it has **real hairs in tufts** instead of painted fur, **the recorded movement of a real animal**, and the **right side towards the camera**. The kit has one finished animal, a Shiba dog, and the tools to give any other model a coat.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show dog
python "$KIT/kit.py" get shiba dog-motion        # model 10 MB, recordings 33 MB; shows the licences, --yes after the user agreed
```

`get shiba` also **builds the furred dog, once**: 15 to 60 s on the processor, 140 MB in the store. If the model was already on the computer (`kit.py use shiba FOLDER`), do it by hand: `python "$KIT/kit.py" run build_shiba`. Until then `dog.make` stops and says so.

**Licences first.** The model is CC BY 4.0. The recorded movements are **CC BY-NC 4.0: only for films without money**. Both makers stand in the description of the film: `dog.CREDIT`. A film that earns money can use `dog.act` only (the model's own sitting, standing, giving paw, rolling over), then `dog.MODEL` is enough.

## How near may the camera come?

| height of the dog in a 1080p picture | what one sees |
|---|---|
| up to 250 pixels (beside a person, 6 m away) | can be taken for filmed, also in motion |
| 250 to 800 pixels, **from the side or at an angle** | the same, with the mouth closed or hardly open; coat, paws, collar and leash hold, even in 4K at full size |
| straight from the front, or the mouth wide open near by | **no:** it smiles like a toy and shows a comb of teeth |

![The dog from the side, sitting](references/dog_close.jpg)

*Near, from the side, mouth closed: this holds. Model "Animated Dog, Shiba Inu" by quander (sketchfab.com), CC BY 4.0, changed: fur, eyes, size, collar.*

What to do instead of the front view: film it from behind or from its own height, show what it sees, or film a real dog. A deeper muzzle and flatter cheeks were tried and looked worse.

## Order of work

1. **Side and size** in the picture (table above), then what it does.
2. **Look for ONE recording that holds all of it**: [references/dog-recordings.md](references/dog-recordings.md). No joint is as good as that.
3. `dog.go` (a path), `dog.play` (one recording), `dog.chain` (several as one), `dog.act` (the model's own).
4. **`life`**: wagging, looking at somebody, ears, closed mouth, breath, closed eyes: what no recording has.
5. **See the movement** with `see_move` before anything else is built on it.
6. Collar, leash, hands; then the person's grip (`moves.grip`, `people.fist`, skill `people`).
7. Measure what goes through what, then one still at full size, then the clip.

```python
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, dog, fur        # in a Blender script
d = dog.make("Rex")                                                            # hairs=.3 for a dog far away
r = dog.go(d, "trot", [(0, 6), (0, 0), (-2, -4)], frame=1, seconds=8, speed=1.2, before=4)
dog.collar(d); dog.leash(d, hand=lambda f: palm[f], file="FILM/leash.pc2", length=1.26)
[fur.give_way(c, d.skin, person.body) for c in d.coats]                        # last of all: the fur makes room for a hand
```

## Which tool

| you want | use |
|---|---|
| the dog, its movement, collar, leash | `dog` |
| to see a movement without fur on a floor with squares | `see_move` |
| real hairs on any animal mesh; fur under a hand | `fur` |
| another coat, other colours | `build_shiba`: length, direction and colour for every region stand there |
| a whole scene: woman with a dog on a leash, its sound | examples `dog_walk`, `dog_walk_sound` |

## Numbers to hold on to

| | |
|---|---|
| walk, trot, canter, gallop | .85; 1.1 to 1.6; 2.4; 3.2 m/s (39 cm at the shoulder) |
| planted paws move | 2 to 5 mm |
| hairs | 945,000 in four layers; .25 s a picture to move, 1 to 3 s to give way to a hand, no card needed |
| render, RTX 3090, 1920 x 1080 | walking shot with lawn and trees 10 s, the dog near 20 s, in 4K 72 s |
| red coat, cream coat, linear red : green : blue | 1 : .47 : .13 and 1 : .82 : .56, measured in photos |

## What made it look real, in the order of the gain

1. **Real hairs:** coloured guard hairs, pale undercoat, short dense fuzz, so that no skin shows where hairs part.
2. **Tufts that all layers share** (`lead=`), leaders about 6 mm apart. Without it: a plush toy. Darker skin and roots give the depth.
3. **Colours measured, not guessed.**
4. **Duller hair than a person's** (`shine` 1.38, not 1.55), otherwise the back turns white in the sun.
5. **The painted face stays:** lips, chin, whisker spots, eyelids as hairs of 2 to 3 mm in exactly these colours. Longer pale fur over them gives a teddy bear.
6. **Eyes** nearly black-brown, no white, only a wet reflection. Round eyes with white are a cartoon's.
7. **The neck** thicker, with a ruff; the collar sits in the fur, tufts fall over its edge.

## What goes wrong

| sign | cause | cure |
|---|---|---|
| bald patch on the neck when it lifts its head | the skin folds, a hair knows only its root | `fur` ties each hair at root and tip |
| hind paws land on the front paws | our dog's back is shorter than the recorded one's | steps of 60 %, built in (`STEP`, `APART`) |
| it lies and light shines through under it | other bones than the recorded dog | built in (`settle`): breast and rump are laid down |
| the leash runs through the back | nobody saw it, the back hid it | `leash` knows the dog as 18 rods; **measure such things before the long render** |
| the leash lags behind the hand | Blender ignores the first picture number inside a .pc2 | `frame_start` in the modifier, built in |
| it looks to the wrong side | with `play`, a place for `look` belongs to the room of the recording | turn the place back when you move `d.rig` afterwards |
| a claw instead of a hand in the fur | `grip` places only the middle of the palm | measure fingertips against the skin; keep such a hand small in the picture |
| fast, short steps look wrong | a small dog steps faster than the recorded one | `rate=1.18` for walking and running, 1 for lying and looking |

## Honest limits

One breed, one dog. A hand that really strokes it close up is not solved: the fur gives way rightly, the fingers do not lie rightly. Hair is combed geometry, not physics: long hair that swings is not built. Tested with Blender 4.5 LTS on Windows.

## Pages

[references/dog-recordings.md](references/dog-recordings.md): which recording holds what, joining them, lying and sleeping · [references/another-animal.md](references/another-animal.md): a coat for another model, models and movements with their licences, judging a skeleton

## Sources

Model: "Animated Dog, Shiba Inu" by quander, [sketchfab.com](https://sketchfab.com/3d-models/animated-dog-shiba-inu-9abfce885a834399b2c3ccaed51cd474), CC BY 4.0 · Movements: H. Zhang, S. Starke, T. Komura, J. Saito, "Mode-Adaptive Neural Networks for Quadruped Motion Control" (SIGGRAPH 2018), CC BY-NC 4.0; only the data, their program is for research only. Other projects: [resources/animals.md](../../resources/animals.md).
