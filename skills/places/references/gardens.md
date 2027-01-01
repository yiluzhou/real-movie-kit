# Gardens and the outside of a house

![Pieces of a garden in full size: lawn, slab, leaf, hose, window, fence](garden.jpg)
*Pieces at 1:1 out of `examples/garden.py`. Leaf sheets, soil, concrete, sky: ambientCG and Poly Haven (CC0).*

Marks as in [rooms](rooms.md): (T) measured with our tools, (B) read or measured in "Backyard POV" (no licence: numbers and ideas only). Colours are linear shares of light.

1 lawn - 2 leaves - 3 a tree - 4 stains - 5 fence - 6 wind - 7 sky - 8 beyond the fence - 9 small life - 10 what did not pay

## 1. Lawn: `lawn`

- **The yellow comes from straw, not from the green.** A sunlit lawn beside a white card has red/green .8 and blue/green .25; the film's measured .82 to .87 and .25 to .28 (B), ours .80 and .24 (T). Yellowing the green gives brown or neon.
- **Shoots, not blades:** three leaves of different age, leaning 15, 34 and 57 degrees; 15 % have fallen over; every clump flops towards one side, or it looks like a star.
- **Cut tips say "lawn":** mowing height 56 to 64 mm with a spread of 6 to 9; the end is square, torn and straw coloured.
- Dead matter: 16 % brown leaves still hanging, loose ribbons of straw, mats of thatch.
- Where the mower does not reach it is taller and a quarter dead: 5 cm along a slab, 13 along a fence, 12 round a trunk. Blades hang over the concrete.
- 10,400 shoots a square metre in ours (T). Blades: bluegrass 2.2 mm wide, rye 2.8, tall fescue 4.4, fine fescue .8 to 1.4, crabgrass 7.
- Maps: where people walk (24 cm wide, grass down to 9 %), shade, moss, dryness, height, species. Weeds push the grass aside.
- **The lawn must know what stands on it** (`ground=`): hard things have no roots inside, soft things (ball, hose) press it down to a third. No blade across the edge of a shoe = the shoe looks laid on.

Order of effect from standing height: straw, then height and wear, then species, then cut tips. Wind last.

## 2. Leaves: `leaves`

- Cut out of scans as solid meshes: no black fringes, no cards. The scan gives only the pattern; colours are set by measured aims.
- Maple (T): upper side .044 .084 .023, lower side .150 .218 .104, through .084 .152 .0085. Thin leaves let through as much as they throw back or more (1.2), leathery ones half.
- **Seen against the light the veins are darker** than the blade.
- A living leaf has one or two soft curves; only dry leaves crumple. The shine has a ceiling (10 % above, 2 % below).
- Faults: holes with a brown rim, bites, tar spots on one leaf in twelve, and seven neighbours that turn yellow together, never single random ones.

## 3. One tree seen from below (B)

Draw trunk and a dozen limbs by hand; grow the rest. The crown is dense at its surface, almost empty inside, with holes of many sizes: **take whole twigs away, never only leaves.** Leaves avoid each other (blades nearer than 11.5 cm turn apart), lie flat in the shade, tilt outwards in the sun. **Keep one ray of sun free** for the leaf one looks at (`sun_gap`). Every branch starts inside its parent with a collar 1.45 times as thick. Thickness: a trunk foot of 16.5 cm, tips of 2 mm.

## 4. Stains: `stains`

Every stain has something that stands there or once stood there.

- **Wall:** runs at the two ENDS of a sill (5 to 9 at each end, 40 to 85 cm), hardly any between; dirt under each lap; one nail in ten bleeds rust; splash from the ground 10 to 20 cm high; paint bleached except under the eaves; a patch of nearly the right paint by the tap.
- **Slab:** people walk in one lane: cleaner there, no moss. Rings under each pot **and one beside it, where it stood before.** Rust exactly under the feet of the chair. Cracks begin at inner corners.
- 950 picture points a metre are enough for 4K from 2.5 m. Of photographed concrete use only the grain, at 40 %; at full strength it looks like gravel.

## 5. Fence (B)

Boards of 13.6 to 15 cm, gap about 5 mm, top corners cut; posts 2.3 to 2.5 m apart leaning by a degree, one by two; a fifth of the boards split at the top; a few special ones: new, slipped, short. **A narrow board takes a narrow slice of a plank photo at true size**, or it looks like a round stave. Ours is good from 3 m.

## 6. Wind: `breeze`

One formula for everything that moves, or nothing fits together. The lean grows with strength to the power 1.6 and points downwind; the swinging comes on top; never multiply time by strength inside a sine. Limbs hear the wind .8 s late, branches .3 s. Leaves: 3.7 Hz, hardly any below a light breeze. Short grass moves by 1 to 3 mm: below a pixel (T).

**Trap (B):** nodes that only read the scene time get no motion blur in Cycles. Shape keys and keyframes do.

## 7. Sky

A photographed sky must obey our sun: `sky_for_sun` (skill `light`) takes the photo's sun out, turns clouds and light to ours, brings it to real lux. When the sky is in the picture `clouds=2.3`, otherwise its clouds are darker than a sunny sidewalk and look like evening (T). Late sun at 29 degrees: 95,000 lux across the rays, 17,000 from the sky, EV 14.9.

## 8. Beyond the fence (B)

Rooms behind the windows (blind, half-drawn blind, curtain, dark room 1.6 m deep), not black holes; dirty water under four of five sills; roofs that sag by 1.2 cm; poles with sagging wires (.55 to .82 m on 35 m); half of everything hidden by a tree. Far trees need sprays of leaves, not evenly spread diamonds.

## 9. Small life with real numbers (B)

Finch: the head jumps every .16 to .7 s, each time 75 ms; a hop lasts 130 ms and is 16 mm high; it crouches 80 ms before take-off; 17 to 18 beats a second. Crow 11 m/s, 4.4 beats. White butterfly 2.4 m/s, 11.8 beats. A leaf sinks at 1.1 m/s, swings 11 cm to each side in about a second and trembles after landing.

## 10. What did not pay off

Grass in a light wind, mower stripes, haze of 2 %, footprints that recover, thick shingles as geometry (looked like wooden steps) (B). More relief on living leaves (crumpled foil), full-strength concrete photos (T).

**Cost (T):** 109 m2 of lawn 8.2 million triangles drawn, 4 s to build; a branch of 74 leaves 10 s; a far tree 2 s; wall 28 s, slab 53 s, once. The whole garden 12.9 million triangles, 1.6 GB on the card, 22 to 32 s a picture in HD with 128 samples.

**Too green in the finished picture?** The camera's contrast and a warm white balance add a third to all greens. Leave the paint, correct the picture (skill `look`: `greens`, `develop --greens .7`).
