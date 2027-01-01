"""A whole small shot of 3 seconds, a dark workshop in low sun with a lamp that swings and a lid that falls shut.

The sun shines towards the camera, and a hand holds it. Order in the script: scene and pictures a second, things,
movement (swing), light, camera, hand. Nothing has to be fetched. Made by an agent that had never seen the skills, in
18 minutes.

    python kit.py run workshop_film -P skills/start/examples/workshop.py -- FOLDER 16 6       keeps the shot as pure
                                          light: folder, samples, minutes; start it again and it goes on
    python kit.py run develop FOLDER OUT.mp4 --beam .8 --room=-2.5,-3,0,2.5,3,2.8 --calm 4 --camera
                                          develops it, with the beam of light in the air (skill look)
    python kit.py run sunplan -P skills/start/examples/workshop.py -- OUT       (clay, tells and walk the same way)

The hits of the lid are written to hits.json in the scratch folder "workshop" (or the folder in the variable WORKSHOP):
second and speed, for the sound. Weak, so correct it when you build on it: every wood is the same, nothing stands
around, nobody is seen who lets the lid fall, the lid has no hinges.
"""

# kit: runs=blender card=no

import math
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import handheld
import real_light as rl
import swing

OUT = os.environ.get('WORKSHOP', moviekit.temp("workshop"))
os.makedirs(OUT, exist_ok=True)
N = 72
scene = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
scene.render.engine = 'CYCLES'
scene.render.fps = 24
scene.frame_start, scene.frame_end = 1, N
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 640, 360, 100
scene.cycles.device = 'CPU'
scene.cycles.diffuse_bounces = 6
scene.cycles.samples = 16
random.seed(4)
lin = lambda c: tuple((v / 255) ** 2.2 for v in c) + (1,)


