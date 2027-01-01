"""Exam of splats with known truth: the pictures against the definition, the learning against trying it out.

    python kit.py test test_splats               processor only, 1 to 2 minutes; must end with ALL RIGHT
    python kit.py run test_splats quick          40 s, without the learning of a small made-up place at the end
"""

# kit: runs=torch slow=100s

import sys, os, math, json, time, tempfile, shutil

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import splats as P, numpy as np, torch as T
T.set_num_threads(4)
import numba
numba.set_num_threads(min(4, numba.config.NUMBA_NUM_THREADS))
r = np.random.default_rng(3)
ok = []
say = lambda w, q, e='': (ok.append(bool(q)), print('TEST', 'ok ' if q else 'BAD', w, e, flush=True))


def scene(n, size=(.05, .25), k=8):
    q = r.normal(size=(n, 4))
    return dict(x=np.float32(r.uniform(-1, 1, (n, 3))), q=np.float32(q),
        s=np.float32(np.log(r.uniform(*size, (n, 3)))), o=np.float32(r.uniform(-1, 3, n)),
        c=np.float32(r.uniform(-1.2, 1.2, (n, 3))), h=np.float32(r.normal(size=(n, k, 3)) * .15))


def at(a, up=.3, far=4.):
    """a camera on a circle that looks at the middle, as in Blender: looks along -z, y up"""
    p = np.array([math.cos(a) * far, math.sin(a) * far, up * far])
    z = p / np.linalg.norm(p)
    x = np.cross([0, 0, 1.], z)
    x /= np.linalg.norm(x)
    M = np.eye(4)
    M[:3, :3] = np.stack([x, np.cross(z, x), z], 1)
    M[:3, 3] = p
    return M


tt = lambda S: {k: T.as_tensor(v) for k, v in S.items()}


def naive(S, M, f, W, H):
    """straight from the definition: every spot at every pixel, nearest first"""
    u, v, z, (ia, ib, ic), _, o, c = P.onto_picture(S, M, f, W / 2, H / 2)
    I, t = np.zeros((H, W, 3)), np.ones((H, W))
    y, x = np.mgrid[0:H, 0:W] + .5
    for i in np.argsort(z, kind='stable'):
        if z[i] <= .02:
            continue
        dx, dy = x - u[i], y - v[i]
        e = ia[i] * dx * dx + 2 * ib[i] * dx * dy + ic[i] * dy * dy
        a = np.where(e < 9, o[i] * np.exp(-.5 * e), 0)
        a = np.where(a < .002, 0, a)
        I += (a * t)[:, :, None] * np.maximum(c[i], 0)
        t *= 1 - a
    return I, 1 - t


S, M = scene(90), at(.7)
W, H, f = 72, 48, 80.
I, C = naive(S, M, f, W, H)
A, a, d = P.picture(S, M, f, W, H)
say('processor picture = the definition', np.abs(A - I).max() < 4e-3 and np.abs(a - C).max() < 4e-3,
    'worst %.5f' % np.abs(A - I).max())
S0 = dict(S, c=np.abs(S['c']) * .5, h=S['h'] * .2)
I, C = naive(S0, M, f, W, H)
B, b = P.look(tt(S0), T.as_tensor(np.float32(M)), f, W, H)
say('torch picture = the definition', np.abs(B.numpy() - I).max() < 4e-3 and np.abs(b.numpy() - C).max() < 4e-3,
    'worst %.5f' % np.abs(B.numpy() - I).max())
B2, _ = P.look(tt(S0), T.as_tensor(np.float32(M)), f, W, H, room=900, slow=True)
B3, _ = P.look(tt(S0), T.as_tensor(np.float32(M)), f, W, H, slow=True)
say('the way of the graphics card gives the same picture', float((B - B3).abs().max()) < 6e-3,
    'worst %.5f' % float((B - B3).abs().max()))
say('in many small portions the same, but for what is nearly hidden', float((B - B2).abs().max()) < 6e-3,
    'worst %.5f' % float((B - B2).abs().max()))

