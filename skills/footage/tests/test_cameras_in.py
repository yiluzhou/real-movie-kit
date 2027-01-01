"""Are cameras of other programs taken over rightly, and does --refine put wrong ones right?

    python kit.py test test_cameras_in        processor only, 1 1/2 to 2 1/2 minutes; must end with ALL RIGHT

The exam workshop, whose cameras are known, written down as WorldMirror 3 and as COLMAP would do it. Then cameras that
are wrong by degrees and centimetres, as a network's are: of the made-up film of test_footage, where they must come back
to the truth, and of the workshop, whose plain walls give few marks: there they must at least become clearly better.
"""

# kit: runs=python needs=colmap slow=120s

import os, sys, json, shutil, struct

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import cv2
import numpy as np
import cameras_in as Q, scan

bad, W = [], moviekit.temp("test_cameras_in")
EXAM = moviekit.skill("footage", "data", "exam_workshop")


def ok(name, good, what=""):
    print(("ok    " if good else "WRONG ") + name + "  " + str(what), flush=True)
    good or bad.append(name)


shutil.rmtree(W, ignore_errors=True)
os.makedirs(W)
J = json.load(open(EXAM + "/camera.json"))
T = np.array(J["matrix"])
F, n = J["focal_px"], len(T)
flip = np.diag([1., -1, -1, 1])
X = np.random.default_rng(5).uniform(-1, 1, (300, 3))
COL = np.random.default_rng(6).integers(0, 255, (300, 3)).astype(np.uint8)


def network(d, M, f, pictures):
    """as wm_common/utils/export.py of WorldMirror 3 writes it: looking along +z, y down"""
    os.makedirs(d + "/frames")
    K = np.tile(np.eye(3), (n, 1, 1))
    K[:, 0, 0], K[:, 1, 1], K[:, 0, 2], K[:, 1, 2] = f, f, 240, 135
    np.savez(d + "/cameras.npz", c2w=(M @ flip).astype(np.float32), intrinsics=K.astype(np.float32),
        image_names=np.array(["%06d.jpg" % i for i in range(n)]), image_size=np.array([(480, 270)] * n),
        timestamps=np.arange(n) / 2.)
    scan.ply(d + "/pointcloud.ply", X, COL)
    for i in range(n if pictures else 0):
        im = cv2.imread(EXAM + "/pictures/%06d.jpg" % i)[..., ::-1]
        np.savez(d + "/frames/%06d.npz" % i, image=im, depth=np.ones(im.shape[:2], np.float32), conf=np.ones(im.shape[:2]))
    return d


def off(J, M):
    """degrees and centimetres after laying both ways on one another (the workshop is in metres)"""
    A = np.array(J["matrix"])
    s, R, t = scan.align(A, M)
    return Q.degrees(R @ A[:, :3, :3], M[:, :3, :3]), 100 * np.linalg.norm(A[:, :3, 3] @ R.T * s + t - M[:, :3, 3], axis=1)


# 1 the right cameras stay right
j = Q.take(network(W + "/net", T, F, True), W + "/a")
e = np.abs(np.array(j["matrix"]) - T).max()
ok("network, its own pictures: cameras unchanged", e < 1e-3 and abs(j["focal_px"] - F) < .01 and j["n"] == n, "%.1e" % e)
v = scan.read_ply(W + "/a/points.ply")[0]
ok("its points come along", np.abs(np.stack([v[q] for q in "xyz"], 1) - X).max() < 1e-5 and (v["red"] == COL[:, 0]).all())
from camfile import Cam
ok("the other tools can read it", Cam(W + "/a/camera.json").n == n)

# as a real result of WorldMirror 3 came: its own numbers for names, photos stretched to sides of 16 pixels
def numbered(d, which, order=1):
    os.makedirs(d + "/frames")
    K = np.tile(np.array([[F, 0, 240], [0, F * 272 / 270, 136], [0, 0, 1]]), (len(which), 1, 1))
    np.savez(d + "/cameras.npz", c2w=(T[which] @ flip).astype(np.float32), intrinsics=K.astype(np.float32),
        image_names=np.array(["image_%04d.png" % i for i in range(len(which))]), image_size=np.array([(480, 272)] * len(which)))
    os.makedirs(d + "_photos")
    for i, q in enumerate(which):
        shutil.copy(EXAM + "/pictures/%06d.jpg" % q, d + "_photos/IMG_%d.jpg" % (1000 + 7 * i))
        im = cv2.resize(cv2.imread(EXAM + "/pictures/%06d.jpg" % which[::order][i]), (480, 272), interpolation=cv2.INTER_CUBIC)
        np.savez(d + "/frames/%06d.npz" % i, image=im[..., ::-1])
    return d


eight = np.linspace(0, n - 1, 8).round().astype(int)
j = Q.take(numbered(W + "/real", eight), W + "/real_out", W + "/real_photos")
ok("photos that were given numbers are found by their order", np.abs(np.array(j["matrix"]) - T[eight]).max() < 1e-3
    and abs(j["focal_px"] - F) < 2 and j["names"][1] == "image_0001.png", "lens %.2f mm" % j["lens_mm"])
