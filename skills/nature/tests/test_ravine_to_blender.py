"""Are the shapes of the gorge thinned without a visible error, and do leaves move while their roots stay?

    python kit.py test test_ravine_to_blender        4 s, without the download, processor only; must end with ALL RIGHT

A made-up export in the format of ravine_build: a flat ground of 20,000 triangles, 300 leaves that stand on it, moss
shoots, the path of a jet. Checked: axes; what the camera sees is moved by less than a pixel; what lies behind it is
coarse; roots stand still, tips move, the same second gives the same place, the speed told to Cycles is the true one.
"""

# kit: runs=blender

import os
import shutil
import sys
import tempfile

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import ravine_to_blender as rv

d = tempfile.mkdtemp(dir=moviekit.temp())
bad = []


def say(what, ok, more=""):
    print("TEST %s  %s  %s" % ("ok " if ok else "BAD", what, more))
    ok or bad.append(what)


def export(name, p, t, bend, kind):
    """p in Blender's axes; stored as Ravine does: y up"""
    v = np.zeros(len(p), rv.V)
    v["p"] = np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1)
    v["n"] = (0, 127, 0)
    v["w"], v["c"], v["k"] = np.round(127 * bend), (40, 90, 20), kind
    v["uv"] = 32767
    v.tofile(d + "/%s.verts" % name)
    np.asarray(t, "<u4").tofile(d + "/%s.idx" % name)


n = 101
x, y = np.meshgrid(np.linspace(-10, 10, n), np.linspace(-10, 10, n))
G = np.stack([x.ravel(), y.ravel(), np.full(n * n, -.5)], 1)
q = np.arange(n * n).reshape(n, n)
T = np.concatenate([np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:]], -1).reshape(-1, 3), np.stack([q[:-1, :-1], q[1:, 1:], q[1:, :-1]],
        -1).reshape(-1, 3)])
export("ground", G, T, np.zeros(len(G)), 0)
r = np.random.default_rng(1)
root = np.stack([r.uniform(-4, 4, 300), r.uniform(-8, 8, 300), np.full(300, .2)], 1)
# a point every 17 mm, finer than the 32 mm that are merged out of view
k, h = 24, np.linspace(0, 1, 24)
leaf = np.concatenate([root[:, None] + np.stack([s * .03 * (1 - h), 0 * h, .4 * h], 1)[None] for s in (-1, 1)], 1).reshape(-1, 3)
one = [(a, a + 1, a + k) for a in range(k - 1)] + [(a + 1, a + k + 1, a + k) for a in range(k - 1)]
export("crown", leaf, np.concatenate([np.array(one) + 2 * k * i for i in range(300)]), np.tile(np.r_[h, h], 300), 2)
s = np.zeros(50, rv.V)
s["p"], s["n"], s["c"] = (0, .1, -2), (0, 127, 0), (60, 90, 20)
s.tofile(d + "/banks.shoots")
open(d + "/scene.txt", "w").write("".join("jet %f %f %f 0 -1 0 %f\n" % (-1.6, 4.7 - .1 * i, -23.6, i * .02) for i in range(48)))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.location, cam.rotation_euler, cam.data.lens = (0, 0, 1.63), (np.pi / 2, 0, 0), 18
W = 960
O = rv.load(sc, d, [(0, 0, 1.63)], width=W, parts=("ground", "crown"))
C = O[1]
P = np.array([v.co[:] for v in C.data.vertices])
say("axes: leaves stand upright on the ground", abs(P[:, 2].min() - .2) < .05 and abs(P[:, 2].max() - .6) < .05, "%.2f to %.2f m" % (
    P[:, 2].min(), P[:, 2].max()))
# inside the picture: 18 mm lens, 16:9, so 45 degrees to each side and 29 down
front = leaf[(leaf[:, 1] > 1) & (np.abs(leaf[:, 0]) < leaf[:, 1]) & (1.63 - leaf[:, 2] < leaf[:, 1] * 9 / 16)]
near = np.sqrt(((front[:, None] - P[None]) ** 2).sum(-1)).min(1)
pixel = np.linalg.norm(front - (0, 0, 1.63), axis=1) * (36 / 18) / W
# tips thinner than a pixel may disappear: both edges fall together there
wide = .06 * (1 - (front[:, 2] - .2) / .4) > pixel
say("what is seen moves by less than a pixel", wide.sum() > 1000 and (near / pixel)[wide].max() < 1, "%.2f pixels, %d corners; thinner tips up to %.1f" % (
    (near / pixel)[wide].max(), wide.sum(), (near / pixel)[~wide].max()))
ahead, behind = (P[:, 1] > 1).sum() / (leaf[:, 1] > 1).sum(), (P[:, 1] < -1).sum() / (leaf[:, 1] < -1).sum()
say("what lies behind the camera is coarser", behind < .8 * ahead, "%.0f %% of the corners kept, in front %.0f %%" % (100 * behind, 100 * ahead))


def places():
    a = np.empty(3 * len(C.data.vertices), np.float32)
    C.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


bend = np.empty(len(P), np.float32)
C.data.attributes["bend"].data.foreach_get("value", bend)
rest = places().copy()
rv.blow(O, 3.0)
a = places().copy()
vel = np.empty(3 * len(P), np.float32)
C.data.attributes["velocity"].data.foreach_get("vector", vel)
rv.blow(O, 3.0 + 1 / 48)
b = places().copy()
rv.blow(O, 3.0)
say("roots stand still, tips move", np.abs(a - rest)[bend < .004].max(initial=0) == 0 and np.linalg.norm(a - rest, axis=1)[bend > .9].mean() > .003,
    "tips %.0f mm" % (1000 * np.linalg.norm(a - rest, axis=1)[bend > .9].mean()))
say("the same second, the same place", np.array_equal(places(), a))
say("the speed for motion blur is the true one", np.abs((b - a) * 48 - vel.reshape(-1, 3)).max() < 2e-3)
m = rv.moss(sc, d, (0, 2, 0), reach=1)
say("a moss shoot has nine leaves", len(m.data.polygons) == 50 * 18, "%d triangles for 50 shoots" % len(m.data.polygons))
w = rv.water(sc, x=(-3, 3), y=(-3, 3), step=.5)
z = np.empty(len(w.data.vertices), np.float32)
w.data.attributes["kind"].data.foreach_get("value", z)
say("the water knows its depth", np.abs(z - .5).max() < .02, "%.2f m" % z.mean())
f = rv.fall(sc, d)
F = np.array([v.co[:] for v in f.data.vertices])
say("the fall stands where the jet is", abs(np.median(F[:, 0]) + 1.6) < .2 and abs(np.median(F[:, 1]) - 23.6) < .3 and F[:, 2].max() > 4)
shutil.rmtree(d, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.stdout.flush()
os._exit(bool(bad))
