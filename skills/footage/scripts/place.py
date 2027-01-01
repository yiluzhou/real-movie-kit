"""Gives the found camera of a clip an up, a ground, metres, and measures in its pictures (sizes, sun, plans), step 3.

Read pixels first, with `show`: it prints a ruler onto the picture. All pixels: x right, y down, in the size that follow
used. --t = the second of the clip in which the pixels were read. Processor only, seconds.

    python kit.py run place show CAMERA.json OUT.png --t 5 [--points]
          the picture with a ruler; --points: also the solved points (the ground box goes round them)
    python kit.py run place show CAMERA.json OUT.png --t 5 --box x,y,w,h --scale 5
          a magnified piece: a corner can be read to half a pixel
    python kit.py run place edges CAMERA.json OUT.png --t 5 [--tilt 35]
          finds long straight edges by itself and prints them ready for --vertical. --tilt: within so many degrees of
          upright in the picture, 90 = all. Which ones are upright in reality: decide with the eye
    python kit.py run place lens CAMERA.json --t 5 --vertical u1,v1,u2,v2 ... --along u1,v1,u2,v2 ... [--across ...]
          the lens out of right angles in ONE picture, when solve says LENS NOT FIRM; two or more lines of each kind
    python kit.py run place set CAMERA.json PLACE.json --t 5  UP  GROUND  SIZE  [--along u1,v1,u2,v2] [--origin u,v]
          UP      --vertical u1,v1,u2,v2  an upright edge of the real world (wall corner, door frame, lamp post); three
                                          or more, spread over the picture: the best way
                  --flat                  no upright edge: up = the ground itself, from the solved points in the ground
                                          box. Good for a table or a floor, risky for a street with cars
          GROUND  --ground x0,y0,x1,y1    a box with mostly floor, road or table: the height on which most solved points
                                          agree becomes z = 0
                  --floor u,v             instead of the box: three or more spots that lie on it
          SIZE    --known u1,v1,u2,v2,M   a length of M metres LYING on the ground: tile, plank, lane 3.0 to 3.7. A car
                                          (4.6 to 4.9) only from wheel to wheel plus overhang: seen from above its roof
                                          makes it look longer, and everything then comes out too small
                  --tall u1,v1,u2,v2,M    a height STANDING on it, foot first: door 2.03, person 1.7, counter .91
                                          several of them: the middle one wins; no size known: --size 1, then it stays
                                          relative
          --along a line on the ground that runs away from you becomes +y; --origin: this spot becomes 0,0,0
    python kit.py run place pick PLACE.json --px u,v@t --px u,v@t2
          the same corner at two moments: its place in metres, with an honest error
    python kit.py run place pick PLACE.json --t 5 --px u,v --z 0
          one moment and one fact (or --x 1.2, or --y 3)
    python kit.py run place sun PLACE.json --t 5 --shadow u1,v1,u2,v2[,HEIGHT | ,u3,v3] [--z .78]
          foot of an upright thing, tip of its shadow, then its height in metres or the pixel of its top (left out:
          1.75 m, a person). --z: it stands on a table. Five or more, the middle one wins
    python kit.py run place map PLACE.json OUT.png --t 5 --area x0,x1,y0,y1 [--z 0] [--ppm 100]
          the picture unrolled into a plan at height z, with a ruler: footprints can be read off
    python kit.py run place wall PLACE.json --t 5 --box x,y,w,h
          fits an upright plane to the solved points in the box and prints it for footage (shot.wall) and over learn
    python kit.py run place boxes PLACE.json OUT.jpg --box x0,y0,z0,x1,y1,z1 [--t 1 --t 5] [--zoom 4]
          draws wire boxes over the clip: do they stick to the real things at the start, in the middle AND at the end?
          --zoom: only the surroundings of the boxes, magnified (small things, drone shots)

A single picture never tells a height: every height gives a tidy plan. Same corner, two moments (`pick`).
Measured on the exam film: corner of a table within 5 mm, sun within 1 degree.
"""

