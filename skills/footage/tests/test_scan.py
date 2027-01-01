"""Does scan find a camera whose way is known, and does it notice a way that breaks?

    python kit.py test test_scan          processor only, 2 1/2 to 4 minutes (--card: 45 s); must end with ALL RIGHT

A made-up broken way, a sudden turn and a trembling hand for the watchdog; then the exam film of test_footage: lens,
bending, way of the camera, floor and table in metres.
"""

# kit: runs=python needs=colmap slow=150s

import os, sys, json, time, shutil, numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import scan, test_footage as film
T0, bad, W = time.time(), [], moviekit.temp("test_scan")


def ok(name, good, what=''):
    print(('ok    ' if good else 'WRONG ') + name + '  ' + str(what))
    good or bad.append(name)


shutil.rmtree(W, ignore_errors=True)
os.makedirs(W, exist_ok=True)

# 1  a way that breaks: the second half is put in another place; one small tremble must not count
M = np.array([film.path(k) for k in range(film.N)])
K = list(range(film.N))
ok('a right way is not blamed', scan.jumps(K, M) == [])
B = M.copy()
B[40:, :3, 3] += (.9, -.4, .1)
ok('sees a jump', scan.jumps(K, B) == [40], scan.jumps(K, B))
C = M.copy()
a = np.radians(35)
C[55:, :3, :3] = C[55:, :3, :3] @ np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
ok('sees a sudden turn', scan.jumps(K, C) == [55], scan.jumps(K, C))
g = np.random.default_rng(1)
D = M.copy()
D[:, :3, 3] += g.normal(0, .001, (film.N, 3))
ok('a trembling hand is no jump', scan.jumps(K, D) == [])
ok('pairs: neighbours, far ones, all',
    len(scan.pairs(100, 'near')) == 1122 and (0, 95) in scan.pairs(100, 'loop') and len(scan.pairs(20, 'all')) == 190)

# 2  the made-up film: lens 26 mm, k1 -.035, a hand that trembles, a car that drives through
film.film(W + '/film.mp4')
J = scan.cams(W + '/film.mp4', W + '/out', most=40)
A = np.array(J['matrix'])
Q = M[J['frames']]
s, R, t = scan.align(A, Q)
e = np.linalg.norm(A[:, :3, 3] @ R.T * s + t - Q[:, :3, 3], axis=1) * 1000
ok('every second picture taken', len(J['frames']) == 40 and J['n'] == 80, (len(J['frames']), J['n']))
ok('lens', abs(J['lens_mm'] / 26 - 1) < .01, '%.2f mm, true 26.00' % J['lens_mm'])
ok('bending of the lens', abs(J['k1'] + .035) < .004, '%.4f, true -.0350' % J['k1'])
ok('way of the camera', np.median(e) < 2 and e.max() < 6,
    '%.1f mm in the middle, %.1f at worst, on 1.7 m' % (np.median(e), e.max()))

# 3  into metres: a place file with the true cameras; the floor of the made-up room lies at z = 0, its table at .75
P = dict(J, kind='placed', matrix=[m.tolist() for m in Q])
json.dump(P, open(W + '/place.json', 'w'))
scan.like(W + '/out', W + '/place.json')
v, _ = scan.read_ply(W + '/out/place_points.ply')
z = v['z']
near = lambda h: np.abs(z - h) < .06
ok('floor and table at their height',
    near(0).sum() > 100 and abs(np.median(z[near(0)])) < .004
    and abs(
        np.median(z[near(.75) & (v['y'] > 2.1) & (v['y'] < 2.75) & (v['x'] > .25) & (v['x'] < 1.35)]) - .75) < .004,
    '%.4f and %.4f m' % (np.median(z[near(0)]),
        np.median(z[near(.75) & (v['y'] > 2.1) & (v['y'] < 2.75) & (v['x'] > .25) & (v['x'] < 1.35)])))
if not bad:
    shutil.rmtree(W, ignore_errors=True)
print('%s  %.0f s' % ('ALL RIGHT' if not bad else 'WRONG: ' + ', '.join(bad), time.time() - T0))
sys.exit(bool(bad))