# where one spot lands: against the camera tool of real-footage
from camfile import Cam
J = dict(kind='placed', width=200, height=120, fps=24, first=0, n=2, focal_px=210., k1=0, k2=0, points=[],
    frames=[0, 1], matrix=[M.tolist(), at(.72).tolist()])
q = np.array([[.3, -.2, .25]])
uv, z = Cam(J).project(q, 0)
O = dict(x=np.float32(q), q=np.float32([[1, 0, 0, 0]]), s=np.float32(np.log([[.03] * 3])), o=np.float32([4]),
    c=np.float32([[1, 1, 1]]), h=np.zeros((1, 0, 3), np.float32))
A, a, d = P.picture(O, M, 210., 200, 120)
y, x = np.mgrid[0:120, 0:200] + .5
m = (a * x).sum() / a.sum(), (a * y).sum() / a.sum()
say('a spot lies where camfile.py projects it, at the right distance',
    abs(m[0] - uv[0, 0]) < .03 and abs(m[1] - uv[0, 1]) < .03 and abs(d.max() - z[0]) < 1e-3,
    '%.2f %.2f / %.2f %.2f' % (*m, *uv[0]))
big = P.picture(S, M, f * 4, W * 4, H * 4)[0].reshape(H, 4, W, 4, 3).mean((1, 3))
A = P.picture(S, M, f, W, H)[0]
say('four times as large and made small again: nearly the same', np.abs(big - A).mean() < .012,
    'on average %.4f' % np.abs(big - A).mean())

# the gradients, against trying it out
Q = tt(scene(14, (.15, .4), 3))
G = T.as_tensor(np.float32(r.uniform(0, 1, (30, 40, 3))))
m = T.as_tensor(np.float32(at(1.9)))
cost = lambda V: ((P.look(V, m, 45., 40, 30, back=T.tensor([.2, .5, .7]))[0] - G).double() ** 2).mean()
V = {k: v.clone().requires_grad_() for k, v in Q.items()}
cost(V).backward()
same = {}
V2 = {k: v.clone().requires_grad_() for k, v in Q.items()}
((P.look(V2, m, 45., 40, 30, back=T.tensor([.2, .5, .7]), slow=True)[0] - G).double() ** 2).mean().backward()
say('both ways learn the same', all(float((V2[k].grad - V[k].grad).norm() / V[k].grad.norm()) < .02 for k in Q),
    ' '.join('%s %.4f' % (k, float((V2[k].grad - V[k].grad).norm() / V[k].grad.norm())) for k in Q))
