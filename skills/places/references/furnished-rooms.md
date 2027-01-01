# Furnished rooms by professionals

![A lounge with a bar, five people in it](lounge.jpg)
*Room: based on Archinteriors Vol. 57 by Evermotion (https://evermotion.org), used under license. Converted to Mitsuba 3 by Arthur Herbette and Wenzel Jakob (Realistic Graphics Lab, EPFL), CC BY 4.0. Changed. People: MakeHuman (CC0). `examples/lounge.py`.*

Twenty interiors made for architects' pictures, freed by EPFL for the renderer Mitsuba, brought to Blender by our own programs with all surfaces, lamps and cameras. Likeness to the makers' pictures (1 = the same): lounge .982, restaurant .977 and .985; ours are .15 stops darker, because Blender leaves out light that glass gathers.

**The credit line must stand in the description of every film:** `room.credit("AI57_009")`.

## Get one

```bash
python kit.py run room_list                 # all 20: size and what one sees
python kit.py get room-lounge               # says what it would fetch (1.85 GB); with --yes after the yes of your user
python kit.py run room_plan AI57_009        # floor plan with the names of all things: LOOK at it before you place anybody
python kit.py run room_look STORE/rooms/AI57_009/AI57_009.blend -- OUT.png --cam Cam1 --size 1280x720
```

## People in a room: the order that saved time

1. **Plan** (`room_plan`). Put the camera where a person with a camera could stand; .6 m of way in 8 s is enough.
2. **Seats:** `s = room.seat(NAME)` gives place, height and direction. Take a movement made for that height (skill `people`): a wrong one lets somebody sink 6 cm into the chair or float 9 cm above the floor.
3. **Tables:** `room.edge(s)`: pull the chair back until the edge is 24 cm before the middle of the seat; `moves.above(p, e["z"])` keeps hands on the wood; `room.clear(places)` takes plates away where hands come; `moves.hold` for cup and glass.
4. **`touch`**: who sticks in what, what jumps. It found shoes in the foot of a table, hands 3 cm in the wood and a walker who brushed a chair; none of it was seen in the small picture.
5. **Three stills.** Look at the feet of those who sit.
6. **Film as light** in turns (`room_film`), then `develop --camera --calm 4` (skill `look`): `--calm` also takes out single light spots that blink for one picture.
7. **Sound:** `examples/lounge_sound.py`.

What we learned (measured or seen in these two rooms):

- **Nobody nearer than 6 m in bright daylight.** In the dim bar people at 6 m are believable; in the sunny restaurant the same people at 3 to 5 m looked like a computer game.
- **Copies share one mesh:** nine stools = one; 30.7 million triangles became 10.3. Before you change one: `o.data = o.data.copy()`.
- With simplify and pictures of 2048 pixels the lounge takes about 6 GB of graphics memory at 1280 x 720. For 4K leave the pictures at 4096.
- The makers' exposure is dark and full of contrast. For a film: look `High Contrast` instead of `Very High Contrast`, exposure + .35.
- While arms are moved picture by picture switch everything but the skeletons off (`moves.bones_only()`): 2 ms instead of 300.
- Behind the restaurant's windows stands a German square. For a film in another country show less of it or change the sky.

## What was taken out

Seven covers of real magazines with real people, a real radio maker, labels of six real wineries and of whiskeys that copy famous ones, corks, names of beers, the makers' own sign; European sockets, light switches and price tags (an American place has others). The sign TOILETS says RESTROOMS now. The lists stand in `room_clean.py` (pictures) and `GONE` in `room.py` (things).

## Another of the twenty

```bash
curl -I https://files.mitsuba-renderer.org/evermotion/AI43_008.zip                       # size and ETag; ask the user
curl -L -C - -o AI43_008.zip https://files.mitsuba-renderer.org/evermotion/AI43_008.zip
python kit.py run room_unpack AI43_008 --zip AI43_008.zip --etag "THE ETAG"              # 30 s: plain files and sheet_*.jpg
```

**Now look at every sheet for names, logos, faces** and write what has to go into `room_clean.py` and `GONE`. Then `room_clean AI43_008` (if you wrote a list), `python kit.py run room -- build AI43_008` (20 s), and compare with the makers' picture in `renderings/`. The build prints NOTE for every kind of surface or light it does not know: two rooms needed nothing more, others may. Looking for names takes half an hour, the rest two minutes.

## Traps of the file format

- In Mitsuba `PackedFile(NAME)` opens for WRITING and empties the file; `PackedFile.open(NAME)` reads. `room_packed` only reads.
- A lamp with a measured beam must be a disc that turns to the viewer (`use_soft_falloff`); as a ball its light is smeared up to the ceiling.
- Glass that only the camera sees has a front but no back for the bent ray: everything behind it is shifted.
- Hue goes round in a circle (1.12 = .12); Blender's node does not know it: yellow stools turned pink.
- A mesh takes its maker's own directions through the attribute `custom_normal`, 100 times faster than the old call.