def mat(name, rgb, rough=.6, stretch=(3, 30, 30), var=.35, metal=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = stretch
    no = nt.nodes.new('ShaderNodeTexNoise')
    no.inputs['Scale'].default_value = 2
    no.inputs['Detail'].default_value = 6
    r = nt.nodes.new('ShaderNodeMapRange')
    r.inputs['To Min'].default_value = 1 - var
    r.inputs['To Max'].default_value = 1 + var
    mx = nt.nodes.new('ShaderNodeVectorMath')
    mx.operation = 'SCALE'
    mx.inputs[0].default_value = lin(rgb)[:3]
    g = nt.nodes.new('ShaderNodeMapRange')
    g.inputs['To Min'].default_value = rough - .1
    g.inputs['To Max'].default_value = rough + .1
    L = nt.links.new
    L(tc.outputs['Object'], mp.inputs[0])
    L(mp.outputs[0], no.inputs[0])
    L(no.outputs[0], r.inputs[0])
    L(no.outputs[0], g.inputs[0])
    L(r.outputs[0], mx.inputs['Scale'])
    L(mx.outputs[0], p.inputs['Base Color'])
    L(g.outputs[0], p.inputs['Roughness'])
    p.inputs['Metallic'].default_value = metal
    return m


wall, floor, wood, pale = mat('Wall_boards', (112, 88, 66), .7, (30, 30, 2)), mat('Floor_boards', (120, 92, 66), .55,
    (30, 2, 30)), mat('Bench_wood', (128, 92, 60), .5, (2, 30, 30)), mat('Box_wood', (168, 126, 82), .5, (3, 40, 40))
grass, enamel, dark = mat('Grass', (95, 105, 60), .9, (1, 1, 1)), mat('Enamel', (38, 62, 50), .3, (2, 2, 2),
    .1), mat('Cord_black', (35, 33, 32), .6, (2, 2, 2), .1)


def box(name, x0, x1, y0, y1, z0, z1, m, at=None, rot=(0, 0, 0), bevel=.002):
    at = Vector(at if at else ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    me = bpy.data.meshes.new(name)
    v = [Vector((x, y, z)) - at for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    o.location = at
    o.rotation_euler = rot
    scene.collection.objects.link(o)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL')
        b.width = bevel
        b.segments = 2
    return o


def turned(name, prof, m, at, seg=48):  # lathe: (radius, z) pairs
    v = [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg),
            z) for r, z in prof for i in range(seg)]
    f = [(k * seg + i, k * seg + (i + 1) % seg, (k + 1) * seg + (i + 1) % seg,
            (k + 1) * seg + i) for k in range(len(prof) - 1) for i in range(seg)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.materials.append(m)
    [setattr(p, 'use_smooth', True) for p in me.polygons]
    o = bpy.data.objects.new(name, me)
    o.location = at
    scene.collection.objects.link(o)
    return o
# room 5 x 6 x 2.8 m, window in the far wall (+Y): x .1 to 1.3, z 1.0 to 2.3
for i in range(25):
    box('Floorboard_%02d' % i, -2.5 + i * .2, -2.302 + i * .2, -3, 3, -.03, random.uniform(-.002, .001), floor)
box('Subfloor', -2.62, 2.62, -3.12, 3.12, -.1, -.031, dark, bevel=0)
box('Ceiling', -2.62, 2.62, -3.12, 3.12, 2.8, 2.9, wall, bevel=0)
box('Wall_left', -2.62, -2.5, -3.12, 3.12, -.1, 2.8, wall, bevel=0)
box('Wall_right', 2.5, 2.62, -3.12, 3.12, -.1, 2.8, wall, bevel=0)
box('Wall_behind', -2.5, 2.5, -3.12, -3, -.1, 2.8, wall, bevel=0)
box('Wall_far_left', -2.5, .7, 3, 3.12, -.1, 2.8, wall, bevel=0)
box('Wall_far_right', 1.9, 2.5, 3, 3.12, -.1, 2.8, wall, bevel=0)
box('Wall_far_below', .7, 1.9, 3, 3.12, -.1, 1.0, wall, bevel=0)
box('Wall_far_above', .7, 1.9, 3, 3.12, 2.3, 2.8, wall, bevel=0)
for x in (.7, 1.28, 1.86):
    box('Sash_v', x, x + .04, 3.03, 3.07, 1.0, 2.3, wood)
for z in (1.0, 1.42, 1.84, 2.26):
    box('Sash_h', .7, 1.9, 3.032, 3.068, z, z + .04, wood)
box('Window_sill', .64, 1.96, 2.9, 3.03, .97, 1.0, wood)
box('Ground_outside', -20, 20, 3.2, 40, -.4, -.3, grass, bevel=0)
box('Hedge_outside', -15, 15, 14, 16, -.3, 1.6, grass, bevel=0)
# bench, box with lid, shelf, planks
box('Bench_top', -1.0, .95, -.35, .38, .82, .87, wood, bevel=.004)
for x in (-.95, .82):
    for y in (-.3, .26):
        box('Bench_leg', x, x + .08, y, y + .08, 0, .82, wood)
box('Bench_rail', -.95, .9, .28, .32, .3, .42, wood)
X0, X1, Y0, Y1, Z0, Z1, T = -.05, .42, -.13, .2, .8695, 1.07, .015
box('Chest_front', X0, X1, Y0, Y0 + T, Z0, Z1, pale)
box('Chest_back', X0, X1, Y1 - T, Y1, Z0, Z1, pale)
box('Chest_floor', X0, X1, Y0, Y1, Z0, Z0 + T, pale)
box('Chest_left', X0, X0 + T, Y0 + T, Y1 - T, Z0, Z1, pale)
box('Chest_right', X1 - T, X1, Y0 + T, Y1 - T, Z0, Z1, pale)
# origin on the hinge, the lid reaches towards the camera (-Y)
lid = box('Lid', X0 - .01, X1 + .01, Y0 - .012, Y1, Z1, Z1 + .018, pale, at=((X0 + X1) / 2, Y1, Z1))
box('Shelf', -2.5, -2.2, .6, 2.6, 1.5, 1.53, wood)
for i in range(7):
    turned('Jar_%d' % i, [(0, 0), (.045, 0), (.047, .01), (.047, .13), (.03, .15), (.03, .17), (0, .17)],
        random.choice((enamel, dark, pale)), (-2.34, .8 + i * .26 + random.uniform(-.04, .04), 1.53))
for i in range(4):
    box('Plank_%d' % i, -1.9 + i * .13, -1.78 + i * .13, 2.60, 2.63, 0, 2.1 - .2 * (i % 3), pale,
        at=(-1.84 + i * .13, 2.62, 0), rot=(math.radians(-7), 0, math.radians(random.uniform(-3, 3))))
# lamp on its cord, origin where it is fastened
LX, LY = -.22, .55
lamp = turned('Lamp',
    [(.004, 0), (.004, -1.10), (.03, -1.10), (.032, -1.15), (.06, -1.165), (.18, -1.27), (.182, -1.275),
        (.176, -1.272), (.056, -1.172), (.02, -1.16)], enamel, (LX, LY, 2.8))
glass = bpy.data.materials.new('Bulb_glass')
rl.glow(glass, 40000, 2700)
bulb = turned('Bulb_glass', [(0, .0), (.012, -.005), (.014, -.03), (.03, -.06), (.022, -.085), (0, -.092)], glass,
    (0, 0, -1.16))
bulb.parent = lamp
light = rl.lamp('Bulb', 'bulb', at=(0, 0, -1.29), scene=scene)
light.parent = lamp
# movement
fall = swing.hinge(lid, 'X', start=-75, length=.171, wide=.342 / 3.46, reach=.342, down=90, stops=[(0, .25)],
    first=26, frames=N, on_picture=0)
sway = swing.hang(lamp, length=1.2, push=(.35, .1), first=1, frames=N)
print('LID ', fall['say'])
print('LAMP', sway['say'])
print('HITS', fall['hits'])
print('LOUD', swing.loud(fall['hits']))
swing.events(fall, OUT + '/hits.json', 'lid')
# light
sun = rl.daylight(scene, elevation=14, azimuth=20)
rl.panel('Window_behind', 9000, 7500, (1.1, 1.1), at=(-.9, -2.9, 1.7), to=(0, 1, 1.0))
# camera in a hand
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
scene.collection.objects.link(cam)
scene.camera = cam
for fr, p in ((1, (-.15, -2.35, 1.52)), (N, (-.10, -2.23, 1.50))):
    cam.location = p
    cam.rotation_euler = (Vector((.12, .5, 1.22)) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert('location', frame=fr)
    cam.keyframe_insert('rotation_euler', frame=fr)
print('CAM ', rl.camera(scene, lens=28, f=11, ev='meter', kelvin=5200, focus=2.6)['say'])
# after rl.camera: it measures with the lens
print('HAND', handheld.recorded(cam, 'closeup', strength=1.0, frames=N)['say'])
