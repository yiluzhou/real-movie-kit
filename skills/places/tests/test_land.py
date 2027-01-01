"""Sun, map coordinates, heights, and the landscape in Blender, against known values.

    python kit.py test test_land        5 s, without the net, processor only; must end with ALL RIGHT

The sun against true noon on the longest and the shortest day in Boston and the equinox on the equator; coordinates
against the usual example of the CN Tower; a made-up hill of 40 m whose heights are known, as file, read back, and as
ground in Blender with trees that stand on it and nowhere too steep. The download of land_fetch is not tested here.
"""

# kit: runs=blender

import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import land
import land_fetch as fetch

bad = []


def say(what, ok, more=""):
    print("TEST %s  %s  %s" % ("ok " if ok else "BAD", what, more))
    ok or bad.append(what)


e, n = fetch.utm(43 + 38 / 60 + 33.24 / 3600, -(79 + 23 / 60 + 13.7 / 3600), 17)
say("CN Tower, the usual example", abs(e - 630084) < 2 and abs(n - 4833438) < 2, "%.0f E, %.0f N (630084, 4833438)" % (e, n))
a, h = fetch.sun(42.36, -71.06, "2026-06-21 12:46", -4)
say("Boston, longest day, true noon at 12:46", abs(h - (90 - 42.36 + 23.44)) < .1 and abs(a - 180) < .6, "height %.2f (71.08), "
    "azimuth %.1f (180)" % (h, a))
a, h = fetch.sun(42.36, -71.06, "2026-12-21 11:42", -5)
say("shortest day, true noon at 11:42", abs(h - (90 - 42.36 - 23.44)) < .1 and abs(a - 180) < .6, "height %.2f (24.20)" % h)
r = [fetch.sun(0, 0, "2026-03-20 %02d:%02d" % (6 + m // 60, m % 60), 0) for m in range(0, 20)]
i = min(range(20), key=lambda i: abs(r[i][1]))
say("equator, day and night equal: rises in the east", abs(r[i][0] - 90) < .6 and i < 12, "%.1f degrees at 6:%02d" % (r[i][0], i))

# a hill of 40 m, 30 m wide, its top 20 m east and 50 m north of the middle; 200 x 200 m, a point every 2 m, as a height file
d = tempfile.mkdtemp(dir=moviekit.temp())
w, s = 100, 2.0
x, y = np.meshgrid((np.arange(w) + .5 - w / 2) * s, (w / 2 - np.arange(w) - .5) * s)
H = (100 + 40 * np.exp(-((x - 20) ** 2 + (y - 50) ** 2) / (2 * 30 ** 2))).astype("<f4")
data = H.tobytes()
big = struct.pack("<3d", s, s, 0) + struct.pack("<6d", 0, 0, 0, 500000, 4000200, 0)
T = [(256, 4, 1, w), (257, 4, 1, w), (258, 3, 1, 32), (259, 3, 1, 1), (262, 3, 1, 1), (273, 4, 1, 8 + len(big)), (277, 3, 1, 1),
    (278, 4, 1, w), (279, 4, 1, len(data)), (339, 3, 1, 3), (33550, 12, 3, 8), (33922, 12, 6, 32)]
with open(d + "/hill.tif", "wb") as f:
    f.write(struct.pack("<2sHI", b"II", 42, 8 + len(big) + len(data)) + big + data + struct.pack("<H", len(T)))
    f.write(b"".join(struct.pack("<HHII", *q) for q in T) + struct.pack("<I", 0))
run = lambda *q: subprocess.run([moviekit.python(), moviekit.skill("places", "scripts", "land_fetch.py"), *q], capture_output=True,
    text=True)
q = run(d, "--from", d + "/hill.tif")
J = json.load(open(d + "/place.json")) if os.path.exists(d + "/place.json") else {}
say("reads a height file", bool(J) and np.array_equal(np.load(d + "/height.npy"), H) and J["size_m"] == [200, 200] and J["utm"] == [
    500000, 4000000], (q.stdout + q.stderr).strip()[:150])
o = run("--sun", "37.74,-119.59", "2026-10-12 16:30", "--zone", "-7").stdout
say("command line", "azimuth 241.8, height 20.7" in o, o.strip())

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
top = float(land.height(d, 20, 50))
say("north is +y, heights count from the lowest point", abs(top - (H.max() - H.min())) < .1 and top > land.height(d, 20, -50) + 35,
    "top %.1f m" % top)
g = land.ground(sc, d, ridges=0)
land.rock_and_green(g)
bpy.context.view_layer.update()
hit, p, *_ = g.ray_cast((20, 50, 500), (0, 0, -1))
say("the ground in Blender has the same height", hit and abs(p.z - top) < .1, "%.2f and %.2f m" % (p.z, top))
t = land.trees(sc, d, n=300, tall=(5, 9), steep=30, seed=2, clear=[(-60, -60, 25)])
P = np.array([v.co[:] for v in t.data.vertices])
k = 6.0
slope = np.degrees(np.arctan(np.hypot(land.height(d, P[:, 0] + k, P[:, 1]) - land.height(d, P[:, 0] - k, P[:, 1]), land.height(d,
                P[:, 0], P[:, 1] + k) - land.height(d, P[:, 0], P[:, 1] - k)) / (2 * k)))
say("trees stand on the ground, not too steep, and leave the meadow free", len(P) > 100 and np.abs(P[:, 2] + .2 - land.height(d, P[:, 0],
                P[:, 1])).max() < .01 and slope.max() <= 30.5 and np.hypot(P[:, 0] + 60, P[:, 1] + 60).min() > 25,
    "%d trees, steepest %.0f degrees" % (len(P), slope.max()))
json.dump([dict(kind="building", tags=dict(height="12"), line=[[0, -60], [10, -60], [10, -50], [0, -50], [0, -60]]),
        dict(kind="highway", tags=dict(highway="residential"), line=[[-90, -80], [90, -80]])], open(d + "/streets.json", "w"))
b, r_ = land.houses(sc, d), land.roads(sc, d)
z = [v.co.z for v in b.data.vertices]
say("a house is as high as the map says", abs(max(z) - min(z) - 12.5) < 1e-3, "%.2f m with .5 m in the ground" % (max(z) - min(z)))
yy = [v.co.y for v in r_.data.vertices]
say("a street is as wide as its kind", abs(max(yy) - min(yy) - 7.5) < .01, "%.2f m" % (max(yy) - min(yy)))
shutil.rmtree(d, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.stdout.flush()
os._exit(bool(bad))
