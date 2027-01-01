---
name: light
description: Lights a film scene so that it looks recorded by a real camera. Sun, sky, windows and lamps in real units (lux, lumen, kelvin, EV, f-stop, ISO), where the patch of sun falls at which hour, skies with real clouds, dust in a beam, sunlight thrown through glass and water. Use when a render looks flat, plastic or "like 3D", when a room by day is too dark, when sun shall come through a window, when lamps, exposure or an HDRI have to be chosen, when a drinking glass throws only a dull shadow, or when the question is how bright something is in reality.
---

# Light

Light makes by far the biggest step from "3D picture" to "film picture". Three things do it: **real numbers** (then sun, sky, lamps and screens fit together by themselves), **one main light** one can point to, and **light that lands a second time** (walls, floor and ground give it back). Blender's own sky counts in thousands of lux; this kit uses that everywhere: 1 unit of light = 1000 lux, 1 W = 1000 lumen, 1 unit of glow = 1000 nits.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show real_light          # the manual of a tool; run NAME ... starts it
```

## Order of work

1. **Decide in words:** place, hour, weather, main source, what it hits, where it lands the second time.
2. **Grey preview with the true sun:** `sunplan` on the unlit scene. Move hour, window or camera until the patch of sun lies where the shot needs it. 0.1 to 0.3 s a picture.
3. **Real numbers:** `real_light.daylight()` or `overcast()`, lamps by name or lumen, then `camera(ev="meter")` as the last line of the build script. Read what it says: a real camera's ISO and the sharp zone.
4. **Measure:** `real_light ... audit meter ball --at x,y,z`. The grey ball gives the contrast between lit and shaded side in stops.
5. **Look at one test picture** beside three real photos of such a place (skill `look`, tool `ruler`). Correct one thing at a time, always with the same fixed exposure.
6. Only then extras: dust (`motes`), patterns behind glass (`caustics`), a drawn sky (`sky`, `sky_for_sun`).

## Which tool

| you want | use |
|---|---|
| sun, sky, lamps, windows, screens in real units; a light meter; exposure like a camera | `real_light` (module and command) |
| to see where sun and shadow fall before lighting anything, at any hour | `sunplan` |
| a downlight, wall lamp or street lamp with its real pattern on the wall | `real_light.ies()` with a lamp maker's IES file; 19 free ones: `get ies-lamps` |
| a sky with clouds for a given height of the sun, also moving | `sky` (drawn, CC0) |
| a photographed or drawn sky turned to your sun, in real lux | `sky_for_sun` (module) |
| one render, every lamp kept apart: brighter, warmer, off, without rendering again | `lights_apart` |
| bright patterns behind a glass, a bottle, water | `caustics` (module, NVIDIA card) |
| glittering dust in a beam | `motes` on light kept by `record` (skill `look`) |
| beams of light in the air, haze, fog | `develop --beam` (skill `look`): afterwards, in seconds |
| rainbows, prisms, lenses, gems | LuxCore: copy from `examples/luxcore_prism.py` |
| true sun for a real place and date | `land` (skill `places`) |

```python
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, real_light as rl
sun = rl.daylight(scene, elevation=27, azimuth=243)               # compass from above: 0 = the sun stands at +Y, 90 at +X
rl.lamp("Desk", "bulb", at=(1, 0, 1.2)); rl.panel("Window_behind", 16000, 8000, (1.1, 1.3), at=(.7, -2, 1.6), to=(.7, 1, 1.3))
print(rl.camera(scene, lens=35, f=16, ev="meter", kelvin=5200, focus=1.3)["say"])
# EV 11.4 (open shade, a dark cloudy day, sunset); 35 mm, f/16, 1/48 s, 5200 K: a real camera needs ISO 300. Sharp from 1.00 m to 1.93 m.
```

## A room by day

- **All walls, also the one behind the camera.** A window with depth: wall 12 to 20 cm thick, sash bars, sill.
- **Ground outside.** Without it no light comes from below and the ceiling stays black (measured: 61 lux against 52,651).
- **A second window in the shade** behind the camera, or the white board of film crews: contrast above 5 stops needs it.
- **Aim the sun:** the patch ends (top of the window - height of the table) / tan(elevation) inside the room. 1.3 m / tan 26 degrees = 2.7 m.
- Light portals in small windows calm the picture (skill `render`, page `engines-and-time.md`).
- `diffuse_bounces` 6 to 8 in rooms, 4 outdoors. Test: paint the sunlit floor red; the shaded wall must turn reddish.

## Numbers to hold on to

| | |
|---|---|
| contrast at the grey ball, in stops | 2 to 4 natural; room by day 3 to 6; **below 2 in a room by day = flat; below 1 = the "3D look"** |
| a household bulb | 800 lumen = 0.8 W in Blender, not 60 |
| haze (`dust_density`) | 4 fits real sunshine at every height of the sun; 2 very clear air; 8 milky |
| full sun, open shade, window without sun, evening living room | 100,000 / 15,000 / 500 to 5,000 / 50 to 150 lux |
| colour: candle, bulb, noon, grey sky, shade | 1900 / 2700 / 5200 / 6500 / 7500 K |
| patch of sun in the middle of the picture | fools the meter: start with `over=0`, then +0.1 to +0.3 |

The whole table (places, lamps, glowing things, metals, sizes): [references/real-numbers.md](references/real-numbers.md).

## What goes wrong

| sign | cause | cure |
|---|---|---|
| flat, "like an advertisement" | three soft lamps and a lit world; no light comes from somewhere | one main light, halve the rest, let shadows be dark, close the room |
| everything a little wrong, nothing findable | lamps in invented watts | `real_light ... audit` |
| two versions look equally good | exposure "meter" evened out the difference | compare with a fixed `ev=11.4` |
| sun twice too strong in the evening | haze 1, Blender's default | haze 4 |
| no patch of sun at all | roof or wall missing in the preview, or the window looks the wrong way | `sunplan --sun HEIGHT,DIRECTION` at several hours |
| burnt-out windows like in a game | view transform "Standard" or "Filmic" | `camera()` sets AgX, "Medium High Contrast" |
| the picture crawls although every still looks clean | too few samples for the soft light | `enough` (skill `check`), `develop --calm` (skill `look`) |
| a drinking glass has a dull grey or black shadow | Cycles does not find the paths through glass | `real_materials.sun_through(material)` (skill `things`, any computer); bright patterns as well: `caustics` |
| sparkling dots beside a glass | Cycles' own caustics are on as well | `caustics.throw` switches them off |

**Beams, haze, dust, lens flare** are seasoning. Make a clip with and without and let the user choose; most scenes are better without.

## Limits

`real_light` and `sunplan` are tested in Blender 4.5 LTS; in 5.x the sky has other names (`MULTIPLE_SCATTERING`), run `kit.py test light` first. `caustics` needs an NVIDIA card and handles one flat surface at a time. A 4K panorama is too soft for a shot that shows mainly sky.

## Sources

Numbers from Google's Filament documents (Apache 2.0) and the articles "Exposure value" and "Lux" of Wikipedia, checked by own measurements in Blender. Skies: Cloud Atlas by Michalogene (MIT). Light patterns: Mitsuba 3 (BSD-3), judged by LuxCore (Apache 2.0). Outside projects for light: [resources/light.md](../../resources/light.md).
