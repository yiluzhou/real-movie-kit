"""Takes over cameras that another program has found, for the photos in which scan finds nothing: plain walls, few
pictures, hardly any overlap. Neural networks guess such cameras in seconds; here they are checked and, where there are
enough marks, made exact.

    python kit.py run cameras_in RESULT OUT [--pictures FOLDER] [--refine] [--width 1600] [--lens 26]
          RESULT = a folder of WorldMirror 3 or Delta3R (cameras.npz), or any model of COLMAP (cameras, images, points3D
          as .bin or .txt: VGGT, Depth Anything 3 and most others can write it).
          OUT = a folder like that of `scan cams`: place, over, footage, splats, `scan look`, `scan like` go on from it
    --pictures FOLDER   the photos in full size, under the names they had for the other program. Without them it takes
                        the small copies that lie in the result, if there are any
    --refine            COLMAP looks for marks in the photos, `adjust` puts cameras and lens right with them, held by
                        where they were (--cpu before the tool's name: without a card). Worth it with large photos full of
                        things. With fewer than 40 marks a photo it would make them worse: then they stay as they are
    --lens 26           the true lens (as on 35 mm film), when it is known

It says what it found: one lens or many (a phone has one: many = guessed), how far the pictures were moved, which ones
have no marks and stand where the network put them. Then LOOK: `scan look OUT`, and the boxes of `place`.
The size of the world is a guess too, even when the other program speaks of metres: set it with `place`.

Measured with cameras made wrong on purpose, as a network makes them wrong (processor only):
  a made-up film of 1.7 m, 27 pictures: 1.6 degrees, 37 mm, lens 27.6 before; .02 degrees, .8 mm, 25.99 after (true 26)
  a small room with plain walls, 112 photos only 480 wide, of which `scan` alone placed 7: 1.5 degrees and 9 cm before,
  .6 to 1 degree and 6 to 7 cm after. Good enough for laying things out, not for sharp splats: larger photos
Real results of WorldMirror 3, the same two places: the film .05 degrees, 7 mm; after --refine .03 degrees, 3 mm. The room
with 8, 24, 112 photos .31, .26, .21 degrees, 1.9 to 1.3 cm; --refine gained nothing there.
Not tried: a real result of the other networks; their formats are read after their own description.
"""

# The format of WorldMirror 3 after wm_common/utils/export.py and results.py (Apache 2.0), read, not copied. Own code.

# kit: runs=python needs=colmap card=optional test=test_cameras_in from=worldmirror-3,colmap

import argparse
import glob
import json
import os
import re
import shutil
import struct
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import cv2
import numpy as np
import adjust
import scan

FLIP = np.diag([1., -1., -1., 1.])  # the others look along +z with y down, we along -z with y up
ENOUGH = 40  # marks a photo: below, adjusting made every result worse, good or bad (room of the exam, 8 and 24 photos)
SHAPES = {0: ("SIMPLE_PINHOLE", 3), 1: ("PINHOLE", 4), 2: ("SIMPLE_RADIAL", 4), 3: ("RADIAL", 5), 4: ("OPENCV", 8)}


def turned(w, x, y, z):
    n = (w * w + x * x + y * y + z * z) ** .5
    w, x, y, z = w / n, x / n, y / n, z / n
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def quaternion(R):
    """w x y z of a turning"""
    K = np.array([[R[0, 0] - R[1, 1] - R[2, 2], 0, 0, 0], [R[1, 0] + R[0, 1], R[1, 1] - R[0, 0] - R[2, 2], 0, 0],
        [R[2, 0] + R[0, 2], R[2, 1] + R[1, 2], R[2, 2] - R[0, 0] - R[1, 1], 0],
        [R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1], np.trace(R)]]) / 3
    v = np.linalg.eigh(K)[1][:, -1]
    return np.array([v[3], v[0], v[1], v[2]]) * (1 if v[3] >= 0 else -1)


