# Rooms: what makes floor, glass, dirt and cloth look filmed

![The same room twice: as usual, and with floor, pane, dirt and tufts](room.jpg)
*Same light, camera and exposure. Chair, books, clock, surfaces: Poly Haven and ambientCG (CC0). `examples/old_living_room.py`.*

Marks: (T) measured with our tools. (B) read or measured in the film "Backyard POV" (RezAIT00/agent-demos, commit 519c214): sixty seconds that many took for real. It has no licence, so these are its numbers and ideas in our words; no line of it is in this kit.

1 what holds and what gives it away - 2 floor - 3 glass - 4 dirt and paint - 5 rug - 6 walls - 7 soft things - 8 small things - 9 door - 10 what did not pay

## 1. What holds, what gives it away (B)

- **Scans, simulation and real geometry hold.** What was drawn as a line or a small bump either vanishes or shows as a drawing: scratches spread evenly over a table, equal dark halos round every knob, a bare wall without structure.
- Every surface has a map of what happened there.
- Decide what the camera sees before anybody models: that film built hands down to the nail folds and then never showed them.

## 2. Floor: `floor`

| | |
|---|---|
| lean of a board, across | 1.5 to 1.9 mm per metre (one sigma) looked right (T); 1.1 in the film (B). These tiny tilts break the reflection |
| step to the neighbour, hollow, gap | .1 mm, .04 mm, .1 to .6 mm (T) |
| joints | never within 10 cm of a joint in the next row |
| tone from board to board | 11 to 13 %, every fourteenth board a fifth darker |
| gloss | varnish .20, +.17 where people walk (T) |
| dirt from the wall inwards | .9 exp(-d / 35 mm) + .28 exp(-d / 160 mm) (B) |
| bleached by decades of sun | 13 % brighter, 16 % less colour, a soft wandering edge (B) |
| on top | 1,500 crumbs of .4 to 2.6 mm, a third at the door, half of the rest along the walls (B) |

## 3. Glass: `pane`

One thin sheet: a mirror over a clear sheet over dirt. Dirt covers 5 to 9 % and lets most of the light through, so against the sun it glows; it is denser at a flat angle. Shadow rays see only a grey sheet, so the patch of sun stays. Every pane bulges by .7 mm and leans by .9 mm per metre.

Measured (T): .906 of the sun passes when clean, .90 "usual"; mirrors .075 square on and .32 at 72 degrees (real glass .08 and .31). Most panes are hardly wiped, one or two with the whole arc of an arm. Before a white sky no dirt can be seen: put something dark behind the lawn.

Where marks sit (B): dabs of fingers near the lever and at 1.3 to 1.4 m, a dog's nose at .46 m, dust in the lower 2 cm, dried drops outside with a bright broken rim, splashes up to .5 m.

## 4. Dirt and paint: `dirt`

- Photographed marks change gloss, not colour. Dust lies only on what looks up and is stronger at a flat angle.
- **Grease by distance from the handle:** full at the handle, nothing at 12 cm on wood, 17 cm on enamel; wood gets darker and shinier, enamel yellower and duller. Strength .3 to .4, another radius for each door.
- **Chipped paint has rings:** top coat, older colour, primer, wood, in all .26 mm deep. It chips beside the lock, along the bottom edge, at the hinge (B).
- Numbers that looked right (T): `grip` .30 to .40, `chips` .25 to .4 for an old kitchen, `dust` .1 used daily, .4 shelf, .7 radiator, `fingers` .3 to .55.
- Cabinet doors: .8 mm sideways, 1.6 mm in height, .16 degrees crooked, open by up to .35 degrees: `dirt.hang`.

## 5. Rug: `tufts`

Pile 8.8 mm, 4.8 mm where walked, a knot every 3.6 mm, lying one way and stroked the other way in patches by feet; flat under furniture. A rug gives back 20 to 35 % of the light and colours the whole room: ours came out at 17 to 20 % (T), raise `faded` or give a lighter picture. One corner a little curled, an outline that waves by 1 cm (B).

## 6. Walls, the weakest surface

Roller relief, waves and joints do not survive in the finished picture: nothing was left of them at .5 to 4 m (B, measured), and ours do not show either (T). What carries a wall: falling light, shadows, a crooked frame, an outlet, smudges at the switch, scuffs at chair height, a dirty baseboard, a bead of caulk of 2 mm with gaps in 12 % of its length. Test a wall in the final light first.

## 7. Soft things (B, described, not built by us)

- **Cushions** are foam with a cover that is .6 to 6 % too large, unevenly. Stuffing = pressure. Somebody sat there: body shapes push in and leave; what stays is kept (seat 60 mm deep). Then piping of 4.6 mm, and small gathers square to every seam (16 mm apart, gone after 23 mm).
- **Folds of natural width** come from springs along the thread over 4 to 10 cells that only resist being pushed together. Without them cloth crumples at the size of a cell.
- **A throw does not fall as a flat sheet**: then it looks like a tablecloth. Start as a loose gathered roll laid over the seat, with the thread lengths of the flat cloth, and let it relax.
- **A curtain** has two to three times as much cloth as rod. Depth of a pleat between two rings: .4 x root of (cloth squared - gap squared); every second fold turned the other way, each a little different. 58 % of the light goes through linen, 34 % at the hem.
- After somebody gets up the dent recovers as .35 + .30 exp(-t / .8 s) + .35 exp(-t / 9 s).
- Towels and throws: yes. Clothes on hooks: only from a scan or far away.

Cloth that really folds on people and flags: skill `people` (`cloth`).

## 8. The small layer that makes it lived in (B)

A mug with a brown broken lip, three old coffee lines and a ring on the table made of two shifted circles; dust bunnies under furniture; cables that sag and lie on the floor; sheets that lie .2 to 1.6 mm apart with curled corners; books of slightly different height, the last one leaning by 7 to 12 degrees, spines up to 22 mm behind the line. Metal in a scanned thing: bright and grey pixels (saturation below .14 to .28) become metal. 14 to 25 % of the leaves of a house plant have a brown tip.

## 9. A door is a machine (B)

A leaf of 35 kg: the seal stretches by .1 degrees, holds, gives; the lever goes down 41 degrees, springs home in .13 s and buzzes; afterwards gusts move the door. `swing.hinge` (skill `things`) computes the leaf, `sweep` whether it scrapes.

## 10. What did not pay off (T)

Straight wipe lines on the floor (looked like cloth); clouds of noise as grease (looked like smoke); very fine fringe seen from standing height; single finger dabs, hairline scratches and most crumbs from 2 to 3 m on: they are below a pixel. They pay only for a near camera.

**Cost:** floor of 19 m2 93,000 triangles, 163 MB of pictures; 12 panes 1,500 triangles, 28 MB; rug of 1.7 x 2.4 m 1.9 million curve pieces. The whole room, 1920 x 1080 with 160 samples: 74 s on a shared RTX 3090, 2.4 GB.