# all directions of a property together: single ones stumble over the edge at which a spot ends (3 half widths)
for k in Q:
    g, n = V[k].grad.reshape(-1).double(), []
    e = {'x': 3e-3, 'q': 1e-2, 's': 1e-2, 'o': 3e-2, 'c': 3e-2, 'h': 3e-2}[k]
    for j in range(0, len(g), max(1, len(g) // 60)):
        up, dn = {q: v.clone() for q, v in Q.items()}, {q: v.clone() for q, v in Q.items()}
        up[k].reshape(-1)[j] += e
        dn[k].reshape(-1)[j] -= e
        n.append(float((cost(up) - cost(dn)) / (2 * e)))
    n = T.tensor(n, dtype=T.double)
    g = g[::max(1, len(g) // 60)][:len(n)]
    same[k] = (float((n @ g) / (n.norm() * g.norm())), float(g.norm() / n.norm()))
say('the learning goes the right way for every property', all(c > .98 and .9 < l < 1.1 for c, l in same.values()),
    ' '.join('%s %.4f x%.2f' % (k, *v) for k, v in same.items()))

# files, moving
d = tempfile.mkdtemp(dir=moviekit.temp())
P.save(d + '/a.ply', S)
L = P.load(d + '/a.ply')
say('written and read again',
    all(np.abs(L[k] - (S[k] / np.linalg.norm(S['q'], axis=1, keepdims=True) if k == 'q' else S[k])).max() < 1e-6
        for k in P.KEYS))
u, _, v = np.linalg.svd(r.normal(size=(3, 3)))
R = u @ np.diag([1, 1, np.linalg.det(u @ v)]) @ v
t = np.array([3., -1, 2])
N = np.eye(4)
N[:3, :3] = R @ M[:3, :3]
N[:3, 3] = 2.5 * R @ M[:3, 3] + t
A, B = P.picture(S, M, f, W, H)[0], P.picture(P.move(S, 2.5, R, t), N, f, W, H)[0]
say('place and camera turned, moved and enlarged together: the same picture', np.abs(A - B).max() < 4e-3,
    'worst %.5f' % np.abs(A - B).max())
P.cut(d + '/a.ply', d + '/b.ply', [-1, -1, -1, 0, 1, 1])
say('cut: only the half that was asked for',
    P.load(d + '/b.ply')['x'][:, 0].max() < 0 and len(P.load(d + '/b.ply')['x']) == (S['x'][:, 0] < 0).sum())
json.dump(J, open(d + '/c.json', 'w'))
P.shoot(d + '/a.ply', d + '/c.json', d + '/o', blur=3)
P.shoot(d + '/a.ply', d + '/c.json', d + '/e', width=100, exr=True)
import cv2, OpenEXR
im = cv2.imread(d + '/o/0000.png')[:, :, ::-1] / 255.
X = OpenEXR.File(d + '/e/0001.exr').channels()
say('film pictures: size, light in the EXR, distance',
    im.shape == (120, 200, 3) and X['RGBA'].pixels.shape == (60, 100,
        4) and 2 < np.median(X['Z'].pixels[X['Z'].pixels < 1e9]) < 6)
big = scene(60000, (.01, .03))
t0 = time.time()
P.picture(big, M, 2400., 3840, 2160)
t1 = time.time()
P.picture(big, M, 2400., 3840, 2160)
print('     4K picture of 60,000 spots on 4 threads: %.1f s' % (time.time() - t1))

if 'quick' not in sys.argv:
    # a small made-up place, filmed from 30 places: learned from a cloud of wrong points, examined from places it
    # never saw
    Z = scene(130, (.05, .14), 3)
    Z['o'] += 2
    Z['c'] = np.abs(Z['c']) * .8 - .3
    W, H, f = 72, 48, 78.
    cams = [at(2 * math.pi * i / 30, .15 + .35 * (i % 3) / 2) for i in range(30)]
    ph = [dict(M=T.as_tensor(np.float32(m)), f=f,
            im=T.as_tensor((np.clip(P.picture(Z, m, f, W, H)[0], 0, 1) * 255 + .5).astype(np.uint8))) for m in cams]
    E = P.Learner(r.uniform(-1.1, 1.1, (220, 3)), r.uniform(0, 1, (220, 3)),
        [p for i, p in enumerate(ph) if i % 6 != 3], most=420, steps=800, dev='cpu', waves_=3, back=[0., 0., 0.])
    t0 = time.time()
    def test():
        V = E.eff(E.P)
        return np.mean([P.mark(P.look(V, p['M'], f, W, H, back=T.zeros(3))[0].detach().clamp(0, 1),
                    p['im'].float() / 255)[0] for i, p in enumerate(ph) if i % 6 == 3])
    a = test()
    while E.n < E.steps and time.time() - t0 < 75:
        E.step()
    b = test()
    S = E.result()
    c = np.mean([P.mark(T.as_tensor(np.clip(P.picture(S, cams[i], f, W, H)[0], 0, 1)),
                ph[i]['im'].float() / 255)[0] for i in range(3, 30, 6)])
    say('learned: a place out of photos', b > 21 and b > a + 5.5,
        'views it never saw: %.1f dB before, %.1f dB after %d steps in %.0f s' % (a, b, E.n, time.time() - t0))
    say('the finished file looks the same on the processor', abs(b - c) < .7, '%.1f dB' % c)
shutil.rmtree(d)
print('ALL RIGHT' if all(ok) else 'WRONG')
