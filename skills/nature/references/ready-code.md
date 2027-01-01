# Ready code for woods, water, sky and weather

All of it lies in the download `nanolize` (NVlabs, Apache 2.0, 17 MB), in the folder `nano-code2video/harness/kit/`; paths below start there. Its pages are called cards: short, full of measured numbers, written for agents. **Read the card, then use its module.** The cards speak of `/home/c2v/kit` and of a render farm: ignore both. What they measured was measured by them (mostly on an H100 with 80 GB), not by us, except where (T) stands.

```python
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit
sys.path.append(moviekit.store("nanolize", "nano-code2video/harness/kit"))          # then: import sky, wet, sim, paving; from flora import scatter, trees, under, wind
```

Append it, never put it in front: some of its modules have the same names as ours.

| card | read it when | module, and what is best in it |
|---|---|---|
| `cards/nature.md` | a wood, a verge, a route past a moving camera | `flora/scatter.py`: density by rules (slope, distance from a path, noise, away from, gathered round), culled to what the camera sees; stems per hectare for real woods; three mistakes that give a landscape away |
| `flora/CARD_trees.md`, `flora/CARD_under.md` | trees and undergrowth of your own | `trees.make(kind, seed, crowding)`, `under.make`, `under.cover`: as many individuals as you ask for, three levels of detail |
| `cards/wet.md` | rain, drops on a pane, puddles, damp ground, thrown water | `wet.py`: water worked out from rain in mm an hour and seconds since it began; drops that join and run; dry reach of a wiper |
| `cards/sky.md` | sky above clouds, sea, horizon, space | `sky.py`: a cloud deck with valleys, an ocean of real waves, the curved horizon, the earth from orbit. For usual daylight take `real_light` instead: it counts in real lux |
| `cards/medium.md` | smoke that rolls, fire, a pouring stream, flying grit | `medium/`: which simulation for what, and how to keep it as data |
| `cards/sim.md` | steam from a cup, a beam of light, rain streaks, sparks, things that lie as gravity wants | `sim.py`: runs a short simulation while building and leaves plain data. It warns that steam is a shaped thing, not cotton wool |
| `cards/paving.md` | a worn road, a yard, a track | `paving.py`: cracks, patches and gravel with their causes; the edge is not a line |
| `cards/density.md` | how much you can afford | one instance costs 360 bytes, a million are fine, ten million are not; an instanced thing must not itself carry instances |
| `cards/real.md` | always, once | eight checks against the "render" look, in the words of viewers |
| `cards/light.md`, `cards/motion.md` | before the first own film | light as causes; movement that can be seen |

## Worth knowing before you open them

- **Three mistakes in a landscape** (their reviews): even spread, with the wood starting like a wall; the same tree twice; clean ground and an end of the world.
- **How many trees:** old open wood 270 to 480 stems a hectare (sky shows through 100 m of it), an unthinned plantation 1,000 to 2,300. A level view through a wood closes only after 50 to 260 m: put something dark behind.
- **Edge of a wood:** mown verge, long grass, bracken and bushes, young trees, then the stand.
- **Altitude changes the sky more than anything**; a hard line between a blue card and a flat plane is the sign of a render.
- **Drops on glass** are beads of very different size: a window at rest after two minutes of heavy rain has half of them under 1.5 mm, one in a hundred above 5.7 mm.
- **Cloud from above is valleys, not bumps**, lit from the side.
- In a wide shot most moving things are too small, too dim and too slow to be seen. Nothing visibly moving for five seconds = a photograph of a model.

## Wind, one for everything

`breeze.Wind` (skill `places`), `ravine_to_blender.blow` and `flora/wind.py` are three winds. Use only one in a film: what blows left in the grass and right in the trees is seen at once. For plants out of numpy `breeze.sway` takes any mesh; for thousands of scattered trees `wind.sway` of the flora part.

## Small weather notes (own, tried)

- Grey day: `real_light.overcast(lux=12000)`. Its light is the easiest for green plants.
- Air in front of the lens, mist over a field, blue distance: `develop --sight 15000` to `60000` (skill `look`), afterwards, without rendering again.
- After rain: dark ground, higher gloss, and puddles only where water would run to. Wet rock: colour x .59, roughness .78 to .3 (from the gorge).
- Real clouds hardly move in ten seconds: a still sky is right, a racing one is a time-lapse.
