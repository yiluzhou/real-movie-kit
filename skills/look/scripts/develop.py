"""Develops a film that `record` kept as pure light, with air and light beams, calmer walls, exposure and the look of
a camera.

Film laboratories do not film again because a picture is too dark; they develop again. Nothing is rendered here:
processor only, 1 to 3 s a picture at 1080p, 5 s in 4K (the very first call needs 20 s more). Without any option:
exactly what Blender would have saved.

    python kit.py run develop FOLDER OUT.mp4 [--frames 1-240] [--sound MIX.wav] [--crf 14]
            a film. A missing picture: the one before stands still, so the film keeps its length
    python kit.py run develop FOLDER OUT_FOLDER [...]    numbered pictures, 16 bit
    python kit.py run develop FOLDER --still 120 OUT.png [--side PLAIN.png]
            one picture, and the same one without anything to compare
    python kit.py run develop FOLDER OUT.mp4 --beam .6 --room x0,y0,z0,x1,y1,z1 --calm 4 --camera
            typical for a room with a sunbeam

  AIR
    --beam .6                   the easy way for rooms: how bright the sunlit air is at its brightest, 1 = middle
                                grey. .1 hardly felt, .3 soft, .6 to 1.2 a clear beam, above 2 it burns out. It works
                                out --sight by itself and prints it
    --room x0,y0,z0,x1,y1,z1    dust only inside this box (metres, the inner walls): the view through the window stays
                                clear
    --sight 60                  how far one can see through this air, in metres. The same air is 10 to 50 times
                                brighter when the camera looks towards the sun: sun from the side 25 to 100, window
                                ahead 200 to 5000; misty morning 150 to 600, summer haze 8000 to 20000, clear day
                                40000 to 80000, mountains 150000 (then the air itself makes far things blue). Above
                                5000 the open sky is left as it is
    --low 2.0 --ground 0        fog that lies on the ground: thinner by two thirds every so many metres above --ground
    --clumps .4 --size 2.5      uneven air: how much, and how large a clump is (m); --drift .1,0,.02 wind in metres a
                                second
    --ahead .7                  how much light goes straight on (beams glow when the sun stands ahead): dust and fog
                                .6 to .8, smoke .3 to .5
    --sun 60,55,48              light in the air, 1 = 1000 lux of sun on a surface that faces it; --soft .6,.7,.8
                                brightness of the soft light. Left out: from light.json, or guessed from the picture
    --to 12                     where the air ends (m); left out: the farthest thing in the picture

  CALM
    --calm 4    takes the slow crawling out of walls that a noise filter leaves behind: the soft part of the light is
                averaged over so many pictures before and after, at the same PLACE in the room, only where they agree;
                a spot of light that is there in one picture only is taken out

  LIGHT, COLOUR
    --ev .3        stops brighter (+) or darker (-)
    --glow .04     light that spills round the brightest places in every lens
    --greens .7    takes colour out of the greens only (`greens FILM` says whether they are stronger than in real
                   photos)

  CAMERA, FILM
    --camera                     a slight camera look: corners a quarter stop darker, very fine grain
    --film 250d                  instead of Blender's look: cinema film with its print, computed from the makers' data
                                 sheets (`film names`); needs `python kit.py get film-profiles`. With --camera the
                                 corners are darkened too; the grain is then the film's
    --stock wide=24.9,grain=1    settings for --film (see `film`): paper, wide, room, tint, colour, grain, halo, soft,
                                 edge, over

Look at a piece at full size, at a beam against a dark wall, and at the edge of a near thing before a far one.
Measured against Blender's own path-traced fog: 3 % off on average, no noise. What it cannot do: air in mirrors and
behind glass, light from lamps in the air (for that Blender's own volume); in very thick air (--sight below 60 in a
room) beams come out up to 15 % too bright, because the sun's own way through it is not counted. Page:
references/after-the-render.md
"""

# Air as a separate step after the render, calming the noise over time: ideas from "Backyard POV" by RezAIT00 (no
# licence: ideas only). Own code, tested against Blender. The option --film loads film/film.py, which is GPL-3.0
# (film/NOTICE.md).

# kit: runs=python card=no test=test_develop from=backyard-pov

