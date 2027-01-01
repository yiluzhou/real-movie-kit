"""Does room.py build a room as it is described, and does it find seats and tables in it?

    python kit.py test test_room        3 s, without any fetched room, processor only; must end with ALL RIGHT

A made-up room in the form that room_unpack writes: floor, table of 74 cm, two equal chairs (seat 46 cm, back behind), a
glass, a lamp, a sun, a camera. Everything asked afterwards is known.
"""

# kit: runs=blender

import json
import math
import os
import shutil
import sys
import tempfile

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import room

d = tempfile.mkdtemp(dir=moviekit.temp()).replace("\\", "/")
os.makedirs(d + "/plain")
bad = []


def say(what, ok, more=""):
    print("TEST %s  %s  %s" % ("ok " if ok else "BAD", what, more))
    ok or bad.append(what)


SHAPES, V, F = [], [], []


def boxes(name, *B):
    """one shape out of boxes ((x0, y0, z0), (x1, y1, z1)), z up; stored with y up as Mitsuba does"""
    nv, nf = sum(map(len, V)), sum(map(len, F))
    p, f = [], []
    for lo, hi in B:
        k = len(p)
        p += [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        for a, b, c, e in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            f += [(k + a, k + b, k + c), (k + a, k + c, k + e)]
    p = np.array(p, np.float32)[:, [0, 2, 1]] * np.float32((1, 1, -1))
    V.append(p)
    F.append(np.array(f, np.uint32))
    SHAPES.append(dict(name=name, v=[nv, len(p)], f=[nf, len(f)], uv=False, flat=True, places=len(p), extra=[],
            box=[p.min(0).tolist(), p.max(0).tolist()]))


def put(i, x=0, y=0, turn=0):
    """shape i at a place of the room, turned about the upright axis"""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return dict(tag="shape", type="packed", name="e%d" % i, v=dict(index=i, to_world=[[c, 0, s, x], [0, 1, 0, 0], [-s, 0, c, -y],
                    [0, 0, 0, 1]]), c=[dict(tag="ref", id="mat-Plain", name="bsdf")])


boxes("Floor", ((-3, -3, -.1), (3, 3, 0)))
boxes("Table", ((-.6, -.4, .70), (.6, .4, .74)), ((-.05, -.05, 0), (.05, .05, .70)))
# looks along -y: the back stands at +y
boxes("Chair", ((-.22, -.22, .42), (.22, .22, .46)), ((-.22, .18, .46), (.22, .22, .90)))
boxes("Glass", ((-.03, -.03, .74), (.03, .03, .86)))
scene = [dict(tag="bsdf", type="principled", id="mat-Plain", name="mat-Plain", v=dict(base_color=[.4, .3, .2], roughness=.5)),
    put(0), put(1), put(2, y=.60), put(2, y=-.60, turn=180), put(3, x=.1, y=.25),
    dict(tag="emitter", type="directional", name="sun", v=dict(irradiance=[10, 9, 8], to_world=[[1, 0, 0, 0], [0, 0, -1, 0],
                [0, 1, 0, 0], [0, 0, 0, 1]])),
    dict(tag="sensor", type="perspective", name="cam", v=dict(fov=60, to_world=[[-1, 0, 0, 0], [0, 1, 0, 1.5], [0, 0, -1, 4],
                [0, 0, 0, 1]]), c=[dict(tag="film", type="hdrfilm", name="film")])]
for n, a in (("p", np.concatenate(V)), ("n", np.zeros_like(np.concatenate(V))), ("uv", np.zeros((sum(map(len, V)), 2), np.float32)),
    ("f", np.concatenate(F)), ("weld", np.arange(sum(map(len, V)), dtype=np.uint32))):
    np.save(d + "/plain/shape_%s.npy" % n, a)
json.dump(dict(room="MADE_UP", pictures={}, shapes=SHAPES, scene=scene), open(d + "/plain/room.json", "w"))

bpy.ops.wm.read_factory_settings(use_empty=True)
R = room.Room(d)
R.build()
say("nothing was left out", not R.note, "; ".join(R.note))
bpy.ops.wm.save_as_mainfile(filepath=d + "/MADE_UP.blend")
r = room.enter(d)
say("opens as the scene", len(r.cams) == 1 and len(r.things) == 5, "%d cameras, %d things" % (len(r.cams), len(r.things)))
C = room.find("chair")
say("equal things share one mesh", len(C) == 2 and bpy.data.objects[C[0]].data == bpy.data.objects[C[1]].data, str(C))
S = sorted((room.seat(n) for n in C), key=lambda s: -s["at"][1])
say("where one sits", abs(S[0]["at"][1] - .58) < .03 and abs(S[0]["height"] - .46) < .01 and abs(S[0]["at"][0]) < .02,
    "at %.2f, %.2f, height %.2f" % (*S[0]["at"], S[0]["height"]))
say("which way one looks", S[0]["look"][1] < -.99 and S[1]["look"][1] > .99 and abs(S[0]["turn"]) < 2, "%.0f and %.0f degrees" % (
    S[0]["turn"], S[1]["turn"]))
e = room.edge(S[0])
say("the table before it", e and e["name"].startswith("Table") and abs(e["z"] - .74) < .005 and abs(e["gap"] - (S[0]["at"][1] - .4)) < .03,
    str(e))
n = [q for _, q in room.near((.1, .25, .8), .1)]
say("what stands there", n[0].startswith(("Glass", "Table")) and any(q.startswith("Glass") for q in n) and not any(
    q.startswith("Floor") for q in n), str(n))
g = room.clear([(.1, .25, .8)])
say("a glass in the way of a hand goes, the table stays", len(g) == 1 and g[0].startswith("Glass"), str(g))
k = r.cams[0]
v = k.matrix_world.to_3x3().col[2]
say("the camera stands where its maker put it", abs(k.location.y + 4) < 1e-5 and abs(k.location.z - 1.5) < 1e-5 and v.y < -.99 and abs(
    2 * math.degrees(math.atan(18 / k.data.lens)) - 60) < .01, "%s, %.1f mm" % ([round(q, 2) for q in k.location], k.data.lens))
L = next(o for o in r.lamps if o.data.type == "SUN")
say("the sun is as strong as it was told and shines down", abs(L.data.energy - 10) < 1e-4 and (L.matrix_world.to_3x3().col[2]).z > .99)
c = room.credit("AI57_010")
say("the credit names makers, converters and licence", all(q in c for q in ("Evermotion", "Herbette", "Jakob", "CC BY 4.0")))
bpy.ops.wm.read_factory_settings(use_empty=True)
shutil.rmtree(d, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.stdout.flush()
os._exit(bool(bad))
