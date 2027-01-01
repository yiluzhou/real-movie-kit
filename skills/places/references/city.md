# American city streets: `citykit`

![A street corner in late sun](city.jpg)
*`examples/city_corner.py`. Made from "Cinematic City Blender" by Prithvi-Web and contributors (MIT); films need no mention.*

For views from a roof, a window, a drone, and for the background. `python kit.py get citykit` fetches the original (3 MB), applies our patch and computes 15 surfaces (8 minutes, processor). Then `from citykit import city`; the head of `city.py` shows every call, `city.names()` everything there is.

Same seed = same result. Nothing of the scene changes; all lands in the collection `citykit`. Lanes are plain lists of points in driving direction: let them begin and end outside the picture. `traffic(...).bad` lists overlaps (empty = clean). Tell a crowd what stands in its way, `avoid=st.posts + [(x, y, radius), ...]`, or people walk through it.

## From which distance it holds

Judged by eye at full size, 35 mm lens (`pixels = height * lens / 36 * picture width / distance`). The 4K column is calculated; nothing was rendered in 4K.

| thing | good up to | 1080p from | 4K from | what shows when nearer |
|---|---|---|---|---|
| people (child) | 110 px high (90) | 30 m (25) | 60 m (50) | no eyes, helmet hair, mitten hands |
| cars, vans | 130 px | 25 m | 50 m | flat lamps, square mirrors, black glass |
| buses, trucks | 250 px | 25 m | 50 m | lamps and letters lie on the surface |
| hydrant, mailbox, bins, cones | 100 px | 15 to 20 m | 30 to 40 m | few edges, one tone |
| wooden water tank | 1200 px | 12 m | 24 m | nothing yet; every board and hoop is real |
| other roof things | 300 px | 12 m | 24 m | |
| brick houses | 500 px (house of 10 m) | 25 m | 50 m | every window of one house alike |
| street trees | 500 px | 25 m | 50 m | leaves are folded paper |
| road and pavement | | 15 m up | 30 m up | joints are faint |

## Cost

Triangles: car 17,000 to 20,000, bus 35,000, person 3,800 to 5,800 a pose, house 27,000 to 49,000, water tank 23,000, most other things under 3,000. Seconds to build: thing .1, car .5, house 1, crossing 1, 18 cars over 240 pictures 6, 28 people 14. The example: 1,550 objects, 2.4 million triangles, 60 to 80 s to build, 60 s for 1920 x 1080 at 200 samples on an RTX 3090. Surfaces: up to 490 MB on the card.

## Limits

- People walk like a flip book (20 poses, `poses=60` for a nearer camera) and wear the same 16 cuts in other colours. Riders do not pedal.
- Traffic keeps its distance and stops at lines, but does not change lanes, turn at random or see walkers. One traffic light phase per shot; other times: give lanes your own `stop=[(place, first picture, last picture)]`.
- American: mailbox, hydrant, signal, school bus, taxi, fire escape, water tank, plain shop words. **Not American:** `booth` (a red British telephone box), `stop` (a European bus stop, not a STOP sign), `chalet`, `church`. New York only: `linkkiosk`, `newsstand`, `shed`, `police`.
- No brands: number plates read CTY 000 to 009, which no office gives out.
- Lamps fit `real_light` (1 = 1000 nits): traffic light 14, brake light 8, head lamp 7, lit window up to 1.
- Steam is drawn, not simulated; nobody has watched it moving yet. It needs 8 or more volume bounces.

## Ideas worth keeping for every large scene (from the original's code and chapters)

1. **Every part carries a random number.** Each board, pane and pier gets a value 0 to 1 on its faces; the shader shifts tone by it.
2. **Pick the pose by the distance walked, not by the clock:** feet cannot slide, slow people take slow steps. Hold the pose while the shutter is open, blend only the place.
3. **Cars as polite people:** `push = 1 - (v/wish)^4 - (room wanted/room)^2`, room wanted = 2 m + 1 s + extra when catching up. Start 6 s early. Brake lights on at -.55 and off at -.18 m/s2: with one limit they flicker.
4. **Prove it with numbers, then take out the offenders:** every pair, every picture, is there daylight between the two rectangles? People who brush somebody are removed, not repaired.
5. **Hide the repeat three ways:** shift the picture by whole bricks per part, lay dirt over the world at sizes that do not fit into each other (23, 11, 6.3 m), let slabs jump by whole slabs.
6. **Brick seen at a flat angle** smears into wood grain: fade tone and relief to their average there.
7. **A room behind each window without a room:** follow the view ray into a box behind the pane; blinds, curtains and 12 % lit lamps by the number of the pane; tilt each pane a little. Lit rooms come in runs along a floor.
8. **Fans:** never more than 36 % of the way to the next blade in one picture, or they seem to turn backwards.
9. **Litter lies at the edge:** keep a piece with the chance `.16 + .84 * exp(-metres to the edge / .7)`.
10. **Detail ends at two pixels:** metres per pixel = distance / (lens / 36 * picture width).

## What our patch changes

One package name; material names begin with `ck_`; no render handler; works on Windows and in Blender 4.5; any road instead of the film's own avenue; any number of pictures at any frame rate; parked cars with lamps off; shop windows by day; smoke that rises. Left out: the film itself, its signs and posters. The original's 13 chapters on matchmoving, light, steam and grading are worth reading on its page.
