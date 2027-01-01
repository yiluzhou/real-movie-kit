# One experiment first, then the repair

Two wrong explanations in a row cost more than one small test that decides. So before anything is repaired: the experiment that separates the causes. And before a subject gets a film: its riskiest three seconds, small and grey.

The idea of both comes from [film-realism-workflow](https://github.com/mizunoreisuke/film-realism-workflow) by mizunoreisuke (no open licence, so only the idea is used; the cases and tools are ours). **(T)** = happened or was tested in our own films; the rest is craft.

1 What one sees and the test that tells why - 2 four tests for any case - 3 how round is round enough - 4 three seconds before a subject gets a film

## 1. What one sees, and the one test that tells why

| one sees | do only this | what the answer means |
|---|---|---|
| a round thing with corners | `tells`, line `corner`; or `clay ... --light` with the light behind it | (T) corners stay in the grey picture: too few segments. Gone: the shading, not the shape |
| a shine that jumps while something moves | everything grey, gloss 0.2, one long narrow light carried past in 24 pictures | it jumps at the same place of the thing: joint, normals. It runs smoothly: the surface pattern was to blame |
| a thing slides in the hand, on its hook, on its shelf | print the touching point in the coordinates of what carries it, picture by picture | it stays: only the shadow is missing. It wanders: wrong pivot, or handed over in the wrong picture |
| plastic | everything round it one grey, one large soft light | shine equally wide everywhere: the gloss never changes. A hard line on every edge: no rounding |
| eyes like stickers | turn only the head | the reflection turns with it: painted on. It stays towards the window: right |
| a wheel that floats | a mark on the rim, a mark on the road, from the side: way / radius = angle | not equal: it slides. Equal: contact shadow missing, tyre does not sag (15 to 25 mm) |
| something sinks into the floor for a moment | list the lowest point of each part, picture by picture | (T) a dog's nose went 17 mm into the floor in the half second in which it bowed; no still would have shown it |
| a lying body that floats | how high is the underside over the floor, part by part | (T) breast 2 to 3 cm in the air, elbows 2 cm in the floor: the sun shone through under a dog that lay "well" |
| a rope or lead suddenly straight | both ends and the spare length as numbers | shorter than the distance: too short, or let go too early |
| background like a painted board | first and last picture of the camera's way, one over the other | nothing shifts against anything: it needs layers at different distances |
| grain that crawls | nothing moves, ten pictures with the same seed, ten with changing seeds | crawls with the same seed too: two surfaces in one place, or a lamp. Only with changing ones: more samples (`enough`) |
| worms on a surface | switch off one after the other: noise filter, sharpening, the finest relief | the step at which they vanish is the cause |
| light that blinks | the raw pictures beside the finished film | also in the raw ones: lamp, simulation, too few samples. Only in the film: filter, automatic exposure, encoder |
| a cut that stutters | eight pictures before and after it, the sound wave below | one picture twice, a wrong length, the tail of a sound cut off |
| the film is paler or darker than the picture | one picture out of the film beside the same one from Blender | (T) colour range written wrongly (full instead of tv), or the look applied twice |
| the story is not understood | without sound, one line for every shot by somebody who knows nothing | (T) found two story faults in a finished short film; one more look in motion showed that the main figure was out of the picture for two seconds |

**A repair counts only when nothing else got worse.** Same shot, same pictures, before and after (`two_versions`, skill `edit`); one new fault: take it back.

## 2. Four tests that decide in any case

1. **Only this part, in one flat glowing colour, without pictures.** What is still visible is shape; what is gone was surface or light. Quick form: `clay ... --light`.
2. **A ray along the axis of the place, listing by NAME everything it hits.** "The hole is blocked" is answered at once.
3. **Render the old version again.** Half of the "new" faults were there before.
4. **Turn the suspect the WRONG way.** If the fault does not grow, it is not the cause.

(From the failure reports of [img2threejs](https://github.com/img2threejs/img2threejs), Apache 2.0.) Then one fault a round, the largest first, outline before gloss. Better: keep. The same or worse: take back and write down what that rules out. A check that could not see says "not measured", never "good".

## 3. How round is round enough

A circle of radius R pixels drawn with n straight pieces lies R x (1 - cos(180 / n)) beside the true one. Below 0.15 pixels nobody sees it, from 0.4 on one does (`tells` uses that).

| radius in the 4K picture | 50 | 100 | 200 | 450 | 900 | 1900 |
|---|---|---|---|---|---|---|
| pieces needed for 0.15 pixels | 41 | 58 | 82 | 122 | 173 | 251 |

Smooth shading hides the facets inside, never the outline. Edges that are cut, folded or forged stay edges.

## 4. The three seconds to test before a subject gets a film

Take the touch that can go wrong, small and grey, before any surface is made.

| subject | film this | look at |
|---|---|---|
| person | hears something, turns the head, lifts a cup | eyes, then head, then shoulders; the cup leaves the table only when the fingers are closed |
| person who comes home | opens the door, steps in, closes it | (T) the door passes through a foot; the hand on the knob; light on the floor changes with the door |
| animal | stands, one step, stands; and: lies down | weight on the paws, tail ends last; (T) belly on the floor, elbows not in it, nose not in it |
| machine | touch, unlock, come free, swing back, from two sides | what carries the weight in each picture |
| car | front wheel over a joint in the road, then brakes | the body nods, the sound has a tail |
| street, shop | sideways past the window | inside and outside shift differently |
| cockpit, train | four seconds of a slow turn, without any shaking | the frame of the window against the clouds |
| wind | one gust | trunk, branch and leaf each in its own time |
| water, dust, rain | where it starts and where it lands | nothing before its cause; drops stay in the world, not on the camera |
| space | two things of different weight let go at once | they fall alike; slow motion is not low gravity |
