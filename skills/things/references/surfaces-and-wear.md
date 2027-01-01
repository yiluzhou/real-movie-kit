# Surfaces with a past, and how things are built

Marks: (T) tried or measured with this kit. (R) read in the work of others, not tested. Nothing else is a fact, only good practice.

1 wear has a cause - 2 numbers for wear - 3 something spreads - 4 metal, glass, paint - 5 shape - 6 set dressing - 7 movement

## 1. Wear has a cause and a place

Ask of every mark: **who made it?** Streaks run down below the window, rust below the metal, tiles are missing at the old waterline, dust lies on what looks up, hands polish, feet dull. Noise that covers everything evenly is the look of a computer.

- The photo of a surface carries only colour, no light and no shine. Joints, cracks and dents are shape; the shine comes from the gloss, so it moves when the camera moves.
- Nothing real has one colour and one gloss. `craft.vary(material)` of NVlabs' kit (after `import objects`) changes both a little over the surface.
- **Two surfaces meet by height, not by a soft mask** (R): `t = clamp((hB - hA + (2*mask - 1)) * contrast + .5)`, hA and hB = how high each surface is. Then sand, dirt, moss and snow fill the cracks first.
- **How fine may grain be?** 100 mm on 500 pixels: a grain of .4 mm is 2 pixels. Finer turns to noise or is wiped away by the denoiser. The shot decides, not the feeling.
- Is the photo healthy? A non-metal has a middle brightness of 50 to 200 of 255 and no pure black or white; a gloss picture that hardly varies (spread below .02) is dead (R).
- Your own snapshot as a surface: divide it by its strongly blurred brightness first (radius = short side / 20, strength .6), or the lamp of the photo stays in it (R).
- A scanned thing that looks foreign in the room: less saturation (.42 to .8), bleached where it looks up, soil on the lowest 8 to 45 cm, roughness up by .12 to .25 (R); dust on top with `dirt.dress(material, dust=.25)` (T).

## 2. Numbers for wear (R, except where marked)

| | |
|---|---|
| paint worn to metal | damage = (.48 slow blotches + .27 fine grit + .25 edge) x how much this part is exposed; primer from .48, bare metal from .69. The blotches decide, not the edge |
| stain under a nail | dark halo of 8 to 9 mm, below it a run 5 mm wide and 20 to 48 mm long, wandering by 1.8 mm; starts again at the next board |
| relief | turned brass .014 mm, wood pores .048 mm, leather .154 mm |
| brass | roughness +.18 where oxidised, -.075 where rubbed |
| turned wood | colour from rings in space (2.7 mm a ring, axis beside the piece), not from a wrapped photo |
| greasy halo round a handle | .30 to .40 looks right, .80 reads as a scorch mark (T) |
| cabinet doors after ten years | .8 mm sideways, 1.6 mm in height, .16 degrees crooked, open by up to .35 degrees (`dirt.hang`, T) |
| printed paper | 3.5 % uneven brightness, a yellow tint, edges browner within 3 % of the size; no sheet lies flat |
| a crease in an old shoe | 45 % of it is always there, also when the foot is straight |

## 3. Something dries, soaks, spreads, is eaten away (T)

![Concrete that dries from its edge, at four moments](drying.jpg)
*Concrete: Poly Haven (CC0). Made with `front`.*

`front.make(h, w, metres, start)` draws one map that says when every point changes; `front.in_blender(material, map, [(1, 0), (96, 1)])` puts it into a finished material. At share .43 exactly 43 of 100 points have changed: the picture shows the number a narrator says. Give dark grains a small `delay`, then drying looks real.

## 4. Metal, glass, paint

