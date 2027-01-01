"""Says how like a reference picture or drawing a model looks, in points for shape and colour of every place, and keeps the best version.

For building a thing, a figure or a place AFTER a picture: not "a bit nicer", but "upper left, brown: shape 61, colour 88, its right edge
12 pixels too far left". Only for pictures one may copy: own drawings, own photos, invented figures. No likeness of a real person.

    python kit.py run like_picture OUT front_ref.png front.png --note "ear turned forward" --file figure.blend
    python kit.py run like_picture OUT front_ref.png front.png side_ref.png side.png ...     every view counts: better in front and worse
                                                                                             from the side is not better
    python kit.py run like_picture OUT --back                      puts the kept --file of the best version back (the present one is saved)
    python kit.py run like_picture OUT --list                      all tries

    --parts PARTS.json     places of your own for the first view: {"left ear": [[x, y], [x, y], ...], ...} in pixels of the reference
    --goal 90 --limit 30 --patience 5        when it says STOP: reached, so many tries, so many without a better one
    --test                 own check with pictures whose faults are known, 15 s, ends with ALL RIGHT

It divides the reference by its colours into places, finds each one again in the render, and gives
    shape    how much the two outlines have in common (common area / area of both together), 100 = the same
    colour   100 - 4 x the mean difference of colour (Delta E); the score of a place is the LOWER of the two
    whole    mean of all places, weighted with the root of their size; a plain ground does not count
First it measures whether the whole picture is moved or larger. Then the verdict is WAIT: correct the CAMERA first, never the thing.
TAKEN = the best so far, kept in OUT/best. WORSE = one view lost a point or more, one of your own places five: go back, try another way.
SAME PICTURE = the render is the file of last time: the drawing failed, or the change never arrived.
OUT/sheet.jpg shows reference, render and difference side by side with the weakest places; OUT/tries.json has all numbers.

What it cannot say: depth (a face as flat as a coin scores 90 from the front: look from the side), whether it looks alive, whether it is the
same person. A high score is a reason to look, not a reason to stop. Reference and render need the same light and view. Measured: 4 s a view.
"""

# Score by places with the lower of shape and colour, the camera before the thing, the best version kept, the signals to stop: method of
# reference-score by paseriINU (MIT), known here through a post by @Jackmudr. Own code.

# kit: runs=python card=no test=self:--test from=reference-score,jackmudr-figures

import argparse
import hashlib
import json
import math
import os
import shutil
import sys
import time

import cv2
import numpy as np

LONG = 800


def load(path):
    a = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED) if os.path.isfile(path) else None
    if a is None:
        sys.exit("WRONG no picture: " + path)
    if a.dtype == np.uint16:
        a = (a / 257).astype(np.uint8)
    if a.ndim == 2:
        a = cv2.cvtColor(a, cv2.COLOR_GRAY2BGR)
    if a.shape[2] == 4:                                            # seen through: on a middle grey, in both pictures alike
        k = a[..., 3:].astype(np.float32) / 255
        a = (a[..., :3] * k + 128 * (1 - k)).astype(np.uint8)
    return a


def lab(a, soft):
    f = cv2.GaussianBlur(a, (0, 0), soft).astype(np.float32) / 255
    return cv2.cvtColor(f, cv2.COLOR_BGR2LAB)


def moved(ref, now):
    """how the render lies to the reference as a whole: scale, x, y in pixels of `ref`, and how much of the difference that explains"""
    k = 400 / max(ref.shape[:2])
    a = lab(cv2.resize(ref, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), 1.2)
    b = lab(cv2.resize(now, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), 1.2)
    h, w = a.shape[:2]

    def lay(s, x, y):
        return cv2.warpAffine(b, np.float32([[s, 0, w / 2 * (1 - s) + x], [0, s, h / 2 * (1 - s) + y]]), (w, h),
                flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)

    def cost(s, x, y):
        return float(((lay(s, x, y) - a) ** 2).sum(-1).mean())

    def shift(s, x, y):
        """the best place for this size, by the way the edges lie"""
        g = [np.hypot(cv2.Sobel(q[..., 0], 5, 1, 0), cv2.Sobel(q[..., 0], 5, 0, 1)) for q in (a, lay(s, x, y))]
        (dx, dy), _ = cv2.phaseCorrelate(g[0], g[1], cv2.createHanningWindow((w, h), 5))
        return x + dx, y + dy

    zero = cost(1, 0, 0)
    best = (zero, 1.0, 0.0, 0.0)
    for s in np.arange(.86, 1.161, .02):
        x, y = shift(s, 0, 0)
        best = min(best, (cost(s, x, y), s, x, y))
    for step_s, step in ((.01, 1.0), (.004, .5), (.0015, .2)):       # then feel the way down
        again = True
        while again:
            again = False
            for ds, dx, dy in ((step_s, 0, 0), (-step_s, 0, 0), (0, step, 0), (0, -step, 0), (0, 0, step), (0, 0, -step)):
                q = (best[1] + ds, best[2] + dx, best[3] + dy)
                c = cost(*q)
                if c < best[0] - 1e-6:
                    best, again = (c, *q), True
    c, s, x, y = best
    gain = 1 - c / zero if zero > 1e-3 else 0.0
    off = gain > .15 and (max(abs(x), abs(y)) > .004 * max(h, w) or abs(s - 1) > .01)
    return dict(scale=float(s), x=float(x / k), y=float(y / k), gain=float(gain), off=bool(off))