def lens(model, p):
    """focal length x, y, middle x, y, bending k1, k2 out of the numbers of a COLMAP camera"""
    if model == "SIMPLE_PINHOLE":
        return p[0], p[0], p[1], p[2], 0., 0.
    if model == "PINHOLE":
        return (*p[:4], 0., 0.)
    if model in ("SIMPLE_RADIAL", "RADIAL"):
        return p[0], p[0], p[1], p[2], p[3], p[4] if model == "RADIAL" else 0.
    if model == "OPENCV":
        return tuple(p[:6])
    sys.exit("lens of the kind %s: first turn it into PINHOLE or RADIAL (colmap image_undistorter)" % model)


def read_colmap(d):
    """[(name, w, h, lens, camera -> world, looking along +z)], points, colours"""
    C, I, X, K = {}, [], [], []
    if os.path.isfile(d + "/cameras.bin"):
        b = open(d + "/cameras.bin", "rb").read()
        at = 8
        for _ in range(struct.unpack_from("<Q", b)[0]):
            i, m, w, h = struct.unpack_from("<iiQQ", b, at)
            if m not in SHAPES:
                sys.exit("camera kind number %d of COLMAP is not known here" % m)
            n = SHAPES[m][1]
            C[i] = w, h, lens(SHAPES[m][0], struct.unpack_from("<%dd" % n, b, at + 24))
            at += 24 + 8 * n
        b = open(d + "/images.bin", "rb").read()
        at = 8
        for _ in range(struct.unpack_from("<Q", b)[0]):
            v = struct.unpack_from("<i7di", b, at)
            e = b.index(b"\0", at + 64)
            n = struct.unpack_from("<Q", b, e + 1)[0]
            I.append((b[at + 64:e].decode("utf-8"), v[8], v[1:5], v[5:8]))
            at = e + 9 + 24 * n
        if os.path.isfile(d + "/points3D.bin"):
            b = open(d + "/points3D.bin", "rb").read()
            at = 8
            for _ in range(struct.unpack_from("<Q", b)[0]):
                v = struct.unpack_from("<Q3d3BdQ", b, at)
                X.append(v[1:4])
                K.append(v[4:7])
                at += 51 + 8 * v[8]
    else:
        rows = lambda n: [l.rstrip("\n") for l in open(d + "/" + n, encoding="utf-8") if l[:1] != "#"]
        for l in rows("cameras.txt"):
            t = l.split()
            if t:
                C[int(t[0])] = int(t[2]), int(t[3]), lens(t[1], [float(q) for q in t[4:]])
        for l in rows("images.txt")[::2]:
            t = l.split(None, 9)
            if t:
                v = [float(q) for q in t[1:8]]
                I.append((t[9], int(t[8]), v[:4], v[4:]))
        if os.path.isfile(d + "/points3D.txt"):
            for l in rows("points3D.txt"):
                t = l.split()
                if t:
                    X.append([float(q) for q in t[1:4]])
                    K.append([int(q) for q in t[4:7]])
    out = []
    for name, c, q, t in sorted(I):
        R = turned(*q)
        M = np.eye(4)
        M[:3, :3], M[:3, 3] = R.T, -R.T @ np.array(t)
        out.append((name, *C[c], M))
    return out, np.array(X, float).reshape(-1, 3), np.array(K, np.uint8).reshape(-1, 3), None


