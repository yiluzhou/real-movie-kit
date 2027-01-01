"""Dust that glitters in a sunbeam, for shots that were kept as pure light by record.py (skill look).

develop.py draws the air of a beam as a smooth slab; the single grains are here. Every grain is a point in the ROOM with
a size of 15 to 90 thousandths of a millimetre (their number falls with the third power of the size). Its place follows
from the time alone, so any picture can be made in any order. It shines only where the sun reaches it and only in front
of things. How bright it gets is worked out, not chosen: sunlight in lux x its cross-section x how much of it goes this
way x the distance x this lens. That is why it is bright towards the window, nearly gone with the sun behind us, and
never visible before a white wall.

    python kit.py run motes FOLDER --still 100 OUT.png --room x0,y0,z0,x1,y1,z1 [--dust 20] [--side PLAIN.png] [--camera]
    python kit.py run motes FOLDER --alive 100 OUT.mp4 --room ... [--seconds 5]     one finished picture in which only the
                                     dust moves (1080p: 2 s a picture): show this beside the plain one before using dust
    python kit.py run motes --test                                                   20 s, ends with ALL RIGHT

    --dust 20     coarse dust in the air, micrograms in a cubic metre: 5 a clean room, 20 lived in, 60 somebody has just
                  shaken a blanket (an estimate, not measured)
    --room        the inner corners of the room in metres, as for develop.py; no dust outside
    --stop 8 --focus 2.5    the lens (only grains nearer than about a metre become small discs)
    --rise .02    how fast the warm air over the patch of sun carries the dust up, metres a second
    --air .7      how lively the air is (1: 5 cm a second)          --seed 7

Where it pays: a DARK room with a beam, camera towards the window. Measured: workshop at EV 8.2 with --dust 60: 1,647
points changed by more than 8 of 255. A bright room by day at EV 12.5, same dust: 2 points. A real camera would not see
it there either.

The idea of motes that light up while they cross a beam comes from "god-rays" in pixelfx (MIT); there 160 painted points
in a flat picture, here own code in space with real light.
"""

# kit: runs=python card=no test=self:--test from=pixelfx

import sys, os, math, json, argparse, subprocess, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# nothing of ours on drive C
import numpy as np
from numba import njit
# mean weight of a grain in millionths of a gram
FF = moviekit.tool("ffmpeg")
SMALL, LARGE = 15e-6, 90e-6
HEAVY = np.pi / 6 * 1000 * (LARGE - SMALL) / (.5 * (SMALL ** -2 - LARGE ** -2)) * 1e9


# which share of the light goes into one steradian; mu = 1: straight on. Adds up to 1 over all directions
def phase(mu, g=.75):
    return .55 * (1 - g * g) / (4 * math.pi * (1 + g * g - 2 * g * mu) ** 1.5) + .45 / (4 * math.pi)


@njit(cache=True)
def splat(out, z, X, Y, D, R, C):
    """X, Y, D (n, k): k places of each grain while the shutter is open, in pixels, and its distance along the view; R its radius in pixels; C its light, which is spread over all the pixels it covers"""
    h, w = z.shape
    n, k = X.shape
    for i in range(n):
        r = max(R[i], .55)
        m = int(math.ceil(r + 1.2)) if r > 1.2 else 2
        for q in range(k):
            x, y = X[i, q], Y[i, q]
            a, b = int(math.floor(x)), int(math.floor(y))
            s = 0.0
            for pas in (0, 1):
                if pas and s <= 0:
                    break
                for v in range(b - m, b + m + 1):
                    for u in range(a - m, a + m + 1):
                        dx, dy = u + .5 - x, v + .5 - y
                        e = math.sqrt(dx * dx + dy * dy)
                        g = min(max(r + .5 - e, 0.0), 1.0) if r > 1.2 else math.exp(-e * e / (2 * r * r))
                        if g <= .004:
                            continue
                        if pas == 0:
                            s += g
                        elif 0 <= u < w and 0 <= v < h and D[i, q] < z[v, u] - .004:
                            for c in range(3):
                                out[v, u, c] += C[i, c] * g / s / k


