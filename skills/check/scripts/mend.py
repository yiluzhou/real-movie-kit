"""Makes single missing or spoiled pictures of a film out of their neighbours, so that nothing has to be rendered again.

For a black picture, a lamp that dropped out for one moment, a picture that was not ready in time. Any film: finished
pictures (.png, .jpg, .tif) or pure light (.exr of record, skill look).

    python kit.py run mend test FOLDER 120 [--name "%04d.png"]                      do this first, at the fastest place
        makes picture 120 although it is there and says how far off it is, beside two simple ways
    python kit.py run mend make FOLDER 120,121,300 [--out FOLDER2] [--name ...]     up to 3 in a row
        the old picture is kept as NAME_spoiled

How: from both neighbours the movement of every pixel is searched in both directions; each place takes the movement on
which both neighbours agree best; what only one neighbour shows comes from that one.
Fine for one or two pictures of a calm shot. Not for things that turn fast, sparks, water, more than 3 in a row, or a
hard cut in between (it refuses). Look at the mended picture in motion. Processor only, 4 to 10 s a picture in 1080p.
"""

# kit: runs=python card=no test=test_mend from=backyard-pov

import argparse
import os
import re
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def load(p):
    if p.endswith('.exr'):
        import OpenEXR
        with OpenEXR.File(p) as f:
            c = {n: np.asarray(v.pixels,
                    np.float32) for q in f.parts for n, v in q.channels.items() if 'Combined' in n or n in ('R', 'G',
                    'B', 'RGB', 'RGBA')}
        # movement and mixing in stops, as the eye sees it
        a = next((v for v in c.values() if v.ndim == 3), None)
        a = a[...,
            :3] if a is not None else np.dstack([next(v for k, v in c.items() if k.split('.')[-1] == q)
                for q in 'RGB'])
        return np.log2(np.maximum(a, 0) + 2 ** -7)
    a = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    if a is None:
        sys.exit('cannot read ' + p)
    return a[..., :3].astype(np.float32) / (65535 if a.dtype == np.uint16 else 255)


def save(p, a, like):
    if p.endswith('.exr'):
        import OpenEXR
        with OpenEXR.File(like) as f:
            parts = [(dict(q.header), {n: np.array(v.pixels) for n, v in q.channels.items()}) for q in f.parts]
        a = np.maximum(np.exp2(a) - 2 ** -7, 0)
        L = []
        for h, c in parts:
            for n in c:
                if 'Combined' in n or n in ('R', 'G', 'B', 'RGB', 'RGBA'):
                    c[n] = (np.dstack([a, np.ones(a.shape[:2])])[...,
                            :c[n].shape[2]] if c[n].ndim == 3 else np.ones(a.shape[:2]) if n.endswith('.A')
                        else a[..., 'RGB'.index(n.split('.')[-1])]).astype(c[n].dtype)
            L.append(OpenEXR.Part({k: v for k, v in h.items() if k in ('compression', 'type', 'name')}, c))
        OpenEXR.File(L).write(p)
        return
    b = cv2.imread(like, cv2.IMREAD_UNCHANGED)
    cv2.imwrite(p, (np.clip(a, 0, 1) * (65535 if b.dtype == np.uint16 else 255) + .5).astype(b.dtype))


def grey(a):
    g = a.mean(2)
    m = cv2.GaussianBlur(g, (0, 0), 20)
    s = max(float(np.percentile(np.abs(g - m), 97)), 1e-3)
    lo, hi = np.percentile(g[::5, ::5], (1, 99))
    return np.clip(128 + (g - m) / s * 45 + (np.clip(m, lo, hi) - (lo + hi) / 2) / max(hi - lo, 1e-3) * 70, 0,
        255).astype(np.uint8)


def flow(a, b):
    d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    d.setFinestScale(0 if a.shape[1] < 2500 else 1)
    d.setUseSpatialPropagation(True)
    return d.calc(a, b, None)


def between(A, B, t):
    """picture at the share t of the way from A to B"""
    h, w = A.shape[:2]
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    ga, gb = grey(A), grey(B)
    F, G = flow(ga, gb), flow(gb, ga)
    at = lambda im, f, k=cv2.INTER_LINEAR: cv2.remap(im, X + f[..., 0], Y + f[..., 1], k,
        borderMode=cv2.BORDER_REPLICATE)
    la, lb = cv2.GaussianBlur(A, (0, 0), .8), cv2.GaussianBlur(B, (0, 0), .8)
    # movement A -> B of what stands here at the moment t, seen from either side
    m1 = at(F, -t * F)
    m1 = at(F, -t * m1)
    m2 = -at(G, (1 - t) * -G)
    m2 = -at(G, (1 - t) * m2)
    best, cost = None, None
    smooth = cv2.GaussianBlur((m1 + m2) / 2, (0, 0), 10)
    C = [m1, m2, np.zeros_like(m1), smooth]
    def price(m):
        d = np.abs(at(la, -t * m) - at(lb, (1 - t) * m)).sum(2)
        return cv2.GaussianBlur(np.minimum(d, 1.0), (0, 0),
            1.6) + .0006 * np.minimum(np.linalg.norm(m - smooth, axis=2), 40)
    for m in C:
        c = price(m)
        if best is None:
            best, cost = m.copy(), c
        else:
            k = c < cost - 1e-4
            best[k] = m[k]
            cost = np.where(k, c, cost)
    for r in (16, 8, 4, 2, 1):  # what a neighbouring place moves like
        for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r)):
            m = cv2.warpAffine(best, np.float32([[1, 0, dx], [0, 1, dy]]), (w, h), borderMode=cv2.BORDER_REPLICATE)
            c = price(m)
            k = c < cost - 1e-4
            best[k] = m[k]
            cost = np.where(k, c, cost)
    # does this neighbour itself agree? if not, something stands in front there
    m = np.dstack([cv2.medianBlur(best[..., i], 5) for i in (0, 1)])
    a, b = at(A, -t * m, cv2.INTER_CUBIC), at(B, (1 - t) * m, cv2.INTER_CUBIC)
    ea = np.linalg.norm(at(F, -t * m) - m, axis=2)
    eb = np.linalg.norm(at(G, (1 - t) * m) + m, axis=2)
    wa, wb = (1 - t) * np.exp(-(ea / 2) ** 2) + 1e-4, t * np.exp(-(eb / 2) ** 2) + 1e-4
    k = wa / (wa + wb)
    d = cv2.GaussianBlur(np.abs(a - b).mean(2), (0, 0), 2)
    hard = np.clip((d - .02) / .05, 0, 1)
    K = cv2.GaussianBlur(k.astype(np.float32), (0, 0), 2)
    k = k * (1 - hard) + (K > .5) * hard
    k = cv2.GaussianBlur(k.astype(np.float32), (0, 0), .8)[..., None]
    return a * k + b * (1 - k), cost


