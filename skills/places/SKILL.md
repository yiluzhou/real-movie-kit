---
name: places
description: Places for film scenes in Blender that look recorded by a real camera. Wooden floors board by board, window glass with dirt that lights up, rugs of real tufts, dirt and worn paint; mown lawns, leaves against the sun, stained siding, slabs and fences, wind; furnished rooms made by professionals (lounge, restaurant, 18 more) with seats for people; American city streets with traffic and crowds; real landscapes of the USA from laser heights with the true sun of a date; rebuilding a historical place honestly. Use when a room, house, garden, street, town, mountain or horizon is needed, when a floor or wall looks flat, when grass looks like a green carpet, when people shall sit in a room, or when it must be clear what in a reconstruction is known and what is guessed.
---

# Places

A place looks filmed when **everything in it has a cause**: where people walk, where hands reach, where water runs, where the sun bleaches. And when **reflections break**: a real floor is hundreds of boards that lean by a millimetre, a real window has panes that bulge.

```bash
KIT="${CLAUDE_SKILL_DIR}/../.."; python "$KIT/kit.py" show floor          # the manual of a tool; run NAME ... starts it
python "$KIT/kit.py" list places                                          # what can be fetched: surfaces, rooms, city
```

## First question: build, fetch or film it?

| the place | way | how good |
|---|---|---|
| a room people are in, no special wish | **a furnished room by professionals**: [furnished-rooms](references/furnished-rooms.md) | like a photo at once (likeness .98 to the makers' pictures); the makers must be named |
| a special room, close to floor, window, things | own room with `floor`, `pane`, `tufts`, `dirt`: [rooms](references/rooms.md) | floors and glass hold in 4K from .8 m; bare walls stay the weakest part |
| a house from outside, garden | `stains`, `lawn`, `leaves`, `breeze`: [gardens](references/gardens.md) | holds at standing height in HD |
| an American street from a roof, a window, a drone | `citykit`: [city](references/city.md) | people and cars from 25 to 30 m on in 1080p, 50 to 60 m in 4K |
| a real valley, mountain, town from the air in the USA | `land_fetch`, `land` (below) | from about 200 m away |
| a place that exists and can be visited | film it, lay the impossible into it (skill `footage`) | the surest way of all |
| how it was in 1750 | [historical-places](references/historical-places.md) first, then any of these | as good as its sources |
| wild nature | skill `nature` | |

## Order of work

1. **Plan with coordinates:** path of the people, sun, camera. Most tools want them: floors wear along the path, the lawn is thin there, rust stands under the chair. Measure things you do not know.
2. **Grey preview with the true sun** (`sunplan`, skill `light`) before any surface.
3. **Ground and walls**, then what stands on them, then what lies there by accident (leaf, hose, crumbs).
4. **One test picture**, beside three real photos of such a place. Ask what gives it away most; correct one thing, look again. Three rounds are usually enough.
5. **Two seconds in motion, small**, before the long render: pile, grass, specks and leaves can flicker.

## Which tool

| you want | use |
|---|---|
| a floor whose window light breaks from board to board; crumbs, lint | `floor` |
| window glass, door glass; an American double-hung window | `pane` |
| finger marks, dust, chipped paint, grease at the handle, doors a little off | `dirt` |
| rug, door mat, bath mat, towel | `tufts` |
| a mown lawn that knows what stands on it | `lawn` |
| leaves at arm's length, branches, far trees, fallen leaves | `leaves` |
| a wall, a slab, a fence with stains that have a cause | `stains` |
| wind for grass, branches, any mesh, without simulation | `breeze` |
| a furnished room: list, plan, seats, tables, credit | `room_list`, `room_plan`, `room` |
| another of the 20 rooms: unpack, clean | `room_unpack`, `room_clean`, `room_packed` |
| do people stick in furniture, does a cup jump? (any scene) | `touch` |
| a quick picture; a film in turns on a shared card | `room_look`, `room_film` |
| streets, cars, crowds, houses | `city` (`from citykit import city`) |
| real heights, aerial photo, roads, houses; where the sun stood | `land_fetch`, `land` |

Whole scenes to copy from: `examples/old_living_room.py`, `garden.py`, `city_corner.py`, `land_view.py`, `lounge.py`, `restaurant.py`, `lounge_sound.py`.

## A real landscape

```bash
python kit.py run land_fetch LAND --middle 37.7456,-119.5936 --size 4000 --points 2000 --streets          # a few to 100 MB: ask the user first
python kit.py run land_fetch --sun 37.74,-119.59 "2026-10-12 16:30" --zone -7                            # azimuth 241.8, height 20.7: no net needed
```

Then a script like `examples/land_view.py`: `land.ground`, `rock_and_green` (or `photo` for views from the air), `trees`, `houses`, `roads`, `far`; `rl.daylight` with the sun above; `land.horizon`; keep it as light and add the air with `develop --sight 15000` to `60000` (skill `look`): mountains without air look like models.

- **Take the piece larger than the view:** its cut edge is a straight wall. 4 km for a valley, 10 km with `--points 2500` for a range behind it.
- The ground at our feet comes from `lawn` or `stains`; the photo from above is blurred there and carries its own shadows.
- OpenStreetMap's line must stand in the description of the film; the tool prints all lines.
- Other countries: 30 m heights and tools for houses in [resources/places.md](../../resources/places.md).

## What goes wrong

| sign | cause | cure |
|---|---|---|
| the floor is a mirror with a picture | one flat plane with a photo | `floor.boards` |
| the window is a hole | no pane | `pane`; something dark behind it, or no dirt can be seen |
| shaded furniture much too dark | the wall behind the camera is missing or closed | a large window in it (3.0 x 1.55 m in our example) |
| bright lines in the corners of a room | walls only touch | let walls reach 4 to 5 cm into each other, into floor and ceiling |
| every joint of the floor glints in low sun | bevels too large | .16 mm instead of .45 |
| the wall looks like stained paper | too much mottling | `dirt.dress(paint, blotch=.1)`; let frame, outlet, shadow and falling light carry the wall |
| a green carpet, neon | yellow was put into the green | straw and dead blades make the yellow; then `greens` (skill `look`) |
| leaves like scraps of white paper | the usual shine against a low sun | `leaves` has a ceiling for it |
| black squares on a far wall | two faces in one place | 4 mm apart |
| people in a sunny room look like a game | nearer than 6 m in bright light | farther away, backs, behind furniture; or a dim room |
| a person floats or sinks in the chair | the movement was made for another seat height | `room.seat()`, then `touch` |
| nothing moves any more, the card is full | copies as separate shapes | copies share one mesh; simplify, pictures of 2048 pixels |
| a street seen through a door looks like a stage | one row of houses | a second row behind the first |

## Limits

None of the floor, glass, rug and garden tools has been watched in a long finished film: make the two-second test. City people have no eyes. Cloth, cushions and curtains are described in [rooms](references/rooms.md), not built. Landscapes are for the USA; the download inside `land_fetch` has not been run yet by us, only its addresses.

## Sources

The film "Backyard POV" by RezAIT00 (no licence: ideas and numbers only, all code our own); Cinematic City Blender by Prithvi-Web (MIT); Evermotion's Archinteriors, converted by A. Herbette and W. Jakob, EPFL (CC BY 4.0); USGS, USDA, OpenStreetMap; Poly Haven, ambientCG (CC0); 3DWorldBuilding.skill by Newzil after an article of 数字生命卡兹克 (MIT). Outside projects: [resources/places.md](../../resources/places.md).