j = Q.take(W + "/real", W + "/real_kept", W + "/real_photos", better=True)
ok("--refine with hardly any marks leaves good cameras alone", np.abs(np.array(j["matrix"]) - T[eight]).max() < 1e-3)
numbered(W + "/mixed", eight, -1)

os.makedirs(W + "/bin/sparse/0")
d = W + "/bin/sparse/0"
with open(d + "/cameras.bin", "wb") as c, open(d + "/images.bin", "wb") as im:
    c.write(struct.pack("<Q", 1) + struct.pack("<iiQQ4d", 7, 1, 960, 540, 2 * F, 2 * F, 480, 270))
    im.write(struct.pack("<Q", n))
    for i, m in enumerate(T):
        R = (m @ flip)[:3, :3].T
        im.write(struct.pack("<i7di", i + 1, *Q.quaternion(R), *(-R @ m[:3, 3]), 7) + b"%06d.jpg\0" % i
            + struct.pack("<Q", 1) + struct.pack("<ddq", 1, 2, -1))
with open(d + "/points3D.bin", "wb") as p:
    p.write(struct.pack("<Q", len(X)))
    for i, (x, k) in enumerate(zip(X, COL)):
        p.write(struct.pack("<Q3d3BdQ", i, *x, *map(int, k), .5, 2) + struct.pack("<4i", 1, 0, 2, 0))
j = Q.take(W + "/bin", W + "/b", EXAM + "/pictures")
e = np.abs(np.array(j["matrix"]) - T).max()
ok("COLMAP .bin, lens for photos twice as large", e < 1e-5 and abs(j["focal_px"] - F) < 1e-6 and len(j["points"]) == 300,
    "%.1e" % e)

# 2 cameras of a network: every picture a little wrong, the whole way bent, the lens too long
def spoil(T, size):
    r, m, M = np.random.default_rng(3), len(T), T.copy()
    s = np.linspace(0, 1, m)
    for i in range(m):
        a = np.radians(r.normal(0, .9, 3) + (0, 0, 2 * np.sin(3 * s[i])))
        M[i, :3, :3] = cv2.Rodrigues(a)[0] @ M[i, :3, :3]
    M[:, :3, 3] += size * (r.normal(0, .03, (m, 3)) + .06 * np.stack([np.sin(5 * s), np.cos(4 * s), 0 * s], 1))
    return M


def exam(name, src, T, F, size, photos, **more):
    print("----", name)
    M = spoil(T, size)
    a0, d0 = off(dict(matrix=M), T)
    d = W + "/" + name
    os.makedirs(d)
    np.savez(d + "/cameras.npz", c2w=(M @ flip).astype(np.float32), image_size=np.array([photos] * len(T)),
        intrinsics=np.tile(np.array([[F * 1.06, 0, photos[0] / 2], [0, F * 1.06, photos[1] / 2], [0, 0, 1]]), (len(T),
                1, 1)), image_names=np.array(["%06d.jpg" % i for i in range(len(T))]), timestamps=np.arange(len(T)))
    j = Q.take(d, d + "_right", src, better=True, **more)
    a1, d1 = off(j, T)
    say = "%.2f degrees, %.1f cm -> %.2f degrees, %.2f cm; lens %.2f mm, true %.2f" % (np.median(a0), np.median(d0),
        np.median(a1), np.median(d1), j["lens_mm"], F / photos[0] * 36)
    return np.median(a1) / np.median(a0), np.median(a1), np.median(d1), j["focal_px"] / F - 1, say


import test_footage as film
os.makedirs(W + "/shot")
film.film(W + "/film.mp4")
v, way = cv2.VideoCapture(W + "/film.mp4"), []
for k in range(film.N):
    im = v.read()[1]
    if k % 3 == 0:
        cv2.imwrite(W + "/shot/%06d.jpg" % len(way), im, [1, 97])
        way.append(film.path(k))
v.release()
way, h, w = np.array(way), *im.shape[:2]
_, a, c, l, say = exam("film", W + "/shot", way, 26 / 36 * w, np.ptp(way[:, :3, 3], 0).max() / 3, (w, h), spots=1500)
ok("--refine, a film with enough marks: right again", a < .1 and c < 1 and abs(l) < .01, say)
part, a, c, l, say = exam("room", EXAM + "/pictures", T, F, 1, (480, 270))
ok("--refine, plain walls and small photos: clearly better", part < .75 and abs(l) < .02, say)

# 3 what is wrong is said
for name, f in (("an empty folder is refused", lambda: Q.take(W, W + "/x")),
    ("missing photos are refused", lambda: Q.take(W + "/film", W + "/y")),
    ("photos in another order are refused", lambda: Q.take(W + "/mixed", W + "/z", W + "/mixed_photos")),
    ("an old result is not overwritten", lambda: Q.take(W + "/net", W + "/a"))):
    try:
        f()
        ok(name, False)
    except SystemExit as e:
        ok(name, bool(str(e)), str(e)[:90])

print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad))
shutil.rmtree(W, ignore_errors=True) if not bad else print("files in", W)
sys.exit(bool(bad))