def settle(a, T):
    """moves a by the tiny turn and shift of the hand that fits it to T best: nobody can know where exactly between two pictures a trembling camera was, and nobody sees it"""
    g = lambda q: cv2.GaussianBlur(cv2.resize(q, None, fx=.5, fy=.5,
            interpolation=cv2.INTER_AREA).mean(2).astype(np.float32), (0, 0), 1)
    M = np.eye(2, 3, dtype=np.float32)
    try:
        _, M = cv2.findTransformECC(g(T), g(a), M, cv2.MOTION_AFFINE, (3, 60, 1e-6), None, 5)
    except cv2.error:
        return a
    M[:, 2] *= 2
    return cv2.warpAffine(a.astype(np.float32), M, (a.shape[1], a.shape[0]),
        flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def main():
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    P.add_argument('what', choices=('make', 'test'))
    P.add_argument('folder')
    P.add_argument('which')
    P.add_argument('--out')
    P.add_argument('--name')
    A = P.parse_args()
    F = [int(q) for q in A.which.split(',')]
    if not A.name:
        n = [q for q in sorted(os.listdir(A.folder)) if re.search(r'\d{3,}\.(png|exr|jpg|tif)$', q)]
        if not n:
            sys.exit('no numbered pictures in ' + A.folder)
        m = re.search(r'(\d{3,})\.(\w+)$', n[0])
        A.name = n[0][:m.start()] + '%0' + str(len(m[1])) + 'd.' + m[2]
    name = lambda f: os.path.join(A.folder, A.name % f)
    show = lambda a: np.clip(a if not A.name.endswith('.exr') else (np.maximum(np.exp2(a) - 2 ** -7, 0)) ** (1 / 2.2),
        0, 1) * 255
    for f in F:
        if A.what == 'make' and os.path.exists(name(f)):
            q = os.path.splitext(name(f))
            os.replace(name(f), q[0] + '_spoiled' + q[1])
        gone = set(F) if A.what == 'make' else {f}
        a = next((g for g in range(f - 1, f - 4, -1) if g not in gone and os.path.exists(name(g))), None)
        b = next((g for g in range(f + 1, f + 4) if g not in gone and os.path.exists(name(g))), None)
        if a is None or b is None:
            print('picture %d: no good neighbour within 3 pictures on both sides' % f)
            continue
        t0 = time.time()
        X, Y_ = load(name(a)), load(name(b))
        s = np.abs(cv2.resize(X, (64, 36), interpolation=cv2.INTER_AREA) - cv2.resize(Y_, (64, 36),
                interpolation=cv2.INTER_AREA)).mean()
        if s > (.12 if not A.name.endswith('.exr') else .8):
            print('picture %d: %d and %d are different shots (a cut), nothing made' % (f, a, b))
            continue
        M, cost = between(X, Y_, (f - a) / (b - a))
        say = 'hard places: %.1f %% of the picture' % (100 * (cost > .12).mean())
        if A.what == 'test':
            T = show(load(name(f)))
            e = lambda q: np.abs(settle(show(q), T) - T)[8:-8, 8:-8]
            m = e(M)
            p = e(X)
            x = e((X + Y_) / 2)
            print(
                'picture %d from %d and %d, the tremble of the hand taken out: %.2f of 255 off (99 %% below %.0f); the neighbour repeated: %.2f (%.0f); a plain mix: %.2f (%.0f); %s; %.1f s' % (
                    f, a, b, m.mean(), np.percentile(m, 99), p.mean(), np.percentile(p, 99), x.mean(),
                    np.percentile(x, 99), say, time.time() - t0))
        o = os.path.join(A.out or (A.folder if A.what == 'make' else os.path.join(A.folder, 'mended')), A.name % f)
        os.makedirs(os.path.dirname(o), exist_ok=True)
        save(o, M, name(a))
        if A.what == 'make':
            print('picture %d made from %d and %d; %s; %.1f s -> %s' % (f, a, b, say, time.time() - t0, o))


if __name__ == '__main__':
    main()
