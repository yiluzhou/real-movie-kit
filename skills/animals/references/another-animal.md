# Another animal

Marks: no mark = done or measured here; *read* = on a page, not tried. Licences were read at the end of December 2026: read them again before you fetch.

## Order of work

`build_shiba.py` is the example. `fur.py` needs a mesh in one connected piece with bone weights, in its rest pose, in metres.

1. **True size** and plain bone names. Glue the seams of the mesh; skin, eyes, mouth, claws and whiskers apart.
2. **Regions out of the weights:** head, ear, neck, trunk, upper and lower legs, paws, tail.
3. **Length** of the hair for every region (Shiba, cm: head .8, ear .36, neck 3.7, trunk 2.5, paw .7, tail 5.5), **direction** (along the bone, backwards and down), **lift** (.15 flat to .6 a bushy tail). Smooth all of it over the skin.
4. **Draw the skin in** by the height of the coat (`S.shrink`), so that skin plus fur has the size the animal had.
5. **Colours from photos** of the real animal, painted light and seams taken out. Keep the painted face.
6. **Coats:** guard hairs first, then undercoat and fuzz with `lead=S.lead`.
7. Look at four views in sunlight (`dog.jpg`): front, side near, side whole, behind.

![Four views of the finished dog](dog.jpg)

*Top left is the weak view. Model by quander (sketchfab.com), CC BY 4.0, changed.*

The recorded dog fits other four-legged animals of similar build after `LEGS`, `STAND`, `FRONT`, `REAR` and the sizes in `dog.py` are set; only tried with this one dog. Real hairs (*read*): guard hair 50 to 60 thousandths of a millimetre, fine fur 25 to 30, down 15. Drawn ones are thicker (90 to 110), because one stands for several.

## Models with a skeleton (*read*, none of them tried)

- **WildMesh_3D** on Sketchfab: elk (53 movements), bear (81), CC BY 4.0, under 8,000 faces; horse, CC BY-NC 4.0, 82,426 faces. Account needed: a person has to fetch them.
- **Digital Life 3D** on Sketchfab: turtles and fish after scans of real animals, CC BY-NC 4.0. Account needed.
- **Autumn** and six small forest animals of Blender Studio, CC BY 4.0, no login: film quality, drawn style.
- More in [resources/animals.md](../../../resources/animals.md).

Traps: a popular "Animated Cat" with a CC BY label comes out of a video game (its own text names it). The same number of faces at several uploaders means copies: take the oldest. A maker who credits somebody else: read that person's page.

## Judging a skeleton

Never in the rest pose and never with its colours: grey, lamp from the side. Four legs: each leg 40 degrees forward and back, muzzle to the ground, back bent 20, tail sideways 60. Look at armpit, groin and the inside of the joints, for points left behind in the air, for a belly that follows the leg.

- **With ordinary weights a joint keeps cos(half the angle) of its thickness:** 92 % at 45 degrees, 71 % at 90, 38 % at 135; twisted by 170 only 9 % (measured on a tube). A wider soft zone does not help.
- **Cure:** `modifier.use_deform_preserve_volume = True` kept 100 % in every test. Make the soft zone as wide as the limb is thick; a narrow one stretches the skin up to 4.6 times. GLB and FBX do not carry this switch over.
- Names: choose only among the names of the movement's skeleton, from the body outwards. Never trust a name for left and right, fingers or tail: check the side by the coordinate, number chains by their distance from the body.
- A few bones of a file can stand at an offset that has no keys (here an eyelid and a paw were torn off): write it into the movement.
- A glTF file sets the skeleton to quaternions; Blender then ignores the usual angles without a word. `rotation_mode = "XYZ"`.
- An attribute must not have the name of a vertex group: Blender returns nothing and says nothing.

Programs that give a mesh a skeleton (UniRig, MIT, *read*): [resources/people.md](../../../resources/people.md). Rigel3D makes figure and skeleton from one picture, but its model files have no licence: wait.
