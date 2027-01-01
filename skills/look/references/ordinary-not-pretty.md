# Ordinary beats pretty

"Realism comes from *ordinary*, not from *pretty*": the finding of [Muse Realism Studio](https://github.com/masonmosen/muse-realism-studio) (MIT), judged there by eye on AI films. (M) = measured or tried here on own scenes, (S) = that source says so.

## Our greens were too strong (M)

![The same picture as built, with duller greens, and with a grey sky](greens.jpg)

Own render. Person: MakeHuman (CC0); leaves from ambientCG (CC0); movement made with Kimodo (NVIDIA).

| greens in the picture | middle | strongest tenth above |
|---|---|---|
| 9 real photos (field, park, forest, grassland, railway, cliff ...) | .18 to .57 | .27 to .69 (autumn ground with little green: .93) |
| two computed gardens | .60, .64 | .93, .95 |
| the gate after `--greens .68` | .47 | .69 |

**The excess comes from the camera settings, not from the paint.** One render, sun 29 degrees high (4700 K), developed in several ways:

| developed with | middle | strongest tenth | how it looks |
|---|---|---|---|
| neutral ("Standard"), white 5300 K | .47 | .59 | natural here; white walls close to burning out |
| AgX base contrast, 5300 K | .53 | .69 | calm, a little softer: **a good second way without any tool** |
| AgX "Medium High Contrast", 5300 K | .64 | .90 | warm sun, right contrast, lawn like an advertisement |
| the same, 4700 K, the sun's own colour | .56 | .77 | the evening sun is gone |
| the same, 6500 K | .88 | 1.00 | lawn mustard yellow |
| **Medium High Contrast, 5300 K, `--greens .68`** | .47 | .69 | warm sun, right contrast, a lawn as one knows it |

So keep the contrast and a white at most about 600 K above the sun's own colour, and correct **only the greens**. Afterwards look at grass in the sun (it turns yellowish) and at olive clothes.

## Seven questions before building

1. **What is the weather on a day nobody would photograph?** Thin cloud, a wet street after rain. Sun is allowed, then with dull greens and a pale sky.
2. **What lies on the ground?** Leaves, a water stain, a tyre mark, a hose. Clean ground = model.
3. **What stands there that nobody would put into a picture?** Dustbin, meter box, cable. Three such things are worth more than one beautiful one.
4. **Who films, with what, and why?** A friend with a phone stands closer and lower than a film crew.
5. **What task does each camera move serve?** The body goes nearer because the eye wants to see something. Never a zoom instead of a step (S).
6. **One main light, one white.** Warm and cold lamps mixed in one room are typical of AI pictures (S).
7. **How does it end?** A small closing beat: the gate falls shut, somebody looks up.

People: ordinary build, ordinary clothes in tired colours; rested, not ill. Sound: only what one could point at; music under a "found" clip makes it false (S).

## Symptom, cause, cure

| one sees | cause | cure |
|---|---|---|
| sky too perfect, trees too green | sun + full colour | `greens`; thin cloud, wet or littered ground |
| skin or walls yellow | white balance follows the warm lamp halfway | set `kelvin` in `real_light.camera` to the main light |
| dark, old, "cinematic" | too little light | meter it, lift by .3 |
| magazine | things placed for the picture | move three things out of line, add one that does not belong |
| uniform, robotic | equal speed, equal pauses | a cause for each move, a short stop in between |

## Reviewing

- **Stills only raise a suspicion; the moving film with sound decides.**
- One card for each try: what was wanted, what came, what drifted, one lesson, and what was **not** checked.
- **Measure, then look:** the white balance that made the numbers right made a house cold (M).
- One finding from one picture is a hint. The greens are measured on 9 photos and 2 scenes; the rest of this page is judgement.
