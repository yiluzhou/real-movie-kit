"""Does photons.py follow the laws of optics? Empty ball, focus of a glass ball, lost light, slanting sun, colours.

    python kit.py test test_photons --card      15 s on the graphics card; must end with ALL RIGHT
"""

# kit: runs=optics card=yes

import sys, os, json, math, numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

HERE = os.path.dirname(os.path.abspath(__file__))
import photons
T = moviekit.temp("caustics_test")
os.makedirs(T, exist_ok=True)
bad = 0


def check(n, ok, v=''):
    global bad
    bad += not ok
    print('%-72s %s %s' % (n, 'ok' if ok else 'WRONG', v), flush=True)


def ball(f, R, at=(0, 0, 0), n=160):
    a, b = np.meshgrid(np.linspace(0, math.pi, n), np.linspace(0, 2 * math.pi, 2 * n, endpoint=False), indexing='ij')
    N = np.stack([np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a)], -1).reshape(-1, 3)
    m = 2 * n
    F = []
    for i in range(n - 1):
        j = np.arange(m)
        k = (j + 1) % m
        F += [np.stack([i * m + j, (i + 1) * m + j, (i + 1) * m + k], 1),
            np.stack([i * m + j, (i + 1) * m + k, i * m + k], 1)]
    F = np.concatenate(F).astype('<i4')
    V = N * R + np.array(at)
    h = 'ply\nformat binary_little_endian 1.0\nelement vertex %d\n%selement face %d\nproperty list uchar int vertex_indices\nend_header\n' % (
        len(V), ''.join('property float %s\n' % c for c in ('x', 'y', 'z', 'nx', 'ny', 'nz')), len(F))
    q = np.empty(len(F), dtype=[('n', 'u1'), ('v', '<i4', 3)])
    q['n'] = 3
    q['v'] = F
    open(f, 'wb').write(h.encode() + np.hstack([V, N]).astype('<f4').tobytes() + q.tobytes())


ball(T + '/ball.ply', .02)
J = lambda ior, z, box=.05, cell=.0005, sun=(0, 0,
    1), rays=60: dict(parts=[dict(file=T + '/ball.ply', inside=ior, outside=1.0)], sun=sun, size=.545,
    box=[-box, -box, box, box], z=z, cell=cell, rays=rays, out=T + '/o.npy')
M = photons.run(J(1.0, -.03))
check('a ball of air changes nothing: light 1 everywhere', abs(M.mean() - 1) < .003 and M.std() < .12,
    (round(float(M.mean()), 4), round(float(M.std()), 3)))
P = {z: float(photons.run(J(1.5, -z / 1000, .03, .00025))[..., 1].max()) for z in (21, 24, 27, 30, 36)}
b = max(P, key=P.get)
check(
    'a glass ball of 4 cm focuses 24 to 30 mm below its middle (theory 30 for the central rays, less for the outer ones)',
    b in (24, 27, 30) and P[b] > 40, {k: round(v) for k, v in P.items()})
M = photons.run(J(1.5, -.027, .06))
lost = 1 - (M[..., 1].mean() - 1) * .12 * .12 / (math.pi * .02 ** 2) - 1
check('light is only lost by mirroring (4 to 16 % of what hits the ball)', .03 < lost < .17, '%.1f %%' % (100 * lost))
y, x = np.unravel_index(M[..., 1].argmax(), M.shape[:2])
check('the bright spot lies under the middle', abs(x - 60 * 2) < 3 and abs(y - 60 * 2) < 3, (int(x), int(y)))
s = math.radians(40)
S = (math.cos(s), 0, math.sin(s))
M = photons.run(J(1.5, -.02, .08, sun=S))
d = np.abs(M[..., 1] - 1) > .5
xs = (np.nonzero(d.any(0))[0] - 160) * .5
check('slanting sun: the pattern lies on the side away from the sun', xs.mean() < -15 and xs.max() < 12,
    (float(xs.min()), float(xs.max()), 'mm'))
A = photons.run(J([1.45, 1.5, 1.55], -.034, .02, .00025))
w = [float((A[..., c] * (np.hypot(*(np.mgrid[0:160, 0:160] - 79.5)) < 6)).sum()) for c in range(3)]
check('three indices give three colours', max(w) / min(w) > 1.05, [round(v) for v in w])
print('ALL RIGHT' if not bad else '%d WRONG' % bad)
sys.exit(bad)