- Start from measured values: `real_materials` (122 substances). Roughness 0 there means the pure, polished substance; a used thing has .15 to .5.
- **Metal and glass are lit by what they mirror.** A wide white panel and a black card; slide the panel until a bright band follows the edge. A shiny part that is a black hole needs something bright to mirror, not more contrast.
- Painted metal is not metal; only the chips are. Coloured shiny metal (anodised, candy paint) turns grey blue as pure metal: metal .35 and a clear coat of .6 (R).
- A glass or a liquid must be a closed body with its skin outwards, in true size. Where a drink touches the glass let it reach .2 mm into the glass (skill `check` finds holes).
- A coated lens: refraction 1.52, a thin film of 395 nm with 1.37: blue reflections (R).
- A lit lamp shade glows with lumen / (pi x area in m2) nits: 420 lumen, .25 m2 = 535 nits. Brightest just below the middle, a third at the top, redder where darker (R).
- Judge a surface under three lights: soft, hard and low from the side, and the film's own.

## 5. Shape

- **Edges** rounded by 1 to 2 mm catch the light. Without them everything looks like plastic.
- **How many segments does a round edge need?** 3.14 x root of its radius in pixels: 100 px 32, 400 px 63, 1600 px 126. Smooth shading does not help at the outline.
- **Cardboard look:** a handle, frame or moulding with ten or fewer different depths looks cut out, however many triangles it has (R).
- Put it together as its maker does: a knob sits on a collar with a visible gap; an opening has a rim and a floor of its own; two materials meet at a real edge. A dark spot is not a hole.
- **Almost touching** is a fault of its own: a gap below 2 % of the smaller part = a handle that misses its mug. What stands sinks in by .5 to 1 mm.
- Left and right hands, wings, shoes are a mirror image, never a half turn.
- Looking through holes at an angle: free width = 2 x radius - thickness x tan(angle). A 3 mm plate with 3 mm holes looks closed from 45 degrees on, and that is right.
- Macro, a 15 cm thing that fills the picture: at 75 mm, f/24 and .35 m only 15 mm are sharp, with any lens. Photographers stack several pictures; here switch the blur off.

## 6. Setting the scene

Nothing in line, nothing twice; move three things out of line and add one that does not belong. Things have a reason to be there: somebody was about to cook. Let fruit really fall. A whole scanned set is loaded at once: hide what you do not use. Of many small things only the large ones need a shadow of their own.

Most of the finest things (below 1 mm) never reach a 1080p picture. Look where the eye rests and work there.

## 7. Movement

- What hangs or turns on a hinge: `swing`. What falls: `objects.fall`. What has springs, waves or bends: `motion-physics`:

```python
import sys; sys.path.insert(0, KIT + "/lib"); import moviekit; sys.path.append(moviekit.store("motion-physics")); import physics as ph
ph.fall(t, .20, .3); ph.hits(.20, .3)                                # let go 20 cm above the table; when it lands and lands again
r = ph.ride(lambda t: (8 * t, 0., 0.), 10); r.body(3.0); r.wheel(3.0, 1.35, .7)      # a car on springs: rise, nose, lean; the wheels
```

  Braking with 4 m/s2 lets the nose dive .8 degrees; on an uneven road at 29 km/h the body moves 4 mm, the wheels 16 mm (calculated, not yet seen in a picture of ours).
- **Speeding up:** never `speed(t) * t`. With q = (t - start) / D from 0 to 1: `turns = base * t + gain * (D * (q**3 - q**4 / 2) + time after the ramp)` (T: right to 0.00000003 turns; the usual mistake spins more than twice too fast).
- **Loops:** let everything use whole multiples of one angle, 2 pi t / length: 1, 2, 3, 5, 7 times, with different offsets. Then place and speed agree at both ends. Compare two pictures on each side of the seam.
- **Traces stay behind:** rings, wakes and dust are written into the world at the place of the contact, not tied to the thing that made them.
- **Something heavy lands:** it stops for a moment; sparks, dust and sound start exactly there, then small chips, then settling grit. Too weak? Take layers away before making it louder.
- A wheel: move the vehicle by 2 pi r, and a marked spoke must be back. A mirrored copy turns the wrong way round.