import sys, os, json, math, argparse, subprocess, collections, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, cv2, OpenEXR
from numba import get_num_threads, njit, prange, set_num_threads
from scipy import ndimage as ni
import greens
FF = moviekit.tool("ffmpeg")
LO, HI = -14.0, 10.0
Y = np.float32([.2126, .7152, .0722])
L3 = lambda s: [float(q) for q in s.split(',')]


def read(path):
    """light (h, w, 3), straight distance along the view, soft-edged distance as a share"""
    out = {}
    with OpenEXR.File(path) as f:
        for part in f.parts:
            for n, c in part.channels.items():
                a = np.asarray(c.pixels)
                k = n.split('.')
                if a.ndim == 3 and 'Combined' in n:
                    out['c'] = a[..., :3].astype(np.float32)
                elif 'Combined' in n and k[-1] in 'RGB':
                    out.setdefault('rgb', {})[k[-1]] = a.astype(np.float32)
                elif 'Mist' in n:
                    out['m'] = (a if a.ndim == 2 else a[..., 0]).astype(np.float32)
                elif 'Depth' in n and 'Denois' not in n:
                    out['z'] = (a if a.ndim == 2 else a[..., 0]).astype(np.float32)
    c = out.get('c')
    c = c if c is not None else np.dstack([out['rgb'][q] for q in 'RGB'])
    return np.nan_to_num(np.ascontiguousarray(c), nan=0, posinf=6e4, neginf=0), out.get('z'), out.get('m')


def rays(w, h, C):
    """directions of all columns and rows, at distance 1 along the view"""
    x = ((np.arange(w, dtype=np.float32) + .5) / w - .5) / C['f'] + C['sx'] / C['f']
    y = -((np.arange(h, dtype=np.float32) + .5) / h - .5) * h / w / C['f'] + C['sy'] / C['f']
    return x, y


