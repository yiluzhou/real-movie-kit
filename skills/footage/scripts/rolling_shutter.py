"""Takes the skew out of phone clips that comes from reading a picture row by row, step 1b before solve.

A phone does not take a picture at once: the last row comes 8 to 30 ms after the first. While the camera turns or
shakes, everything stands a little askew, and the solver takes the skew for movement. This tool brings every followed
spot to the middle moment of its picture.

    python kit.py run rolling_shutter SPOTS.npz UPRIGHT.npz [--lens 26] [--bend no]
    python kit.py run solve -- UPRIGHT.npz CAMERA.json                     with the same --lens and --bend
    python kit.py run rolling_shutter --test         made-up walks with known truth, 4 minutes, ends with ALL RIGHT

How: p - v R (y / H - 1/2), v = the spot's own speed in pixels a picture, R = the share of a picture that the reading
takes. R is unknown, so the solver is asked: it runs with R = -.4, 0 and .4; the error squared is a parabola in R, its
lowest point is the true R, and one more run proves it. Four to seven runs of solve, 20 to 40 s each, processor only.
A phone held upright (columns instead of rows) is tried by itself. Gain under 8 %: the camera was calm enough, or the
sensor reads at once; then the file is copied as it is.

Measured with made-up spots, R = .5: a calm walk, .08 picture widths a second: solver error .52 -> .19 pixels, camera
2.2 -> .2 mm off, direction .79 -> .02 degrees; quick looks round, .25 widths a second: 5.5 -> .2 mm, 1.7 -> .05
degrees. Not yet tried on a clip of a real phone.

What is missing: a thing laid into the clip has to be read row by row as well, otherwise it floats against the room:
each point of the finished layer goes the other way, p + v R (y / H - 1/2). That is NOT BUILT into over; at .1 widths a
second and R = .5 it makes 1.6 pixels at the edge of a picture 1920 wide.

The formula is that of the Rolling Shutter Repair in EffectCraft (MIT or Apache 2.0), there for whole pictures; here it
works on the spots, where it costs nothing and blurs nothing. That the reading time can be found by trying is an idea of
DMap (Apache 2.0). The code is our own.
"""

# kit: runs=python needs=blender card=no test=self:--test slow=240s from=effectcraft,dmap

import json, math, os, shutil, subprocess, sys, tempfile
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def upright(O, size, R, axis=1):
    """O: rows of picture, spot, x, y. axis 1: rows, top first (R < 0: bottom first); axis 0: columns"""
    O = O[np.lexsort((O[:, 0], O[:, 1]))].copy()
    cut = np.flatnonzero(np.diff(O[:, 1])) + 1
    for s in np.split(np.arange(len(O)), cut):
        if len(s) < 2:
            continue
        p = O[s, 2:].copy()
        v = np.gradient(p, O[s, 0], axis=0)
        O[s, 2:] = p - v * R * (p[:, axis:axis + 1] / size[axis] - .5)
    return O[np.lexsort((O[:, 1], O[:, 0]))]


def ask(Z, O, folder, more):
    """the solver's error in pixels for these spots"""
    s = os.path.join(folder, 'try').replace('\\', '/')
    np.savez_compressed(s + '.npz', **{**Z, 'obs': O})
    os.path.exists(s + '.json') and os.remove(s + '.json')
    c = [moviekit.tool("blender"), '-b', '--factory-startup', '-t', '3', '-P',
        moviekit.skill("footage", "scripts", "solve.py"), '--', s + '.npz', s + '.json', *more]
    r = subprocess.run(c, capture_output=True, text=True, errors='replace', env=moviekit.child_env(cpu=True))
    if not os.path.exists(s + '.json'):
        sys.exit('solve found nothing: ' + r.stdout[-500:])
    J = json.load(open(s + '.json'))
    return float(J['error_px']) if 'error_px' in J else float(J.get('error', J.get('err')))


def find(Z, more=(), say=print):
    Z = dict(Z)
    O = Z['obs']
    size = (int(Z['W']), int(Z['H']))
    d = tempfile.mkdtemp(prefix='rolling_shutter_')
    best = None
    try:
        e0 = ask(Z, O, d, more)
        say('as filmed: error %.2f px' % e0)
        for axis in (1, 0):
            a, b = (ask(Z, upright(O, size, r, axis), d, more) for r in (-.4, .4))
            say('%s, R -.4: %.2f px, R +.4: %.2f px' % (('columns', 'rows')[axis], a, b))
            c = (a * a + b * b) / 2 - e0 * e0
            if c <= 0:
                continue
            R = float(np.clip(.4 * (a * a - b * b) / (4 * c), -1, 1))
            low = e0 * e0 - c * (R / .4) ** 2
            if low < (.92 * e0) ** 2:
                e = ask(Z, upright(O, size, R, axis), d, more)
                best = (R, axis, e)
                break
        if not best or best[2] > .92 * e0:
            say('NO GAIN: calm camera or a sensor that reads at once. Go on with the file as it is')
            return 0.0, 1, e0, e0
        R, axis, e = best
        say(
            '%s one after the other, R = %.2f = %.1f ms at %.4g pictures a second: error %.2f -> %.2f px' % (
                ('columns', 'rows')[axis], R, 1000 * abs(R) / float(Z['fps']), float(Z['fps']), e0, e))
        return R, axis, e0, e
    finally:
        shutil.rmtree(d, ignore_errors=True)


