"""Finds single faulty pictures in a rendered film, like a lamp that dropped out, a missing thing, a half written file.

Such faults come at random, one picture in some hundred, when programs draw for hours; no still shows them, in the film
they flash. Every picture is shrunk to 96 x 54 patches and has to lie between the one before and the one after it, in
brightness and in every patch, with room for everything that moves. Cuts, zooms and fades pass.

    python kit.py run picture_gate FOLDER                  pictures 0001.png ... or f0001.exr ... of record; prints a
                                                           list
    python kit.py run picture_gate FOLDER --aside          moves the suspicious ones to FOLDER/aside. Start render_film
                                                           again, it draws them anew; run this again: a new picture that
                                                           is the same as the old one is meant so and stays
    python kit.py run picture_gate --same A B [1 120 240]  the same pictures from two folders side by side: two cards,
                                                           computers, versions of Blender, more or fewer samples

    --frames 1-240    only these              --jobs 4     pictures at the same time
    --list OUT.json   writes the result

What --same says, in steps of 255: mean difference; difference of brightness; largest soft difference = after averaging
blocks of 32 pixels, so that noise is gone: a missing lamp or thing shows here. Below 0.5 nobody can tell them apart;
1.5 was still fine in noisy fur; 3 to 5 at one glass edge in every picture flickered between two cards: then one card
draws the whole shot.

Measured on finished films (25,500 pictures with all their cuts): false alarms 0 to 1.5 % in calm films, 3 to 4 % where
somebody dances or cloth flies. Faults built in: a lamp that lost 6 % of its light in a quarter of the picture, 92 %
found; 15 % of its light, 98 %; half written pictures, all; a missing thing of a tenth of the width 68 %, of a sixth
88 %. So it finds most, not all: look at the film too (viewings, skill check). A flash of light that is meant is listed
as well. 0.1 to 0.4 s for each 4K picture, four at a time. Processor only.
"""


# kit: runs=python card=no test=test_picture_gate

import argparse
import concurrent.futures
import glob
import json
import os
import re
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

W, H = 96, 54


def light(path):
    """(h, w, 3) linear light of an .exr (the picture itself, no helper layers)"""
    import OpenEXR

    OpenEXR.set_global_thread_count(2)
    loose = {}
    with OpenEXR.File(path) as f:
        for part in f.parts:
            for name, c in part.channels.items():
                if any(q in name for q in ("Noisy", "Denois", "Albedo", "Normal", "Depth", "Mist")):
                    continue
                a = np.asarray(c.pixels)
                if a.ndim == 3 and a.shape[2] >= 3:
                    return np.nan_to_num(a[..., :3].astype(np.float32), nan=0, posinf=6e4, neginf=0)
                if name.split(".")[-1] in "RGB":
                    loose[name.split(".")[-1]] = a
    return np.nan_to_num(np.dstack([loose[q] for q in "RGB"]).astype(np.float32), nan=0, posinf=6e4, neginf=0)


def table(folder):
    """how this folder's light becomes a picture: the look that record.py wrote beside it"""
    p = os.path.join(folder, "look.npy")
    return np.load(p) if os.path.exists(p) else None


def shown(a, look=None):
    """light -> what one sees, 0 to 1"""
    if look is None:
        return np.clip(a, 0, 1) ** (1 / 2.2)
    # the table covers 2**-14 to 2**10 in equal steps of stops (record.py)
    n = look.shape[0]
    v = np.clip((np.log2(np.maximum(a, 1e-9)) + 14) / 24 * (n - 1), 0, n - 1.001).astype(np.float32)
    i = v.astype(np.int32)
    v -= i
    out = np.zeros(a.shape, np.float32)
    for k in range(8):
        q = [(k >> c) & 1 for c in range(3)]
        share = np.ones(a.shape[:2], np.float32)
        for c in range(3):
            share *= v[..., c] if q[c] else 1 - v[..., c]
        out += look[i[..., 0] + q[0], i[..., 1] + q[1], i[..., 2] + q[2]] * share[..., None]
    return out