# kit: runs=python card=no test=test_footage from=cinematic-city,blender-anything
# Partly adapted from the matchmove tools of https://github.com/Prithvi-Web/cinematic-city-blender
# (MIT, Copyright (c) 2026 the Cinematic City Blender contributors; the terms: LICENSE of that project).

import sys, os, json, math, argparse
import numpy as np, cv2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

from camfile import Cam
from follow import pictures
L = lambda s: [float(q) for q in s.split(',')]


def picture(C, t):
    J = C.J
    k = C.picture(t) + J['first']
    for j, im in pictures(J['clip'], max(0, (k - .5) / C.fps), None, J['crop'] or None, C.W):
        if j == k:
            return im
    sys.exit('the clip has no picture at %.2f s' % t)


def ruled(im, x0=0, y0=0, s=1.0, step=None):
    im = im.copy()
    h, w = im.shape[:2]
    step = step or next(q for q in (5, 10, 20, 50, 100, 200) if q * s >= 60)
    def put(t, p):
        cv2.putText(im, t, p, 0, .45, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(im, t, p, 0, .45, (0, 255, 255), 1, cv2.LINE_AA)
    for X in range(math.ceil(x0 / step) * step, int(x0 + w / s) + 1, step):
        q = int((X - x0 + .5) * s)
        im[:, q:q + 1] = im[:, q:q + 1] // 2 + np.uint8([110, 110, 0])
        put(str(X), (q + 3, 13))
    for Y in range(math.ceil(y0 / step) * step, int(y0 + h / s) + 1, step):
        q = int((Y - y0 + .5) * s)
        im[q:q + 1] = im[q:q + 1] // 2 + np.uint8([110, 110, 0])
        put(str(Y), (2, q - 3))
    return im


def snap(im, l, half=4):
    """slides a clicked line sideways onto the edge it means (about 0.1 pixels instead of 0.5); returns it and how far
    it moved, or None when there is no clean edge"""
    g = cv2.GaussianBlur(im if im.ndim == 2 else cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), .7).astype(np.float32)
    a, b = np.array(l[:2], np.float32), np.array(l[2:4], np.float32)
    d = b - a
    ln = float(np.linalg.norm(d))
    d /= ln
    nrm = np.array([-d[1], d[0]])
    m = max(6, int(ln // 6))
    o = np.arange(-half, half + .01, .25, np.float32)
    t = (np.arange(m) + .5) / m
    q = (a + (b - a) * t[:, None])[:, None] + nrm * o[:, None]
    v = cv2.remap(g, q[..., 0].astype(np.float32), q[..., 1].astype(np.float32), cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE)
    e = np.gradient(v, axis=1)
    s = np.sign(np.median(e[np.arange(m), np.abs(e).argmax(1)]))
    e = np.maximum(e * s, 0)
    k = e.argmax(1)
    top = e[np.arange(m), k]
    ok = top > max(1.0, .4 * np.median(top))
    if ok.sum() < .5 * m:
        return None
    c = (e * o).sum(1) / np.maximum(e.sum(1), 1e-6)
    c = np.where(np.abs(o[k]) < half - .3,
        (np.take_along_axis(e, np.clip(k[:, None] + np.arange(-3, 4), 0, len(o) - 1),
                1) * o[np.clip(k[:, None] + np.arange(-3, 4), 0,
                    len(o) - 1)]).sum(1) / np.maximum(np.take_along_axis(e,
                np.clip(k[:, None] + np.arange(-3, 4), 0, len(o) - 1), 1).sum(1), 1e-6), np.nan)
    ok &= np.isfinite(c)
    w = ok.astype(float)
    if ok.sum() < .5 * m:
        return None
    c = np.nan_to_num(c)
    A = np.stack([1 - t, t], 1)
    for _ in range(8):
        x = np.linalg.lstsq(A * w[:, None], c * w, rcond=None)[0]
        w = ok / np.sqrt(1 + ((c - A @ x) / .25) ** 2)
    if np.abs(x).max() > 2.5 or np.median(np.abs(c - A @ x)[ok]) > .8:
        return None
    return [*(a + nrm * x[0]), *(b + nrm * x[1])], float(np.abs(x).max())


def lines(C, im, ls, what):
    out = []
    for l in ls:
        s = snap(im, l)
        print('  %-8s %s  %s' % (what, ','.join('%.1f' % q for q in (s[0] if s else l)),
                'moved %.2f px onto the edge' % s[1] if s else 'kept as read'))
        out.append(list(s[0] if s else l[:4]))
    return out


def sheet(C, l):
    """normal of the plane that a line of the picture spans with the lens, in camera axes"""
    x, y = C.straight((np.array([l[0], l[2]]) - C.W / 2) / C.f, (C.H / 2 - np.array([l[1], l[3]])) / C.f)
    n = np.cross([x[0], y[0], -1], [x[1], y[1], -1])
    return n / np.linalg.norm(n)


def common(N):
    return np.linalg.svd(np.array(N))[2][2]


def lens(A):
    from scipy.optimize import least_squares
    from scipy.spatial.transform import Rotation as Ro
    C = Cam(A.camera)
    im = picture(C, A.t[0])
    S = [(2, l) for l in lines(C, im, A.vertical, 'vertical')] + [(1, l) for l in lines(C, im, A.along,
            'along')] + [(0, l) for l in lines(C, im, A.across, 'across')]
    if len(A.vertical) < 2 or len(A.along) + len(A.across) < 2:
        sys.exit('two or more --vertical and two or more --along')
    ax = np.array([a for a, _ in S])
    E = np.array([l for _, l in S], float)
    keep = (C.f, C.k1, C.k2)
    def miss(x, E):
        """pixels between the end of each line and the line through its middle that aims at its vanishing point"""
        f = math.exp(x[0]) * C.W
        R = Ro.from_rotvec(x[1:]).as_matrix()
        d = R[:, ax].T
        m = (E[:, :2] + E[:, 2:]) / 2 - [C.W / 2, C.H / 2]
        e = (E[:, :2] - E[:, 2:]) / 2
        v = np.stack([f * d[:, 0] + m[:, 0] * d[:, 2], -f * d[:, 1] + m[:, 1] * d[:, 2]], 1)
        return (e[:, 0] * v[:, 1] - e[:, 1] * v[:, 0]) / np.maximum(np.linalg.norm(v, axis=1), 1e-9)
    def fit(E, st):
        return min((least_squares(miss, x, args=(E,)) for x in st), key=lambda r: r.cost)
    def start(mm, p):
        a = math.radians(p)
        return np.r_[math.log(mm / 36),
            Ro.from_matrix(np.array([[1, 0, 0], [0, math.sin(a), math.cos(a)],
                        [0, -math.cos(a), math.sin(a)]])).as_rotvec()]
    r = fit(E, [start(mm, p) for mm in (18, 28, 50) for p in (0, 15, 45, -15)])
    mm = math.exp(r.x[0]) * 36
    g = np.random.default_rng(0)
    ln = np.hypot(E[:, 2] - E[:, 0], E[:, 3] - E[:, 1])
    nr = np.stack([E[:, 1] - E[:, 3], E[:, 2] - E[:, 0]], 1) / ln[:, None]
    # ends read half a pixel wrong, and edges of real houses are parallel to about 0.2 degrees
    def worse():
        a = g.normal(0, .5, (len(E), 2)) + g.normal(0, math.radians(.2), (len(E), 1)) * ln[:, None] * [[-.5, .5]]
        return E + np.concatenate([nr * a[:, :1], nr * a[:, 1:]], 1)
    T = [math.exp(fit(worse(), [r.x]).x[0]) * 36 for _ in range(60)]
    lo, hi = np.percentile(T, [10, 90])
    ok = (hi - lo) / mm < .12 and np.abs(r.fun).max() < 3 and 10 < mm < 300
    [print('  misses by %.2f px (%3.0f px long): %s' % (abs(q), n, ','.join('%.0f' % v for v in e)))
        for q, n, e in sorted(zip(r.fun, ln, E.tolist()), key=lambda a: -abs(a[0]))[:3]]
    print('misfit of each line:', np.abs(r.fun).round(2),
        'pixels' + (' (the worst one is not what you think: leave it out)' if np.abs(r.fun).max() > 1.5 else ''))
    print('LENS %.1f mm, probably between %.1f and %.1f%s' % (mm, lo, hi,
            '' if ok
            else '   TOO LOOSE, do not use it: longer lines, farther apart, some that run away from the camera (a '
                'wall seen straight on says nothing about the lens)'))
    ok and print('now again:  kit.py run solve -- SPOTS.npz CAMERA.json --lens %.1f --hold' % mm)


def put(A):
    C = Cam(A.camera)
    k = C.picture(A.t[0])
    im = picture(C, A.t[0])
    M = C.at(k)
    R, c = M[:3, :3], M[:3, 3]
    uv, z = C.project(C.P, k)
    if A.ground:
        x0, y0, x1, y1 = A.ground
        G = C.P[(uv[:, 0] > x0) & (uv[:, 0] < x1) & (uv[:, 1] > y0) & (uv[:, 1] < y1) & (z > 0)]
        dist = np.median(np.linalg.norm(G - c, axis=1)) if len(G) else 0
    elif not A.floor:
        sys.exit('give --ground x0,y0,x1,y1 or three --floor u,v')
    if A.ground and len(G) < 6:
        sys.exit('only %d solved points in the ground box: draw it larger, or use --floor' % len(G))
    down = -R[:, 1]  # the lower edge of the picture: a first idea of "down"
    if len(A.vertical) >= 2:
        N = [sheet(C, l) for l in lines(C, im, A.vertical, 'vertical')]
        up = R @ common(N)
        up *= np.sign(up @ -down)
        err = np.degrees(np.arcsin(np.clip(np.abs(np.array(N) @ (R.T @ up)), 0, 1)))
        print('up from %d upright edges; each misses it by' % len(N), err.round(2),
            'degrees' + ('   (leave the worst one out)' if err.max() > .8 else ''))
    elif A.flat and A.ground:
        g = np.random.default_rng(0)
        best = None
        tol = dist * .004
        for _ in range(4000):
            a = G[g.choice(len(G), 3, replace=False)]
            q = np.cross(a[1] - a[0], a[2] - a[0])
            l = np.linalg.norm(q)
            if l < 1e-9:
                continue
            m = np.abs((G - a[0]) @ (q / l)) < tol
            if best is None or m.sum() > best.sum():
                best = m
        g = G[best]
        up = np.linalg.svd(g - g.mean(0))[2][2]
        up *= np.sign(up @ -down)
        print('up from the ground itself: %d of %d solved points lie in one plane' % (best.sum(), len(G)))
    else:
        sys.exit('up is missing: three --vertical edges, or --flat')
    if A.ground:
        h = G @ up
        tol = dist * .004
        b = max((np.abs(h - q) < tol for q in h), key=np.sum)
        level = float(h[b].mean())
        print('ground: %d of %d solved points agree on one height%s' % (b.sum(), len(G),
                '' if b.sum() >= 8
                else '   THIN: place show --points shows where solved points lie; larger box, or --floor'))
    else:
        F = []
        for u, v in A.floor:
            i = np.argsort(np.hypot(*(uv - [u, v]).T))[:3]
            F.append(np.median(C.P[i] @ up))
        level = float(np.median(F))
        print('ground from the solved points next to %d spots, they differ by %.1f %% of the distance' % (len(F),
                100 * np.ptp(F) / np.linalg.norm(C.P.mean(0) - c)))
    hit = lambda u, v: C.on(np.array(u), np.array(v), k, up, level)
    S = []
    for l in A.known:
        a, b = hit(*l[:2]), hit(*l[2:4])
        S.append(l[4] / np.linalg.norm(b - a))
    for l in A.tall:
        a = hit(*l[:2])
        o, d = C.ray(l[2], l[3], k)
        q = np.linalg.lstsq(np.stack([up, -d], 1), o - a, rcond=None)[0]
        if q[0] <= 0:
            sys.exit('--tall wants the foot first, then the top')
        S.append(l[4] / q[0])
    if not S and not A.size:
        sys.exit('a size is missing: --known or --tall (or --size 1 for a place without a size)')
    s = float(np.median(S)) if S else float(A.size)
    if len(S) > 1:
        [print('  %-7s %s: said %.2f m, measured %.2f m%s' % (n, ','.join('%.0f' % v for v in l[:4]), l[4],
                    l[4] / q * s, '   <- ' if abs(s / q - 1) > .06 else '')) for (n,
                l), q in zip([('--known', l) for l in A.known] + [('--tall', l) for l in A.tall], S)]
    if len(S) > 1:
        print('%d sizes agree within %.1f %%%s' % (len(S), 100 * (max(S) / min(S) - 1),
                '' if max(S) / min(S) < 1.1 else '   LOOK AGAIN: one of them is not as long as you think'))
    if A.along:
        a, b = hit(*A.along[0][:2]), hit(*A.along[0][2:4])
        y = b - a
        y = y if y @ -R[:, 2] > 0 else -y
    else:
        y = -R[:, 2]
    y = y - up * (y @ up)
    y /= np.linalg.norm(y)
    B = np.stack([np.cross(y, up), y, up])
    o = hit(*A.origin) if A.origin else c - up * (c @ up - level)
    J = dict(C.J, kind='placed', matrix=[], scale=s)
    for m in C.M:
        q = np.eye(4)
        q[:3, :3] = B @ m[:3, :3]
        q[:3, 3] = s * (B @ (m[:3, 3] - o))
        J['matrix'].append(q.tolist())
    J['points'] = [dict(p, xyz=(s * (B @ (np.array(p['xyz']) - o))).tolist()) for p in C.J['points']]
    J['t'] = A.t[0]
    json.dump(J, open(A.out, 'w'))
    D = Cam(J)
    m = D.at(k)
    p = np.array(D.M)[:, :3, 3]
    print(
        'camera %.3g m above the ground, looks %.1f degrees down, lens %.1f mm; on its way it covers %.3g m -> %s' % (
            m[2, 3], math.degrees(math.asin(m[2, 2])), C.f / C.W * 36, np.linalg.norm(np.ptp(p, 0)), A.out))
    print('check it: kit.py run place boxes %s OUT.jpg --box ... at the start, in the middle and at the end' % A.out)


def pick(A):
    C = Cam(A.camera)
    Q = []
    for q in A.px:
        a, _, t = q.partition('@')
        Q.append((*L(a), C.picture(float(t) if t else A.t[0])))
    if len({q[2] for q in Q}) > 1:
        c, d = zip(*[C.ray(u, v, k) for u, v, k in Q])
        E = [np.eye(3) - np.outer(q, q) for q in d]
        X = np.linalg.solve(sum(E), sum(e @ o for e, o in zip(E, c)))
        gap = max(np.linalg.norm(e @ (X - o)) for e, o in zip(E, c))
        I = np.linalg.inv(sum(E))
        V = sum((.5 / C.f * np.linalg.norm(X - o)) ** 2 * I @ e @ I for e, o in zip(E, c))
        w = float(np.linalg.eigvalsh(V)[2] ** .5)
        print('place', X.round(3),
            'm   the lines of sight pass each other by %.3g m; '
            'reading half a pixel wrong moves it by about %.3g m%s' % (gap, w,
                '   TOO LOOSE: moments farther apart, or its foot with --z 0' if w > .06 * np.linalg.norm(X - c[0])
                else ''))
    else:
        n, v = ((0, 0, 1), A.z) if A.z is not None else ((1, 0, 0), A.x) if A.x is not None else ((0, 1, 0), A.y)
        if v is None:
            sys.exit('one moment only: give a fact (--z, --x or --y), or the same corner at a second moment')
        for u, w, k in Q:
            print((u, w), '->', C.on(np.array(u), np.array(w), k, n, v).round(3), 'm')


def sun(A):
    C = Cam(A.camera)
    k = C.picture(A.t[0])
    z = A.z or 0.0
    az, el = [], []
    for l in A.shadow:
        a, b = C.on(np.array(l[0]), np.array(l[1]), k, d=z), C.on(np.array(l[2]), np.array(l[3]), k, d=z)
        d = (b - a)[:2]
        h = l[4] if len(l) > 4 else 1.75
        # the top was read in the picture: height of the upright line through the foot
        if len(l) == 6:
            o, r = C.ray(l[4], l[5], k)
            h = float(np.linalg.lstsq(np.stack([[0, 0, 1.0], -r], 1), o - a, rcond=None)[0][0])
        az.append(math.atan2(-d[0], -d[1]))
        el.append(math.atan2(h, np.hypot(*d)))
        print('  thing %.3g m high, shadow %.3g m long: sun at %6.1f degrees, %4.1f high' % (h, np.hypot(*d),
                math.degrees(az[-1]) % 360, math.degrees(el[-1])))
    a = math.degrees(math.atan2(np.median(np.sin(az)), np.median(np.cos(az)))) % 360
    e = math.degrees(np.median(el))
    print(
        'SUN azimuth %.1f, elevation %.1f (as in real_light: 0 = the sun stands at +y, 90 at +x)   '
        'rl.daylight(scene, elevation=%.1f, azimuth=%.1f)' % (
            a, e, e, a))


def unroll(A):
    C = Cam(A.camera)
    k = C.picture(A.t[0])
    im = picture(C, A.t[0])
    x0, x1, y0, y1 = A.area
    X, Y = np.meshgrid(np.arange(x0, x1, 1 / A.ppm), np.arange(y1, y0, -1 / A.ppm))
    uv, z = C.project(np.stack([X.ravel(), Y.ravel(), np.full(X.size, A.z or 0.0)], 1), k)
    uv = np.where(z[:, None] > 0, uv, -9).reshape(*X.shape, 2).astype(np.float32)
    o = cv2.remap(im, uv[..., 0], uv[..., 1], cv2.INTER_LINEAR)
    span = x1 - x0
    st = next(q for q in (.1, .2, .5, 1, 2, 5, 10, 20, 50) if q * A.ppm >= 60)
    for v, axis in [(v, 0) for v in np.arange(math.ceil(x0 / st) * st, x1, st)] + [(v,
            1) for v in np.arange(math.ceil(y0 / st) * st, y1, st)]:
        q = int((v - x0) * A.ppm) if axis == 0 else int((y1 - v) * A.ppm)
        (cv2.line(o, (q, 0), (q, o.shape[0]), (200, 200, 0), 1) if axis == 0 else cv2.line(o, (0, q), (o.shape[1], q),
                (200, 200, 0), 1))
        cv2.putText(o, '%g' % round(v, 3), (q + 2, 12) if axis == 0 else (2, q - 3), 0, .42, (0, 255, 255), 1,
            cv2.LINE_AA)
    cv2.imwrite(A.out, o)
    print(A.out, '%d x %d; only things at height %g m are in their true place' % (o.shape[1], o.shape[0], A.z or 0))


def wall(A):
    C = Cam(A.camera)
    k = C.picture(A.t[0])
    uv, z = C.project(C.P, k)
    x, y, w, h = A.box[0][:4]
    P = C.P[(uv[:, 0] > x) & (uv[:, 0] < x + w) & (uv[:, 1] > y) & (uv[:, 1] < y + h) & (z > 0)]
    c = C.at(k)[:3, 3]
    if len(P) < 6:
        sys.exit('only %d solved points in the box' % len(P))
    g = np.random.default_rng(0)
    best = None
    tol = .006 * np.median(np.linalg.norm(P - c, axis=1))
    for _ in range(3000):
        a, b = P[g.choice(len(P), 2, replace=False)][:, :2]
        d = b - a
        l = np.hypot(*d)
        if l < 5 * tol:
            continue
        n = np.array([-d[1], d[0]]) / l
        m = np.abs((P[:, :2] - a) @ n) < tol
        if best is None or m.sum() > best.sum():
            best = m
    q = P[best]
    o = q[:, :2].mean(0)
    n = np.linalg.svd(q[:, :2] - o)[2][1]
    n = n if (c[:2] - o) @ n > 0 else -n
    t = np.array([-n[1], n[0]])
    s = (q[:, :2] - o) @ t
    a, b = o + t * (s.min() - .3), o + t * (s.max() + .3)
    print('%d of %d points lie in one upright plane (within %.1f cm)' % (best.sum(), len(P), 100 * tol))
    print(
        "shot.wall('Wall', (%.3f, %.3f), (%.3f, %.3f), 0, 2.4)      over learn ... --plane %.4f,%.4f,0,%.4f" % (*a,
            *b, *n, o @ n))


def boxes(A):
    C = Cam(A.camera)
    T = A.t if A.t and len(A.t) > 1 else [(C.J['first'] + q * (C.n - 1)) / C.fps for q in (0, .5, 1)]
    out = []
    for t in T:
        k = C.picture(t)
        im = picture(C, t)
        for b in A.box:
            v = np.array([(x, y, z) for z in (b[2], b[5]) for x, y in ((b[0], b[1]), (b[3], b[1]), (b[3], b[4]),
                        (b[0], b[4]))])
            for a, c in ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6),
                (3, 7)):
                P = v[a] + (v[c] - v[a]) * np.linspace(0, 1, 40)[:, None]
                uv, z = C.project(P, k)
                ok = z > .01
                uv = np.clip(uv, -1e4, 1e4)
                for i in range(39):
                    if ok[i] and ok[i + 1]:
                        cv2.line(im, tuple(int(q * 8) for q in uv[i]), tuple(int(q * 8) for q in uv[i + 1]),
                            (0, 140, 255) if a < 4 and c < 4 else (0, 255, 255), 2, cv2.LINE_AA, 3)
        if A.zoom > 1:
            q = np.concatenate(
                [C.project(np.array([(x, y, z) for z in (b[2], b[5]) for x in (b[0], b[3]) for y in (b[1], b[4])]),
                        k)[0] for b in A.box])
            m = np.clip((q.min(0) + q.max(0)) / 2, 0, [C.W, im.shape[0]])
            h = 540 / A.zoom / 2
            w = h * 16 / 9
            x, y = int(np.clip(m[0] - w, 0, max(0, im.shape[1] - 2 * w))), int(np.clip(m[1] - h, 0,
                    max(0, im.shape[0] - 2 * h)))
            im = cv2.resize(im[y:y + int(2 * h), x:x + int(2 * w)], (960, 540), interpolation=cv2.INTER_CUBIC)
        say = '%.2f s = picture %d' % (t, k + 1)
        cv2.putText(im, say, (12, 34), 0, 1, (0, 0, 0), 5)
        cv2.putText(im, say, (12, 34), 0, 1, (255, 255, 255), 2)
        out.append(cv2.resize(im, (960, round(960 * im.shape[0] / im.shape[1])), interpolation=cv2.INTER_AREA))
    cv2.imwrite(A.out, np.vstack(out), [1, 90])
    print('look at', A.out)


