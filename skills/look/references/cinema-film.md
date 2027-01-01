# Cinema film, computed

`develop --film 250d` puts recorded light on a negative, its print and a projector, out of the makers' data sheets. **Dark colours get richer, bright ones paler, as when light goes through three layers of dye.** It takes away the electronic look of a good picture; a plastic surface stays plastic.

Needs `python kit.py get film-profiles` (12 MB). The code is GPL-3.0, the profiles CC BY-SA 4.0 ([NOTICE.md](../scripts/film/NOTICE.md)).

```bash
python "$KIT/kit.py" run film choose LIGHT_FOLDER 96 OUT.jpg --films now,250d,50d,500t      # one picture on several films; now = Blender's look
python "$KIT/kit.py" run develop LIGHT_FOLDER OUT.mp4 --film 250d --greens .9 --camera --calm 4
python "$KIT/kit.py" run film cube OUT.cube --film 250d                                     # only the colours, for other programs
```

## Which film

- `250d` daylight, the all-round choice. `50d` finest grain, bright sun. `500t`, `200t` lamps, evening, night. `verita` softer, yellower. All on the print `2383`.
- Photo films on paper (`portra400`, `gold`, `ektar`): paler blacks, an album rather than a cinema. Slides (`kodachrome`, `ektachrome`): for a memory.
- `wide` decides grain and crispness: 52.6 mm (default) hardly any grain, 24.9 ordinary cinema film, 12.5 Super 16. `grain=1` = exactly the data sheet, `.4` (default) very fine.

## What it changes (measured, same light)

| | Blender AgX, medium high contrast | 250d, default settings | full strength (`colour=1,tint=1`) |
|---|---|---|---|
| grey card | 117 | 121, neutral | the same |
| 3 stops darker | 24 | 18, neutral | 19, clearly blue-green |
| 4 stops brighter | 242 | 237 | 240, yellowish |
| light skin | hue 24, colour 26 % | hue 25, 23 % | 29 % |
| grass | hue 88, colour 61 % | hue 70 (yellower), 60 % | 67 % |
| blue sky | colour 39 % | 25 % | 25 % |
| oak floor in the sun | hue 29, reddish | hue 34, golden | hue 35 |

A dark evening room needs `--ev .8 --stock room=.72`, otherwise the shadows close. Outdoors with `--greens .9` the greens measure as in real photos; without it .63 and .69.

## Checked, and honest limits

Five reference cases of the original program: largest difference .00002. Grain through a hole of 48 micrometres as the maker measures it: 1 % off. No flicker in two clips. Halo sizes and strength of the couplers are estimates of the original authors; grain of the photo films is partly a guess. Not in it: scratches, dust, a trembling gate, ageing.
