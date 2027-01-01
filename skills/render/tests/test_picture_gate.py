"""Does the checker find the faulty pictures that were built in, and only them?

    python kit.py test test_picture_gate             about 15 s, processor only; must end with ALL RIGHT

A made-up film of 48 pictures: a camera that pans over a pattern, a ball that flies through, a hard cut, a slow fade.
Built in: a lamp that is weaker in one picture, a thing that is missing in one, a half written picture, one that cannot
be read. Then the comparison of two folders with known differences, and the way of a picture that is drawn again.
"""


# kit: runs=python

import os
import shutil
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import picture_gate as gate

T, bad = moviekit.temp("test_picture_gate"), []


def ok(name, good, what=""):
    print("TEST %s %s  %s" % ("ok " if good else "BAD", name, what))
    if not good:
        bad.append(name)


rng = np.random.default_rng(5)
W, H = 640, 360
wall = cv2.GaussianBlur(rng.random((H * 2, W * 3)).astype(np.float32), (0, 0), 14)
wall = 0.35 + 0.5 * (wall - wall.min()) / np.ptp(wall)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def draw(f):
    """picture f of the film, 0 to 1"""
    if f <= 24:
        x = int(5 * f)
        im = np.dstack([wall[40 : 40 + H, x : x + W] * c for c in (1, 0.9, 0.75)])
        ball = (xx - 30 - 22 * f) ** 2 + (yy - 180) ** 2 < 34**2
        im[ball] = (0.8, 0.2, 0.1)
    else:
        im = np.dstack([wall[300 : 300 + H, 500 : 500 + W] * c for c in (0.5, 0.7, 1)]) * (1 - 0.02 * max(f - 36, 0))
    im[200:290, 430:520] = (0.1, 0.35, 0.2)  # a box that stands still
    return im + rng.normal(0, 0.01, im.shape).astype(np.float32)


def save(folder, f, im):
    cv2.imwrite("%s/%04d.png" % (folder, f), (np.clip(im[..., ::-1], 0, 1) * 255 + 0.5).astype(np.uint8))


def spoil(f, im):
    im = im.copy()
    if f == 9:
        im *= (1 - 0.1 * np.exp(-((xx - 150) ** 2 + (yy - 90) ** 2) / (2 * 90**2)))[..., None]
    if f == 30:
        im[200:290, 430:520] = draw(30)[200:290, 330:420]
    if f == 17:
        im[H // 2 :] = 0
    return im


good, film = T + "/good", T + "/film"
for d in (good, film):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
for f in range(1, 49):
    im = draw(f)
    save(good, f, im)
    save(film, f, spoil(f, im))
open(film + "/0041.png", "wb").write(b"\x89PNG half a picture")
ok("a clean film with cut, pan, ball and fade", not gate.check(good, jobs=2), gate.check(good, jobs=2))
found = gate.check(film, jobs=2)
ok("all four faults and nothing else", sorted(found) == [9, 17, 30, 41], found)

# the command moves them aside; drawn again the same way a picture is accepted, drawn right it is clean
run = lambda *a: subprocess.run([sys.executable, gate.__file__, *a], capture_output=True, text=True,
    encoding="utf-8").stdout
said = run(film, "--aside", "--jobs", "2", "--list", T + "/list.json")
ok("moves them aside", sorted(gate.pictures(film + "/aside")) == [9, 17, 30, 41] and len(gate.pictures(film)) == 44,
    said.strip().split("\n")[-1])
shutil.copy(film + "/aside/0009.png", film + "/0009.png")  # comes out the same again: it is meant
for f in (17, 30, 41):
    save(film, f, draw(f))
again = gate.check(film, jobs=2)
ok("the same picture twice is accepted, the others are clean", not again, again)

# two folders with a known difference
a, b = T + "/a", T + "/b"
for d in (a, b):
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
im = np.full((288, 512, 3), 100, np.float32)
noise = rng.integers(-3, 4, im.shape).astype(np.float32)
cv2.imwrite(a + "/0001.png", im.astype(np.uint8))
k = im + noise
k[64:128, 320:384] += 4
cv2.imwrite(b + "/0001.png", k.astype(np.uint8))
r = gate.compare(a + "/0001.png", b + "/0001.png")
ok("a soft difference of 4 steps in one place",
    abs(r["soft"] - 4) < 0.35 and 320 <= r["at"][0] < 384 and 64 <= r["at"][1] < 128, r)
ok("noise alone is not a soft difference", r["mean"] > 1.2 and abs(r["brighter"] - 4 * 64 * 64 / (288 * 512)) < 0.05)

# pure light as record.py keeps it: shown through the scene's own look
import OpenEXR

d = T + "/light"
shutil.rmtree(d, ignore_errors=True)
os.makedirs(d)
g = 2.0 ** np.linspace(-14, 10, 65)
curve = (g / (g + 4)) ** 0.5
L = np.stack(np.meshgrid(curve, curve, curve, indexing="ij"), -1).astype(np.float32)
np.save(d + "/look.npy", L)
v = np.array([[[0.37, 5.1, 40.0]]], np.float32)
ok("the look of the scene is applied", np.abs(gate.shown(v, L) - (v / (v + 4)) ** 0.5).max() < 0.004)
for f in range(1, 9):
    x = np.clip(draw(f), 0.01, 0.98) ** 2
    x = (4 * x / (1 - x)).astype(np.float16)  # light that this look turns into the picture
    if f == 5:
        x = (x * 0.9).astype(np.float16)
    ch = {"ViewLayer.Combined." + q: x[..., i] for i, q in enumerate("RGB")}
    ch.update({"ViewLayer.Combined.A": np.ones((H, W), np.float16),
            "ViewLayer.Depth.Z": np.full((H, W), 3 + f, np.float32)})
    OpenEXR.File({"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage},
        ch).write("%s/f%04d.exr" % (d, f))
found = gate.check(d, jobs=2)
ok("a weaker light in one picture of pure light", list(found) == [5], found)
if not bad:
    shutil.rmtree(T, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad))
sys.exit(bool(bad))
