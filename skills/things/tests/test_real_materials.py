"""Do the measured values arrive in Blender, and does light obey them?

    python kit.py test test_real_materials        20 s, processor only; must end with ALL RIGHT

Checks: gold throws back its measured colour; one centimetre of red wine lets through what the table says; two centimetres
the square of it; every substance of the table makes a material without an error.
"""

# kit: runs=blender

import math
import os
import sys

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import real_materials as rm

bad = []


def say(what, ok, more=""):
    print("TEST %s  %s %s" % ("ok " if ok else "BAD", what, more))
    if not ok:
        bad.append(what)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
S = bpy.context.scene
for n in rm.ITEMS:
    bpy.data.materials.remove(rm.make(n))
say("every substance makes a material", True, "(%d)" % len(rm.ITEMS))

S.render.engine = "CYCLES"
S.cycles.device = "CPU"
S.cycles.samples = 64
S.cycles.use_denoising = False
S.cycles.max_bounces = 12
S.render.resolution_x = S.render.resolution_y = 24
S.view_settings.view_transform = "Raw"
S.render.image_settings.file_format = "OPEN_EXR"
W = bpy.data.worlds.new("white")
S.world = W
W.use_nodes = True
W.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
S.collection.objects.link(cam)
S.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = .01
cam.location = (0, 0, 1)


def look(name):
    p = moviekit.temp("test_materials") + "/%s.exr" % name
    S.render.filepath = p
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(p, check_existing=False)
    a = list(im.pixels)
    bpy.data.images.remove(im)
    n = len(a) // 4
    return [sum(a[4 * i + k] for i in range(n)) / n for k in range(3)]


def box(depth, mat):
    for o in [o for o in S.objects if o.type == "MESH"]:
        bpy.data.objects.remove(o)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    o = bpy.context.object
    o.scale = (.4, .4, depth)
    o.data.materials.append(mat)


box(.01, rm.make("Gold", rough=.0))
got, want = look("gold"), [min(1, c) for c in rm.get("Gold")["color"]]
say("gold throws back its measured colour", all(abs(a - b) < .02 for a, b in zip(got, want)), "%s / %s" % ([round(q, 3) for q in got], want))

wine = rm.get("Wine (Red)")
face = 1 - ((wine["ior"] - 1) / (wine["ior"] + 1)) ** 2                               # what one smooth face lets through
for cm in (1, 2):
    box(.01 * cm, rm.make("Wine (Red)"))
    got = look("wine%d" % cm)
    glass = [face ** 2 * math.exp(-cm * (a + s * .1)) + (1 - face) for a, s in zip(wine["absorb_cm"], wine["scatter_cm"])]
    say("%d cm of red wine" % cm, all(abs(a - b) < .025 for a, b in zip(got, glass)), "%s / %s" % ([round(q, 3) for q in got], [round(q, 3) for q in glass]))

seen = (.60, .24, .05)
box(.06, rm.drink("Tea", seen, through_cm=6))
got, want = look("tea"), [face ** 2 * c + (1 - face) for c in seen]
say("a drink has the colour one asked for", all(abs(a - b) < .03 for a, b in zip(got, want)), "%s / %s" % ([round(q, 3) for q in got], [round(q, 3) for q in want]))

# a lamp above a sheet of glass above a white floor: how bright is the floor below the glass?
S.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
S.cycles.caustics_refractive = S.cycles.caustics_reflective = False
lamp = bpy.data.objects.new("Lamp", bpy.data.lights.new("Lamp", "SUN"))
lamp.data.energy = 3.14159
S.collection.objects.link(lamp)
cam.location, cam.rotation_euler = (0, 0, -.1), (0, 0, 0)
light = {}
for name in ("as it is", "sun_through"):
    g = rm.make("Glass (Soda-lime)")
    box(.005, rm.sun_through(g) if name == "sun_through" else g)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, -.6))
    w = bpy.data.materials.new("White")
    w.use_nodes = True
    w.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.8, .8, .8, 1)
    w.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0
    bpy.context.object.data.materials.append(w)
    light[name] = look("under_glass")[1]
say("sun shines through glass", light["as it is"] < .1 and abs(light["sun_through"] - .8 * .92 ** 2) < .08, str({k: round(v, 3) for k, v in light.items()}))

say("a part of a name is enough", rm.get("soda-lime")["ior"] == 1.52)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