def read_network(d):
    """a result of WorldMirror 3 or Delta3R: the same as read_colmap, and a way to its own small pictures"""
    with np.load(d + "/cameras.npz", allow_pickle=False) as z:
        M, A, names, size = z["c2w"].astype(float), z["intrinsics"].astype(float), z["image_names"], z["image_size"]
    if not len(M) == len(A) == len(names) == len(size):
        sys.exit(d + "/cameras.npz: the lists in it have different lengths")
    out = []
    for m, k, n, (w, h) in zip(M, A, names, size):
        q = np.eye(4)
        q[:3, :4] = m[:3, :4]
        out.append((str(n), int(w), int(h), (k[0, 0], k[1, 1], k[0, 2], k[1, 2], 0., 0.), q))
    X, C = np.zeros((0, 3)), np.zeros((0, 3), np.uint8)
    for n in ("pointcloud.ply", "points.ply"):
        if os.path.isfile(d + "/" + n):
            v = scan.read_ply(d + "/" + n)[0]
            X = np.stack([v[q] for q in "xyz"], 1).astype(float)
            C = np.stack([v[q] for q in ("red", "green", "blue")], 1)
            break

    def small(i):
        p = d + "/frames/%06d.npz" % i
        if os.path.isfile(p):
            with np.load(p, allow_pickle=False) as z:
                return z["image"][..., ::-1].copy()
    return out, X, C, small