def read(path, look=None, width=None):
    """(h, w, 3) as one sees it, 0 to 1, red first; width: shrunk to about so many pixels"""
    exr = path.endswith(".exr")
    a = light(path) if exr else cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if a is None:
        raise OSError("cannot be read")
    if not exr:
        a = a[..., None].repeat(3, 2) if a.ndim == 2 else a[..., 2::-1]
        a = np.ascontiguousarray(a).astype(np.float32) / (65535 if a.dtype == np.uint16 else 255)
    if width and a.shape[1] > 1.5 * width:
        # single bright points must not decide for their surroundings: shrunk as square roots
        a = np.sqrt(np.clip(a, 0, 64)) if exr else a
        a = cv2.resize(a, (width, max(1, round(a.shape[0] * width / a.shape[1]))), interpolation=cv2.INTER_AREA)
        a = a * a if exr else a
    return shown(a, look) if exr else a


def small(path, look=None):
    """the picture as 54 x 96 patches, or None if it cannot be read"""
    cv2.setNumThreads(1)
    try:
        return cv2.resize(read(path, look, 960), (W, H), interpolation=cv2.INTER_AREA)
    except Exception:
        return None


def wide(a, n):
    """the largest value round every patch, n patches wide"""
    return cv2.dilate(a, np.ones((n, n), np.uint8))


def judge(x, near):
    """'' or what is wrong with picture x. near = {distance in pictures: small picture}, for example {-1: ..., 1: ..., -3: ...}"""
    if x is None:
        return "cannot be read"
    near = {k: v for k, v in near.items() if v is not None}
    blank = float(x.std()) < 0.002
    if blank and near and all(float(v.std()) > 0.01 for v in near.values()):
        return "empty: one colour everywhere"
    before, after = [max((k for k in near if k < 0), default=None), min((k for k in near if k > 0), default=None)]
    if before is not None and after is not None and after - before <= 4:
        a, b = near[before], near[after]
        m = a + (b - a) * (-before / (after - before))
    else:
        # the end of a run: compare with the next one and with how much changes there from picture to picture
        ends = [q for q in ((-1, -3), (-1, -2), (1, 3), (1, 2)) if q[0] in near and q[1] in near]
        if not ends:
            return ""
        a, b = near[ends[0][0]], near[ends[0][1]]
        m = a
    d, e = np.abs(x - m).max(-1), np.abs(a - b).max(-1)
    jump, room = 255 * abs(float(x.mean() - m.mean())), 255 * abs(float(a.mean() - b.mean()))
    out = float((d > 1.25 * wide(e, 7) + 0.03).mean())
    say = []
    if jump > 0.4 + room:
        say.append("brightness jumps by %.1f of 255" % jump)
    if out > 0.002:
        y, z = np.unravel_index(np.argmax(d - 1.25 * wide(e, 7)), d.shape)
        say.append("%.1f %% of the picture differs, most at %d %% from the left, %d %% from the top" % (100 * out,
                100 * z / W, 100 * y / H))
    return "; ".join(say)


