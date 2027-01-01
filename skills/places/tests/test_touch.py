"""Does touch find a hand that sticks in a table and a jump between two pictures, and does it stay silent otherwise?

    python kit.py test test_touch        4 s, processor only; must end with ALL RIGHT

A figure of one bone with a box for a body walks past a table: in picture 10 it stands free, in picture 20 it is 5 cm
in the wood. A ball moves evenly, a second one jumps by 30 cm.
"""

# kit: runs=blender

import os
import shutil
import subprocess
import sys
import tempfile

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

d = tempfile.mkdtemp(dir=moviekit.temp())
bad = []


def say(what, ok, more=""):
    print("TEST %s  %s  %s" % ("ok " if ok else "BAD", what, more))
    ok or bad.append(what)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 24


def box(n, lo, hi):
    me = bpy.data.meshes.new(n)
    me.from_pydata([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], [],
        [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    o = bpy.data.objects.new(n, me)
    sc.collection.objects.link(o)
    return o


box("Table", (1, -.5, 0), (2, .5, .75))
box("Floor", (-5, -5, -.1), (5, 5, .01))
body = box("Body", (-.2, -.2, 0), (.2, .2, 1.7))
rig = bpy.data.objects.new("Ann", bpy.data.armatures.new("Ann"))
sc.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
b = rig.data.edit_bones.new("Head")
b.head, b.tail = (0, 0, 1.5), (0, 0, 1.7)
bpy.ops.object.mode_set(mode="OBJECT")
body.parent = rig


def keys(o, places):
    for f, x in places:
        o.location.x = x
        o.keyframe_insert("location", frame=f)
    for c in o.animation_data.action.fcurves:
        for k in c.keyframe_points:
            k.interpolation = "LINEAR"


keys(rig, [(1, .36), (10, .54), (20, .85), (24, .974)])
even, jump = box("Even", (0, 2, 1), (.1, 2.1, 1.1)), box("Jump", (0, 3, 1), (.1, 3.1, 1.1))
keys(even, [(1, 0), (24, .5)])
keys(jump, [(1, 0), (12, 0), (13, .3), (24, .3)])
f = os.path.join(d, "s.blend")
bpy.ops.wm.save_as_mainfile(filepath=f)
t = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", f, "-P", moviekit.skill("places", "scripts", "touch.py"), "--",
        "10,20"], capture_output=True, text=True, errors="replace").stdout
T = [q for q in t.split("\n") if q.startswith("TOUCH Ann")]
say("finds the body in the table", len(T) == 1 and "Table" in T[0] and "picture 20" in T[0], T[0][:120] if T else t[-300:])
say("silent while it stands free", bool(T) and "picture 10" not in T[0])
J = [q for q in t.split("\n") if q.startswith("JOLT ") and "done" not in q]
say("finds the jump and its size", any("Jump: 30.0 cm" in q for q in J), "; ".join(J))
say("an even way is no jump", not any("Even" in q or "Ann" in q for q in J))
t = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", f, "-P", moviekit.skill("places", "scripts", "touch.py"), "--",
        "20", "--skip", "Table"], capture_output=True, text=True, errors="replace").stdout
say("--skip leaves a thing out", "TOUCH done" in t and "TOUCH Ann" not in t)
shutil.rmtree(d, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.stdout.flush()
os._exit(bool(bad))
