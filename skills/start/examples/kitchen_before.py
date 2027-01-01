"""A kitchen corner with fruit on a table, the way one usually begins: grey walls, three soft lamps, things in a row.

    python kit.py run kitchen_before -- --still OUT.png                    one picture, 960 x 540, 48 samples, processor
    python kit.py run tells -P skills/start/examples/kitchen_before.py -- --frames 1      names what is wrong with it

All of it is wrong on purpose: the cutting board has sunk into the table (black patch), cups without rounding in equal
steps, a mirror-smooth wall of pure white, a fridge up to the ceiling, light from nowhere. kitchen_after.py is the same
corner after working through the skills.

Fetch first: python kit.py get nanolize, then
python kit.py run library get ph:wooden_table_02 nv:food_produce_banana_bunch_a01 nv:food_produce_eggplant_a01
"""

# kit: runs=blender needs=nanolize card=no from=polyhaven,simready

import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

if '--help' in sys.argv:
    sys.exit(__doc__)
import objects as lib

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 96
sc.render.resolution_x, sc.render.resolution_y = 3840, 2160


def mat(n, c, r=.5, m=0):
    a = bpy.data.materials.new(n)
    a.use_nodes = True
    b = a.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*c, 1)
    b.inputs['Roughness'].default_value = r
    b.inputs['Metallic'].default_value = m
    return a


def box(n, size, at, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    o = bpy.context.object
    o.name = n
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(m)
    return o


def wall(n, w, h, at, rot, m):
    bpy.ops.mesh.primitive_plane_add(size=1, location=at, rotation=rot)
    o = bpy.context.object
    o.name = n
    o.scale = (w, h, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(m)
    return o


white, floor = mat('Wall_paint', (1, 1, 1)), mat('Floor_tiles', (.35, .33, .3), .2)
wall('Floor', 4, 4, (0, 0, 0), (0, 0, 0), floor)
wall('Wall_back', 4, 2.6, (0, 2, 1.3), (math.pi / 2, 0, 0), white)
wall('Wall_left', 4, 2.6, (-2, 0, 1.3), (math.pi / 2, 0, math.pi / 2), white)
wall('Wall_right', 4, 2.6, (2, 0, 1.3), (math.pi / 2, 0, -math.pi / 2), white)
wall('Ceiling', 4, 4, (0, 0, 2.6), (math.pi, 0, 0), white)
t = lib.model('wooden_table_02')[0]
t.name = 'Table'
t.location = (0, 1.2, 0)
bpy.context.view_layer.update()
top = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), (0, 1.2, 2), (0, 0, -1))[1].z
b = lib.model('nv_food_produce_banana_bunch_a01')[0]
b.name = 'Bananas'
b.location = (-.05, 1.05, top + .007)
e = lib.model('nv_food_produce_eggplant_a01')[0]
e.name = 'Eggplant'
e.location = (.28, 1.15, top - .0005)
e.rotation_euler[2] = 1.1
box('Cutting_board', (.34, .22, .02), (-.05, 1.05, top - .0105 + .0005), mat('Board', (.45, .27, .12), .5))
box('Fridge', (.7, .65, 2.6), (1.4, 1.65, 1.3), mat('Steel', (.25, .25, .26), .3, 1))
box('Door', (.85, .04, 2.03), (-1.3, 1.98, 1.015), mat('Door_paint', (.55, .6, .6), .4))
for i in range(4):
    box('Cup.%d' % i, (.07, .07, .09), (-.45 + .1 * i, 1.4, top + .045 - .0005), mat('China', (.85, .83, .8), .1))
w = bpy.data.worlds.new('w')
sc.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[1].default_value = .6
for n, p in (('Key', (-1.2, -1, 2.3)), ('Fill', (1.3, -1, 2.2)), ('Top', (0, .6, 2.5))):
    l = bpy.data.lights.new(n, 'AREA')
    l.energy = 45
    l.size = 1
    o = bpy.data.objects.new(n, l)
    sc.collection.objects.link(o)
    o.location = p
    o.rotation_euler = (Vector((0, 1.2, .9)) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 35
for f, p in ((1, (.35, -.45, 1.45)), (96, (.2, -.25, 1.4))):
    cam.location = p
    cam.rotation_euler = (Vector((.03, 1.15, .86)) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_euler', frame=f)
sc.frame_set(1)
sc.view_settings.view_transform = 'Filmic'
sc.view_settings.exposure = -.5
sc.cycles.use_denoising = True
if '--still' in sys.argv:
    i = sys.argv.index('--still')
    sc.render.filepath = sys.argv[i + 1]
    sc.render.resolution_percentage = 25
    sc.cycles.samples = 48
    sc.cycles.device = 'CPU'
    bpy.ops.render.render(write_still=True)
