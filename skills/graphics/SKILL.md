---
name: graphics
description: Films made of graphics instead of filmed or filmed-looking pictures - explainers, diagrams, maps with routes, charts, product and app launch films, screen and terminal walkthroughs, moving words, whiteboard and paper looks, a still picture in which rain or flags move, wide for YouTube and upright for Shorts, Reels and TikTok. Use when somebody wants an explainer video, motion graphics, 2D animation, an animated infographic, a launch video for a tool or a repository, a video without footage or a face, "like the big explaining channels", or when words on the screen are cut off, too small, over each other or gone too soon.
---

# Graphics

A graphics film is not a row of slides that fade. **Every idea becomes a thing that does something**, one at a time, and the words only name it. It is drawn by a page whose only input is the second: so every picture can be made again, in any size, wide and upright, sharp in 4K, for nothing.

![The example: wide and upright from one page](references/ice_floats.jpg)

`examples/ice_floats.js`, 150 lines, one page for both shapes, drawn by the processor in a quarter of a second a picture in Full HD.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show words_fit          # the manual of a tool; run NAME ... starts it
python "$KIT/kit.py" get node-modules                                         # once: shows what it would fetch (45 MB); --yes after the user has agreed
```

![A way from London to Iceland, drawn by map_film](references/map.jpg)

## Order of work

1. **One sentence:** "The viewer sees [thing] do [action] in [place], and understands [idea]." If only cards, arrows and glowing boxes come to mind, the sentence is not finished.
2. **Words first** (skill `story`, page [explaining-hard-things.md](../story/references/explaining-hard-things.md)), then the voice (skill `audio`), then the pictures: they take their length from the sound.
3. **Choose one look and write it down** before drawing: [references/looks.md](references/looks.md). Two or three stills in different looks for the user, one key moment, no more.
4. **Six stills of the whole film as small as stamps, side by side.** Without the words: does one still see what happens?
5. Build it from [examples/ice_floats.js](examples/ice_floats.js). One function of `t`, no clock, no chance without a seed.
6. `words_fit PAGE.html --seconds N --size 1920x1080,1080x1920`: words cut off, over each other, too small, gone too soon.
7. `frames PAGE.html OUT.mp4 --size 1280x720` (skill `browser`): look at it in motion, with sound. The user says yes. Then 4K.
8. Sound and joining: `cutlist` (skill `edit`). Cover, upright version, description: skill `publish`.

## Which tool

| you want | use |
|---|---|
| a flat film on a canvas, with motion blur | `studio/flat.js` and `frames` (skill `browser`) |
| any HTML, SVG or CSS page as a film in 4K | `frames`; the page offers `window.at(seconds)` |
| to know whether the words fit, in both shapes | `words_fit` |
| a map that moves: globe to one land, ways that grow, lands that take colour | `map_film` |
| (a complete map film to copy: [examples/map_iceland.json](examples/map_iceland.json)) | |
| a program in the browser: gliding cursor, real clicks and typing, going near | `screen_demo` |
| clay, flat cartoon colours with an outline, in Blender | `handmade` (skill `cartoon`) |
| one graph that grows and cannot lie | `graph` (skill `edit`) |
| how things come, go and land | page [titles-numbers-motion.md](../edit/references/titles-numbers-motion.md), `eases` |
| a phone, a laboratory screen, a terminal in a filmed-looking scene | `screens` (skill `things`) |
| real things with depth, glass, metal in an explaining film | Blender with skills `light`, `things`; or Three.js with `wander` (skill `browser`) |
| a place that really exists, as a relief | `land` (skill `places`) |
| small sounds for titles, lines, numbers | `sfxkit` (skill `audio`) |
| a still picture in which only some things move | [references/living-still.md](references/living-still.md) |

## Rules that carry

- **One new thing at a time**, in the order in which the voice names it. Hold still .8 to 1.2 s after the thing that matters.
- **The heading says the finding** ("Frozen water takes 9 % more room"), not the subject ("Density of ice").
- **Names stand at their thing**, no legend. One colour has one meaning in the whole film; red and green never alone: a word or a shape says it too.
- **Words: one phrase and one short line beneath, no more.** No small capitals above every heading, no "01 / CHAPTER", no frames and corner marks.
- **Light is a choice.** Dark blue with neon is what every machine makes. Take the light from the subject: a museum by day, paper under a lamp, the sea at evening.
- **The camera moves to show size or a new relation,** otherwise it stands.
- **True to the thing.** A line drawn on a map that only means "influence" says so; a made-up number says "example"; a source stands on the screen where its number stands.
- **Shape the page twice.** Upright is no cut-out of wide: what lies side by side goes one above the other, letters grow, words stay out of the top 15 %, the bottom 22 % and the right 15 %.

## Turning an idea into something that happens

| the idea | what one sees |
|---|---|
| cause and effect | the first thing touches the second; the line grows first, then what it causes |
| before and after | the same camera, the same place, one thing changed |
| growth, collapse | things one can count that pile up or fall; or one line, with its end marked |
| very large, very small | something from the kitchen beside it, then equal steps in proportion |
| where the money, the water, the time goes | one amount that is divided, the pieces stay as large as they are |
| a place on earth, a route | `map_film`: from the whole to the spot in one move; only one route lights up at a time |
| what is inside | the thing works once, then it opens (page on taking apart in `titles-numbers-motion.md`) |
| a program, a command | the real screen, large, one action, the cursor arrives before the click |
| chance, risk | a hundred dots, each one a person; some change |

## What goes wrong

| sign | cause | cure |
|---|---|---|
| looks like slides | everything arrives, rests, leaves; nothing leads to the next | go into the next scene through a thing of this one |
| looks like every machine-made film | dark ground, glow, three cards, all centred | the list "looks machine-made" in `titles-numbers-motion.md`; a look from the subject's own world |
| one reads instead of listening | the sentence being spoken stands on the screen | two to six words that the voice does not say |
| letters change their shape after the first pictures | the font came late | `await document.fonts.ready` before `READY` |
| a picture differs from run to run | `Math.random()`, `Date`, a library with its own clock | only `t`; CSS animations are set by `frames` itself |
| thin lines shimmer | narrower than a pixel in the small version | two pixels at the final size, not at the test size |
| a label lies on its drawing | `words_fit` knows words, not drawings | look at the stills, in both shapes |
| right in the wide film, cut off upright | the page was only made narrower | two arrangements in one page, chosen by the shape |

## Limits

`words_fit` sees HTML, SVG and 2D canvas, no letters inside Three.js or pictures. Measured here: the example in both shapes, pages with built-in faults. The recipes of [looks.md](references/looks.md) are read and arranged, not all drawn by us. No look needs the name or the sign of a channel, and none should carry it.

## Pages

- [references/looks.md](references/looks.md): twelve families of looks with what makes each one work, and what breaks it.
- [references/living-still.md](references/living-still.md): one large still, a fixed camera, and layers that move.

## Sources

[explainer-video](https://github.com/doorlessai/explainer-video) by doorlessai (MIT): a thing that does something instead of a card, the test without words, the boxes of all words in both shapes, families of looks. [AI-Video-Workflow](https://github.com/mizunoreisuke/AI-Video-Workflow) by mizunoreisuke (MIT): the living still. [OpenFilm](https://github.com/openfilm/openfilm) (MIT): a page per shot, a picture that depends on nothing but its second. Told in our own words; all code here is own. Outside projects: [resources/graphics.md](../../resources/graphics.md).
