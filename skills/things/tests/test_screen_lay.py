"""Is the film on a screen laid into the picture as light, at the right place, the right way up, and nothing else changed?

    python kit.py test test_screen_lay        3 s, processor only; must end with ALL RIGHT

A made-up plate (light of .2 everywhere, a slanted screen with known corners, a picture curve that is a plain logarithm)
and screen pictures with known colours: what comes out can be worked out on paper.
"""

# kit: runs=python

import json
import os
import shutil
import subprocess
import sys
import tempfile

import cv2
import numpy as np
import OpenEXR

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

d = tempfile.mkdtemp(dir=moviekit.temp())
bad = []


def say(what, ok, more=""):
    print("TEST %s  %s  %s" % ("ok " if ok else "BAD", what, more))
    ok or bad.append(what)


W, H, NITS, LIGHT = 320, 180, 500, .2
corners = [[90.0, 30.0], [240.0, 45.0], [230.0, 150.0], [80.0, 130.0]]
os.makedirs(d + "/plate")
os.makedirs(d + "/screen")
json.dump(dict(size=[W, H], nits=NITS, corners=corners, outline=corners, eye=[]), open(d + "/plate/plate.json", "w"))
OpenEXR.File(dict(compression=OpenEXR.ZIP_COMPRESSION, type=OpenEXR.scanlineimage),
    dict(RGB=np.full((H, W, 3), LIGHT, np.float16))).write(d + "/plate/plate.exr")
# the way from light to picture: 0 to 1 along the logarithm of the light, each colour by itself
n = 33
g = np.linspace(0, 1, n, dtype=np.float32)
np.save(d + "/plate/look.npy", np.stack(np.meshgrid(g, g, g, indexing="ij"), -1))
value = lambda light: (np.log2(light) + 14) / 24
# picture 1: white; 2: the same; 3: upper left quarter red, the rest black
white = np.full((200, 300, 3), 255, np.uint8)
quarter = np.zeros((200, 300, 3), np.uint8)
quarter[:100, :150] = (0, 0, 255)
for i, a in enumerate((white, white, quarter)):
    cv2.imwrite(d + "/screen/%04d.png" % (i + 1), a)
run = lambda out: subprocess.run([sys.executable, moviekit.skill("things", "scripts", "screen_lay.py"), d + "/plate",
        d + "/screen", out], capture_output=True, text=True)
r = run(d + "/out")
say("runs", r.returncode == 0, (r.stdout + r.stderr).strip()[-200:])
P = [cv2.imread(d + "/out/%04d.png" % (i + 1), cv2.IMREAD_UNCHANGED)[:, :, ::-1] / 65535 for i in range(3)]
at = lambda p, u, v: p[int(round((1 - v) * ((1 - u) * corners[0][1] + u * corners[1][1]) + v * ((1 - u) * corners[3][1]
        + u * corners[2][1]))), int(round((1 - v) * ((1 - u) * corners[0][0] + u * corners[1][0]) + v * ((1 - u)
        * corners[3][0] + u * corners[2][0])))]
want = value(LIGHT + NITS / 1000)
say("white of %d nits on a light of %.1f" % (NITS, LIGHT), abs(at(P[0], .5, .5) - want).max() < 2e-3,
    "%.4f, worked out %.4f" % (at(P[0], .5, .5).mean(), want))
say("nothing changed beside the screen", abs(P[0][:25] - value(LIGHT)).max() < 1e-3 and abs(P[0][155:]
        - value(LIGHT)).max() < 1e-3, "%.4f" % P[0][:25].mean())
q = at(P[2], .25, .25), at(P[2], .75, .25), at(P[2], .25, .75)
say("upper left stays upper left", abs(q[0][0] - want) < 2e-3 and max(q[0][1], *q[1], *q[2]) < value(LIGHT) + 1e-3,
    "red %.3f there, %.3f and %.3f beside and below" % (q[0][0], q[1][0], q[2][0]))
c = np.array(corners)
true = abs(np.sum(c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1])) / 2
light = 2.0 ** (P[0][..., 1] * 24 - 14)
got = float((light - LIGHT).sum() / (NITS / 1000))
say("as large as it was drawn, edges included", abs(got / true - 1) < .01, "%.0f points, geometry says %.0f" % (got, true))
say("the same picture twice", np.array_equal(P[0], P[1]))
r = run(d + "/out.mp4")
v = cv2.VideoCapture(d + "/out.mp4")
k = int(v.get(cv2.CAP_PROP_FRAME_COUNT)) if r.returncode == 0 else 0
v.release()
say("as a film", k == 3, "%d pictures" % k)
shutil.rmtree(d, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
