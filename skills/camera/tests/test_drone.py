"""Does the drone lean as physics says?

    python kit.py test test_drone          5 s; must end with ALL RIGHT

A level circle at steady speed without drag needs the lean atan(v * v / (r * g)); steady straight flight with drag needs
atan(drag * v / g) forwards; a gimbal keeps the horizon level; a racing drone's camera shows the lean.
"""

# kit: runs=blender

import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import drone

bad = []


def say(what, ok, more=""):
    print("TEST %s  %s %s" % ("ok " if ok else "BAD", what, more))
    if not ok:
        bad.append(what)


r, v = 20., 8.
T = 2 * math.pi * r / v
circle = [(T * i / 48, r * math.cos(2 * math.pi * i / 48), r * math.sin(2 * math.pi * i / 48), 10) for i in range(49)]
t, X, V, A, up = drone.flight(circle, 48, wind=0, drag=0)
lean = np.degrees(np.arccos(up[:, 2]))[100:-100]
want = math.degrees(math.atan(v * v / (r * drone.G)))
say("lean in a level circle", abs(np.median(lean) - want) < .5 and np.ptp(lean) < 1.5, "%.1f degrees, formula %.1f" % (np.median(lean), want))
inward = (up[100:-100, :2] * -X[100:-100, :2]).sum(1)
say("it leans into the curve", (inward > 0).all())
t, X, V, A, up = drone.flight([(0, 0, 0, 5), (10, 100, 0, 5)], 48, wind=0)
want = math.degrees(math.atan(.28 * 10 / drone.G))
got = math.degrees(math.atan2(up[240, 0], up[240, 2]))
say("lean in steady fast flight", abs(got - want) < .5, "%.1f degrees forwards, formula %.1f" % (got, want))

S = bpy.context.scene
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
S.collection.objects.link(cam)
S.camera = cam


def roll():
    m = cam.matrix_world.to_3x3()
    return math.degrees(math.asin(max(-1, min(1, (m @ __import__("mathutils").Vector((1, 0, 0))).z))))


for fpv in (None, 20):
    q = drone.fly(cam, circle, fpv=fpv, wind=0, drag=0)
    R = []
    for f in range(60, q["last"] - 60, 10):
        S.frame_set(f)
        R.append(roll())
    if fpv is None:
        say("a gimbal keeps the horizon level", max(map(abs, R)) < .5, "%.2f degrees at most" % max(map(abs, R)))
    else:
        say("the camera of a racing drone tilts with the curve", 12 < abs(np.median(R)) < 20, "%.1f degrees" % np.median(R))
a = drone.fly(cam, [(0, 0, -30, 12), (4, 3, -12, 8), (7, 10, 0, 7), (11, 24, 6, 15)], looks=[(0, (0, 0, 2)), (6, (12, 4, 3))])
print("    ", a["say"])
say("same seed, same flight", np.array_equal(a["speed"], drone.fly(cam, [(0, 0, -30, 12), (4, 3, -12, 8), (7, 10, 0, 7), (11, 24, 6, 15)], looks=[(0, (0, 0, 2)), (6, (12, 4, 3))])["speed"]))
S.frame_set(1)
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

p = world_to_camera_view(S, cam, Vector((0, 0, 2)))
say("it looks at the place it was told", abs(p.x - .5) < .05 and abs(p.y - .5) < .08 and 25 < p.z < 40, "%.3f %.3f, %.1f m away" % tuple(p))
say("warns when it is impossible", "TOO FAST" in drone.fly(cam, [(0, 0, 0, 5), (2, 80, 0, 5)])["say"])
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
