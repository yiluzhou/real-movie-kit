"""Follows a few hundred small spots through a clip, step 1 of laying 3D things into it (camera tracking).

    python kit.py run follow CLIP.mp4 SPOTS.npz --look SPOTS.jpg [--from 2 --to 9]           then look at SPOTS.jpg
    python kit.py run follow CLIP.mp4 SPOTS.npz --hide 0,900,1920,180 --crop 1920:800:0:140

    --from, --to    seconds of the clip. One shot, no cut inside: at a hard cut the rest is left out, and it says so
    --look FILE     draws the spots with their tails: green = follows the camera, red = moves by itself (cars, people,
                    steam) or drifts. Cars that drive straight towards or away from the camera often stay green: that is
                    harmless, solve throws them out
    --hide x,y,w,h  a place without any use, as often as needed: a caption, a clock, the bonnet of a car, a person who
                    fills the picture. Pixels of the picture at --width
    --crop w:h:x:y  takes black bars, a player or a logo away. Cut the SAME amount left and right (and above and below):
                    the solver believes that the lens looks at the middle of the picture
    --width 1920    the size at which it works; every later tool counts pixels in this size
    --spots 350     how many at a time

A spot counts only when it is found again on the way BACK as well (within 0.6 pixels).
Measured: 10 s of film in about 20 s, processor only.
Next: solve. Clips of a phone that turns or shakes: rolling_shutter first.
"""

# kit: runs=python card=no test=test_footage from=cinematic-city
# Partly adapted from the matchmove tools of https://github.com/Prithvi-Web/cinematic-city-blender
# (MIT, Copyright (c) 2026 the Cinematic City Blender contributors; the terms: LICENSE of that project).

import sys, math, argparse
import numpy as np, cv2
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
for a, k in (('clip', {}), ('out', {}), ('--from', dict(type=float, default=0, dest='a')),
    ('--to', dict(type=float, dest='b')), ('--crop', {}), ('--width', dict(type=int, default=1920)),
    ('--spots', dict(type=int, default=350)), ('--hide', dict(action='append', default=[])), ('--look', {})):
    P.add_argument(a, **k)


def pictures(clip, a=0.0, b=None, crop=None, width=1920):
    """(number in the clip, colour picture) one after the other; phones that film upright are turned the right way by
    OpenCV itself"""
    v = cv2.VideoCapture(clip)
    if not v.isOpened():
        sys.exit('cannot read ' + clip)
    fps = v.get(cv2.CAP_PROP_FPS)
    k = -1
    while True:
        ok, im = v.read()
        k += 1
        if not ok or (b is not None and k / fps > b + 1e-6):
            return
        if k / fps < a - 1e-6:
            continue
        if crop:
            w, h, x, y = map(int, crop.split(':'))
            im = im[y:y + h, x:x + w]
        if width and im.shape[1] > width:
            im = cv2.resize(im, (width, round(im.shape[0] * width / im.shape[1] / 2) * 2),
                interpolation=cv2.INTER_AREA)
        yield k, im


def fps_of(clip):
    return cv2.VideoCapture(clip).get(cv2.CAP_PROP_FPS)


def follow(clip, a=0, b=None, crop=None, width=1920, spots=350, hide=()):
    lk = dict(winSize=(21, 21), maxLevel=5, criteria=(3, 40, .003), minEigThreshold=1e-4)
    clahe = cv2.createCLAHE(2.0, (8, 8))
    obs, live, ids, nid, prev, first, n, cut, F = [], np.zeros((0, 2), np.float32), np.zeros(0,
        int), 0, None, None, 0, None, []
    for k, im in pictures(clip, a, b, crop, width):
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        e = clahe.apply(g)
        H, W = g.shape
        if prev is None:
            first = k
            mask0 = np.full((H, W), 255, np.uint8)
            mask0[:12] = mask0[-12:] = 0
            mask0[:, :12] = mask0[:, -12:] = 0
        if prev is None:
            for s in hide:
                x, y, w, h = [int(float(q)) for q in s.split(',')]
                mask0[max(0, y):y + h, max(0, x):x + w] = 0
        else:
            if np.abs(g[::8, ::8].astype(int) - small).mean() > 30:
                cut = k
                break
            if len(live):
                q, st, _ = cv2.calcOpticalFlowPyrLK(prev, e, live[:, None], None, **lk)
                r, sb, _ = cv2.calcOpticalFlowPyrLK(e, prev, q, None, **lk)
                q, r = q[:, 0], r[:, 0]
                ok = (st[:, 0] > 0) & (sb[:, 0] > 0) & (np.hypot(*(r - live).T) < .6) & (q[:, 0] > 8) & (q[:,
                        0] < W - 9) & (q[:, 1] > 8) & (q[:, 1] < H - 9)
                ok[ok] &= mask0[q[ok][:, 1].astype(int), q[ok][:, 0].astype(int)] > 0
                live, ids = q[ok], ids[ok]
        small = g[::8, ::8].astype(int)
        # new spots, spread over 8 x 5 fields so that one busy corner cannot take them all
        if n % 5 == 0 and len(live) < spots:
            m = mask0.copy()
            gap = max(9, int(W / 1920 * 22))
            for x, y in live:
                cv2.circle(m, (int(x), int(y)), gap, 0, -1)
            for i in range(5):
                for j in range(8):
                    y0, y1, x0, x1 = i * H // 5, (i + 1) * H // 5, j * W // 8, (j + 1) * W // 8
                    have = ((live[:, 0] >= x0) & (live[:, 0] < x1) & (live[:, 1] >= y0) & (live[:, 1] < y1)).sum()
                    want = max(0, math.ceil(spots / 40 * 1.25) - have)
                    if not want or not m[y0:y1, x0:x1].any():
                        continue
                    c = cv2.goodFeaturesToTrack(e[y0:y1, x0:x1], int(want), .012, gap, mask=m[y0:y1, x0:x1],
                        blockSize=5)
                    if c is not None:
                        c = cv2.cornerSubPix(e, c + np.float32([x0, y0]), (4, 4), (-1, -1), (3, 20, .02))
                        c = c[:, 0]
                        c = c[(c[:, 0] > 8) & (c[:, 0] < W - 9) & (c[:, 1] > 8) & (c[:, 1] < H - 9)]
                        live = np.vstack([live, c]).astype(np.float32)
                        ids = np.r_[ids, np.arange(nid, nid + len(c))]
                        nid += len(c)
        obs += [(n, i, x, y) for i, (x, y) in zip(ids, live)]
        prev = e
        n += 1
        F.append(float(cv2.Laplacian(g, cv2.CV_64F).var()))
    o = np.array(obs, float)
    return dict(obs=o, W=W, H=H, n=n, first=first, fps=fps_of(clip), cut=-1 if cut is None else cut,
        sharp=np.array(F))