def split(L):
    """the reference in places of one colour -> numbers, 0 ... n - 1"""
    h, w = L.shape[:2]
    cell = 12
    small = cv2.resize(L, (max(2, w // cell), max(2, h // cell)), interpolation=cv2.INTER_AREA)
    yy, xx = np.mgrid[:small.shape[0], :small.shape[1]].astype(np.float32)
    # groups of like colour first (k-means on colour alone), then only what hangs together is one place
    X = small.reshape(-1, 3)
    best = None
    for k in range(2, 13):
        cv2.setRNGSeed(7)
        c, who, mid = cv2.kmeans(X, min(k, len(X)), None, (3, 30, .2), 3, cv2.KMEANS_PP_CENTERS)
        c = c / len(X)
        if best is not None and c > .72 * best[0]:                   # one colour more no longer explains much
            break
        best = (c, mid)
        if c < 9:
            break
    mid = best[1]
    near = np.stack([((L - m) ** 2).sum(-1) for m in mid])
    who = near.argmin(0).astype(np.uint8)
    who = cv2.medianBlur(who, 7)
    out, n = np.full((h, w), -1, np.int32), 0
    least = .002 * h * w
    for c in range(len(mid)):
        num, lay, stat, _ = cv2.connectedComponentsWithStats((who == c).astype(np.uint8), connectivity=4)
        for i in range(1, num):
            m = lay == i
            thick = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 3).max()
            if stat[i, 4] >= least and thick >= 4:
                out[m] = n
                n += 1
    if not n:
        return np.zeros((h, w), np.int32)
    # crumbs and thin seams go to the place beside them
    _, lay = cv2.distanceTransformWithLabels((out < 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    table = np.zeros(lay.max() + 1, np.int32)
    table[lay[out >= 0]] = out[out >= 0]
    return np.where(out < 0, table[lay], out)


def find(L, Lr, A):
    """the places of the reference in the render: every pixel goes to the place whose colour and position fit best"""
    h, w = A.shape
    n = A.max() + 1
    best, who = np.full((h, w), np.inf, np.float32), np.zeros((h, w), np.int32)
    for g in range(n):
        m = A == g
        # a part may be off in colour as a whole: that is a fault of colour, not of shape
        d = np.median((L - Lr)[m], 0)
        d *= min(1, 15 / max(float(np.linalg.norm(d)), 1e-6))
        # each pixel is compared with the nearest pixel of the place, so gradients inside it do no harm
        far, lay = cv2.distanceTransformWithLabels((~m).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        tab = np.zeros((lay.max() + 1, 3), np.float32)
        tab[lay[m]] = cv2.blur(np.where(m[..., None], Lr, 0), (15, 15))[m] / np.maximum(cv2.blur(m.astype(np.float32), (15, 15))[m], 1e-3)[:, None]
        c = ((L - tab[lay] - d) ** 2).sum(-1) + (.4 * far) ** 2
        u = c < best
        best[u], who[u] = c[u], g
    return who


def colour(c):
    L, a, b = (float(q) for q in c)
    s, q = math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360
    if s < 7:
        return "white" if L > 88 else "light grey" if L > 65 else "grey" if L > 35 else "black"
    if L < 18:
        return "black"
    if 20 <= q < 100 and s < 45:
        return "pale orange" if L > 60 else "brown"
    return next(n for d, n in ((45, "red"), (80, "orange"), (107, "yellow"), (170, "green"), (230, "turquoise"), (312, "blue"),
            (345, "purple"), (361, "red")) if q < d)


def title(m, c):
    y, x = np.nonzero(m)
    h, w = m.shape
    if m[0].mean() + m[-1].mean() + m[:, 0].mean() + m[:, -1].mean() > 2.4:
        return "ground, " + colour(c)
    v, u = y.mean() / h, x.mean() / w
    where = "%s %s" % ("upper" if v < 1 / 3 else "lower" if v > 2 / 3 else "middle", "left" if u < 1 / 3 else "right" if u > 2 / 3 else "centre")
    return where.replace("middle centre", "middle") + ", " + colour(c)


def edges(a, b, k):
    """how far each side of the outline is off, in pixels of the reference"""
    out = []
    for ax, names, ways in ((1, ("left", "right"), ("left", "right")), (0, ("upper", "lower"), ("up", "down"))):
        both = a.any(ax) & b.any(ax)
        if not both.any():
            continue
        n = a.shape[ax]
        for name, f in zip(names, (lambda m: m.argmax(ax), lambda m: n - 1 - np.flip(m, ax).argmax(ax))):
            d = float(np.median((f(b) - f(a))[both])) / k
            if abs(d) >= 3:
                out.append("%s edge %d px too far %s" % (name, abs(d), ways[d > 0]))
    return out


def score(ref, now, parts=None):
    """-> list of places with their points, the whole, both maps of places, the difference"""
    if abs(now.shape[1] / now.shape[0] - ref.shape[1] / ref.shape[0]) > .02:
        sys.exit("WRONG reference and render have different shapes: %dx%d and %dx%d" % (ref.shape[1], ref.shape[0], now.shape[1], now.shape[0]))
    now = cv2.resize(now, ref.shape[1::-1], interpolation=cv2.INTER_AREA)
    off = moved(ref, now)
    k = min(1, LONG / max(ref.shape[:2]))
    r, n = (cv2.resize(q, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) for q in (ref, now))
    Lr, Ln = lab(r, 1.5), lab(n, 1.5)
    wide = .004 * max(r.shape[:2])
    d = lab(n, wide) - lab(r, wide)
    S = split(Lr)
    A, B = find(Lr, Lr, S), find(Ln, Lr, S)                       # both by the same rule, so the same picture gets 100
    rows = []

    def add(name, a, b, own=False, plain=False):
        both = a & b
        on = both if both.sum() >= .2 * a.sum() else a
        v = d[on]
        e = dict(name=name, own=own, plain=bool(plain), area=float(a.mean()), shape=100 * float(both.sum()) / float((a | b).sum()),
                color=max(0.0, 100 - 4 * float(np.linalg.norm(v, axis=1).mean())), hints=edges(a, b, k))
        L, x, y = v.mean(0)
        for q, plus, minus in ((L, "too bright", "too dark"), (x, "too red", "too green"), (y, "too yellow", "too blue")):
            if abs(q) >= 2:
                e["hints"].append("%s (%.0f)" % (plus if q > 0 else minus, abs(q)))
        e["points"] = min(e["shape"], e["color"])
        rows.append(e)

    seen = {}
    for g in np.unique(A):
        m = A == g
        name = title(m, Lr[m].mean(0))
        seen[name] = seen.get(name, 0) + 1
        quiet = name.startswith("ground") and float((np.linalg.norm(Lr[m] - np.median(Lr[m], 0), axis=1) > 5).mean()) < .1
        add(name + (" %d" % seen[name] if seen[name] > 1 else ""), m, B == g, plain=quiet)
    for name, pts in (parts or {}).items():
        z = np.zeros(A.shape, np.uint8)
        cv2.fillPoly(z, [np.round(np.float32(pts) * k).astype(np.int32)], 1)
        z = z > 0
        # inside the drawn outline: what belongs to the places that mostly lie in it
        inner = [g for g in np.unique(A[z]) if (z & (A == g)).sum() > .5 * (A == g).sum()] or [int(np.bincount(A[z]).argmax())]
        room = cv2.dilate(z.astype(np.uint8), np.ones((3, 3)), iterations=int(.03 * LONG)) > 0
        add(name, np.isin(A, inner) & z, np.isin(B, inner) & room, own=True)
    L = [e for e in rows if not e["plain"] and not e["own"]] or rows
    w = np.sqrt([e["area"] for e in L])
    return rows, float((np.array([e["points"] for e in L]) * w).sum() / w.sum()), off, (r, n, A, B, np.linalg.norm(d, axis=-1))


def sheet(views, out):
    V = []
    for rows, whole, off, (r, n, A, B, d) in views:
        rim = lambda a, M: np.where((cv2.morphologyEx(M.astype(np.float32), cv2.MORPH_GRADIENT, np.ones((3, 3))) > 0)[..., None],
                np.uint8([255, 255, 255]), a).astype(np.uint8)
        heat = cv2.applyColorMap(np.clip(d * 8, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
        h = r.shape[0]
        T = np.full((h, 560, 3), 24, np.uint8)
        cv2.putText(T, "whole %.0f" % whole, (16, 40), 0, 1, (255, 255, 255), 2, cv2.LINE_AA)
        y = 76
        for e in sorted((e for e in rows if not e["plain"]), key=lambda e: e["points"])[:max(1, (h - 90) // 48)]:
            cv2.putText(T, "%3.0f  %s   shape %.0f colour %.0f" % (e["points"], e["name"], e["shape"], e["color"]), (16, y), 0, .5,
                    (120, 230, 120) if e["points"] >= 90 else (120, 170, 255), 1, cv2.LINE_AA)
            cv2.putText(T, "; ".join(e["hints"])[:76], (52, y + 19), 0, .42, (190, 190, 190), 1, cv2.LINE_AA)
            y += 48
        V.append(np.hstack([rim(r, A), rim(n, B), heat, T]))
    W = max(v.shape[1] for v in V)
    cv2.imencode(".jpg", np.vstack([np.pad(v, ((0, 4), (0, W - v.shape[1]), (0, 0))) for v in V]), [1, 88])[1].tofile(out)


def digest(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def judge(H, new, a):
    """compares with the best version -> verdict, reasons"""
    last = H["tries"][-1] if H["tries"] else None
    if last and last["refs"] == new["refs"] and last["now"] == new["now"]:
        return "SAME PICTURE", ["it is the file of last time: did the drawing fail, did the change arrive?"]
    off = [v for v in new["views"] if v["off"]["off"]]
    if off:
        return "WAIT", ["%s: the whole picture is %.0f px %s, %.0f px %s, size %.3f: correct the camera, nothing else" % (v["view"],
                abs(v["off"]["x"]), "right" if v["off"]["x"] > 0 else "left", abs(v["off"]["y"]), "down" if v["off"]["y"] > 0 else "up",
                v["off"]["scale"]) for v in off]
    best = next((t for t in reversed(H["tries"]) if t["verdict"] == "TAKEN" and t["refs"] == new["refs"] and t["parts"] == new["parts"]), None)
    if not best:
        return "TAKEN", ["the first version with these views"]
    worse, better = [], 0.0
    for v, w in zip(new["views"], best["views"]):
        better += v["whole"] - w["whole"]
        if v["whole"] <= w["whole"] - 1:
            worse.append("%s: whole %.0f -> %.0f" % (v["view"], w["whole"], v["whole"]))
        old = {e["name"]: e["points"] for e in w["places"] if e["own"]}
        worse += ["%s: %.0f -> %.0f" % (e["name"], old[e["name"]], e["points"]) for e in v["places"] if e["own"] and e["points"] <= old[e["name"]] - 5]
    if worse:
        return "WORSE", worse
    return ("TAKEN", ["better by %.1f points" % better]) if better > .3 else ("NO CHANGE", ["%.1f points" % better])


def work(a):
    out = a.files[0]
    book = os.path.join(out, "tries.json")
    H = json.load(open(book, encoding="utf-8")) if os.path.exists(book) else dict(tries=[])
    if a.list:
        for t in H["tries"]:
            print("%3d  %-12s %s  %s" % (t["no"], t["verdict"], "  ".join("%.0f" % v["whole"] for v in t["views"]), t["note"]))
        return 0
    if a.back:
        best = next((t for t in reversed(H["tries"]) if t["verdict"] == "TAKEN" and t["files"]), None)
        if not best:
            sys.exit("WRONG no version with --file was kept")
        for src, kept in best["files"]:
            if os.path.exists(src):
                os.makedirs(os.path.join(out, "before_back"), exist_ok=True)
                shutil.copy2(src, os.path.join(out, "before_back", time.strftime("%Y%m%d_%H%M%S_") + os.path.basename(src)))
            shutil.copy2(os.path.join(out, kept), src)
            print("BACK  %s is version %d again; what was there lies in %s/before_back" % (src, best["no"], out))
        return 0
    P = a.files[1:]
    if not P or len(P) % 2:
        sys.exit("like_picture OUT REFERENCE RENDER [REFERENCE RENDER ...]    (python kit.py show like_picture)")
    if os.path.isdir(out) and os.listdir(out) and not os.path.exists(book):
        sys.exit("WRONG %s holds other things: take a new folder" % out)
    os.makedirs(out, exist_ok=True)
    parts = json.load(open(a.parts, encoding="utf-8")) if a.parts else None
    views, full = [], []
    for i in range(0, len(P), 2):
        q = score(load(P[i]), load(P[i + 1]), parts if i == 0 else None)
        full.append(q)
        views.append(dict(view=os.path.splitext(os.path.basename(P[i]))[0], whole=q[1], off=q[2], places=q[0]))
    new = dict(no=len(H["tries"]) + 1, note=a.note, refs=[digest(p) for p in P[::2]], now=[digest(p) for p in P[1::2]],
            parts=sorted(parts) if parts else [], views=views, files=[])
    new["verdict"], why = judge(H, new, a)
    for v in views:
        print("VIEW  %s: whole %.0f" % (v["view"], v["whole"]))
        for e in sorted((e for e in v["places"] if not e["plain"]), key=lambda e: (not e["own"], e["points"]))[:10]:
            print("  %3.0f  %-28s shape %3.0f  colour %3.0f  %s" % (e["points"], e["name"], e["shape"], e["color"], "; ".join(e["hints"])))
    if new["verdict"] == "TAKEN":
        for j, f in enumerate(a.file):
            kept = "best/%d_%s" % (j, os.path.basename(f))
            os.makedirs(os.path.join(out, "best"), exist_ok=True)
            shutil.copy2(f, os.path.join(out, kept))
            new["files"].append([os.path.abspath(f), kept])
        for j, p in enumerate(P[1::2]):
            os.makedirs(os.path.join(out, "best"), exist_ok=True)
            shutil.copy2(p, os.path.join(out, "best", "view%d%s" % (j + 1, os.path.splitext(p)[1])))
    sheet(full, os.path.join(out, "sheet.jpg"))
    H["tries"].append(new)
    with open(book + ".part", "w", encoding="utf-8") as f:
        json.dump(H, f, indent=1)
    os.replace(book + ".part", book)
    print("%s  %s" % (new["verdict"], "; ".join(why)))
    if new["verdict"] == "WORSE" and a.file:
        print("      go back: python kit.py run like_picture %s --back" % out)
    T = H["tries"]
    last = max((t["no"] for t in T if t["verdict"] == "TAKEN"), default=0)
    stop = "every view has %d points" % a.goal if new["verdict"] == "TAKEN" and min(v["whole"] for v in views) >= a.goal else \
        "%d tries" % len(T) if len(T) >= a.limit else "%d tries without a better one: the way is wrong, not the numbers" % (len(T) - last) \
        if len(T) - last >= a.patience else None
    if stop:
        print("STOP  %s. Show the best version to your user and decide how to go on." % stop)
    print("LOOK at %s/sheet.jpg" % out)
    return 0


def test():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
    import moviekit
    bad = []

    def ok(name, good, more=""):
        print("TEST %-4s %s  %s" % ("ok" if good else "BAD", name, more))
        good or bad.append(name)

    def figure(ear=0, hair=(40, 60, 90), body=0, s=1.0, x=0, y=0):
        a = np.full((1200, 900, 3), (200, 190, 180), np.uint8)
        p = lambda u, v: (int((u - 450) * s + 450 + x), int((v - 600) * s + 600 + y))
        r = lambda u, v: (int(u * s), int(v * s))
        cv2.ellipse(a, p(450, 1100), r(330 + body, 300), 0, 0, 360, (150, 70, 40), -1, cv2.LINE_AA)
        cv2.ellipse(a, p(450, 430), r(250, 290), 0, 0, 360, hair, -1, cv2.LINE_AA)
        cv2.ellipse(a, p(450, 520), r(180, 230), 0, 0, 360, (150, 180, 225), -1, cv2.LINE_AA)
        cv2.ellipse(a, p(150 + ear, 380), r(70, 110), 0, 0, 360, (60, 60, 200), -1, cv2.LINE_AA)
        return cv2.GaussianBlur(a, (0, 0), 1)

    R = figure()
    rows, whole, off, _ = score(R, R)
    ok("the reference against itself", whole > 99.5 and not off["off"], "%.1f, %d places" % (whole, len(rows)))
    ok("it finds the parts", 5 <= len(rows) <= 7, [e["name"] for e in rows])
    get = lambda rows, word: next(e for e in rows if word in e["name"])
    rows, whole, off, _ = score(R, figure(ear=30))
    e = get(rows, "red")
    u = np.zeros((1200, 900), np.uint8)
    v = u.copy()
    cv2.ellipse(u, (150, 380), (70, 110), 0, 0, 360, 1, -1)
    cv2.ellipse(v, (180, 380), (70, 110), 0, 0, 360, 1, -1)
    want = 100 * (u & v).sum() / (u | v).sum()
    ok("an ear 30 px too far right: its shape", abs(e["shape"] - want) < 3, "%.1f, by counting %.1f" % (e["shape"], want))
    ok("and says so", any("left edge" in h and "right" in h for h in e["hints"]), e["hints"])
    ok("the face stays right", get(rows, "pale").get("points") > 97 and not off["off"])
    c0, c1 = (cv2.cvtColor(np.float32([[q]]) / 255, cv2.COLOR_BGR2LAB)[0, 0] for q in ((40, 60, 90), (55, 75, 105)))
    rows, _, _, _ = score(R, figure(hair=(55, 75, 105)))
    e = get(rows, "brown")
    want = 100 - 4 * float(np.linalg.norm(c1 - c0))
    ok("hair of another colour", abs(e["color"] - want) < 3 and e["shape"] > 95 and any("bright" in h for h in e["hints"]), "%.1f, by formula %.1f" % (e["color"], want))
    _, _, off, _ = score(R, figure(s=1.03, x=21, y=-11))
    ok("camera moved and nearer is measured", off["off"] and abs(off["scale"] - 1.03) < .004 and abs(off["x"] - 21) < 2.5 and abs(off["y"] + 11) < 2.5,
            "size %.3f, %.0f, %.0f" % (off["scale"], off["x"], off["y"]))
    D = moviekit.temp("test_like_picture")
    shutil.rmtree(D, ignore_errors=True)
    os.makedirs(D)
    for name, im in dict(ref=R, v1=figure(ear=40, body=60), v2=figure(ear=10, body=60), v3=figure(ear=10, body=160), v4=figure(ear=10, body=60, x=25)).items():
        cv2.imwrite("%s/%s.png" % (D, name), im)
    json.dump({"ear": [[70, 260], [240, 260], [240, 500], [70, 500]]}, open(D + "/parts.json", "w"))

    def go(v, **k):
        open(D + "/thing.txt", "w").write(v)
        import contextlib
        import io
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            work(argparse.Namespace(**dict(dict(files=[D + "/out", D + "/ref.png", "%s/%s.png" % (D, v)], note=v, file=[D + "/thing.txt"], back=False,
                    list=False, parts=D + "/parts.json", goal=99.9, limit=30, patience=3), **k)))
        return s.getvalue()
    ok("first version is taken", "\nTAKEN" in go("v1"))
    ok("a better one is taken", "\nTAKEN" in go("v2"))
    ok("the same file again is noticed", "SAME PICTURE" in go("v2"))
    ok("a worse one is refused", "\nWORSE" in go("v3"))
    s = go("v4")
    ok("a moved camera: wait, and after three without gain stop", "\nWAIT" in s and "\nSTOP" in s)
    go("v4", files=[D + "/out"], back=True)
    ok("going back brings the kept file", open(D + "/thing.txt").read() == "v2" and len(os.listdir(D + "/out/before_back")) == 1)
    if not bad:
        shutil.rmtree(D, ignore_errors=True)
    print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad))
    return not bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    A = ap.add_argument
    A("files", nargs="*")
    A("--note", default="")
    A("--file", action="append", default=[])
    A("--parts")
    A("--goal", type=float, default=90)
    A("--limit", type=int, default=30)
    A("--patience", type=int, default=5)
    A("--back", action="store_true")
    A("--list", action="store_true")
    A("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        sys.exit(0 if test() else 1)
    if not a.files:
        sys.exit("like_picture OUT REFERENCE RENDER ...    (python kit.py show like_picture)")
    sys.exit(work(a))
