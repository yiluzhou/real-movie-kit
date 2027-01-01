"""Are poses really held, do held poses tremble as little as said, has the cartoon skin two tones and an outline of the right width?

    python kit.py test test_handmade             about 15 s, processor only; must end with ALL RIGHT
"""

# kit: runs=blender

import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import handmade as hm

bad = []


def say(good, text, more=""):
    print("TEST %s  %s  %s" % ("ok " if good else "BAD", text, more))
    good or bad.append(text)


bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
D = moviekit.temp("test_handmade")


def ball(x, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=.05, location=(x, 0, .05))
    o = bpy.context.object
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


a = ball(0, hm.toon("T", (.8, .4, .2), shade=.4))
a.keyframe_insert("location", frame=1)
a.location.x = .24
a.keyframe_insert("location", frame=25)
for f in a.animation_data.action.fcurves:
    for q in f.keyframe_points:
        q.interpolation = "LINEAR"
at = lambda f: (s.frame_set(f), a.matrix_world.translation.copy())[1]
free = [at(f).x for f in range(1, 25)]
hm.twos([a], every=2)
X = [at(f).x for f in range(1, 25)]
say(all(abs(X[i] - X[i + 1]) < 1e-7 for i in range(0, 24, 2)) and all(X[i + 2] - X[i] > .015 for i in range(0, 22, 2)), "every pose stands for two pictures")
say(all(abs(X[i] - free[i]) < 1e-6 for i in range(0, 24, 2)), "and is the pose of its first picture")
hm.boil([a], size=.1, every=2, last=24)
P = np.array([at(f) for f in range(1, 25)])
e = np.linalg.norm(P - np.column_stack([X, np.zeros(24), np.full(24, .05)]), axis=1)
say(.00003 < e.mean() < .0005 and all(np.allclose(P[i], P[i + 1]) for i in range(0, 24, 2)), "held poses tremble by a fraction of a millimetre", "%.2f mm" % (1000 * e.mean()))
hm.smooth([a])
say(np.allclose([at(f).x for f in range(1, 25)], free), "smooth() brings back what was there")
a.animation_data_clear()
a.location = (0, 0, .05)
hm.squash(a, .8)
say(abs(np.prod(a.scale) - 1) < 1e-6 and abs(a.scale[2] - .8) < 1e-6, "flatter, the same amount")
a.scale = (1, 1, 1)
hm.outline(a, .003, color=(0, 0, 0))
b = ball(.14, hm.clay("C", (.1, .25, .6)))
hm.lumps(b, .1)
L = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
L.data.energy, L.data.angle, L.rotation_euler = math.pi, .01, (math.radians(50), 0, math.radians(40))
c = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
c.data.type, c.data.ortho_scale = "ORTHO", .3
c.location, c.rotation_euler = (.07, -1, .05), (math.radians(90), 0, 0)
for o in (L, c):
    s.collection.objects.link(o)
w = bpy.data.worlds.new("W")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = .0
s.world = w
s.camera, s.render.engine, s.cycles.samples, s.cycles.use_denoising = c, "CYCLES", 32, False
s.cycles.device = "CPU"
s.render.resolution_x, s.render.resolution_y, s.render.film_transparent = 600, 300, True
s.view_settings.view_transform = "Raw"
s.render.image_settings.file_format, s.render.image_settings.color_mode = "OPEN_EXR", "RGBA"
s.render.filepath = D + "/two.exr"
bpy.ops.render.render(write_still=True)
im = bpy.data.images.load(D + "/two.exr")
p = np.array(im.pixels[:], np.float32).reshape(300, 600, 4)[::-1]
px = 600 / .3
red, alpha = p[..., 0], p[..., 3]
row = int(150)
line = np.nonzero((alpha[row] > .5) & (red[row] < .02))[0]
left = line[line < 200]
say(abs(len(left) - .003 * px) <= 1.6, "the outline is 3 mm wide", "%d pixels, should be %.0f" % (len(left), .003 * px))
m = np.zeros((300, 600), bool)
yy, xx = np.mgrid[:300, :600]
m = np.hypot(xx - 160, yy - 150) < 92
v = red[m]
two = ((np.abs(v - .32) < .03) | (np.abs(v - .8) < .05)).mean()
say(two > .93 and (np.abs(v - .32) < .03).mean() > .1 and (np.abs(v - .8) < .05).mean() > .1, "the cartoon skin has two tones and hardly anything between", "%.0f %%" % (100 * two))
q = p[120:200, 400:480, 2]
say(q.std() / q.mean() > .01 and not np.allclose(q, q.mean()), "clay is not smooth", "%.3f" % (q.std() / q.mean()))
say(bool((np.hypot(xx - 440, yy - 150)[alpha > .5][np.hypot(xx - 440, yy - 150)[alpha > .5] < 130]).max() < 112), "its outline stays a ball with dents")
print("ALL RIGHT" if not bad else "WRONG: %d" % len(bad))
