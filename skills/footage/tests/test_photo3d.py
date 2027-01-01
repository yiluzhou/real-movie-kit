"""The parts of the photo tools that need no trained file and no card: floor finder, sizes, cutting and painting.

    python kit.py test test_photo3d              40 s, processor only; must end with ALL RIGHT

A drawn room with known distances. The net itself was measured once against four scenes with known depth: see
references/one-photo.md.
"""

# kit: runs=python

import sys, os, json, math, time, numpy as np, cv2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import photo3d as p, photo_layers
bad = 0
T = moviekit.temp("moge_test")
os.makedirs(T, exist_ok=True)


def check(n, ok, v=''):
    global bad
    bad += not ok
    print('%-70s %s %s' % (n, 'ok' if ok else 'WRONG', v), flush=True)


def scene(W, H, lens, high, down, roll=0.0):
    """a drawn room with known distances: floor at 0, wall 4 m away, a table of .75 m, a box on it"""
    f = lens / 36 * W
    a, r = math.radians(down), math.radians(roll)
    y, x = np.mgrid[0:H, 0:W]
    D = np.stack([(x + .5 - W / 2) / f, (H / 2 - y - .5) / f, -np.ones_like(x, float)], -1)
    R = np.array([[1, 0, 0], [0, math.sin(a), math.cos(a)], [0, math.cos(a), -math.sin(a)]]) @ np.diag([1, 1, -1.])
    R = np.array([[1., 0, 0], [0, math.sin(a), math.cos(a)], [0, math.cos(a), -math.sin(a)]])
    R = np.stack([[1, 0, 0], [0, math.sin(a), math.cos(a)], [0, -math.cos(a), math.sin(a)]], 1).astype(float)
    Z = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
    R = R @ Z
    V = D @ R.T
    t = np.full((H, W), np.inf)
    im = np.zeros((H, W, 3))
    C = np.array([0, 0, high])
    g = np.random.default_rng(0)
    tex = cv2.GaussianBlur(g.normal(0, 1, (H, W, 3)), (0, 0), 1.2)
    tex /= tex.std()
    def plane(n, d, col, box=None):
        nonlocal t
        q = V @ n
        s = np.where(np.abs(q) > 1e-6, (d - C @ n) / np.where(np.abs(q) > 1e-6, q, 1), np.inf)
        s = np.where(s > .05, s, np.inf)
        P = C + V * np.where(np.isfinite(s), s, 0)[..., None]
        ok = np.isfinite(s) & (s < t)
        if box:
            ok &= np.all([(P[..., i] >= lo - 1e-6) & (P[..., i] <= hi + 1e-6) for i, (lo, hi) in enumerate(box)],
                axis=0)
        t = np.where(ok, s, t)
        im[ok] = np.array(col) + 9 * tex[ok]
    e = np.eye(3)
    plane(e[2], 0, (70, 90, 120))
    plane(e[1], 4, (200, 205, 200))
    plane(e[2], .75, (40, 70, 140), [(-.6, .8), (2, 3), (0, 9)])
    plane(e[1], 2, (30, 55, 110), [(-.6, .8), (0, 9), (.70, .75)])
    plane(e[1], 2.3, (60, 160, 60), [(-.1, .25), (0, 9), (.75, 1.05)])
    plane(e[2], 1.05, (80, 190, 80), [(-.1, .25), (2.3, 2.6), (0, 9)])
    return np.clip(im, 0, 255).astype(np.uint8), t.astype(np.float32)


for n, (l, h, d, r) in dict(plain=(28, 1.5, 9, 0), high=(24, 2.6, 28, 0), crooked=(35, 1.4, 6, 4)).items():
    im, z = scene(960, 540, l, h, d, r)
    u, F, s = p.level(z, l)
    M = p.matrix(u, F[0][0])
    dn, ro = math.degrees(math.asin(M[2, 2])), math.degrees(math.asin(M[2, 0]))
    check('floor finder, room "%s"' % n,
        abs(F[0][0] - h) < .03 and abs(dn - d) < .5 and abs(abs(ro) - r) < .5
        and any(abs(h - f[0] - .75) < .03 for f in F),
        ('height %.2f (%.2f)' % (F[0][0], h), 'down %.1f (%.1f)' % (dn, d), 'roll %.1f (%.1f)' % (ro, r), 'flats',
            [round(h - f[0], 2) for f in F]))
im, z = scene(1920, 1080, 28, 1.5, 9)
f = 28 / 36 * 1920
a = [900, 300, 900 + int(f * .5 / z[300, 900]), 300]
k = p.size(z * .8, 28, im.shape, ['%d,%d,%d,%d,%.4f' % (*a, .5)])
check('a known length sets the size right', abs(k - 1.25) < .02, round(k, 3))
q = cv2.GaussianBlur(1 / z, (0, 0), 3.0)
L = T + '/room'
os.makedirs(L, exist_ok=True)
cv2.imwrite(L + '/photo.png', im)
np.save(L + '/depth.npy', (1 / q).astype(np.float32))
u, F, s = p.level(z, 28)
json.dump(dict(lens=28, matrix=p.matrix(u, F[0][0]).tolist(), far=5, sky=0, W=1920, H=1080),
    open(L + '/camera.json', 'w'))
t0 = time.time()
J = photo_layers.make(L, .10)
n = np.load(L + '/near.npy')
b = np.load(L + '/behind.npy')
wide = np.abs(n / z - 1) > .05
check('soft depth is sharp again at the edges', wide.mean() < .004,
    '%.2f %% of the picture on the wrong side' % (100 * wide.mean()))
# high on the box: lower down the table goes on behind it, not the wall
e = (z < 2.62) & (z > 2.0) & (im[..., 1] > im[..., 0] + 40) & (im[..., 1] > im[..., 2] + 40)
ys, xs = np.nonzero(e)
y = int(np.percentile(ys, 12))
x = xs[ys == y].min()
near, beh = n[y, x + 6], b[y, x + 6]
check('behind the box the wall goes on', np.isfinite(beh) and beh > 3.0,
    (round(float(near), 2), round(float(beh), 2)))
c = cv2.imread(L + '/behind.png')[y, x + 6].astype(int)
check('and it has the colour of the wall', np.abs(c - [200, 205, 200]).max() < 40, c.tolist())
want = f * .10 * (1 / 2.3 - 1 / 4)
check('says how wide the uncovered strips get', .6 * want < J['strip'] < 2.2 * want, (J['strip'], round(want, 1)))
print('ALL RIGHT' if not bad else '%d WRONG' % bad)
sys.exit(bad)
