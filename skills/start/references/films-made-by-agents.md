# Films that agents have made, and what they teach

Real examples with numbers, read at their source in December 2026 and January 2027. Most of them publish everything: worth an hour before the first own film. Marks: (read) in their code or text, (ours) our conclusion.

| film | length, size | how | time and cost | source |
|---|---|---|---|---|
| **night train** (Lenny Enderle with Claude) | 45 s, one take, 1080 x 1350, 30 pictures a second | Blender, drone at night in the rain, 80 samples, noise filter, motion blur; then a "small cheap camera" over the clean light | 15 minutes on 10 rented graphics cards, 7 dollars; first test picture 15 s on a laptop (read) | [code, MIT](https://github.com/lennystepn-hue/night-train) |
| **code2video-rally** (NVIDIA) | 40 s, 4K | Blender, a rally car in the rain; shot list, kit of trees, rain and road, sound from code | not said | [in nanolize, Apache 2.0](https://github.com/NVlabs/nanolize/tree/code2video-rally) |
| **Backyard POV** (RezAIT00 with Claude) | 60 s, one take, 1080p | Blender, 20 helpers, every room and object built by its own helper; many took it for real | 7 hours, 332 dollars (read) | [prompts, no licence: read only](https://github.com/RezAIT00/agent-demos) |
| **gary-hometown-3d** (Gary Cao) | 46 s, one take | an old Chinese farmhouse, every surface measured against photos of the real one | about 11 dollars of rented cards for 1,380 pictures (read) | [code MIT, texts CC BY 4.0](https://github.com/garycaogan/gary-hometown-3d) |
| **Cinematic City Blender** (Prithvi) | some minutes | an American crossing laid into a drone shot, 13 chapters of making-of | not said | [MIT](https://github.com/Prithvi-Web/cinematic-city-blender) |
| several hundred shorter ones | | with their prompts | | [list](https://github.com/yihui-dev/awesome-opus5-6-videos) |

## What the convincing ones have in common (ours)

1. **Somebody holds the camera for a reason.** A drone that chases a train, a man who walks through his garden. The movement follows from that (weight, lean, steps), not from a curve. Tools: `drone`, `handheld` (skill `camera`).
2. **The camera is a bad one.** Three of the films that fooled people look like a phone, an action camera or a drone: lifted shadows, a little noise, sharpened edges, exposure that comes late. Perfect glass is what nobody has at home. Tool: `small_camera` (skill `look`).
3. **One place, one take, one minute or less.** All work goes into what this one path sees. What the camera does not see is not built.
4. **Night, rain, low sun, back light.** They hide the weakest surfaces and give the strong ones something to do. Flat noon light forgives nothing.
5. **Every surface has a history, placed by a cause:** rust under bolts, dust where nobody wipes, a path where people walk. Evenly spread dirt is the look of a computer.
6. **Sound recorded in the real world**, each one tied to what makes it. The pictures are believed because of the sound.
7. **Checked at full size, piece by piece, against photos**, by somebody who did not build it.

## How they were organised

- **Small jobs with a measurable end.** "Build a wooden door" fails; "door 2.03 x 0.91 m, paint chipped at hand height, holds at 1.5 m from the camera in 4K, test picture from these two places" works.
- **One description of the world that all helpers read:** units, axes, sun, colours, names of things, who owns which file.
- **Helpers bring pictures, not reports.** The one who leads looks at them at full size.
- **Frozen states:** what is being drawn is never changed underneath. New version, new folder.
- **The expensive drawing starts when nothing is open any more.** One night of rendering costs less than repeating it.

## Cost, soberly

One minute is 1,440 pictures (24 a second). A picture of a furnished room in 4K took 1 to 4 minutes on one RTX 3090 in our tests, at 1080p a quarter of that: a minute of film is one to four nights on one card. Rented cards cost 7 and 11 dollars for the two films above (45 seconds, about 1080p); 4K has four times as many points. An agent's own working time is hours, for the first film a day or two.

## Mistakes worth reading about

- A sound "fixed" in a table and still 1.4 pictures early in the finished film: measure the film, not the plan (`sync`, skill `audio`).
- A door one walks through that was never opened; a hand that holds nothing: look at every entrance and every grip as a row of pictures.
- A beautiful still whose walls crawl in motion: test two seconds of film early (`enough`, skill `check`).
- Brand names and signs of real firms in a scanned or downloaded thing: look for them at full size before publishing.