def by_order(L, there, pictures, small):
    """WorldMirror 3 calls the photos image_0000.png ... in the order of their names: which photo is which? Its small
    copies must look like them, otherwise nothing is believed"""
    if not pictures or not all(re.fullmatch(r"image_\d+\.(png|jpg)", n[0]) for n in L) or L[0][0] in there:
        return None
    P = sorted((p for p in glob.glob(glob.escape(pictures) + "/*")
        if os.path.splitext(p)[1].lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff")), key=os.path.basename)
    if len(P) != len(L):
        sys.exit("the other program numbered its %d photos, but %s holds %d: give the same folder that it got" % (len(L),
                pictures, len(P)))
    for i, p in enumerate(P):
        a, b = small(i) if small else None, cv2.imread(p)
        if a is not None and b is not None:
            a, b = (cv2.resize(q, (32, 32), interpolation=cv2.INTER_AREA).astype(float) for q in (a, b))
            if np.abs(a - b).mean() > 6:
                sys.exit("%s is not the photo number %d that the other program saw: give the same folder" % (p, i))
    return P


def read(d):
    if os.path.isfile(d + "/cameras.npz"):
        return read_network(d)
    for q in [d, d + "/sparse/0", d + "/sparse", *sorted(glob.glob(d + "/sparse/*"))]:
        if os.path.isfile(q + "/images.bin") or os.path.isfile(q + "/images.txt"):
            return read_colmap(q)
    sys.exit("%s: neither cameras.npz nor a model of COLMAP (cameras, images, points3D)" % d)


def neighbours(M, near=14):
    """pairs of pictures that may show the same: of each the nearest ones that look the same way"""
    P, L = M[:, :3, 3], -M[:, :3, 2]
    D = np.linalg.norm(P[:, None] - P[None], axis=2)
    D = D / (np.median(np.sort(D, 1)[:, 1:4]) + 1e-9) + 40 * np.clip(.5 - L @ L.T, 0, None) + 4 * (1 - L @ L.T)
    return sorted({(min(i, j), max(i, j)) for i in range(len(M)) for j in np.argsort(D[i])[1:near + 1] if i != j})


def refine(out, M, f, k1, w, h, hold=False, spots=4000):
    """marks by COLMAP, then cameras, lens and marks put right together (adjust), starting from M"""
    log, db, im = out + "/colmap.txt", out + "/refine.db", out + "/pictures"
    names = ["%06d.jpg" % i for i in range(len(M))]
    scan.run("feature_extractor", log, database_path=db, image_path=im, ImageReader__camera_model="RADIAL",
        ImageReader__single_camera=1, SiftExtraction__max_num_features=spots, SiftExtraction__peak_threshold=.002,
        ImageReader__camera_params="%f,%f,%f,%f,0" % (f, w / 2, h / 2, k1))
    with open(out + "/pairs.txt", "w") as q:
        q.write("\n".join("%s %s" % (names[i], names[j]) for i, j in neighbours(M)))
    scan.run("matches_importer", log, database_path=db, match_list_path=out + "/pairs.txt", match_type="pairs")
    return adjust.put_right(adjust.Marks(db, names), M, f, k1, (w, h), hold, print)


def degrees(A, B):
    t = (np.einsum("nij,nij->n", A[:, :3, :3], B[:, :3, :3]) - 1) / 2
    return np.degrees(np.arccos(np.clip(t, -1, 1)))


def take(src, out, pictures=None, width=1600, better=False, true_lens=None, spots=4000):
    t0 = time.time()
    src, out = src.replace("\\", "/").rstrip("/"), out.replace("\\", "/").rstrip("/")
    if os.path.exists(out) and os.listdir(out):
        sys.exit(out + " is not empty: take a new folder")
    L, X, C, small = read(src)
    if not L or not all(np.isfinite(q[4]).all() for q in L):
        sys.exit("no usable cameras in " + src)
    os.makedirs(out + "/pictures")
    there = {}
    for p in glob.glob(glob.escape(pictures or src + "/images") + "/**/*", recursive=True):
        there.setdefault(os.path.basename(p).lower(), p)
    numbered = by_order(L, there, pictures, small)
    use, F, shift, lost = [], [], [], []
    W = H = None
    for i, (name, w, h, (fx, fy, cx, cy, k1, k2), m) in enumerate(L):
        p = numbered[i] if numbered else there.get(os.path.basename(name.replace("\\", "/")).lower())
        im = cv2.imread(p) if p else small(i) if small and not pictures else None
        if im is None:
            lost.append(name)
            continue
        if abs(im.shape[1] / im.shape[0] / (w / h) - 1) > .035:  # WorldMirror stretches to sides of 16 pixels
            sys.exit("%s is %d x %d, the other program saw %d x %d: it had cut the photo. Give --pictures the photos as "
                "it saw them" % (name, im.shape[1], im.shape[0], w, h))
        if W is None:
            W = min(width, im.shape[1]) // 2 * 2
            H = round(W * im.shape[0] / im.shape[1] / 2) * 2
        if abs(im.shape[1] / im.shape[0] / (W / H) - 1) > .02:
            sys.exit("%s has another shape than the others: one phone, one way of holding it" % name)
        if im.shape[:2] != (H, W):
            im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA if im.shape[1] > W else cv2.INTER_CUBIC)
        cv2.imwrite(out + "/pictures/%06d.jpg" % len(use), im, [1, 97])
        m = m.copy()
        u, _, v = np.linalg.svd(m[:3, :3])
        m[:3, :3] = u @ np.diag([1, 1, np.linalg.det(u @ v)]) @ v  # networks write turnings that are not quite clean
        use.append((name, m @ FLIP))
        F.append((fx / w * W, fy / h * H, k1, k2))
        shift.append(max(abs(cx / w - .5), abs(cy / h - .5)))
    if len(use) < 2:
        sys.exit("the photos are missing (%s ...): --pictures FOLDER" % ", ".join(lost[:3]))
    M, F = np.array([m for _, m in use]), np.array(F)
    f = true_lens / 36 * W if true_lens else float(np.median(F[:, :2]))
    k1, k2 = np.median(F[:, 2]), np.median(F[:, 3])
    spread = float(np.percentile(np.abs(F[:, :2] / f - 1), 90))
    print("%d cameras, %d points; lens %.1f mm, 9 of 10 pictures within %.1f %% of it%s" % (len(use), len(X), f / W * 36,
            100 * spread, ": GUESSED anew for every picture, take --refine or --lens" if spread > .02 else ""))
    if lost:
        print("%d cameras left out, their photos are missing: %s" % (len(lost), ", ".join(lost[:6])))
    if max(shift) > .02:
        print("THE MIDDLE OF THE LENS lies up to %.0f %% beside the middle of the picture (cut photos?): the kit puts it "
            "into the middle" % (100 * max(shift)))
    err, e, weak = None, 0., []
    if better:
        q = refine(out, M, f, k1, W, H, bool(true_lens), spots)
        if q is None:
            sys.exit("NOTHING TO HOLD ON TO: hardly any marks in the photos. Run it without --refine; the cameras then "
                "stay a guess")
        few = np.median(q["marks"])
        if few < ENOUGH:
            print("KEPT AS THEY WERE: only %d marks in the middle photo (%d are needed). With so few, putting right makes "
                "cameras worse. Larger photos or more of them help" % (few, ENOUGH))
            better = False
    if better:
        N, f, k1, e, k2 = q["M"], q["f"], q["k1"], q["error"], 0.
        weak = [int(i) for i in np.flatnonzero(q["marks"] < 15)]
        size = np.median(np.linalg.norm(M[:, :3, 3] - np.median(M[:, :3, 3], 0), axis=1)) + 1e-9
        d, a = np.linalg.norm(N[:, :3, 3] - M[:, :3, 3], axis=1), degrees(N, M)
        k = (q["seen"] >= 2) & (q["off"] < 4)
        X, err, n, c = q["X"][k], q["off"][k], q["seen"][k], q["where"][k]
        C = np.zeros((len(X), 3), np.uint8)
        for i in np.unique(c[:, 0]).astype(int):
            im = cv2.imread(out + "/pictures/%06d.jpg" % i)
            on = c[:, 0] == i
            C[on] = im[np.clip(c[on, 2], 0, H - 1).astype(int), np.clip(c[on, 1], 0, W - 1).astype(int), ::-1]
        print("put right: %.1f degrees and %.0f %% of the way's size in the middle, %.1f degrees at worst; lens %.1f mm; "
            "error %.2f px" % (np.median(a), 100 * np.median(d) / size, a.max(), f / W * 36, e))
        M = N
        if weak:
            print("%d pictures have too few marks and stand where the other program put them: %s" % (len(weak),
                    ", ".join(map(str, weak[:12]))))
    if len(X):
        scan.ply(out + "/points.ply", X, C)
    pos, look = M[:, :3, 3], -M[:, :3, 2]
    keep = np.random.default_rng(1).permutation(len(X))[:4000] if err is None else np.argsort(err - n)[:4000]
    far = float(np.median(np.linalg.norm(X - pos.mean(0), axis=1))) if len(X) else 1.
    J = dict(kind="raw", clip="", crop="", width=W, height=H, fps=1.0, first=0, n=len(use), focal_px=float(f),
        lens_mm=float(f / W * 36), lens_range=[float(f / W * 36)] * 2, k1=float(k1), k2=float(k2), error_px=e,
        turn_deg=float(np.degrees(np.arccos(np.clip(look @ look.T, -1, 1))).max()),
        travel_share=float(np.ptp(pos, 0).max() / far), tripod=False, frames=list(range(len(use))), matrix=M.tolist(),
        error=[round(e, 3)] * len(use), points=[dict(id=int(i), xyz=X[i].tolist(), px=[0., 0.], at=0,
                err=0. if err is None else round(float(err[i]), 3)) for i in keep],
        by="cameras_in" + (" and adjust" if better else ""), jumps=[], names=[n for n, _ in use], weak=weak)
    with open(out + "/camera.json", "w", encoding="utf-8") as q:
        json.dump(J, q)
    say = "A GUESS of the other program, not checked" if not better else "GOOD" if e < .4 and not weak else \
        "BETTER, but the marks do not hold it firmly: look closely"
    print("%s: %s/camera.json, %.0f s. Now: scan look %s" % (say, out, time.time() - t0, out))
    return J


if __name__ == "__main__":
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    P.add_argument("result")
    P.add_argument("out")
    P.add_argument("--pictures")
    P.add_argument("--refine", action="store_true")
    P.add_argument("--width", type=int, default=1600)
    P.add_argument("--lens", type=float)
    A = P.parse_args()
    take(A.result, A.out, A.pictures, A.width, A.refine, A.lens)