def made_up(R, turn, axis=1, n=150, fps=30, lens=26.0, seed=5):
    """somebody walks 1.3 m through a room with 800 spots, the hand trembles; turn: degrees of the look round"""
    W, H = (1920, 1080) if axis == 1 else (1080, 1920)
    f = lens / 36 * W
    g = np.random.default_rng(seed)
    def shoot(P, t):
        s = np.asarray(t, float) / fps
        c = np.stack([.25 * s, -.05 * s + .02 * np.sin(2.1 * s), 1.5 + .012 * np.sin(10.7 * s)], -1)
        y = np.radians(turn * np.sin(1.1 * s) + .5 * np.sin(5.1 * s) + .25 * np.sin(11 * s))
        p = np.radians(-4 + .3 * turn * np.sin(.8 * s + 1) + .5 * np.sin(6.3 * s) + .2 * np.sin(13 * s))
        a = np.stack([-np.sin(y) * np.cos(p), np.cos(y) * np.cos(p), np.sin(p)], -1)
        r = np.stack([np.cos(y), np.sin(y), 0 * y], -1)
        q = np.einsum('nij,nj->ni', np.stack([r, np.cross(a, r), a], -2), P - c)
        return np.stack([W / 2 + f * q[:, 0] / q[:, 2], H / 2 + f * q[:, 1] / q[:, 2]], -1), q[:, 2]
    P = np.concatenate([np.c_[g.uniform(-3, 4, 500), g.uniform(2.2, 6, 500), g.uniform(0, 2.8, 500)],
            np.c_[g.uniform(-8, 9, 300), np.full(300, 6.5), g.uniform(-1, 4.5, 300)]])
    O, out, new = [], [], 0
    for k in range(n):
        t = np.full(len(P), float(k))
        for _ in range(6):
            q, z = shoot(P, t)
            t = k + R * (np.clip(q[:, axis], 0, (W, H)[axis]) / (W, H)[axis] - .5)
        i = np.flatnonzero((z > .5) & (q > 12).all(1) & (q[:, 0] < W - 12) & (q[:, 1] < H - 12))
        O.append(np.c_[np.full(len(i), k), i, q[i] + g.normal(0, .15, (len(i), 2))])
    O = np.concatenate(O)
    for i in np.unique(O[:, 1]):
        r = O[O[:, 1] == i]
        for s in np.split(r, np.flatnonzero(np.diff(r[:, 0]) > 1) + 1):
            if len(s) >= 10:
                s = s.copy()
                s[:, 1] = new
                new += 1
                out.append(s)
    O = np.concatenate(out)
    return dict(obs=O[np.lexsort((O[:, 1], O[:, 0]))], W=W, H=H, n=n, own=np.zeros(new), fps=fps, first=0, start=0.0,
        clip='made up', crop='')


def test():
    bad = []
    for name, R, turn, axis in (('calm walk, top row first', .5, 7, 1),
        ('phone held upright, columns, last one first', -.35, 7, 0), ('reads at once', 0.0, 7, 1)):
        print(name, '(true R %.2f)' % R)
        r, ax, e0, e = find(made_up(R, turn, axis), ('--bend', 'no', '--lens', '26'),
            lambda s: print('   ' + s, flush=True))
        ok = abs(r - R) < .04 and (ax == axis or R == 0)
        print('%-5s found %.2f' % ('ok' if ok else 'WRONG', r))
        bad += [] if ok else [name]
    print('ALL RIGHT' if not bad else 'WRONG: %s' % bad)
    return not bad


if __name__ == '__main__':
    A = sys.argv[1:]
    if '--test' in A:
        sys.exit(0 if test() else 1)
    if len(A) < 2:
        sys.exit(__doc__)
    Z = dict(np.load(A[0], allow_pickle=False))
    R, axis, e0, e = find(Z, A[2:])
    np.savez_compressed(A[1],
        **{**Z, 'obs': upright(Z['obs'], (int(Z['W']), int(Z['H'])), R, axis) if R else Z['obs'],
            'rows': np.array([R, axis])})
    print('written', A[1])
