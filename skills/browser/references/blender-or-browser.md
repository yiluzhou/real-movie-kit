# Blender or browser graphics?

Both were tried with the same things (December 2026). "9 of 9" counts how many measures of brightness, colour and detail lie where real photos of such places lie (`ruler`, skill `look`).

![The same bench in both](blender_and_browser.jpg)

*The same shapes, the same sun. Things: microscope, chemistry set and table from Poly Haven (CC0), plaster from ambientCG (CC0), beaker from NVIDIA SimReady (CC BY 4.0).*

| | Blender (Cycles) | browser graphics (Three.js, WebGPU) |
|---|---|---|
| a bench with a microscope, same shapes, same sun | 9 of 9 measures as in real photos | 6 of 9: glass, thin metal and dark corners look drawn, although it was more work (light stored in pictures, sun with a shadow picture, mirrors from one picture of the room) |
| a rainforest gorge with 64 million triangles | very good light; water, mist and moss need more work | better: everything tuned for this one place, water really flows |
| one 4K picture, RTX 3090 shared with two renders | 1 to 3 minutes | 0.7 s for the bench (16 looks through the shutter), 1.3 to 2.4 s for the gorge (6 looks) |
| light | comes by itself | every kind has to be arranged by hand |

## Take the browser when

- **wild nature fills the picture:** millions of moving leaves, flowing water, mist, and the place exists as a program already (`ravine_film`, skill `nature`) or will serve several films. Writing one from nothing is a large project: the gorge is 1 MB of source code for a single place.
- **many small things move in a simple way** and a picture may cost a second, not a minute: crowds of particles, birds far away, falling leaves.
- **long calm shots** in real 4K are wanted today, and somebody has checked one still beside a photo.
- **the viewer steers:** a set to walk through (`walk`, skill `start`), a place out of photos (`splat_page`, skill `footage`), a page on which the user chooses between takes (`takes`, skill `start`).
- **a screen in the film:** phone, laboratory program, lit sign (`screens`, skill `things`): a page, filmed, then laid onto the thing in Blender.
- **skies:** `sky` (skill `light`) draws clouds as pure light for Blender in 17 s.

## Take Blender when

- the picture shows **glass, metal, water in a glass, skin, fabric close up**, a room with light that bounces, a laboratory, a night with many lamps;
- only a few shots are needed: arranging light by hand in the browser costs more than the render saves;
- the shot has to stand beside filmed footage (`over`, skill `footage`);
- something falls, folds, or a person walks: the tools for that are made for Blender.

**Middle way: EEVEE inside Blender.** In a test wood of 60 trees it looked nearly like Cycles and took 0.9 s instead of 5.5 s a picture (960 x 540); with furry characters it was not faster and the fur changed its colour. Test it on one picture before writing anything for the browser ([engines-and-time.md](../../render/references/engines-and-time.md)).

**Mixing both in one film:** three's AgX is paler than Blender's, most of all in the dark. Hand over pure light and develop both alike ([threejs-r188.md](threejs-r188.md), section 3), or compare one picture of each at the cut (`same_film`, `two_versions`, skill `edit`).

## Splats: a real place in the browser

A place filmed from many sides, turned into millions of soft coloured spots. Near the filmed path it looks like the film, because it is made of it. Three.js 0.188 draws them itself ([threejs-r188.md](threejs-r188.md), section 9).

- They bring the light of the day on which they were filmed; no lamp of yours changes them. So your things must be lit like the place, never the other way round.
- They take and throw no shadow. An invisible sheet 4 mm above their ground catches the shadow of your things (tested: 138 became 95).
- No more detail than the filming had: what is nearer than the camera was becomes soft blobs. Nothing moves in them: leaves, water and people are frozen or smeared. So rooms, streets without people, ruins, rocks; no wood in the wind.
- Their stored colours are screen colours: decode them, and do not put a film's tone curve on top a second time.
- [Spark](https://github.com/sparkjsdev/spark) (MIT, 2.5.0; read, not tested) adds coarse and fine versions for tens of millions of splats; its own list of sample scenes names no licences: do not use them.

## Looked at and not needed for films (December 2026, read unless marked)

| project | licence | why not |
|---|---|---|
| [react-three-fiber](https://github.com/pmndrs/react-three-fiber), [drei](https://github.com/pmndrs/drei) | MIT | the same Three.js written as React parts for clickable pages; a film page has one scene and one clock |
| [postprocessing](https://github.com/pmndrs/postprocessing) 6.39 | Zlib | glow, blur and dark corners as tricks on the finished picture; wants a Three.js below 0.188 |
| [model-viewer](https://github.com/google/model-viewer) 4.4 | Apache 2.0 | shows one object on a page; `walk` shows whole sets |
| [three.quarks](https://github.com/Alchemist0823/three.quarks) | MIT | sparks and smoke as flat cards: looks like a game; fine for leaves far away |
| [Paper Shaders](https://github.com/paper-design/shaders) | Apache 2.0 | moving flat patterns; think of it for a title card |
| [Filament](https://github.com/google/filament) as a program | Apache 2.0 | draws in real time like EEVEE, which Blender has; its documents are the source of the numbers in the skill `light` |
