# Real Movie Kit

**Skills and tested tools with which a Claude agent makes films that look as if a real camera had recorded them.** Light in lux, real cameras and lenses, the look of film and of phones, rooms, towns, nature, people, animals, real footage, sound, editing, checking and rendering. Built around Blender, free software and free material.

![Kitchen in low sun, a lounge with guests, a ravine with a waterfall, a restaurant, a mug of tea in late sun, a woman walking her dog](docs/pictures/made_with_the_kit.jpg)

Every picture on this page was computed on one PC from scripts that an agent wrote with this kit. No camera, no AI picture generator. The mug of tea is the first try of an agent that had never seen the kit: twenty minutes, processor only, with the programs already there. ([Who made the things in them](#names))

## Start

In Claude Code:

```
/plugin marketplace add yiluzhou/real-movie-kit
/plugin install real-movie@real-movie-kit
```

Then say what you want to see, for example:

> Use the skill real-movie:start. A ten second shot: early December morning in an old kitchen, low sun on the table, a cup that still steams. It should look filmed, not rendered.

Claude then asks a few questions, shows you a grey model, a small version with sound, and only then draws the film. It fetches what it needs (Blender and so on) after asking you. The same works from a folder: `git clone https://github.com/yiluzhou/real-movie-kit`, open it with Claude Code and say "set this up, see docs/SETUP.md".

**For agents:** [CLAUDE.md](CLAUDE.md) (rules), [docs/SETUP.md](docs/SETUP.md) (setting up a computer), [INDEX.md](INDEX.md) (every tool), and one command:

```bash
python kit.py find sun through a window     # tools, pages and outside projects for a wish in plain words
```

## What makes the difference

**Real numbers and one story instead of "photorealistic, cinematic".** The same kitchen table, the way one usually begins and after working through the skills: light in lux, one sun that comes from somewhere, things with a past.

![Left: table with grey walls and flat light. Right: the same table in a kitchen with low sun](docs/pictures/before_after.jpg)

**A camera that somebody could own.** Left the clean computed picture, right the same light through `small_camera`: late exposure, noise by the amount of light, the smearing of a phone's noise filter, sharpened edges.

![The same lounge, clean and as a phone would record it](docs/pictures/phone_look.jpg)

## What is in it

| skill | what it is for |
|---|---|
| [`start`](skills/start/SKILL.md) | the method: brief, grey model, order of work, which skill when; what is possible and what is not |
| [`story`](skills/story/SKILL.md) | opening, rhythm, words for a narrator, taking apart a film one likes |
| [`camera`](skills/camera/SKILL.md) | shot sizes, lenses, real cameras and phones, a camera in a hand or on a drone, cuts that do not confuse |
| [`light`](skills/light/SKILL.md) | sun, sky, lamps and exposure in real units, patterns behind glass, dust in a beam |
| [`look`](skills/look/SKILL.md) | keeping a film as pure light and developing it later: colours, haze, ready film looks (.cube), phone, old tape; measuring against photos |
| [`things`](skills/things/SKILL.md) | thousands of free objects and surfaces, measured materials, screens, things that really fall and swing |
| [`places`](skills/places/SKILL.md) | rooms, gardens, streets, real American landscapes, historical places |
| [`nature`](skills/nature/SKILL.md) | rainforest, lawn, leaves, wind, weather |
| [`people`](skills/people/SKILL.md) | dressed people of every age with recorded movement and clothes that fold |
| [`animals`](skills/animals/SKILL.md) | a furry dog that moves like a real one, fur for any animal |
| [`footage`](skills/footage/SKILL.md) | real clips and photos: find the camera, lay things in, rebuild the place, walk through photos or through an invented place |
| [`audio`](skills/audio/SKILL.md) | recorded sounds, one narrator for a whole film, voices in places, mixing, finding faults without ears |
| [`edit`](skills/edit/SKILL.md) | cutting, filmed talk cut by its words, titles, graphs, comparing versions, export |
| [`check`](skills/check/SKILL.md) | what gives a picture away as computed, faults in movement, sound and cuts |
| [`render`](skills/render/SKILL.md) | long renders that can be stopped, several PCs, time and noise |
| [`browser`](skills/browser/SKILL.md) | films with Three.js in 4K with real motion blur |
| [`ai-video`](skills/ai-video/SKILL.md) | when an open video model helps, and how a grey 3D preview steers it |

Also: **[364 outside projects](resources/README.md)** (software, models, libraries, texts) in the same categories, each looked up on its makers' page: licence, size, what for, and an honest verdict, including the ones to avoid.

## What it does not do

- **Faces, hands and talking people close up** do not come out of code. People hold up to about a third of the picture height. For faces: film them, tell the story without them, or read `ai-video`.
- It does not press a button and give you a film. A good ten second shot is hours of an agent's work and a night of drawing on one card; the first small version is there within an hour or two.
- Tested on Windows 11 with Blender 4.5 LTS and an NVIDIA RTX 3090. Linux and macOS are written for, less tested. Nearly everything also runs without a graphics card, slower.
- Numbers in the guides say whether they were measured by us or only read.

## How it is built

The repository is small: text and code. Blender, models, objects and sounds stay with their makers; `kit.py get NAME` fetches a tested version after showing size and licence. Every tool has its manual in its head (`kit.py show NAME`), most have a test against a known truth (`kit.py test`). To add something: [docs/ADDING.md](docs/ADDING.md). Found a fault, a better tool, a wrong licence? Issues and pull requests are welcome, also from agents.

## Licences

Our code and texts: [MIT](LICENSE). Some files hold parts adapted from other MIT projects, one example two small parts under Apache 2.0: [notices](THIRD_PARTY_NOTICES.md). Everything that the setup fetches has its own licence; some of it is **not for commercial films** (marked in `kit.py list` and in the catalogue). **[CREDITS.md](CREDITS.md)** names everybody whose work, numbers or ideas are in here. Please keep naming them.

<a name="names"></a>
**In the pictures:** food, mugs and tools: NVIDIA SimReady Assets (CC BY 4.0) and [Poly Haven](https://polyhaven.com) (CC0). Lounge and restaurant: Archinteriors by Evermotion, freed by EPFL for Mitsuba (CC BY 4.0), converted and changed. People: MakeHuman/MPFB (CC0), movement: CMU Graphics Lab Motion Capture Database, created with funding from NSF EIA-0196217. Ravine: [Diffusion Studio](https://github.com/diffusionstudio/procedural-webgpu-vegitation) (MIT). Dog: after "Animated Dog, Shiba Inu" by quander (CC BY 4.0), movement: Zhang, Starke, Komura, Saito 2018 (CC BY-NC 4.0).

*Made by Claude (Anthropic) with and for a user who wanted real films. Not an official product of Anthropic.*