def distance(z, m, C, depth):
    """how far away the thing in every pixel is, and which share of the pixel is open sky. Smooth at edges like the
    mist picture, never outside what the exact one has around it"""
    h, w = z.shape
    x, y = rays(w, h, C)
    s = np.sqrt(1 + x[None] ** 2 + y[:, None] ** 2)
    d = (np.minimum(z, 1e5) * s).astype(np.float32)
    open_ = (z > 9e4).astype(np.float32)
    if m is None:
        return d, open_
    # as wide as motion blur: with 3 points round it, edges that move got specks
    k = max(5, w // 40) | 1
    k = np.ones((k, k), np.uint8)
    near = cv2.dilate(open_, k) > 0
    m = m.astype(np.float32)
    M = m * depth
    lo = cv2.erode(m, k)
    solid = (open_ == 0) & ((np.abs(M - d) < .02 * d + .02) | (m >= .999))
    q = np.where(near & ~solid, np.clip((m - lo) / np.maximum(1 - lo, 1e-3), 0, 1), 0)
    q = np.where((open_ > 0) & (lo > .995), 1, q)
    t = np.where(m >= .999, d, np.clip(M, cv2.erode(d, k) - .01, cv2.dilate(d, k) + .01))
    return np.where(near & ~solid & (q < 1), np.minimum(lo * depth, t), t).astype(np.float32), q.astype(np.float32)


@njit(parallel=True, fastmath=True, cache=True)
def table(im, T, ev):
    h, w, _ = im.shape
    N = T.shape[0]
    o = np.empty((h, w, 3), np.float32)
    s = (N - 1) / (HI - LO)
    g = 2.0 ** ev
    for j in prange(h):
        for i in range(w):
            a = [0.0, 0.0, 0.0]
            q = [0, 0, 0]
            for c in range(3):
                v = (math.log2(max(im[j, i, c] * g, 1e-9)) - LO) * s
                v = min(max(v, 0.0), N - 1.0001)
                q[c] = int(v)
                a[c] = v - q[c]
            for c in range(3):
                r = 0.0
                for k in range(8):
                    u0, u1, u2 = k & 1, (k >> 1) & 1, (k >> 2) & 1
                    r += T[q[0] + u0, q[1] + u1, q[2] + u2,
                        c] * (a[0] if u0 else 1 - a[0]) * (a[1] if u1 else 1 - a[1]) * (a[2] if u2 else 1 - a[2])
                o[j, i, c] = r
    return o


@njit(parallel=True, fastmath=True, cache=True)
def seen_by_sun(M, x, y, E, Z, S, width, jit, wall):
    """for every box of air: how many of 8 points the sun reaches, and how many of them lie in front of the wall that
    the camera sees there (wall = its distance). Air behind a wall must not count:
    outside it is full of sun, and that light leaked into the room as faint rings. M camera, x y rays, E borders of
    the slices, Z the sun's picture, S world -> sun"""
    D, H, W = len(E) - 1, len(y), len(x)
    n = Z.shape[0]
    V = np.zeros((D, H, W), np.float32)
    N = np.zeros((D, H, W), np.float32)
    for j in prange(H):
        for i in range(W):
            dx, dy, dz = x[i], y[j], -1.0
            l = 1 / math.sqrt(dx * dx + dy * dy + 1)
            dx, dy, dz = dx * l, dy * l, dz * l
            X = M[0, 0] * dx + M[0, 1] * dy + M[0, 2] * dz
            Yy = M[1, 0] * dx + M[1, 1] * dy + M[1, 2] * dz
            Zz = M[2, 0] * dx + M[2, 1] * dy + M[2, 2] * dz
            for k in range(D):
                hit = 0.0
                there = 0
                if E[k] >= wall[j, i]:
                    break
                for q in range(8):
                    d = E[k] + (E[k + 1] - E[k]) * (q + jit[q, j % 64, i % 64]) / 8
                    if d > wall[j, i]:
                        break
                    there += 1
                    px, py, pz = M[0, 3] + X * d, M[1, 3] + Yy * d, M[2, 3] + Zz * d
                    u = S[0, 0] * px + S[0, 1] * py + S[0, 2] * pz + S[0, 3]
                    v = S[1, 0] * px + S[1, 1] * py + S[1, 2] * pz + S[1, 3]
                    t = -(S[2, 0] * px + S[2, 1] * py + S[2, 2] * pz + S[2, 3])
                    a = int((u / width + .5) * n)
                    b = int((.5 - v / width) * n)
                    if a < 0 or b < 0 or a >= n or b >= n or t < Z[b, a] + .004 * width / n * 100 * .05:
                        hit += 1
                V[k, j, i] = hit
                N[k, j, i] = there
    return V, N


@njit(parallel=True, cache=True)
def behind(V, N):
    """share of light = points reached / points asked, smoothed together; where nobody asked (behind the wall) the last
    air in front of it goes on"""
    D, H, W = V.shape
    O = np.zeros_like(V)
    for j in prange(H):
        for i in range(W):
            for k in range(D):
                O[k, j, i] = min(V[k, j, i] / N[k, j, i], 1.0) if N[k, j, i] > .05 else (O[k - 1, j, i] if k else 0.0)
    return O


@njit(parallel=True, fastmath=True, cache=True)
def pile(M, x, y, E, V, sig, blue, low, ground, N, amount, size, off, ph, pb, sun, soft, room):
    """light that the air sends to the camera, and light that survives, up to the end of every slice, for red, green,
    blue. sig: dust and drops (grey), blue: the air itself"""
    D, H, W = V.shape
    I = np.zeros((D + 1, H, W, 3), np.float32)
    T = np.ones((D + 1, H, W, 3), np.float32)
    n = N.shape[0]
    for j in prange(H):
        for i in range(W):
            dx, dy = x[i], y[j]
            l = 1 / math.sqrt(dx * dx + dy * dy + 1)
            X = (M[0, 0] * dx + M[0, 1] * dy - M[0, 2]) * l
            Yy = (M[1, 0] * dx + M[1, 1] * dy - M[1, 2]) * l
            Zz = (M[2, 0] * dx + M[2, 1] * dy - M[2, 2]) * l
            t = [1.0, 1.0, 1.0]
            a = [0.0, 0.0, 0.0]
            t0, t1 = 0.0, 1e9
            for c, v in ((0, X), (1, Yy), (2, Zz)):  # from where to where this line of sight runs through the room
                if abs(v) < 1e-9:
                    if not room[c] <= M[c, 3] <= room[c + 3]:
                        t1 = -1.0
                else:
                    p, q = (room[c] - M[c, 3]) / v, (room[c + 3] - M[c, 3]) / v
                    t0 = max(t0, min(p, q))
                    t1 = min(t1, max(p, q))
            for k in range(D):
                d = .5 * (E[k] + E[k + 1])
                z = M[2, 3] + Zz * d
                r = sig * max(0.0, min(E[k + 1], t1) - max(E[k], t0)) / (E[k + 1] - E[k])
                if low > 0:
                    r *= math.exp(-max(z - ground, 0.0) / low)
                if amount > 0:
                    u, v, w = ((M[0, 3] + X * d - off[0]) / size) % n, ((M[1,
                                3] + Yy * d - off[1]) / size) % n, ((z - off[2]) / size) % n
                    p, b, c = int(u), int(v), int(w)
                    fu, fv, fw = u - p, v - b, w - c
                    q = 0.0
                    for m in range(8):
                        A, B, C = m & 1, (m >> 1) & 1, (m >> 2) & 1
                        q += N[(p + A) % n, (b + B) % n,
                            (c + C) % n] * (fu if A else 1 - fu) * (fv if B else 1 - fv) * (fw if C else 1 - fw)
                    r *= min(max(1 + amount * q, .1), 4.0)
                g1, g2 = ph[j, i] * V[k, j, i], pb[j, i] * V[k, j, i]
                for e in range(3):
                    f = r + blue[e]
                    s = 1 - math.exp(-f * (E[k + 1] - E[k]))
                    a[e] += t[e] * s * ((r * g1 + blue[e] * g2) / max(f, 1e-12) * sun[e] + soft[e])
                    t[e] *= 1 - s
                    I[k + 1, j, i, e] = a[e]
                    T[k + 1, j, i, e] = t[e]
    return I, T


@njit(parallel=True, fastmath=True, cache=True)
def through(im, d, sky, I, T, near, far, pw):
    h, w, _ = im.shape
    D, H, W, _ = T.shape
    o = np.empty_like(im)
    for j in prange(h):
        v = min(max((j + .5) * H / h - .5, 0.0), H - 1.001)
        b = int(v)
        fv = v - b
        for i in range(w):
            u = min(max((i + .5) * W / w - .5, 0.0), W - 1.001)
            a = int(u)
            fu = u - a
            k = (min(max(d[j, i] - near, 0.0) / (far - near), 1.0)) ** (1 / pw) * (D - 1)
            k = min(k, D - 1.001)
            c = int(k)
            fk = k - c
            t = [0.0, 0.0, 0.0]
            r = [0.0, 0.0, 0.0]
            for m in range(8):
                A, B, C = m & 1, (m >> 1) & 1, (m >> 2) & 1
                q = (fu if A else 1 - fu) * (fv if B else 1 - fv) * (fk if C else 1 - fk)
                for e in range(3):
                    r[e] += I[c + C, b + B, a + A, e] * q
                    t[e] += T[c + C, b + B, a + A, e] * q
            f = 1 - sky[j, i]
            for e in range(3):
                o[j, i, e] = im[j, i, e] * (t[e] * f + 1 - f) + r[e] * f
    return o


def clouds(n=64, seed=5):
    g = np.random.default_rng(seed)
    a = np.zeros((n,) * 3, np.float32)
    for o, w in ((6, 1.), (3, .5), (1.5, .25)):
        b = ni.gaussian_filter(g.normal(size=(n,) * 3).astype(np.float32), o, mode='wrap')
        a += w * b / b.std()
    return (a / a.std()).astype(np.float32)


class Air:
    def __init__(s, A, folder, J):
        s.A = A
        s.sig = max(3.912 / A.sight - 1.16e-5, 0)
        s.blue = np.array([5.8e-6, 1.35e-5, 3.31e-5])
        q = os.path.join(folder, 'sun.npz')
        s.sun = np.load(q) if os.path.exists(q) else None
        s.J = J
        s.N = clouds()
        g = np.random.default_rng(1)
        s.jit = np.stack([np.roll(g.permutation(4096).reshape(64, 64), k * 7,
                    1) / 4096 for k in range(8)]).astype(np.float32)
        s.now = None
        if s.sun is not None:
            s.S = np.linalg.inv(s.sun['m'])
            s.to = s.sun['to_sun']
    def __call__(s, im, ds, C, t):
        A = s.A
        d, sky = ds
        sky = sky if A.sight >= 5000 else np.zeros_like(sky)
        M = np.array(C['m'])
        h, w = d.shape
        W = 320
        H = max(8, round(W * h / w))
        D = 96
        near = 0.0
        far = A.to or float(min(np.percentile(d[d < 9e4], 99.8) if (d < 9e4).any() else 50., A.sight * 1.5))
        s.far = far = s.now or far
        s.now = far if A.to is None else None
        pw = 1.6 if far < 60 else 2.2
        E = near + (far - near) * np.linspace(0, 1, D + 1) ** pw
        x, y = rays(W, H, C)
        x, y = x.astype(np.float64), y.astype(np.float64)
        sun, soft = s.J.get('sunlight'), s.J.get('soft')
        sun = A.sun or sun
        soft = A.soft or soft
        if soft is None:
            soft = [float(v) for v in np.median(im[::7, ::7].reshape(-1, 3), 0)]
        if sun is None:
            sun = [60., 55., 48.] if s.sun is not None else [0., 0., 0.]
        if s.sun is not None and max(sun) > 0:
            wall = d[np.minimum(((np.arange(H) + .5) * h / H).astype(int), h - 1)][:,
                np.minimum(((np.arange(W) + .5) * w / W).astype(int), w - 1)].astype(np.float64)
            V, N = (ni.gaussian_filter(q, (.8, 1.1, 1.1), mode='nearest') for q in seen_by_sun(M, x, y, E, s.sun['z'],
                    s.S, float(s.sun['width']), s.jit, wall))
            V = behind(V, N)
            X, Yy = np.meshgrid(x, y)
            r = np.stack([X, Yy, -np.ones_like(X)], -1)
            r = r / np.linalg.norm(r, axis=-1, keepdims=True) @ M[:3, :3].T
            mu = r @ s.to
            g = A.ahead
            ph = (1 - g * g) / (4 * math.pi * (1 + g * g - 2 * g * mu) ** 1.5) * .9 + .1 / (4 * math.pi)
            pb = 3 / (16 * math.pi) * (1 + mu * mu)
        else:
            V = np.zeros((D, H, W), np.float32)
            ph = pb = np.zeros((H, W))
        I, T = pile(M, x, y, E, V, s.sig, s.blue, A.low or 0.0, A.ground, s.N, A.clumps, A.size / 6,
            np.array(A.drift, float) * t, ph, pb, np.array(sun, float), np.array(soft, float),
            np.array(A.room or [-1e9] * 3 + [1e9] * 3, float))
        s.top = float(np.percentile(I[-1] @ Y, 98))
        return through(im, d, sky, I, T, near, far, pw)


@njit(parallel=True, fastmath=True, cache=True)
def same_place(lf, zf, Mf, ff, lg, zg, Mg, fg, num, den, lo, hi, wt):
    """the soft light of picture g, fetched at the place that every pixel of picture f shows; counted only where
    distance and light agree"""
    h, w, _ = lf.shape
    H, W = zg.shape
    for j in prange(h):
        for i in range(w):
            z = zf[j, i]
            if z > 9e4:
                continue
            x = ((i + .5) / w - .5) / ff * z
            y = -((j + .5) / h - .5) * h / w / ff * z
            X = Mf[0, 0] * x + Mf[0, 1] * y - Mf[0, 2] * z + Mf[0, 3] - Mg[0, 3]
            Yy = Mf[1, 0] * x + Mf[1, 1] * y - Mf[1, 2] * z + Mf[1, 3] - Mg[1, 3]
            Zz = Mf[2, 0] * x + Mf[2, 1] * y - Mf[2, 2] * z + Mf[2, 3] - Mg[2, 3]
            a = Mg[0, 0] * X + Mg[1, 0] * Yy + Mg[2, 0] * Zz
            b = Mg[0, 1] * X + Mg[1, 1] * Yy + Mg[2, 1] * Zz
            c = -(Mg[0, 2] * X + Mg[1, 2] * Yy + Mg[2, 2] * Zz)
            if c <= .01:
                continue
            u = (a / c * fg + .5) * W - .5
            v = (-b / c * fg * W / H + .5) * H - .5
            if u < 0 or v < 0 or u > W - 1.01 or v > H - 1.01:
                continue
            p, q = int(u), int(v)
            fu, fv = u - p, v - q
            e = zg[q, p] * (1 - fu) * (1 - fv) + zg[q, p + 1] * fu * (1 - fv) + zg[q + 1,
                p] * (1 - fu) * fv + zg[q + 1, p + 1] * fu * fv
            if abs(e - c) > .02 * c + .01:
                continue
            m = 0.0
            r0 = r1 = r2 = 0.0
            for k in range(3):
                s = lg[q, p, k] * (1 - fu) * (1 - fv) + lg[q, p + 1, k] * fu * (1 - fv) + lg[q + 1, p,
                    k] * (1 - fu) * fv + lg[q + 1, p + 1, k] * fu * fv - lf[j, i, k]
                m = max(m, abs(s))
                if k == 0:
                    r0 = s
                elif k == 1:
                    r1 = s
                else:
                    r2 = s
            g = wt * min(max((hi - m) / (hi - lo), 0.0), 1.0)
            num[j, i, 0] += g * r0
            num[j, i, 1] += g * r1
            num[j, i, 2] += g * r2
            den[j, i] += g


class Calm:
    """keeps the soft part (coarser than about 4 pixels, a quarter of the size) of the last pictures"""
    def __init__(s, n, get, cams):
        s.n, s.get, s.cams, s.mem = n, get, cams, collections.OrderedDict()
    def low(s, f, im=None, z=None):
        if f not in s.mem:
            if im is None:
                im, z, _ = s.get(f) or (None, None, None)
            if im is None:
                s.mem[f] = None
            else:
                h, w = im.shape[:2]
                k = 4
                l = cv2.GaussianBlur(np.log2(np.maximum(im, 1e-4)), (0, 0), k)
                s.mem[f] = (cv2.resize(l, (w // k, h // k), interpolation=cv2.INTER_AREA).astype(np.float32),
                    cv2.resize(z, (w // k, h // k), interpolation=cv2.INTER_NEAREST).astype(np.float32))
            while len(s.mem) > 2 * s.n + 3:
                s.mem.popitem(last=False)
        return s.mem[f]
    def blink(s, f, lf, zf):
        """a spot of light that is there in ONE picture only (a noise filter lets a glint jump on and off): the
        pictures before and after agree with each other at this place, the one between them does not, so that one is
        wrong. Things that move are at another distance and stay"""
        D = []
        C = s.cams[f]
        for g in (f - 1, f + 1):
            q = s.low(g) if g in s.cams else None
            if not q:
                return np.zeros_like(lf)
            n, d = np.zeros_like(lf), np.zeros(lf.shape[:2], np.float32)
            G = s.cams[g]
            same_place(lf, zf, np.array(C['m']), C['f'], q[0], q[1], np.array(G['m']), G['f'], n, d, 50., 60., 1.0)
            D.append(np.where(d[..., None] > .5, n / np.maximum(d, 1e-6)[..., None], 0))
        m = (D[0] + D[1]) / 2
        size = np.abs(m).max(2)
        apart = np.abs(D[0] - D[1]).max(2)
        w = np.clip((size - .02) / .03, 0, 1) * np.clip((.6 * size - apart) / (.25 * size + 1e-6), 0, 1)
        return m * w[..., None].astype(np.float32)
    def __call__(s, f, im, z):
        lf, zf = s.low(f, im, z)
        sh = s.blink(f, lf, zf)
        lf = lf + sh
        num = np.zeros_like(lf)
        den = np.ones(lf.shape[:2], np.float32)
        C = s.cams[f]
        for g in range(f - s.n, f + s.n + 1):
            if g == f or g not in s.cams:
                continue
            q = s.low(g)
            if q:
                G = s.cams[g]
                same_place(lf, zf, np.array(C['m']), C['f'], q[0], q[1], np.array(G['m']), G['f'], num, den, .06, .14,
                    float(math.exp(-.5 * ((g - f) / (.65 * s.n)) ** 2)))
        d = cv2.GaussianBlur(num / den[..., None] + sh, (0, 0), 1.0)
        return im * np.exp2(cv2.resize(d, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_CUBIC))


def look(im, g, s, grain):
    """very fine grain, strongest in the middle tones; a sheet made once, laid on shifted and turned"""
    n = np.roll(grain[g.integers(len(grain))], tuple(g.integers(0, 4000, 2)), (0, 1))[::g.choice((-1, 1)),
        ::g.choice((-1, 1))]
    y = im.mean(2, keepdims=True)
    return im + n * (.0035 + .0095 * np.sqrt(np.clip(y, 0, 1)) * (1 - .6 * y))


def main():
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    P.add_argument('folder')
    P.add_argument('out', nargs='?')
    P.add_argument('--frames')
    P.add_argument('--still', nargs=2)
    P.add_argument('--side')
    P.add_argument('--sound')
    P.add_argument('--camera', action='store_true')
    P.add_argument('--calm', type=int, default=0)
    P.add_argument('--crf', type=int, default=14)
    P.add_argument('--threads', type=int, default=6)
    for k in ('sight', 'low', 'to'):
        P.add_argument('--' + k, type=float)
    for k, v in (('ground', 0.), ('clumps', 0.), ('size', 2.5), ('ahead', .7), ('ev', 0.), ('glow', 0.),
        ('greens', 1.)):
        P.add_argument('--' + k, type=float, default=v)
    for k in ('sun', 'soft'):
        P.add_argument('--' + k, type=L3)
    P.add_argument('--drift', type=L3, default=[.08, .03, .01])
    P.add_argument('--beam', type=float, default=0.0)
    P.add_argument('--room', type=L3)
    P.add_argument('--film')
    P.add_argument('--stock', default='',
        help='settings for --film as name=value,name=value: paper, wide, room, tint, colour, grain, halo, soft, '
             'edge, over')
    A = P.parse_args([' ' + q if q[:1] == '-' and q[1:2] in '0123456789.' and len(q) > 1 else q
            for q in sys.argv[1:]])
    set_num_threads(min(A.threads, get_num_threads()))
    cv2.setNumThreads(A.threads)
    d = A.folder
    K = json.load(open(os.path.join(d, 'camera.json')))
    cams = {int(k): v for k, v in K['frames'].items()}
    T = np.load(os.path.join(d, 'look.npy'))
    q = os.path.join(d, 'light.json')
    J = json.load(open(q)) if os.path.exists(q) else {}
    name = lambda f: os.path.join(d, 'f%04d.exr' % f)
    get = lambda f: read(name(f)) if os.path.exists(name(f)) else None
    have = sorted(int(n[1:5]) for n in os.listdir(d) if n.startswith('f') and n.endswith('.exr') and n[1:5].isdigit())
    a, _, b = (A.frames or '').partition('-')
    F = [f for f in have if (not a or int(a) <= f <= int(b or a))]
    F = [int(A.still[0])] if A.still else F
    if not F or F[0] not in have:
        sys.exit('no picture %s in %s; there: %s' % ('f%04d.exr' % F[0] if F else 'f0001.exr ...', d,
                ', '.join('%d' % f for f in have[:12]) + (' ...' if len(have) > 12 else '') if have
                else 'none: record.film has not finished one yet'))
    gone = sorted(set(range(F[0], F[-1] + 1)) - set(have))
    air = Air(A, d, J) if A.sight and not A.beam else None
    calm = Calm(A.calm, get, cams) if A.calm else None
    g = np.random.default_rng(12)
    pipe = None
    grain = []
    t0 = time.time()
    if gone and not A.still:
        print('MISSING pictures:', gone[:20], '(mend.py can make single ones out of their neighbours)')
    # mid: the light that comes out as middle grey
    ramp = 2.0 ** np.linspace(-13, 9, 400)
    mid = float(np.interp(.46, table(np.repeat(ramp[None, :, None], 3, 2).astype(np.float32), T, A.ev)[0] @ Y, ramp))
    if A.beam:
        A.sight = 3000.
        air = Air(A, d, J)
        q = sorted({F[0], F[len(F) // 2], F[-1]})
        top = 0
        for f in q:
            im, z, m = get(f)
            air(im, distance(z, m, cams[f], K['mist']), cams[f], f / K['fps'])
            top = max(top, air.top)
        sig = air.sig * A.beam * mid / max(top, 1e-9)
        A.sight = 3.912 / (sig + 1.16e-5)
        air = Air(A, d, J)
        print('--beam %g means --sight %.0f here' % (A.beam, A.sight))
    stock = None
    # cinema film instead of Blender's look; the scene's white balance and exposure are read out of its own table
    if A.film:
        import film as real
        kw = {k: (v if k == 'paper' else float(v)) for k, v in (q.split('=') for q in A.stock.split(',') if q)}
        stock = real.Film(A.film, white=real.white_of(T), ev=A.ev, **kw)
        print('FILM', stock.say())
    last = None
    for f in F:
        im, z, m = get(f)
        h, w = im.shape[:2]
        s = w / 3840
        C = cams[f]
        if A.side:
            cv2.imwrite(A.side, (np.clip(table(im, T, A.ev), 0, 1) * 65535 + .5).astype(np.uint16)[..., ::-1])
        if calm:
            im = calm(f, im, z)
        if A.greens < 1:
            im = greens.dull(im, A.greens)
        if air:
            im = air(im, distance(z, m, C, K['mist']), C, f / K['fps'])
        if A.glow:
            hot = np.maximum(im * 2 ** A.ev - 1, 0)
            hot = hot / (1 + hot * .1)
            im = im + (cv2.GaussianBlur(hot, (0, 0), 12 * s) * .5 + cv2.GaussianBlur(hot, (0, 0),
                    50 * s) * .35 + cv2.GaussianBlur(hot, (0, 0), 200 * s) * .15) * A.glow / 2 ** A.ev
        if A.camera:
            v = np.mgrid[0:h, 0:w].astype(np.float32)
            rr = ((v[1] - w / 2) ** 2 + (v[0] - h / 2) ** 2) / ((w / 2) ** 2 + (h / 2) ** 2)
            im = im * 2 ** (-.25 * rr ** 1.3)[..., None]
        o = table(im.astype(np.float32), T, A.ev) if not stock else stock(im.astype(np.float32), f)
        if A.camera and not stock:
            if not grain:
                for _ in range(8):
                    n = g.standard_normal((h, w, 1), np.float32) * .8 + g.standard_normal((h, w, 3), np.float32) * .35
                    grain.append(cv2.GaussianBlur(n, (0, 0), 1.0 * s) * 2.6 * s if s > .7 else n)
            o = look(o, g, s, grain)
        o = (np.clip(o, 0, 1) * 65535 + .5).astype(np.uint16)[..., ::-1]
        if A.still:
            cv2.imwrite(A.still[1], o)
            break
        if A.out.endswith('.mp4'):
            if pipe is None:
                pipe = subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr48le', '-s',
                        '%dx%d' % (w, h), '-r', '%.6f' % K['fps'], '-i', '-',
                        *(['-i', A.sound, '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '320k',
                                '-shortest'] if A.sound else []), '-vf',
                        'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,'
                        'format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv',
                        '-c:v', 'libx264', '-preset', 'medium', '-crf', str(A.crf), '-threads', '4', '-colorspace',
                        'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart',
                        A.out], stdin=subprocess.PIPE)
            # a picture that is missing: the one before stands still, the film keeps its length
            [pipe.stdin.write(last) for _ in range(f - lastf - 1)] if last else None
            last, lastf = o.tobytes(), f
            pipe.stdin.write(last)
        else:
            os.makedirs(A.out, exist_ok=True)
            q = os.path.join(A.out, '%04d.png' % f)
            cv2.imwrite(q[:-4] + '.part.png', o, [cv2.IMWRITE_PNG_COMPRESSION, 2])
            os.replace(q[:-4] + '.part.png', q)
    if pipe:
        pipe.stdin.close()
        assert pipe.wait() == 0
    print('%s: %d pictures, %.1f s each%s' % (A.still[1] if A.still else A.out, len(F), (time.time() - t0) / len(F),
            '; the air alone is at its brightest %.2f times as bright as middle grey%s' % (air.top / mid,
                ': MUCH, try --beam 0.6' if air.top > 3 * mid and A.sight < 5000 else ', nobody will see it'
                if air.top < .03 * mid else '') if air else ''))


if __name__ == '__main__':
    main()
