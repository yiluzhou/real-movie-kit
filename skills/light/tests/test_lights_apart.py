"""Are the lamps taken apart rightly? Known lamps above a grey floor.

    python kit.py test test_lights_apart        10 s, processor; must end with ALL RIGHT
"""

# kit: runs=blender

import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import lights_apart as la
import real_light as rl

bad = []


def say(what, ok, more=""):
    print("TEST %s  %s %s" % ("ok " if ok else "BAD", what, more))
    if not ok:
        bad.append(what)


bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.resolution_x, S.render.resolution_y = 960, 540
bpy.ops.mesh.primitive_plane_add(size=20)
floor = bpy.context.object
m = bpy.data.materials.new("grey")
m.use_nodes = True
b = m.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (.18, .18, .18, 1)
b.inputs["Specular IOR Level"].default_value = 0
floor.data.materials.append(m)
rl.lamp("Strong", "bulb", at=(-1.5, 0, 1.2), lumen=1500)
rl.lamp("Weak", "bulb", at=(1.5, 0, 1.2), lumen=500)
rl.lamp("Nothing", "candle", at=(1.5, 1, 6), lumen=5)
bpy.ops.mesh.primitive_uv_sphere_add(radius=.1, location=(0, 1.2, .6))
g = bpy.data.materials.new("glow")
rl.glow(g, 500)
bpy.context.object.data.materials.append(g)
bpy.context.object.name = "Globe"
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
S.collection.objects.link(cam)
S.camera = cam
cam.location = (0, 0, 7)
before = {o.name: o.lightgroup for o in S.objects}
P = la.parts(S, 240, 48)
say("every light has its part", set(P) == {"ALL", "Strong", "Weak", "Nothing", "Globe"}, str(sorted(P)))
whole = sum(P[n] for n in P if n != "ALL")
say("the parts add up to the whole", abs(whole.mean() / P["ALL"].mean() - 1) < .01, "%.4f" % (whole.mean() / P["ALL"].mean()))
T = {n: (p, s) for n, p, s, _ in la.table(P)}
say("three times the lumen, three times the light", abs(T["Strong"][0] / T["Weak"][0] - 3) < .1, "%.2f" % (T["Strong"][0] / T["Weak"][0]))
say("a lamp that does nothing is seen", T["Nothing"][0] < .02, "%.2f %%" % (100 * T["Nothing"][0]))
spot = la.table(P, (.7, .4, .05, .1))
say("at a spot on the right the weak lamp is the cause", spot[0][0] == "Weak" and spot[0][2] > .6, "%s %.0f %%" % (spot[0][0], 100 * spot[0][2]))
say("the scene is as before", before == {o.name: o.lightgroup for o in S.objects} and S.render.image_settings.file_format == "PNG")
out = moviekit.temp("lights_apart") + "/test.jpg"
la.sheet(P, la.table(P), out, S)
say("the sheet is written", os.path.getsize(out) > 5000)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