def edges(A):
    """long straight edges, joined from pieces that lie on one line"""
    C = Cam(A.camera)
    im = picture(C, A.t[0])
    s = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))[0].reshape(-1,
        4).astype(float)
    n = lambda q: np.hypot(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1])
    s = s[n(s) > C.W / 110]
    s = s[np.argsort(-n(s))]
    used = np.zeros(len(s), bool)
    J = []
    Q = s.reshape(-1, 2, 2)
    for i, a in enumerate(s):
        d = a[2:] - a[:2]
        ln = np.linalg.norm(d)
        d = d / ln
        if used[i] or ln < C.W / 40:
            continue
        r = Q - a[:2]
        ok = (np.abs(r @ [-d[1], d[0]]).max(1) < .012 * np.abs(r @ d).max(1) + .9) & ~used
        p = Q[ok].reshape(-1, 2)
        w = np.repeat(n(s[ok]), 2)
        for _ in range(4):
            c = (p * w[:, None]).sum(0) / w.sum()
            u = np.linalg.svd((p - c) * np.sqrt(w)[:, None], full_matrices=False)[2][0]
            k = np.abs((p - c) @ [-u[1], u[0]]) < 1.2
            w = w * k if (w * k).sum() > 0 else w
        q = (p[w > 0] - c) @ u
        e = np.r_[c + u * q.min(), c + u * q.max()]
        e = e if e[1] < e[3] else e[[2, 3, 0, 1]]
        used |= ok
        L_ = np.hypot(e[2] - e[0], e[3] - e[1])
        lean = math.degrees(math.atan2(e[2] - e[0], e[3] - e[1]))
        if n(s[ok]).sum() > .5 * L_ and abs(lean) <= A.tilt:
            J.append((L_, lean, e))
    J = sorted(J, key=lambda q: -q[0])[:45]
    for i, (l, lean, e) in enumerate(J):
        t = ((0, 255, 0), (0, 255, 255), (255, 120, 255), (255, 200, 0))[i % 4]
        m = (int(e[0] + e[2]) // 2, int(e[1] + e[3]) // 2)
        cv2.line(im, (round(e[0]), round(e[1])), (round(e[2]), round(e[3])), t, 1, cv2.LINE_AA)
        cv2.putText(im, str(i), m, 0, .5, (0, 0, 0), 3)
        cv2.putText(im, str(i), m, 0, .5, t, 1)
        print('%2d  %4.0f px long, leans %+5.1f degrees   --vertical %s' % (i, l, lean,
                ','.join('%.1f' % v for v in e)))
    cv2.imwrite(A.out, im)
    print('look at', A.out, ': only edges that are upright in the real world, far apart from each other')


def show(A):
    C = Cam(A.camera)
    im = picture(C, A.t[0])
    if A.box:
        x, y, w, h = [int(q) for q in A.box[0][:4]]
        s = A.scale
        im = ruled(cv2.resize(im[y:y + h, x:x + w], None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC), x, y, s)
    elif A.points:
        uv, z = C.project(C.P, C.picture(A.t[0]))
        [cv2.circle(im, (int(u), int(v)), 4, (0, 255, 0), 1, cv2.LINE_AA) for (u, v), q in zip(uv,
                z) if q > 0 and 0 < u < C.W and 0 < v < im.shape[0]]
        im = ruled(im)
    else:
        im = ruled(im)
    cv2.imwrite(A.out, im)
    print('%s %d x %d; %.2f s = picture %d' % (A.out, im.shape[1], im.shape[0], A.t[0], C.picture(A.t[0]) + 1))


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ('show', 'edges', 'lens', 'set', 'pick', 'sun', 'map', 'wall',
        'boxes'):
        print(__doc__)
        sys.exit(1)
    c = sys.argv[1]
    P = argparse.ArgumentParser()
    P.add_argument('camera')
    if c in ('show', 'edges', 'set', 'map', 'boxes'):
        P.add_argument('out')
    P.add_argument('--tilt', type=float, default=35)
    P.add_argument('--zoom', type=float, default=1)
    P.add_argument('--points', action='store_true')
    P.add_argument('--t', type=float, action='append')
    P.add_argument('--scale', type=float, default=4)
    P.add_argument('--size', type=float)
    P.add_argument('--flat', action='store_true')
    P.add_argument('--ppm', type=float, default=100)
    for a in ('vertical', 'along', 'across', 'known', 'tall', 'shadow', 'box', 'floor'):
        P.add_argument('--' + a, type=L, action='append', default=[])
    for a in ('ground', 'origin', 'area'):
        P.add_argument('--' + a, type=L)
    for a in 'xyz':
        P.add_argument('--' + a, type=float)
    P.add_argument('--px', action='append', default=[])
    A = P.parse_args([q if not (q.startswith('-') and len(q) > 1 and (q[1].isdigit() or q[1] == '.')) else ' ' + q
            for q in sys.argv[2:]])
    if not A.t and c not in ('boxes', 'pick'):
        sys.exit('--t is missing: the second of the clip in which the pixels were read')
    dict(show=show, edges=edges, lens=lens, set=put, pick=pick, sun=sun, map=unroll, wall=wall, boxes=boxes)[c](A)


if __name__ == '__main__':
    main()