def compare(a, b, look=None):
    """two pictures of the same moment: dict of differences in steps of 255"""
    x, y = 255 * read(a, look), 255 * read(b, look)
    if x.shape != y.shape:
        return dict(mean=255.0, top=255.0, brighter=255.0, soft=255.0, at=(0, 0), fine=0.0)
    h, w = (max(q // 32, 1) for q in x.shape[:2])
    n = min(32, *x.shape[:2])
    d = cv2.resize((y - x)[: h * n, : w * n], (w, h), interpolation=cv2.INTER_AREA).reshape(h, w, 3)
    at = np.unravel_index(np.abs(d).max(-1).argmax(), (h, w))
    fine = lambda q: float(np.abs(np.diff(q.mean(-1), axis=1)).mean()) + 1e-6
    return dict(
        mean=float(np.abs(x - y).mean()),
        top=float(np.percentile(np.abs(x - y), 99.9)),
        brighter=float((y - x).mean()),
        soft=float(np.abs(d).max()),
        at=(int(at[1] * n + n // 2), int(at[0] * n + n // 2)),
        fine=fine(y) / fine(x),
    )


def pictures(folder):
    """{number: path} of the finished pictures of a folder"""
    out = {}
    for p in glob.glob(os.path.join(glob.escape(folder), "*")):
        m = re.fullmatch(r"f?(\d{4,6})\.(png|exr|jpg|tif)", os.path.basename(p))
        if m:
            out[int(m.group(1))] = p.replace("\\", "/")
    return out


def numbers(text):
    """'1-240', '1-240:6', '5,9,12-20' -> [numbers]"""
    out = []
    for q in str(text).split(","):
        m = re.fullmatch(r"\s*(\d+)(?:-(\d+)(?::(\d+))?)?\s*", q)
        if not m:
            raise SystemExit("not a list of pictures: " + str(text))
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        out += range(a, b + 1, int(m.group(3) or 1))
    return sorted(set(out))


def check(folder, frames=None, jobs=4, accept=True):
    """{number: what is wrong} for a folder of pictures"""
    look = table(folder)
    P = {f: p for f, p in sorted(pictures(folder).items()) if frames is None or f in frames}
    old = pictures(os.path.join(folder, "aside")) if accept else {}
    F = list(P)
    # threads are enough: OpenCV and OpenEXR work side by side
    with concurrent.futures.ThreadPoolExecutor(max(1, jobs)) as ex:
        X = dict(zip(F, ex.map(lambda f: small(P[f], look), F)))
    bad = {}
    for f in F:
        why = judge(X[f], {k: X[f + k] for k in (-3, -2, -1, 1, 2, 3) if f + k in X})
        if why and f in old and X[f] is not None and compare(old[f], P[f], look)["soft"] < 0.75:
            continue  # drawn a second time and the same again: it is meant
        if why:
            bad[f] = why
    # a faulty picture makes its neighbours look guilty too: keep the one that fits worst
    for f in sorted(bad):
        for g in (f - 1, f + 1):
            if f in bad and g in bad and X[f] is not None and X[g] is not None:
                rest = lambda q, leave: judge(X[q],
                    {k: X[q + k] for k in (-3, -2, -1, 1, 2, 3) if q + k in X and q + k != leave})
                if not rest(f, g) and rest(g, f):
                    del bad[f]
    return bad


def main():
    p = argparse.ArgumentParser(prog="picture_gate", description="python kit.py show picture_gate")
    p.add_argument("what", nargs="+")
    p.add_argument("--same", action="store_true")
    p.add_argument("--frames")
    p.add_argument("--aside", action="store_true")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--list")
    a = p.parse_args()
    if a.same:
        A, B = a.what[:2]
        pa, pb, look = pictures(A), pictures(B), table(A)
        F = [int(q) for q in a.what[2:]] or sorted(set(pa) & set(pb))
        if not F:
            sys.exit("no picture is in both folders")
        worst = 0
        for f in F:
            r = compare(pa[f], pb[f], look)
            worst = max(worst, r["soft"])
            print("%05d  mean %.3f  99.9 %% below %.0f  brighter by %+.3f  largest soft difference %.2f at %d,%d  fineness %.3f"
                  % (f, r["mean"], r["top"], r["brighter"], r["soft"], *r["at"], r["fine"]))
        print("SAME largest soft difference in %d pictures: %.2f of 255  (%s)" % (len(F), worst,
                "fine" if worst < 0.5 else "look at these places in motion" if worst < 2
                else "too much to mix them inside a shot"))
        return
    folder = a.what[0]
    bad = check(folder, set(numbers(a.frames)) if a.frames else None, a.jobs)
    for f, why in bad.items():
        print("GATE %05d  %s" % (f, why))
    if a.list:
        json.dump(bad, open(a.list, "w", encoding="utf-8", newline="\n"), indent=1)
    if a.aside and bad:
        os.makedirs(os.path.join(folder, "aside"), exist_ok=True)
        P = pictures(folder)
        for f in bad:
            os.replace(P[f], os.path.join(folder, "aside", os.path.basename(P[f])))
        print("GATE %d moved to %s/aside; draw them again" % (len(bad), folder))
    print("GATE %d pictures looked at, %d suspicious" % (len(pictures(folder)) + (len(bad) if a.aside else 0),
            len(bad)))


if __name__ == "__main__":
    main()
