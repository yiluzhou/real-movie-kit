---
name: start
description: From the first wish to the finished film, for every kind of video. Open this skill first when somebody wants a film, clip or video made: one that looks as if a real camera had recorded it ("like a real movie", "photoreal"), an explainer, science or product film, a cartoon or a song, a vertical short, or a cut of their own footage. Says which kind needs which skill, which questions to ask, the order of work, when the user decides, what is possible, how long it takes. Also when a render looks fake, like plastic, like a game, and nobody can say why. Shows a set as a grey model with a person in it and as a page to walk through, and lets the user choose between versions by tapping.
---

# Start here

**Which kind of film is it?** Explainer, graphics, product film, cartoon, song, filmed talk, living picture, upright short: [references/kinds-of-film.md](references/kinds-of-film.md) names the skill to read and what decides there. Brief, order of work and habits on this page (sections 2, 3, 6) serve all of them. The rest is about the hardest kind, the film that looks recorded.

A film looks filmed when three things are true: **the light has real numbers and one place it comes from, somebody could stand where the camera stands, and everything in the picture has a past.** None of them costs rendering time. So most of the work happens before the first good picture, in steps of minutes, and the user sees every one of them.

![The same table: as one usually begins, and after working through the skills](references/kitchen.jpg)

Left `examples/kitchen_before.py`, right `examples/kitchen_after.py`, made by an agent that had never seen the skills, in half an hour, processor only. Against real photos (tool `ruler`) 3 of 9 points fitted before, 8 of 9 after. An old laboratory bench went from 4 to 9 (`examples/bench.py`). Food and towel: NVIDIA SimReady Assets (CC BY 4.0); table: Poly Haven (CC0).

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."
python "$KIT/kit.py" doctor                       # what is on this computer, what is missing (setting up: docs/SETUP.md)
python "$KIT/kit.py" find rain on a window        # tools, pages and outside projects for a wish in plain words
```

## 1. Before planning: say what is possible

| wish | way | say it plainly |
|---|---|---|
| rooms, things, machines, vehicles, a laboratory, weather, space | Blender with skills `light`, `things`, `places` | very good, also close up |
| a furnished room | rooms made by professionals (`places`) | looks like a photo at once; the maker must be named |
| rainforest, water, wild plants | `nature`, `browser` | excellent, real 4K in seconds a picture |
| a real valley, mountain or town from the air | measured land (`places`) | good from about 200 m away; the ground at our feet has to be built |
| **a place that exists, and only the impossible thing is 3D** | the user films 10 to 20 s with a phone, `footage` lays the thing in | the surest way of all to a film that looks filmed |
| a photo as a place; photos or a slow walk as a set | `footage` | the camera moves some centimetres in one photo; many photos give a set in which nothing moves |
| people who walk, sit, talk, drink, carry | `people` | believable up to a third of the picture height, half when they move and are not the subject; from behind or half from behind, in clothes that fold; in bright daylight not nearer than 6 m |
| a dog; fur on other animals | `animals` | taken for real at middle distance, from the side up to two thirds of the picture height |
| a memory, "how it was done before" | an old camera (`look`) | there even faces pass up to half the picture height |
| **faces, hands, talking people close up** | not from code | three honest ways: tell it without them (hands leave the picture, backs, shadows, voices), somebody films them (`footage`), or an AI video model (`ai-video`) |

**Time, soberly.** One minute of film is 1,440 pictures. A furnished room in 4K took 1 to 4 minutes a picture on one RTX 3090: one to four nights for a minute of film. So: few, long, well chosen shots, and one full-size picture measured before a length is promised. What other agents needed: [references/films-made-by-agents.md](references/films-made-by-agents.md).

## 2. The brief: six questions and the medium

Never "photorealistic, cinematic, 4K": such words decide nothing. Say what one would tell a friend about a photo.

    PLACE   where exactly, time of day, weather            CAMERA  where does the person stand who films, how high, how does it move
    EVENT   the one thing that happens                     LIGHT   main source, its colour, what it hits, where it lands the second time
    WEAR    what is old, wet, broken, used, mended         END     length, size, sound
    MEDIUM  who recorded this, with what, for whom (a visitor with a phone, a news team of 1926, a crew with a tripod)

- Details in the words of those who know the place (architect, sailor, chemist), not of a program: "moss only on the ledges that look up", not "noise texture".
- Ask only what the user alone can know. Everything else: propose it.
- Then give the shot in **five lines** and name **the part most likely to look fake**. Wait for the yes.
- **Ordinary beats pretty.** The place of a real person, something dark or near in the foreground, a larger room behind. A whole building, car or machine at middle distance in clean even light looks like an old computer picture however long one works on it: go nearer, cut it off, put it partly in the shade.

## 3. Order of work

Every step ends with something the user can look at. Five lines are changed in seconds; after the long render everything has to be drawn again.

| | step | with | the user decides |
|---|---|---|---|
| 1 | brief: the questions above, five lines, the riskiest part | this page; `story` | **yes** |
| 2 | study: 5 to 10 real photos of such a place; write down ten details to copy, how the thing is really built, how it ages and gets wet | eyes, web; photos only for measuring | |
| 3 | grey model with a person of 1.75 m: first, middle, last picture and the camera move; then the true patch of sun with the actors moving, .2 s a picture | `clay`, `sunplan` (`light`), `camera` | **yes** |
| 4 | walk through the set, choose lens and place of the camera | `walk` | if the set is large |
| 5 | light and camera in real numbers | `light`, `camera` | |
| 6 | surfaces and things with a past: scanned first, by hand only what is missing | `things`, `places`, `people` ... | |
| 7 | what gives it away? Correct the list, then look at one 4K picture, pieces at full size, beside a real photo | `tells` (`check`), `ruler` (`look`) | **still picture** |
| 8 | small moving version **with sound**: what lets it live, three viewings, at most four rounds | [references/living-shot.md](references/living-shot.md), `audio`, `viewings` (`check`) | **yes** |
| 9 | long render as pure light: how many samples, scene check, every sixth picture first, look, then the rest | `enough`, `scene_check` (`check`), `record` (`look`), `render` | **yes, before it starts** |
| 10 | develop (exposure, air, calm walls, camera or film look), cut, sound, in seconds and as often as one likes | `look`, `edit`, `audio` | |
| 11 | look through the finished film; names into the description; publish only after a yes | `check` (page `find-glitches.md`), `things` (`library credits`) | **yes** |

**A shot that exists already and looks fake:** `tells`, the brief in five lines, then correct in this order: light, place, things; `row` (`look`) after each step. Light alone made by far the biggest step in our tests. Before a repair make the one experiment that tells the cause: [references/first-experiment.md](references/first-experiment.md).

## 4. The tools of this skill

```bash
python "$KIT/kit.py" run clay -P build.py -- OUT --move              # grey pictures in a row and the camera move
python "$KIT/kit.py" run clay SCENE.blend -- OUT --light             # all in one grey under the film's own lamps: is it the shape or the surface?
python "$KIT/kit.py" run walk SCENE.blend -- SET.html --name "Old laboratory"
python "$KIT/kit.py" run takes keep tries "warmer" OUT.png --with build.py --set ev=12
python "$KIT/kit.py" run takes page choose.html "The kitchen" "Light=morning" a.png "Light=noon" b.png
```

- **Under every grey picture write one line: what does a viewer notice first?** If it is not the subject, move the camera or the things, never repair it with light. What is boring in grey stays boring in colour.
- **Take a page of `takes` whenever the user shall choose** (light, height of the camera, with and without a thing): all pictures in the same spot, changed by tapping, each with a number. Side by side nobody sees small differences.
- `takes changed A B` answers "the edit never arrived", "the camera moved", "the light changed by x stops", or names the places. Look at it before believing that a change did something.
- Build scripts must not quit Blender and must not render by themselves; then every tool can be put behind them: `run NAME -P build.py -- ...`.

## 5. Which skill when

| | |
|---|---|
| `story` | opening, rhythm, narration, a film one likes taken apart |
| `camera` | shot sizes, lenses, moves, a hand or a drone, cuts and continuity |
| `light` | sun, sky, lamps, exposure in real units; where the patch of sun falls |
| `look` | pure light kept and developed later; colours, haze, film, phone, old tape; measuring against photos |
| `things` | free objects and surfaces, materials, screens, what falls, swings, opens |
| `places` | rooms, gardens, streets, real landscapes; floors, glass, dirt, lawn |
| `nature` | forest, water, wind, weather |
| `people`, `animals` | dressed people with recorded movement, a dog, fur |
| `footage` | real clips and photos: camera, sizes, sun out of the picture; laying things in; free footage |
| `audio` | recorded sounds, a narrator, sound in a place, mixing, finding faults |
| `edit` | one list that is the film, cutting, titles, graphs, comparing versions, export |
| `graphics` | explainers, maps, moving words, launch films, living stills |
| `cartoon` | figures, songs for children, words that light up |
| `check` | what gives it away, faults in movement and cuts, fresh eyes |
| `render` | samples, noise, several PCs, stopping and going on |
| `browser` | films with Three.js; when it beats Blender |
| `ai-video` | when a video model helps, steered by a grey preview |
| `publish` | cover, upright version, title, description, names, what platforms ask |
| page [films-made-by-agents.md](references/films-made-by-agents.md) | real examples with time, cost and how they were organised |

## 6. Working habits that paid off

- **Versions: v1, v2, v3, never over an older one.** After each a line in a PLAN.md beside the film: what changed, what is still weak. Another agent must be able to go on from there.
- **Look at every picture, not at the log.** When main memory is short, Blender drops shapes without a word and shows an empty world.
- **One change at a time**, same camera, same fixed exposure, a picture each time. What makes it worse is taken back.
- **Small first.** Tiny pictures on the processor answer most questions; a graphics card is needed only for the long render. Ask who else is using it.
- **The first three seconds of a new subject** (a person who opens a door, an animal that lies down) are filmed small and grey before any surface is made: table in `first-experiment.md`.
- **Limit every round** (minutes, number of pictures). At the end show the strongest version and say what is still weak.

## 7. What goes wrong

| sign | cause | cure |
|---|---|---|
| a day of work on surfaces, still fake | the light has no main source, or the camera stands where nobody could | back to step 3; half a step back, something near in the foreground |
| the user wants a change after the long render | they never saw it moving with sound | step 8 is not optional |
| "better", but nobody can say what changed | several changes at once, exposure set to "meter" | `takes changed`, fixed `ev=` |
| beautiful still, strange film | stills hide time | two seconds of film early, `viewings` |
| everything new, clean, in line | made by hand in one go | scanned things, turn each a little, ask of every stain who made it |
| a picture goes out with a real brand, number plate or face in it | it was on a scanned thing or in a photo | look at every thing at full size before publishing |

## Pages

- [references/kinds-of-film.md](references/kinds-of-film.md): fifteen kinds of film, what to read for each, what is different from a film that looks recorded.
- [references/first-experiment.md](references/first-experiment.md): one test that tells the cause, for 16 things one sees; how round is round enough; three seconds to test before a subject gets a film.
- [references/living-shot.md](references/living-shot.md): from a good still to ten seconds that live, with sound; the small things that gave it away.
- [references/films-made-by-agents.md](references/films-made-by-agents.md): real examples with time and cost.
- Examples to copy from: `kitchen_before`, `kitchen_after`, `bench` (need objects, see their heads), `workshop` with `workshop_film` (a whole moving shot, nothing to fetch).

## Sources

The questions of the brief, the grey model with a person as ruler, one change at a time and the three viewings follow an article by Brucky (@danikkk_wqs); the medium as a question and "ordinary beats pretty" come from Muse Realism Studio (MIT); the experiment before the repair from film-realism-workflow (ideas only); `takes` from an idea of Ashen Engine (Apache 2.0). Numbers are our own measurements with Blender 4.5 LTS on Windows 11. Everybody: [CREDITS.md](../../CREDITS.md).
