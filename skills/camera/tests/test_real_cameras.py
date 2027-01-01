"""Do the real cameras show what their makers say?

    python kit.py test test_real_cameras          5 s; must end with ALL RIGHT

The makers name phone lenses by the equal lens of a 36 mm camera ("24 mm main"): computed from sensor and true focal
length it must come out the same. And a Blender camera set by use() must see exactly the angle that was announced.
"""

# kit: runs=blender

import math
import os
import re
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import real_cameras as rc

bad, n, worst = [], 0, 0
for c in rc.ITEMS:
    for f in c["formats"]:
        m = re.match(r"(\d+) mm", f["name"])
        if m and "lens" in f:
            n += 1
            off = abs(rc.equal_lens(f["mm"], f["lens"]) / float(m[1]) - 1)
            worst = max(worst, off)
            if off > .07:
                bad.append("%s %s" % (c["model"], f["name"]))
print("TEST %s  %d built-in lenses are what their makers call them, worst %.1f %% off" % ("ok " if not bad else "BAD", n, 100 * worst))
S = bpy.context.scene
S.render.resolution_x, S.render.resolution_y = 1920, 1080
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
S.collection.objects.link(cam)
for a in (("iPhone 17 Pro", "main"), ("Alexa 35", "16:9", 32), ("Analog 16 mm", "Super 16", 12)):
    r = rc.use(cam, *a)
    bpy.context.view_layer.update()
    x = math.tan(math.radians(r["width_deg"] / 2)) * 5
    p = world_to_camera_view(S, cam, Vector((x, 0, -5)))
    ok = abs(p.x - 1) < 1e-4
    print("TEST %s  %s" % ("ok " if ok else "BAD", r["say"]))
    if not ok:
        bad.append(a[0])
if rc.get("iPhone 17 Pro")[0]["model"] != "iPhone 17 Pro":
    bad.append("Pro and Pro Max mixed up")
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
