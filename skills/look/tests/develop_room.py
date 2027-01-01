"""The little room with a window hole that test_develop renders; not a test by itself.

    blender -b --factory-startup -P develop_room.py -- FOLDER film       nine pictures kept as light, and one by Blender itself
    blender -b --factory-startup -P develop_room.py -- FOLDER clear      only the sun, no bounces, clear air
    blender -b --factory-startup -P develop_room.py -- FOLDER fog        the same with Blender's own path-traced fog

A closed room of 4 x 4 m, a hole in its west wall, sun 35 degrees high from there, a red box that glides along the back wall.
"""

# kit: runs=blender

import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import record

D, WHAT = sys.argv[-2], sys.argv[-1]
sc = bpy.context.scene
SUN = (35, 265)
ROUND = ((0, 0, 1.3), 8)


def mat(c):
    m = bpy.data.materials.new('m')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*c, 1)
    b.inputs['Roughness'].default_value = 1
    b.inputs['Specular IOR Level'].default_value = 0
    return m


def box(lo, hi, c):
    bpy.ops.mesh.primitive_cube_add(size=1, location=[(a + b) / 2 for a, b in zip(lo, hi)])
    o = bpy.context.object
    o.scale = [b - a for a, b in zip(lo, hi)]
    o.data.materials.append(mat(c))
    return o


def room():
    g = (.35, .33, .30)
    box((-2.2, -2.2, -.2), (2.2, 2.2, 0), (.3, .2, .12))
    box((-2.2, -2.2, 2.6), (2.2, 2.2, 2.8), g)
    box((-2.2, 2, 0), (2.2, 2.2, 2.6), g)
    box((2, -2.2, 0), (2.2, 2.2, 2.6), g)
    box((-2.2, -2.2, 0), (2.2, -2, 2.6), g)
    # the west wall with its hole: y 0 to 1, z 1 to 2.1
    box((-2.2, -2, 0), (-2, 2, 1.0), g)
    box((-2.2, -2, 2.1), (-2, 2, 2.6), g)
    box((-2.2, -2, 1), (-2, 0, 2.1), g)
    box((-2.2, 1.0, 1), (-2, 2, 2.1), g)
    m = box((.9, 1.2, 0), (1.3, 1.6, .5), (.7, .1, .05))
    m.name = 'Mover'
    for f, x in ((1, .6), (9, 1.4)):
        m.location.x = x
        m.keyframe_insert('location', frame=f)


def light():
    l = bpy.data.lights.new('Sun', 'SUN')
    l.energy = 60
    l.angle = math.radians(.53)
    s = bpy.data.objects.new('Sun', l)
    sc.collection.objects.link(s)
    s.rotation_euler = record.to_sun(*SUN).to_track_quat('Z', 'Y').to_euler()
    sc.world = sc.world or bpy.data.worlds.new('w')
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (.5, .6, .8, 1)
    bg.inputs[1].default_value = 8 if WHAT == 'film' else 0


def camera():
    c = bpy.data.cameras.new('c')
    c.lens = 24
    c.clip_end = 100
    o = bpy.data.objects.new('c', c)
    sc.collection.objects.link(o)
    sc.camera = o
    o.rotation_mode = 'QUATERNION'
    for f, x in ((1, .2), (9, .1)):
        o.location = (x, -1.8, 1.3)
        o.rotation_quaternion = (Vector((-.1, 2, 1.0)) - o.location).to_track_quat('-Z', 'Y')
        o.keyframe_insert('location', frame=f)
        o.keyframe_insert('rotation_quaternion', frame=f)


def fog():
    """thin smoke that fills the room: one sees 200 m far, light goes the same way in all directions"""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 1.3))
    v = bpy.context.object
    v.scale = (3.96, 3.96, 2.58)
    a = bpy.data.materials.new('fog')
    a.use_nodes = True
    n = a.node_tree.nodes
    n.clear()
    q = n.new('ShaderNodeVolumeScatter')
    q.inputs['Density'].default_value = 3.912 / 200
    q.inputs['Color'].default_value = (1, 1, 1, 1)
    q.inputs['Anisotropy'].default_value = 0
    u = n.new('ShaderNodeOutputMaterial')
    a.node_tree.links.new(q.outputs[0], u.inputs['Volume'])
    v.data.materials.append(a)


def save(path, kind, depth):
    i = sc.render.image_settings
    i.file_format, i.color_mode, i.color_depth = kind, 'RGB', depth
    sc.frame_set(5)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
room()
light()
camera()
r, k = sc.render, sc.cycles
r.engine = 'CYCLES'
k.device = 'CPU'
r.use_motion_blur = False
r.fps = 24
r.dither_intensity = 0
sc.frame_start, sc.frame_end = 1, 9
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'
sc.view_settings.exposure = -1.5
if WHAT == 'film':
    r.resolution_x, r.resolution_y = 480, 270
    k.max_bounces = 4
    record.start(sc, D, sun=SUN, around=ROUND, moving=['Mover'])
    record.film(sc, D, frames=range(1, 10), samples=12)
    k.seed = 5
    save(D + '/own.png', 'PNG', '16')
else:  # only the sun, no bounces: once clear, once with real fog
    r.resolution_x, r.resolution_y = 240, 134
    k.max_bounces = 0
    k.use_denoising = False
    sc.view_settings.exposure = 0
    if WHAT == 'clear':
        record.start(sc, D, sun=SUN, around=ROUND, frames=[5])
        record.film(sc, D, frames=[5], samples=64)
    else:
        fog()
        k.volume_bounces = 0
        k.samples = 900
        k.volume_max_steps = 256
        save(D + '/fog.exr', 'OPEN_EXR', '32')
sys.stdout.flush()
os._exit(0)
