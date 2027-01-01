# Looks made by hand

Clay, paper, flat colours with a line. `handmade` has the materials and the movement for Blender. Numbers from [blender-claymation-skill](https://github.com/angrypenguinpng/blender-claymation-skill) by angrypenguinpng and [claymation](https://github.com/fournarin/claymation) by fournarin (both MIT); **(T)** = tried here on single pictures, no whole film was made with it yet.

![Left clay, right cartoon colours with an outline: the same figure](handmade.jpg)

## Movement decides, not the material

- **Poses are held**: `twos`, 12 poses a second. Smooth gliding is what gives clay away as computed. 8 a second is rough and homemade, 24 only for very quick things. The camera obeys the same step.
- **A held pose still trembles** (`boil`): .1 to .2 mm and a quarter of a degree for a figure of 10 cm, new at each pose. Table and walls stand still.
- Strong poses held for 3 to 8 pictures; before a jump down by 12 to 18 %, in the air 8 to 15 % longer, flat again, then rest. `squash` keeps the amount.
- Blinks are two pictures. Faces are exchanged, not bent: one mouth out, the next one in (`mouths` with six shapes, `soft=0`).
- Water, smoke, splashes are things too: rings of clay, three to five white balls that grow and shrink, drops on a wire.
- The lamp may flicker by 1 %, not more.

## Clay

- The set is small: figures 5 to 10 cm, lens 50 mm half a metre away, backdrop 30 to 60 cm behind. Only a little softness in the distance: the user's picture shall be clear.
- Finger marks are about 9 mm wide, **whatever the size of the thing**. Give `size` truthfully.
- Too bright turns clay into pastel plastic: exposure -.3 to -1. One warm lamp from the front left, a tenth as much cool light from the other side.
- Nothing straight, nothing exactly round (`lumps`), edges pressed, not cut.

## Flat colours and a line

- Two tones, one hard border (`toon`), ONE strong lamp, little light from around. Faces: turn the lamp until the shadow falls where you would draw it; move `border` for each part.
- The line (`outline`) is 1 to 1.5 % of the height of the figure, a little thicker for the near ones. It follows the outline, not the folds inside: draw those as thin dark shapes.
- Colours of the shadow: not black in it, but darker and a little towards blue or violet.
- "Raw" or "Standard" as view transform, otherwise the colours are not the ones that were chosen.

## Cut paper

Planes of 1 to 2 mm with a white cut edge, each a few millimetres above the next, so that the lamp throws small true shadows; rough paper in the surface; joints are seen (brads, strips of tape). It turns at joints, it never bends. On twos.

## What goes wrong

| sign | cause | cure |
|---|---|---|
| looks like plastic | too much shine, no marks, or light in it like wax | roughness .5 to .7, `marks=.5`, subsurface below .15 |
| everything crawls | the set trembles too | `boil` for figures only |
| the line is missing in places | open surface, or thinner than a pixel | closed shapes; 2 pixels in the small version |
| the border of the tones is grey | a sky or a large soft lamp | one sun, world below .3 |
| a mirror or glass shows no line | the line is for the camera only | on purpose |
