"""Does ordinary take colour out of the greens of a scene, and only out of them?

    python kit.py test test_ordinary          10 s, no graphics card; must end with ALL RIGHT

Three balls (green, skin, and a green that comes out of a node) on a grey floor: their colours are read in the materials, and the
whole command is run once on small pictures.
"""

# kit: runs=blender

import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import ordinary

D = moviekit.temp("test_ordinary")
bad = []
sc = bpy.context.scene


def ok(name, good, more=''):
    print('TEST %-4s %s  %s' % ('ok' if good else 'BAD', name, more))
    good or bad.append(name)


def ball(name, colour, x, node=False):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.5, location=(x, 0, .5))
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = m.node_tree.nodes['Principled BSDF'].inputs['Base Color']
    if node:
        n = m.node_tree.nodes.new('ShaderNodeRGB')
        n.outputs[0].default_value = (*colour, 1)
        m.node_tree.links.new(n.outputs[0], s)
    else:
        s.default_value = (*colour, 1)
    bpy.context.object.data.materials.append(m)
    return s


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
GREEN, SKIN = (.10, .40, .05), (.60, .35, .25)
a, b, c = ball('Green', GREEN, -1.2), ball('Skin', SKIN, 0), ball('Green_node', GREEN, 1.2, True)
bpy.ops.mesh.primitive_plane_add(size=20)
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
sc.collection.objects.link(sun)
sun.data.energy = 50
sun.rotation_euler = (.9, 0, .6)
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
sc.collection.objects.link(cam)
cam.location = (0, -6, 1.6)
cam.rotation_euler = (1.38, 0, 0)
sc.camera = cam
sc.cycles.device = 'CPU'
sc.render.resolution_x, sc.render.resolution_y = 640, 360
strong = lambda v: (max(v[:3]) - min(v[:3])) / max(v[:3])
ordinary.main([D + '/o.jpg', '--size', '240', '--spp', '8', '--greens', '.6'])
ok('green lost four tenths of its colour', abs(strong(a.default_value) / strong(GREEN) - .6) < .01,
    '%.2f to %.2f' % (strong(GREEN), strong(a.default_value)))
ok('skin stays', np.allclose(b.default_value[:3], SKIN))
ok('a colour out of a node goes through the group', c.links[0].from_node.type == 'GROUP')
ok('the sun is out, the sky is grey', sun.hide_render and sc.world is not None)
ok('a second call changes linked colours only once', ordinary.greens(.6) >= 0 and c.links[0].from_node.inputs[0].links[
    0].from_node.type == 'RGB')
ok('before, after and both are there', all(os.path.getsize(D + '/' + n) > 2000 for n in ('o.jpg', 'o_pretty.png',
            'o_ordinary.png')))
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.stdout.flush()
os._exit(bool(bad))