class Motes:
    def __init__(s, folder, room, dust=20., sunlight=None, stop=8., focus=2.5, shutter=.5, rise=.02, seed=7,
        sensor=.036, air=.7):
        q = np.load(os.path.join(folder, 'sun.npz'))
        s.z, s.S, s.width, s.to = q['z'], np.linalg.inv(q['m']), float(q['width']), np.asarray(q['to_sun'], float)
        s.sun = np.asarray(sunlight or json.load(open(os.path.join(folder, 'light.json')))['sunlight'], float)
        s.lo, s.hi = np.array(room[:3], float), np.array(room[3:], float)
        s.size = s.hi - s.lo
        s.stop, s.focus, s.shutter, s.sensor, s.air = stop, focus, shutter, sensor, air
        g = np.random.default_rng(seed)
        n = s.n = int(np.prod(s.size) * dust / HEAVY)
        s.p = s.lo + g.random((n, 3)) * s.size
        # it falls as such a light grain falls, but lint sails
        s.d = (SMALL ** -2 - g.random(n) * (SMALL ** -2 - LARGE ** -2)) ** -.5
        s.fall = np.minimum(.0272 * (s.d / 30e-6) ** 2 * .35, .05)
        s.rise = rise
        s.own = g.random((n, 3, 2)) * 2 * np.pi
        s.rate = 2 * np.pi / g.uniform(2, 6, (n, 3))
        s.tw = np.c_[2 * np.pi / g.uniform(.6, 4, n), g.random(n) * 2 * np.pi]
        # the air: seven slow eddies, neighbours go together
        k = g.standard_normal((7, 3))
        k /= np.linalg.norm(k, axis=1)[:, None]
        a = np.cross(k, g.standard_normal((7, 3)))
        a /= np.linalg.norm(a, axis=1)[:, None]
        s.wave = [(k[i] * 2 * np.pi / g.uniform(.8, 2.5), a[i] * g.uniform(.03, .08) * air,
                2 * np.pi / g.uniform(8, 25), g.random() * 2 * np.pi) for i in range(7)]

    def where(s, t):
        """place of every grain at second t, and how much of it is there (it fades within 15 cm of a wall, so nothing pops when it comes in again on the other side)"""
        p = s.p + .012 * s.air * np.sin(s.rate * t + s.own[..., 0]) + np.c_[np.full(s.n, .008 * t), np.zeros(s.n),
            (s.rise - s.fall) * t]
        for k, a, w, f in s.wave:
            p = p + a * np.sin(s.p @ k + w * t + f)[:, None]
        q = np.mod(p - s.lo, s.size)
        return s.lo + q, np.clip(np.minimum(q, s.size - q).min(1) / .15, 0, 1)

    def lit(s, p):
        """share of the sun that reaches these places, 0 to 1, with a soft edge"""
        q = np.c_[p, np.ones(len(p))] @ s.S.T
        n = s.z.shape[0]
        u, v, t = (q[:, 0] / s.width + .5) * n, (.5 - q[:, 1] / s.width) * n, -q[:, 2]
        o = np.zeros(len(p))
        for a, b in ((-1.6, -.6), (.6, -1.6), (1.6, .6), (-.6, 1.6)):
            i, j = np.floor(u + a).astype(int), np.floor(v + b).astype(int)
            inside = (i >= 0) & (j >= 0) & (i < n) & (j < n)
            o += np.where(inside, t < s.z[np.clip(j, 0, n - 1), np.clip(i, 0, n - 1)] + .01, True) / 4
        return o

    def seen(s, C, w, h, t, fps):
        """everything splat() needs, for the grains that shine into this picture"""
        M = np.array(C['m'], float)
        f = C['f']
        K = np.linalg.inv(M)
        e = M[:3, 3]
        p, there = s.where(t)
        q = np.c_[p, np.ones(s.n)] @ K.T
        D = -q[:, 2]
        ok = (D > .12) & (there > 0)
        x = np.where(ok, (q[:, 0] / np.maximum(D, .01) * f - C.get('sx', 0) + .5) * w, -99)
        y = np.where(ok, h / 2 - (q[:, 1] / np.maximum(D, .01) * f - C.get('sy', 0)) * w, -99)
        i = np.flatnonzero(ok & (x > -30) & (x < w + 30) & (y > -30) & (y < h + 30))
        i = i[(L := s.lit(p[i])) > 0]
        L = L[L > 0]
        if not len(i):
            return None
        # a turning flake flashes; 1 on average
        r = p[i] - e
        dist = np.linalg.norm(r, axis=1)
        mu = r @ s.to / dist
        cos = D[i] / dist
        glint = .55 + 3 * np.maximum(np.sin(s.tw[i, 0] * t + s.tw[i, 1]), 0) ** 6
        flux = np.pi / 4 * s.d[i] ** 2 * phase(mu) * L * there[i] * glint / dist ** 2 * (f * w) ** 2 / cos ** 3
        fl = f * s.sensor
        blur = fl / s.stop * np.abs(D[i] - s.focus) / D[i] * fl / (s.focus - fl) / s.sensor * w / 2
        m = max(1,
            min(16,
                int(
                    np.ceil(
                        np.percentile(
                        np.hypot(*(np.array(s._xy(i, K, f, C, w, h, t + s.shutter / fps)[:2]) - [x[i], y[i]])),
                        98) / .7)) + 1))
        P = [s._xy(i, K, f, C, w, h, t + s.shutter / fps * (j + .5) / m) for j in range(m)]
        return np.stack([a[0] for a in P], 1), np.stack([a[1] for a in P], 1), np.stack([a[2] for a in P],
            1), blur, flux[:, None] * s.sun, i

    def _xy(s, i, K, f, C, w, h, t):
        p, _ = s.where(t)
        q = np.c_[p[i], np.ones(len(i))] @ K.T
        D = np.maximum(-q[:, 2], .05)
        return (q[:, 0] / D * f - C.get('sx', 0) + .5) * w, h / 2 - (q[:, 1] / D * f - C.get('sy', 0)) * w, D

    def __call__(s, im, z, C, t, fps=24.):
        """im: light of the picture (h, w, 3), 1 = 1000 cd/m2; z: distance along the view; C: entry of camera.json. Gives back the light with the dust in it"""
        h, w = im.shape[:2]
        out = np.zeros((h, w, 3), np.float64)
        a = s.seen(C, w, h, t, fps)
        if a:
            splat(out, z.astype(np.float64), a[0], a[1], a[2], a[3], a[4])
        s.last = out
        return (im + out).astype(np.float32)


