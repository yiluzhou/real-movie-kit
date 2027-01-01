# Real numbers for light, camera, surfaces and sizes

Sources: Google's [Filament documents](https://github.com/google/filament) (Apache 2.0; `docs_src/src_markdeep/Filament.md.html`), Wikipedia ("Exposure value", "Lux", "Orders of magnitude (illuminance)", read in December 2026), and own measurements in Blender 4.5.18, marked (M).

1 Blender's units - 2 how bright is it there, lamps, colours of light - 3 camera - 4 surfaces - 5 sizes

## 1. Blender counts in thousands of lux (M)

Blender's own sky (Sky Texture, Nishita, strength 1) gives 100 to 130 units of light across the sun; the real sun gives 100,000 to 130,000 lux. So:

| in Blender | is really |
|---|---|
| 1 unit of light on a surface; sun lamp of strength 1 | 1000 lux |
| lamp of 1 W (point, spot, area; spot: as if it shone to all sides) | 1000 lumen |
| emission strength 1 | 1000 nits (cd/m2) |
| view exposure `e` | a camera set for EV `10.5 - e` at ISO 100 |

A household bulb of 800 lumen is **0.8 W**. The usual 60 to 100 W are 60,000 to 100,000 lumen, more than a spotlight on a film set. The table in Blender's manual says 2.1 W for the same bulb and 1000 for the sun: its sun is ten times too strong for Blender's own sky, and shadows turn black.

**Haze of the sky** (`dust_density`): measured by the authors of Filament with a light meter, California, March, thousands of lux across the sun:

