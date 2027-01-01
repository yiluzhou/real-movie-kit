---
name: browser
description: Films made with browser graphics (Three.js, WebGL, WebGPU, canvas, any HTML or SVG page), picture by picture in real 4K, with the motion blur, soft light and exact clock of a film camera, drawn on the processor or on a card. Use when a page, a Three.js scene or a canvas animation shall become a video, when wild nature, water or millions of leaves are too slow in Blender, when a web page has to be opened invisibly and photographed or checked, when a page needs WebGPU but the graphics card belongs to somebody else, when a Three.js picture looks flat, washed out, stripy or "floating", when code from memory does not work with Three.js 0.188, or when the question is Blender or Three.js.
---

# Browser

A page that is filmed is not a page that runs: nothing follows the clock of the computer, every picture is computed for its own second, and each picture is the **mean of many short looks through an open shutter**. That gives real motion blur, a real lens opening and, with lamps that wander from look to look, soft shadows that no shadow picture has. Speed is the reason to come here: a 4K picture in 1 to 3 seconds where Cycles needs minutes. Light is the reason to stay in Blender.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show frames          # the manual of a tool; run NAME ... starts it
python "$KIT/kit.py" get node-modules                                      # once: shows what it would fetch (45 MB); --yes after the user has agreed
```

## Order of work

1. **Is the browser right at all?** [references/blender-or-browser.md](references/blender-or-browser.md): nature, water, crowds of small things, pages and screens yes; glass, metal, rooms, people close up no. In doubt one still of each beside a real photo.
2. **Copy the example** [examples/still_life.js](examples/still_life.js) with its page [still_life.html](examples/still_life.html). It has everything a film page needs: real lens, exposure in the lights, wandering sun and sky, movement from the time alone.
3. **Read [references/threejs-r188.md](references/threejs-r188.md) before writing from memory.** Much of what one remembers about Three.js lights, shadows and colour is no longer true, and often nothing warns.
4. `build` packs page and Three.js into one file. `frames ... --size 1280x720 --from 1 --to 1` draws one picture on the processor: look at it at full size.
5. Every 12th picture small, in a row: does it move as planned, does something pop?
6. Then the film in 4K: into a folder of single pictures with `--go-on` if it is long, so that it can be stopped; on the card only when it is free.
7. Sound, cut and colour as for every other shot (skills `audio`, `edit`, `look`).

## Which tool

| you want | use |
|---|---|
| to pack a page and its packages into one file | `build PAGE.js [OUT.js]` |
| a film of any HTML, SVG or CSS page that offers `window.at(seconds)`, `seekTo` or `film.frame` | `frames PAGE.html OUT.mp4`; without motion blur |
| a film or single pictures of a Three.js page, real 4K, true motion blur | `frames PAGE.html OUT.mp4` or `OUT_FOLDER` |
| to open any page invisibly, take a picture, ask it something | `page_look FILE.html OUT.png --js "..."` |
| the same for a page that needs WebGPU, without the graphics card | `page_look_gpu PAGE.html OUT.png` |
| the camera for a flat film on a 2D canvas, with motion blur | `studio/flat.js`; example `ice_floats` (skill `graphics`) |
| the camera for a page with WebGLRenderer, with WebGPURenderer | `studio/picture.js`, `studio/picture_gpu.js` |
| sun, sky and ground with soft, true shadows | `studio/wander.js` |
| the earth, lands, routes, a camera that flies | `studio/globe.js`; ready film: `map_film` (skill `graphics`) |
| shadow pictures without a hand-set bias in shaders of your own | copy from [examples/shadow_two_planes.html](examples/shadow_two_planes.html) |
| a filmed gorge, a set to walk through, skies, screens | `ravine_film` (skill `nature`), `walk` (`start`), `sky` (`light`), `screens` (`things`) |

`studio/...` are the files in `scripts/src`; `build` finds them by that name.

```js
import * as THREE from 'three';
import { picture } from 'studio/picture.js';
camera.filmGauge = 36; camera.setFocalLength(35);                       // a real lens on 36 mm film
picture({ renderer, scene, camera, at(t) { ball.position.x = 0.25 * t; }, focus: 2.4, stop: 2.8 });      // focus 0 = sharp from front to back
window.READY = true;                                                    // frames waits for this word
```

## Rules for a page that is filmed

- **Only `t` moves things.** No `Date`, no `performance.now()`, no `requestAnimationFrame`, no `Math.random()` without a seed, nothing that is carried from picture to picture. Then any picture can be made alone, again, and by several programs at once. Test: the same picture twice must be the same file.
- Whatever needs a past (water, cloth, particles) is run up from a fixed start, or stored beforehand.
- Wait for every picture and font before `READY`: `await document.fonts.ready`, `await loader.loadAsync(...)`. Otherwise metal looks white and letters change their shape in picture 2.
- When lights are in lux, the exposure goes into the lights (`k = 1 / (1.2 * 2 ** EV)`), never into `toneMappingExposure`.

## Numbers to hold on to

| | |
|---|---|
| looks for each picture | 16 for motion blur; 64 for a test with `wander`, 128 and more for a film |
| shutter | 0.5 = 180 degrees, as in films; 0 looks like a game |
| time on the processor (10 cores) | 1280 x 720, 128 looks with `wander`: 11 s a picture |
| time in 4K on an RTX 3090 | a bench 0.7 s (16 looks), a gorge 1.3 to 2.4 s (6 looks) |
| white | a white matt wall needs 3.14 lux of `DirectionalLight` |

## What goes wrong

| sign | cause | cure |
|---|---|---|
| things float, a bright ring under a ball | the far side of things throws the shadow | `shadowSide: THREE.FrontSide`, small `normalBias` |
| every shadow equally soft, no dark under the table | Three's shadow picture; the environment throws none | `wander` |
| stripes on sunlit walls | bias too small for this angle | `normalBias` of 1.5 texels; own shaders: both planes |
| pale, washed out beside Blender's shots | three's AgX is paler than Blender's | hand over pure light and develop both alike (threejs-r188.md, section 3) |
| glints turn black, a grey ball much too dark | raw lux in a half float picture, looks cut at 64 | exposure into the lights |
| fine floor patterns vanish at middle distance | `anisotropy` is 1 | set it to the maximum |
| movement stutters or differs from run to run | something follows the computer's clock (`time` in shaders, `Timer`, a library) | `picture_gpu.js`; move it from `t` |
| the saved picture is empty | the canvas is read later than it was drawn | read it in the same breath |
| a page with WebGPU takes the graphics card by itself | the browser gives it the strongest adapter | `page_look_gpu`, or `forceWebGL: true` |
| glass or metal looks drawn | that is the limit of this way | Blender |

## Limits

Tested with Three.js 0.188.0, Chrome 159 and Node 25 on Windows 11; on Linux and macOS not tried. The software adapter of Chrome draws right, but slowly. `picture_gpu.js` has no lens opening yet. `wander.js` lets light go from the ground to things, not from thing to thing. Real-looking rooms, glass and faces do not come out of this skill.

## Tests

`python kit.py test browser`: motion blur, lens and repeatability against formulas; soft light against formulas; WebGPU pages; `page_look` and the shadows of the example. All on the processor, about 90 s together.

## Sources

Three.js (MIT), Playwright core (Apache 2.0), esbuild (MIT). The idea of adding up many looks through the open shutter: Teddy (@teddyaisi), "How to Make Realistic 3D Scenes". `threejs-r188.md` after threejs-skills by CloudAI-X (MIT), checked here. Shadows along both planes: Ashen Engine by Nick (Apache 2.0). Outside projects for the browser: [resources/browser.md](../../resources/browser.md).
