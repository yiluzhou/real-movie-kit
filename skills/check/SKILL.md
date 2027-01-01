---
name: check
description: Finds what gives a film away and what has gone wrong in it, before and after the long render. Names in a Blender scene what looks computer-made (things that float, razor edges, plastic surfaces, flat light, wrong sizes, two surfaces in one place, glass inside out), checks what the renderer will really get, how many samples are enough, and in finished pictures what blinks, jumps, crawls or is missing for one picture, and mends single ones. Use when a render looks fake and nobody can say why, before every long render, after every correction, when something flickers, flashes or floats, when a viewer's remark has to be turned into a cause, when a finished film is to be looked through for mistakes, and when a helper with fresh eyes shall judge it.
---

# Check

Three ways of looking find different faults, and none replaces the others: **a program** that measures the scene, **your own eyes** on pages made from the finished film, and **somebody who has never seen it**. In one film a checking program and a look at the finished pictures each found faults the other had missed.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show tells          # the manual of a tool; run NAME ... starts it
```

## Order of work

**Before the render (minutes, no graphics card)**

1. `tells` on the scene: correct A, look at B, one at a time.
2. One picture in full size beside three real photos of such a place. The list of `tells` may be empty and the picture bad.
3. `shots_measure`, `shots_check` (skill `camera`) for a film with several shots.
4. `enough`: how many samples. `scene_check`: missing pictures, live simulations, pictures that depend on their forerunners.
5. **Fresh eyes**: one full-size picture of every shot to a helper without any history, [references/fresh-eyes.md](references/fresh-eyes.md).

**While it renders:** every sixth picture first, look at all of them, then the rest. `one_picture` again and again on the growing folder.

**After it**

6. Three viewings of every shot, `viewings`, one job each: only the subject (weight? slides? jumps?), then everything but the subject (blinks? pops? crawls?), then the sound (what causes it?).
7. The finished film from cut to cut: [references/find-glitches.md](references/find-glitches.md).
8. After a correction the shot **and both its neighbours** again. Corrections are where new faults come from.
9. Say what you measured, what you looked at, and what you did not check.

## Which tool

| question | use |
|---|---|
| what gives this picture away as computed? | `tells` |
| what will the renderer really get? | `scene_check` |
| how many samples, so that walls do not crawl? | `enough`; two finished versions compared: `flicker` |
| does something blink, jump, stand dead, or sound without a cause? | `viewings` |
| is something black, missing or doubled for ONE picture? | `one_picture` for small things beside quick movement; `picture_gate` (skill `render`) for a whole folder in minutes, it also sets the bad ones aside |
| can I make that one picture out of its neighbours? | `mend test`, then `mend make` |
| does the finished film hold every picture, in order? | `film_vs_pictures` |
| which light is it that is too bright? | `lights_apart` (skill `light`) |
| shape or surface? did my change arrive? | `clay --light`, `takes changed` (skill `start`) |
| does a door, lid or arm hit something on its way? | `sweep` (skill `things`) |
| do people stick in furniture? | `touch` (skill `places`) |
| covered faces, jump cuts, people or things that vanish | `shots_check`, `film_pages` (skill `camera`) |
| is the sound in time, whole, owned? | `sync`, `sound_faults`, `owners` (skill `audio`) |
| is the new version still the film that was approved? | `same_film`, `two_versions` (skill `edit`) |
| like a real photo? | `ruler`, `greens`, `row` (skill `look`) |
| what does a viewer's remark mean ("too bright", "blurry", "too fast")? | [references/what-a-note-means.md](references/what-a-note-means.md) |

## What one says, what it is, what cures it

| one sees | `tells` calls it | cure, one at a time |
|---|---|---|
| it floats | floats | look at every place where two things touch; sink it by 0.5 to 1 mm |
| it looks like plastic | plastic, razor, colour | gloss that changes by 0.1 to 0.2 over the surface, edges rounded by 1 to 2 mm |
| a round thing has corners at its outline | corner | more segments, the line says how many times as many; smooth shading does not help there |
| the light is flat | light | one main light, halve the rest, let shadows be dark; close the room, no world of one colour |
| the size is wrong | size | put a person of 1.75 m beside it (`clay`) |
| the camera is a robot | camera | walking speed, eye height, ease in and out, a hand |
| strange squares, a patch that wanders over a paper | double | two surfaces in one place: move one by 2 mm |
| the same stain again and again; blurred up close | photo, twins | second photo, slow noise, larger photo; turn each copy |
| glass or water like jelly, dark, inside out | shell | its skin has a hole or looks inward: close it, Recalculate Outside |
| an advertisement: too green, too blue, too clean | (eye) `greens` | a third of the colour out of the greens only; ground with traces |
| evening sky over a midday ground | (eye) | clouds facing the sun must be as bright as a sunny sidewalk or brighter |

**"It looks fake and I cannot say why."** Add nothing. Compare with three real photos of such a place and choose three differences: one in shape, one in surface, one in light. Change one after the other from the same camera with the same exposure; what makes it worse is taken back. Nothing found? Mix your picture among real photos of the same size and ask a helper which one is computed and **what gave it away**: use the answer, not the score.

## Numbers to hold on to

| | |
|---|---|
| noise that crawls (`soft`, `blotch`), of 255 | below 0.35 nobody sees it, 0.5 passes, above 0.8 walls boil |
| a round outline beside the true curve | below 0.15 pixels invisible, from 0.4 on seen |
| sound against picture | noticed when 45 ms too early or 125 ms too late |
| rounds of correction | stop when a round brings no new line, or after four |
| flashing | never more than three flashes a second on a quarter of the picture: it can harm people with epilepsy (WCAG 2.3.1) |

## What goes wrong with checking

| sign | cause | cure |
|---|---|---|
| "the numbers are fine", and the user sees the fault at once | a program only finds what somebody has taught it | steps 5 to 7 are not optional; what the eye finds goes into the tool, with a test |
| `tells` stalls for many minutes | trees whose leaves are single copies | `--not "TREE_*"` |
| a page looks fine at a glance | a fault of 20 pixels in a small picture | write one line for every cut before going on; pieces in full size |
| the fault is "meant to be so" | that is where faults hide: a figure 0.5 m deep in a haystack was ticked off as "bursts out of it" | whatever is deeper than 0.10 m in something solid or faster than 2 m/s without running is looked at as a row of pictures first |
| empty world, half the things missing, no error | main memory was short, Blender drops shapes silently | look at the first picture of every program that starts; a file suddenly much smaller than its neighbours |
| one picture black in a shot in which nothing moves | on the card, a thing that came to rest (seen several times, cause not proven) | let it creep invisibly; `mend` the picture |
| two reviewers agree and are wrong | they make the same mistakes | look at the place in full size yourself |

## Pages and sources

[references/find-glitches.md](references/find-glitches.md): how to look through a film, step by step, and which tool finds which fault. [references/fresh-eyes.md](references/fresh-eyes.md): the text for the helper. [references/what-a-note-means.md](references/what-a-note-means.md): from a viewer's sentence to its cause. [references/giveaways.md](references/giveaways.md): lawn, trees, house, door, floor, furniture: what betrays each. [references/check-a-thing.md](references/check-a-thing.md): is a thing built right, surfaces, gates for larger projects.

`scene_check` and `giveaways.md` stand on headless-cinema (MIT). The three viewings and the sentences for a bad render follow an article by Brucky. Glass shells after blender-skills (MIT), outline corners after film-realism-workflow (idea), "one picture with two seeds" after cinematic-city-blender (MIT). Outside projects: [resources/check.md](../../resources/check.md).