| height of the sun | real: sun / sky | haze 1 (Blender's default) | haze 4 (`daylight()`) |
|---|---|---|---|
| 35 degrees (10 h) | 100 / 20 | 119 / 13 | 103 / 22 |
| 50 degrees (12 h) | 105 / 25 | 125 / 12 | 113 / 20 |
| 19 degrees (17:30) | 81 / 9 | 101 / 15 | 79 / 21 |

The sun alone in Blender, thousands of lux across its rays, against a usual formula for clear air (Meinel):

| height of the sun, degrees | 5 | 10 | 15 | 20 | 27 | 35 | 50 | 65 |
|---|---|---|---|---|---|---|---|---|
| formula | 19 | 39 | 54 | 63 | 73 | 81 | 90 | 94 |
| haze 4 | 17 | 47 | 67 | 81 | 94 | 103 | 112 | 117 |
| haze 1 | 42 | 74 | 92 | 102 | 112 | 118 | 125 | 128 |
| colour of the sun, kelvin (haze changes nothing; at 45 degrees 4970) | 2770 | 3630 | 4090 | 4420 | 4650 | | | |

So haze 4 at every height; a low sun with haze 1 is twice too strong. Haze changes the colour of the sky: 10,500 K at 1, 8500 at 2, 6900 at 4, 6600 at 5. A very clear evening in the mountains: 2.

## 2. How bright is it there?

| place | lux on things | EV (ISO 100) |
|---|---|---|
| full sun; on sand or snow | 80,000 to 120,000 | 15; 16 |
| hazy sun, soft shadows | 40,000 | 14 |
| cloudy and bright | 20,000 | 13 |
| open shade, blue sky; dark cloudy day; sunset | 10,000 to 20,000 | 12 |
| just after sunset | 1,000 to 5,000 | 9 to 11 |
| near a window, no sun | 500 to 5,000 | 8 to 11 |
| office, lit shop window at night, bright street at night | 300 to 600 | 7 to 8 |
| living room in the evening | 50 to 150 | 5 to 7 |
| night traffic | 20 to 80 | 5 |
| candles, floodlit building | 10 to 40 | 3 to 5 |
| full moon | 0.05 to 0.3 | -3 to -2 (films never use it: they light the night and darken the picture) |

**Lamps** (lumen, kelvin): candle 13, 1900; night light 15, 2700; bulb "60 W" 800, 2700; "100 W" 1600, 2700; desk lamp 450, 3000; tube 120 cm 2900, 4000; torch 300 to 1000, 5000 to 6000; phone lamp 50, 5500; car headlight 1000 (halogen, 3300) to 2500 (LED, 5700); street lamp 8000 to 10,000, 2050 (old orange) or 4000 (LED); work light 5000; film lamp of 1.2 kW 110,000, 5600.
**Glowing things** (nits): phone 500, monitor 250, television 300, cinema screen 55, moon 2500, cloudy sky 2000, blue sky 3000 to 8000, white wall in the sun 25,000, fluorescent tube 12,000, frosted bulb 20,000 to 130,000, sun 1,600,000,000.
**Colour of light** (kelvin): match 1700, candle 1900, sun at the horizon 2000 to 3000, bulb 2700, halogen 3200, fluorescent 3200 to 4000, sun at noon 5000 to 5400, daylight with sky 5500 to 6500, grey sky 6000 to 7500, shade 7000 to 8000, blue sky 8000 to 12,000.

**The grey ball at the place of the subject** (`real_light.py ball`), lit against shaded side in stops (M): sunshine from the side 2.7 to 3.4, sun from behind the camera
2.2, sun from behind the subject 1.7, grey sky 1.6, white room with one window 2.5, dark room with one window 4.6, one bulb in a white room 1.8, patch of sun in a room 5 to 7, office ceiling 0.5, three soft lamps and a lit world (the usual "3D look") **0.3**.

## 3. The camera

- EV = log2(stop x stop / seconds) - log2(ISO / 100). Real films have few free choices: 24 pictures a second and a shutter of 180 degrees mean 1/48 s. In full sun at f/8 a camera therefore needs a grey filter of 3.4 stops; in a living room at f/4 ISO 3200. `real_light.camera()` says so.
- A light meter turns what it sees into middle grey (0.18). Snow needs +1 to +2, a dark stage -1 to -2 (`over=`).
- White balance: outdoors 5600, in lamp light 3200 (then a window turns blue), on purpose in between 4300. A camera does not change it inside a shot.
- **Sharp from front to back** (36 mm sensor, blur below 2 pixels of a 4K picture), focus at twice the near distance:

| lens | f/5.6 | f/8 | f/11 | f/16 |
|---|---|---|---|---|
| 16 mm | from 1.2 m | 0.9 m | 0.6 m | 0.4 m |
| 24 mm | 2.8 m | 1.9 m | 1.4 m | 1.0 m |
| 28 mm | 3.8 m | 2.6 m | 1.9 m | 1.3 m |
| 35 mm | 5.9 m | 4.1 m | 3.0 m | 2.1 m |
| 50 mm | 12 m | 8.4 m | 6.1 m | 4.2 m |

  Nearer than that: `real_light.sharp(lens, stop, focus)` gives the zone around the focus. Real lenses get a little soft beyond f/16.
- Eye height standing 1.6 m, sitting 1.2 m, child 1.0 m. Walking 1.2 to 1.5 m a second, turning at most 90 degrees a second.

## 4. Surfaces (colours in sRGB, 0 to 255)

- Not metal: base colour between 30 and 240, never 0, never 255. Coal 50 50 50, rubber 53 53 53, mud 85 61 49, wood 135 92 60, leaves 123 130 78, brick 148 125 117, sand 177 168 132, concrete 192 191 187; white paint 225 to 235, fresh snow 240.
- Metal is metal (1) or not (0); in between only at the border of rust or paint. Rust is not metal. Colours: silver 250 249 245, aluminium 244 245 245, platinum 214 209 200, iron 192 189 186, titanium 206 200 194, copper 251 216 184, gold 255 220 157, brass 244 228 173. Dirty or oxidised metal is darker, clean metal is not.
- The surface photo carries **no light and no shadow**; the shine comes from the gloss, not from the picture.
- Index of refraction: water 1.33, eye 1.38, skin 1.40, most things 1.45 to 1.5, glass 1.5, hair 1.55, teeth 1.63, gems 1.58 to 2.33 (diamond 2.42). Nothing real is below 1.33.
- Gloss (roughness) changes over every surface by 0.1 to 0.2. Seen flat along the floor everything shines more: that comes by itself, do not paint it.
- Car paint, varnished wood, a wet stone have two layers: `Coat Weight` 1, `Coat Roughness` 0.03 to 0.1 over a dull ground. Cloth: `Sheen Weight` 0.1 to 0.3.

## 5. Sizes (metres; American where it differs)

Person 1.75, door 2.03 x 0.81 to 0.91, table 0.73 to 0.76 high, chair seat 0.45, kitchen counter 0.91, stair step 0.18 high and 0.28 deep, ceiling 2.4 to 2.7, light switch 1.2 above the floor, wall plate 0.070 x 0.114, brick 0.194 x 0.057, STOP sign 0.76, car 4.5 to 5 long, school bus 11, lane 3.7 wide, sidewalk 1.5, curb 0.15, street lamp 4 to 10, mug 0.09, book 0.23, quarter 0.024. `tells.py` compares things by the last word of their names. In an American house (usual sizes, from general knowledge, not measured): inner wall 0.12 thick, outer wall 0.15 to 0.20; window sill 0.6 to 0.9 above the floor, over a kitchen counter 1.07; top of windows and doors
2.03 to 2.08; door casing 0.06 to 0.09 wide; baseboard 0.08 to 0.14 high; outlet 0.30 to 0.40 above the floor, over a counter 1.1 to 1.2; fridge 0.76 to 0.91 wide, 0.71 to 0.86 deep, 1.68 to 1.78 high; stove 0.76 wide; counter 0.64 deep; upper cabinets 0.46 above it, 0.30 to 0.33 deep. Edges: hand-sized things 0.3 to 1 mm of rounding, furniture 1 to 3 mm, doors and frames 2 to 5 mm, masonry 5 to 15 mm.