def own_movers(T, gap=8):
    """share of the time in which a spot does not fit the common movement of the picture between moments `gap` pictures
    apart (one plane and its parallax: RANSAC on the epipolar lines)"""
    o = T['obs']
    f = o[:, 0].astype(int)
    i = o[:, 1].astype(int)
    N = i.max() + 1
    bad, seen = np.zeros(N), np.zeros(N)
    X = {k: o[f == k] for k in range(0, T['n'], max(1, gap // 2))}
    K = sorted(X)
    for a in K:
        if a + gap not in X:
            continue
        A, B = X[a], X[a + gap]
        c, ia, ib = np.intersect1d(A[:, 1], B[:, 1], return_indices=True)
        if len(c) < 24:
            continue
        # a camera that hardly travels: a flat picture explains everything
        p, q = A[ia][:, 2:].astype(np.float32), B[ib][:, 2:].astype(np.float32)
        M, m = cv2.findHomography(p, q, cv2.RANSAC, 1.5)
        far = m[:, 0] == 0
        if far.sum() > .25 * len(c):
            E, m2 = cv2.findFundamentalMat(p, q, cv2.USAC_MAGSAC, 1.2, .999, 4000)
            if m2 is not None:
                far = far & (m2[:, 0] == 0)
        c = c.astype(int)
        seen[c] += 1
        bad[c] += far
    return bad / np.maximum(seen, 1)


def main():
    A = P.parse_args()
    T = follow(A.clip, A.a, A.b, A.crop, A.width, A.spots, A.hide)
    L = np.bincount(T['obs'][:, 1].astype(int))
    own = own_movers(T)
    dur = T['n'] / T['fps']
    np.savez_compressed(A.out, **T, own=own, clip=A.clip, crop=A.crop or '', start=T['first'] / T['fps'])
    if T['cut'] >= 0:
        print(
            'HARD CUT at %.2f s: only the part before it is used (start again with --from for the other part)' % (
                T['cut'] / T['fps']))
    print(
        '%d pictures (%.1f s) of %d x %d, %d spots, half of them seen in more than %d pictures, %d in 24 or more; %d '
        'move by themselves' % (
            T['n'], dur, T['W'], T['H'], len(L), np.median(L), (L >= 24).sum(), (own > .5).sum()))
    if (L >= 24).sum() < 40:
        print(
            'TOO FEW LONG SPOTS: blurred, dark, or sky and water only. Another part of the clip, or mark points by '
            'hand '
            '(references/marks-and-scans.md of the skill footage)')
    if A.look:
        o = T['obs']
        k = T['n'] // 2
        im = next(p for j, p in pictures(A.clip, A.a, A.b, A.crop, A.width) if j == T['first'] + k)
        for i in np.unique(o[o[:, 0] == k][:, 1]).astype(int):
            q = o[(o[:, 1] == i) & (o[:, 0] <= k) & (o[:, 0] >= k - 24)][:, 2:]
            c = (60, 60, 255) if own[i] > .5 else (90, 255, 90)
            cv2.polylines(im, [np.int32(q * 8)], False, c, 2, cv2.LINE_AA, 3)
            cv2.circle(im, tuple(int(v * 8) for v in q[-1]), 24, c, -1, cv2.LINE_AA, 3)
        cv2.imwrite(A.look, im, [1, 90])
        print('look at', A.look)


if __name__ == '__main__':
    main()