def test():
    import tempfile, shutil
    # the sun stands at +x and sees the room from there
    bad = []
    say = lambda ok, t: (print('  ok   ' if ok else '  WRONG', t), ok or bad.append(t))
    d = tempfile.mkdtemp(dir=moviekit.temp())
    m = np.eye(4)
    m[:3, :3] = [[0, 0, 1], [0, 1, 0], [-1, 0, 0]]
    m[0, 3] = 50
    # half of the sun's picture is blocked 10 m before the room
    n = 512
    Z = np.full((n, n), 100.)
    Z[:, :] = 100
    v = (np.arange(n) + .5) / n * 12 - 6
    Z[np.ix_(np.ones(n, bool), v > 0)] = 100
    Z[:, :] = np.where((-v)[:, None] > 0, 100., 40.)
    np.savez(d + '/sun.npz', z=Z, m=m, width=12., to_sun=np.array([1., 0, 0]))
    room = [-2, -2, 0, 2, 2, 2.6]
    S = Motes(d, room, dust=20, sunlight=[100, 90, 80])
    S.focus = 2
    say(abs(HEAVY * S.n / np.prod(S.size) - 20) < .5,
        '%d grains in %.0f m3 weigh %.1f millionths of a gram a cubic metre' % (S.n, np.prod(S.size),
            HEAVY * S.n / np.prod(S.size)))
    a = np.random.default_rng(1).normal(size=(200000, 3))
    a /= np.linalg.norm(a, axis=1)[:, None]
    say(abs(4 * math.pi * phase(a[:, 0]).mean() - 1) < .02,
        'all directions together get %.3f of the light' % (4 * math.pi * phase(a[:, 0]).mean()))
    p, w = S.where(3.)
    q, _ = S.where(3. + 1 / 24)
    v_ = np.linalg.norm(q - p, axis=1)[w > 0] * 24
    v_ = v_[v_ < 5]
    say(.015 < np.median(v_) < .08 and np.percentile(v_, 99) < .3,
        'speed of the dust: middle %.3f, fastest %.2f metres a second' % (np.median(v_), np.percentile(v_, 99)))
    l = S.lit(p)
    y = (np.c_[p, np.ones(len(p))] @ S.S.T)[:, 1]
    say((l[y > .06] == 1).all() and (l[y < -.06] == 0).all() and 0 < l[abs(y) < .02].mean() < 1,
        'light only where the sun gets through, soft edge between')
    C = dict(m=[[1, 0, 0, 0], [0, 0, -1, -1.9], [0, 1, 0, 1.3], [0, 0, 0, 1]], f=.8)
    zf = np.full((540, 960), 50.)
    a = S(np.zeros((540, 960, 3), np.float32), zf, C, 3.)
    A = S.last.copy()
    b = S(np.zeros((540, 960, 3), np.float32), zf, C, 9.)
    a2 = S(np.zeros((540, 960, 3), np.float32), zf, C, 3.)
    say(np.array_equal(a, a2) and not np.array_equal(a, b), 'the same second gives the same picture, in any order')
    one = S.seen(C, 960, 540, 3., 24.)
    inn = ((one[0] > 25) & (one[0] < 935) & (one[1] > 25) & (one[1] < 515)).all(1)
    full = one[4][((one[0] > -20) & (one[0] < 980) & (one[1] > -20) & (one[1] < 560)).all(1)].sum()
    say(one[4][inn].sum() * .98 < A.sum() < full * 1.02,
        'all light that was worked out arrives in the picture (%.1f, between %.1f and %.1f)' % (A.sum(),
            one[4][inn].sum(), full))
    S(np.zeros((1080, 1920, 3), np.float32), np.full((1080, 1920), 50.), C, 3.)
    r = S.last.sum() / A.sum() / 4
    say(.93 < r < 1.07, 'twice as large a picture: the same light on four times the pixels (%.3f)' % r)
    S(np.zeros((540, 960, 3), np.float32), np.full((540, 960), .1), C, 3.)
    say(S.last.max() == 0, 'nothing shines through a wall before it')
    e = S.focus
    k = one[5][0]
    D = one[2][0].mean()
    r = np.array(S.where(3.)[0][k]) - np.array(C['m'])[:3, 3]
    I = 100 * math.pi / 4 * S.d[k] ** 2 * phase((r @ S.to) / np.linalg.norm(r))
    print(
        '  one grain of %.0f thousandths of a millimetre, %.1f m away, gives %.4f of a pixel 1/%.0f rad wide in units of 1000 cd/m2' % (
            S.d[k] * 1e6, D, I / (r @ r) * (.8 * 960) ** 2, .8 * 960))
    t0 = time.time()
    [S(np.zeros((2160, 3840, 3), np.float32), np.full((2160, 3840), 50.), C, k / 24) for k in range(3)]
    say(True, '4K: %.2f s a picture' % ((time.time() - t0) / 3))
    shutil.rmtree(d, ignore_errors=True)
    print('ALL RIGHT' if not bad else 'WRONG: %s' % bad)
    return not bad


