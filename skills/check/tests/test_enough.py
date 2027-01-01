"""Does enough.py measure the noise that is really left? A dim room with one small lamp, 4 and 64 samples.

    python kit.py test test_enough          30 s, processor only; must end with ALL RIGHT
"""

# kit: runs=blender

import io
import math
import os
import re
import sys
from contextlib import redirect_stdout

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import enough

bad = []


def say(good, text):
    print('TEST %s  %s' % ('ok ' if good else 'BAD', text))
    good or bad.append(text)


bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine, s.cycles.device = 'CYCLES', 'CPU'
s.render.resolution_x, s.render.resolution_y, s.cycles.max_bounces = 960, 540, 4
s.render.threads_mode, s.render.threads = 'FIXED', 5
m = bpy.data.materials.new('Wall')
m.use_nodes = True
m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.6, .55, .5, 1)
for name, at, turn in (('Floor', (0, 0, 0), (0, 0, 0)), ('Back', (0, 2, 1.3), (math.pi / 2, 0, 0)),
        ('Left', (-2, 0, 1.3), (0, math.pi / 2, 0)), ('Ceiling', (0, 0, 2.6), (math.pi, 0, 0))):
    bpy.ops.mesh.primitive_plane_add(size=4.2, location=at, rotation=turn)
    bpy.context.object.name = name
    bpy.context.object.data.materials.append(m)
bpy.ops.mesh.primitive_cube_add(size=.8, location=(.2, .6, .4))                    # keeps the lamp from the wall
bpy.context.object.data.materials.append(m)
l = bpy.data.objects.new('Lamp', bpy.data.lights.new('Lamp', 'AREA'))
l.data.energy, l.data.size = 30, .5
l.location, l.rotation_euler = (1.2, -.6, .5), (math.radians(60), 0, math.radians(40))
s.collection.objects.link(l)
c = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
c.location, c.rotation_euler, c.data.lens, s.camera = (0, -2.6, 1.3), (math.radians(86), 0, 0), 24, c
s.collection.objects.link(c)
bpy.context.view_layer.update()


def measure(*args):
    enough.av = list(args)
    out = io.StringIO()
    with redirect_stdout(out):
        enough.main()
    t = out.getvalue()
    return t, {int(a): (float(b), float(q)) for a, b, q in re.findall(r'(?m)^ENOUGH +(\d+) \| +([\d.]+) +([\d.]+)', t)}


t, R = measure('--at', '.3,.35', '--samples', '4,64', '--piece', '160')
say(set(R) == {4, 64}, 'two lines: %s' % R)
say(R[4][0] > 1.6 * R[64][0] and R[4][1] > R[64][1], 'more samples, less left after the filter: %.2f against %.2f' % (
        R[4][0], R[64][0]))
# the same place without any chance in the light: a wall that glows by itself
e = bpy.data.materials.new('Glow')
e.use_nodes = True
b = e.node_tree.nodes['Principled BSDF']
b.inputs['Base Color'].default_value, b.inputs['Emission Color'].default_value = (0, 0, 0, 1), (.3, .3, .3, 1)
b.inputs['Emission Strength'].default_value, b.inputs['Specular IOR Level'].default_value = 1, 0
for o in s.objects:
    if o.type == 'MESH':
        o.data.materials[0] = e
l.hide_render = True
t, R = measure('--at', '.3,.35', '--samples', '4', '--piece', '160')
say(R[4][0] < .05 and R[4][1] < .1, 'nothing by chance, nothing left: %.2f and %.2f' % R[4])
say('4 samples are enough' in t, 'and it says so')
t, R = measure('--samples', '4', '--piece', '96')
say('looked at 6 places' in t and len(R) == 1, 'finds its places by itself')
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.stdout.flush()
os._exit(bool(bad))