def main():
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    P.add_argument('folder', nargs='?')
    P.add_argument('--still', nargs=2)
    P.add_argument('--alive', nargs=2)
    P.add_argument('--side')
    P.add_argument('--room', type=lambda s: [float(q) for q in s.split(',')])
    P.add_argument('--camera', action='store_true')
    P.add_argument('--test', action='store_true')
    P.add_argument('--seconds', type=float, default=5.)
    P.add_argument('--at', type=float, help='second at which the dust is looked at')
    for k, v in (('dust', 20.), ('stop', 8.), ('focus', 2.5), ('rise', .02), ('air', .7), ('ev', 0.), ('seed', 7),
        ('crf', 14)):
        P.add_argument('--' + k, type=type(v), default=v)
    A = P.parse_args([' ' + q if q[:1] == '-' and q[1:2] in '0123456789.' and len(q) > 1 else q
            for q in sys.argv[1:]])
    if A.test:
        sys.exit(0 if test() else 1)
    import cv2, develop as D
    cv2.setNumThreads(4)
    D.set_num_threads(4)
    f, out = (A.still or A.alive)
    f = int(f)
    K = json.load(open(os.path.join(A.folder, 'camera.json')))
    C = K['frames'][str(f)]
    im, z, m = D.read(os.path.join(A.folder, 'f%04d.exr' % f))
    h, w = im.shape[:2]
    T = np.load(os.path.join(A.folder, 'look.npy'))
    s = w / 3840
    g = np.random.default_rng(12)
    grain = []
    S = Motes(A.folder, A.room, dust=A.dust, stop=A.stop, focus=A.focus, rise=A.rise, air=A.air, seed=A.seed)
    t0 = time.time()
    if A.camera:
        v = np.mgrid[0:h, 0:w].astype(np.float32)
        rr = ((v[1] - w / 2) ** 2 + (v[0] - h / 2) ** 2) / ((w / 2) ** 2 + (h / 2) ** 2)
        corner = (2 ** (-.25 * rr ** 1.3))[..., None]
        for _ in range(8):
            n = g.standard_normal((h, w, 1), np.float32) * .8 + g.standard_normal((h, w, 3), np.float32) * .35
            grain.append(cv2.GaussianBlur(n, (0, 0), 1.0 * s) * 2.6 * s if s > .7 else n)
    show = lambda a: (
        np.clip((lambda o: D.look(o, g, s,
                    grain) if A.camera else o)(D.table((a * corner if A.camera else a).astype(np.float32), T, A.ev)),
            0, 1) * 65535 + .5).astype(np.uint16)[..., ::-1]
    if A.side:
        cv2.imwrite(A.side, show(im))
    if A.still:
        cv2.imwrite(out, show(S(im, z, C, A.at if A.at is not None else f / K['fps'], K['fps'])))
        y = S.last @ [.2126, .7152, .0722]
        print(
            '%s: %d grains in the room, %d shine into this picture, brightest %.2f (1 = 1000 cd/m2); pixels changed by more than 1 of 255: %d' % (
                out, S.n, len(S.seen(C, w, h, f / K['fps'], K['fps'])[5]), y.max(),
                (np.abs(show(im + S.last).astype(int) - show(im)).max(2) > 257).sum() if not A.camera else -1))
        return
    pipe = subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr48le', '-s', '%dx%d' % (w, h),
            '-r', '%g' % K['fps'], '-i', '-', '-vf',
            'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv',
            '-c:v', 'libx264', '-preset', 'medium', '-crf', str(A.crf), '-threads', '4', '-movflags', '+faststart',
            out], stdin=subprocess.PIPE)
    n = int(A.seconds * K['fps'])
    for k in range(n):
        pipe.stdin.write(show(S(im, z, C, k / K['fps'], K['fps'])).tobytes())
    pipe.stdin.close()
    assert pipe.wait() == 0
    print('%s: %d pictures, %.2f s each' % (out, n, (time.time() - t0) / n))


if __name__ == '__main__':
    main()
