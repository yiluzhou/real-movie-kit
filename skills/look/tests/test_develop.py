"""Is a film developed out of pure light what Blender itself would have drawn, and is the air right?

    python kit.py test test_develop                    about 60 s, no graphics card; must end with ALL RIGHT
    python skills/look/tests/test_develop.py FOLDER    keeps the pictures in FOLDER

A small room with a window hole (develop_room.py): 1 developed without anything = Blender's own picture, 2 light beam
and haze against Blender's own path-traced fog and against formulas (a wall 10 km away, full sun behind a wall, an
edge that moves, dust only in the room), 3 --calm takes the crawling of a coarse noise filter out of the wall, leaves
a moving box alone and removes a spot that is there in one picture only, 4 the film file carries its colour labels.
"""

# kit: runs=python needs=blender slow=90s

import sys, os, json, subprocess, shutil
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

PY = sys.executable


def plain(path):
    import OpenEXR
    with OpenEXR.File(path) as f:
        c = {n: np.asarray(v.pixels, np.float32) for q in f.parts for n, v in q.channels.items()}
    a = next((v for v in c.values() if v.ndim == 3), None)
    return a[...,
        :3] if a is not None else np.dstack([next(v for k, v in c.items() if k.split('.')[-1] == q) for q in 'RGB'])


def far_away(D, say):
    """a black and a white wall 10 km away under open sky, on a clear day: against the formula, colour by colour"""
    class A:
        sight = 60000
        room = None
        low = None
        ground = 0
        clumps = 0
        size = 2.5
        ahead = .7
        to = 20000.
        sun = None
        soft = [2.2, 2.4, 2.45]
        drift = [0, 0, 0]
    im = np.zeros((90, 160, 3), np.float32)
    im[:, 80:] = 5
    im[:30] = (1, 2, 4)
    d = np.full((90, 160), 1e4, np.float32)
    sky = np.zeros((90, 160), np.float32)
    sky[:30] = 1
    d[:30] = 1e5
    C = dict(m=np.eye(4).tolist(), f=1.0, sx=0, sy=0)
    z = np.full((90, 160), 1e4, np.float32)
    try:
        x, y = D.rays(160, 90, C)
    except KeyError as e:
        raise SystemExit('rays() wants another camera entry: %s' % e)
    air = D.Air(A, 'nothing', {})
    o = air(im, (d, sky), C, 0)
    k = air.sig + air.blue
    T = np.exp(-1e4 * k)
    soft = np.array(A.soft)
    say(np.abs(o[60, 40] / (soft * (1 - T)) - 1).max() < .02
        and np.abs(o[60, 120] / (5 * T + soft * (1 - T)) - 1).max() < .02,
        'clear day, wall 10 km away: black one shines %s, formula %s: far shade turns blue' % (o[60, 40].round(2),
            (soft * (1 - T)).round(2)))
    say(np.abs(o[:29] - im[:29]).max() < 1e-5, 'the open sky stays as it is')


def behind_the_wall(D, say):
    """a dark room, a wall at x = 2 m seen at a slant, full sun behind it: not a spark of it may come through (an early
    version showed faint rings here). Then the same without the wall in the sun's way: the formula"""
    d0 = moviekit.temp('test_develop_wall')
    m = np.array([[0, 0, 1, 10.], [0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 0, 1]])
    C = dict(m=np.eye(4).tolist(), f=1.0, sx=0, sy=0)
    h, w = 180, 320
    x, y = D.rays(w, h, C)
    l = np.sqrt(1 + x[None] ** 2 + y[:, None] ** 2)
    d = np.where(x[None] > .12, 2 * l / np.maximum(x[None], .12), 16.5 * l).astype(np.float32)
    d = np.minimum(d, 16.5)
    out = []
    class A:
        sight = 35
        room = None
        low = None
        ground = 0
        clumps = 0
        size = 2.5
        ahead = 0.
        to = 17.
        sun = [100, 100, 100]
        soft = [0, 0, 0]
        drift = [0, 0, 0]
    for z in (7.9, 60.):
        np.savez(os.path.join(d0, 'sun.npz'), z=np.full((64, 64), z, np.float32), m=m, width=40.,
            to_sun=np.array([1., 0, 0]))
        out.append(D.Air(A, d0, {})(np.zeros((h, w, 3), np.float32), (d, np.zeros_like(d)), C, 0).mean(2))
    q = d < 14
    s_ = 3.912 / 35
    want = 100 / (4 * np.pi) * (1 - np.exp(-s_ * d))
    say(out[0][q].max() < .002 * out[1][q].mean(),
        'dark room with full sun behind its wall: %.4f of the glow of lit air comes through' % (
            out[0][q].max() / out[1][q].mean()))
    e = np.abs(out[1][q] / want[q] - 1)
    say(np.percentile(e, 99) < .02, 'the same air in the sun: %.1f %% off the formula' % (100 * np.percentile(e, 99)))
    shutil.rmtree(d0, ignore_errors=True)


def moving_edge(D, say):
    """an edge blurred by movement: the exact distance jumps from point to point between near (4 m) and far (5.6 m),
    the mist picture shows the mixture: that one must win, otherwise the air gets specks"""
    g = np.random.default_rng(2)
    C = dict(m=np.eye(4).tolist(), f=1.0, sx=0, sy=0)
    h, w = 90, 640
    x, y = D.rays(w, h, C)
    l = np.sqrt(1 + x[None] ** 2 + y[:, None] ** 2)
    a = np.clip((np.arange(w) - 316) / 9, 0, 1)[None].repeat(h, 0)
    near = g.random((h, w)) >= a
    z = np.where(near, 4.0, 5.6).astype(np.float32)
    m = ((4 * (1 - a) + 5.6 * a) * l / 50).astype(np.float32)
    d, sky = D.distance(z, m, C, 50.)
    e = np.abs(d - m * 50).max()
    say(e < .02 and sky.max() == 0, 'edge blurred by movement: distance %.3f m off at worst, no specks' % e)
    z2, m2 = np.where(near, 4.0, 1e10).astype(np.float32), np.where(a >= 1, 1,
        (4 * l / 50) * (1 - a) + a).astype(np.float32)
    d, sky = D.distance(z2, m2, C, 50.)
    q = np.abs(sky - a)[:, 300:340]
    say(q.max() < .02 and np.abs(d[:, 317:324] / (4 * l[:, 317:324]) - 1).max() < .03,
        'the same edge before open sky: share of sky %.3f off at worst' % q.max())


def only_the_room(D, say):
    """dust only up to a window 3 m away, sight 35 m: a hedge 10 m away gets the haze of 3 m, not of 10"""
    class A:
        sight = 35
        low = None
        ground = 0
        clumps = 0
        size = 2.5
        ahead = 0.
        to = 17.
        sun = None
        soft = [1., 1, 1]
        drift = [0, 0, 0]
        room = [-50, -50, -3, 50, 50, 1]
    C = dict(m=np.eye(4).tolist(), f=1.0, sx=0, sy=0)
    h, w = 90, 160
    x, y = D.rays(w, h, C)
    l = np.sqrt(1 + x[None] ** 2 + y[:, None] ** 2)
    o = D.Air(A, 'nothing', {})(np.zeros((h, w, 3), np.float32),
        ((10 * l).astype(np.float32), np.zeros((h, w), np.float32)), C, 0).mean(2)
    want = 1 - np.exp(-3.912 / 35 * 3 * l)
    e = np.abs(o / want - 1).max()
    say(e < .01, 'dust only in the room: %.1f %% off the formula at worst' % (100 * e))


def main():
    keep = len(sys.argv) > 1
    d = sys.argv[1] if keep else moviekit.temp('test_develop')
    shutil.rmtree(d, ignore_errors=True) if not keep else None
    os.makedirs(d, exist_ok=True)
    p = moviekit.skill('look', 'tests', 'develop_room.py')
    env = moviekit.child_env(cpu=True)
    bad = []
    J = [subprocess.Popen([moviekit.tool('blender'), '-b', '--factory-startup', '-t', '4', '-P', p, '--',
                os.path.join(d, 'film' if w == 'film' else 'fog'), w], env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, errors='replace') for w in ('film', 'clear', 'fog')]
    O = [j.communicate()[0] for j in J]
    for w, o in zip(('film', 'clear', 'fog'), O):
        if 'Error' in o or 'Traceback' in o:
            print(w, o[-1500:])
            sys.exit('BLENDER FAILED')
    import cv2, develop as D
    say = lambda ok, t: (print(('ok    ' if ok else 'FAULT ') + t), bad.append(t) if not ok else None)
    run = lambda *a: subprocess.run([PY, moviekit.skill('look', 'scripts', 'develop.py'), *a], check=True, env=env,
        capture_output=True, text=True).stdout
    F, G = os.path.join(d, 'film'), os.path.join(d, 'fog')
    run(F, '--still', '5', os.path.join(d, 'mine.png'))
    a, b = (cv2.imread(q, -1).astype(float) / 257 for q in (os.path.join(d, 'mine.png'), os.path.join(F, 'own.png')))
    e = np.abs(a - b)
    say(e.mean() < .5 and np.percentile(e, 99) < 3,
        'developed without anything against Blender itself: %.2f of 255 off on average, 99 %% below %.2f' % (e.mean(),
            np.percentile(e, 99)))
    im, z, m = D.read(os.path.join(G, 'f0005.exr'))
    K = json.load(open(os.path.join(G, 'camera.json')))
    C = K['frames']['5']
    ref = plain(os.path.join(G, 'fog.exr'))
    class A:
        sight = 200
        room = None
        low = None
        ground = 0
        clumps = 0
        size = 2.5
        ahead = 0.
        to = None
        sun = [60 , 60, 60]
        soft = [0, 0, 0]
        drift = [0, 0, 0]
    mine = D.Air(A, G, {})(im, D.distance(z, m, C, K['mist']), C, 0)
    q = lambda x: cv2.GaussianBlur(x.mean(2).astype(np.float32), (0, 0), 3)
    dark = cv2.erode((im.mean(2) < 1e-4).astype(np.uint8), np.ones((9, 9))) > 0
    x, y = q(mine)[dark], q(ref)[dark]
    r = np.corrcoef(x, y)[0, 1]
    k = float((x * y).sum() / (y * y).sum())
    err = float(np.abs(x - y).mean() / y.mean())
    say(r > .97 and .92 < k < 1.08,
        'beam and haze against path-traced fog (%d dark pixels): brightness x %.3f, alike %.3f, %.0f %% off on '
        'average' % (
            dark.sum(), k, r, 100 * err))
    say(np.percentile(x, 98) > 3 * np.percentile(x, 20) and np.percentile(y, 98) > 3 * np.percentile(y, 20),
        'the beam stands out against the unlit air in both')
    far_away(D, say)
    behind_the_wall(D, say)
    moving_edge(D, say)
    only_the_room(D, say)
    for n, o in (('raw', []), ('calm', ['--calm', '4'])):
        run(F, os.path.join(d, n), *o)
    P = {
        n: np.stack([cv2.imread(os.path.join(d, n, '%04d.png' % f), -1).astype(np.float32) / 257 for f in range(1,
                    10)]) for n in ('raw', 'calm')}
    wall = (slice(60, 110), slice(200, 330))
    crawl = {n: float(np.abs(np.diff(np.stack([cv2.GaussianBlur(p[wall], (0, 0), 5) for p in P[n]]), axis=0)).mean())
        for n in P}
    say(crawl['calm'] < .6 * crawl['raw'],
        'crawling of the wall: %.3f -> %.3f of 255 from picture to picture' % (crawl['raw'], crawl['calm']))
    red = lambda p: p[..., 2] - p[..., 0]
    mv = [float(np.abs(red(P['calm'][f]) - red(P['raw'][f]))[red(P['raw'][f]) > 60].mean()) for f in range(9)]
    say(max(mv) < 3, 'the moving box stays as it was: at most %.2f of 255 changed' % max(mv))
    fine = float(
        np.abs((P['calm'][4] - cv2.GaussianBlur(P['calm'][4], (0, 0),
                    2)) - (P['raw'][4] - cv2.GaussianBlur(P['raw'][4], (0, 0), 2))).mean())
    say(fine < .15, 'fine detail untouched: %.3f of 255' % fine)
    # a spot of light in one single picture, put in on purpose (mend: skill check)
    import mend
    B = os.path.join(d, 'blink')
    shutil.copytree(F, B, ignore=shutil.ignore_patterns('*.png'))
    q = os.path.join(B, 'f0005.exr')
    l = mend.load(q)
    s = np.zeros(l.shape[:2], np.float32)
    s[72:98, 235:290] = .35
    os.replace(q, q + '.old')
    os.rename(q + '.old', os.path.join(B, 'old.exr'))
    mend.save(q, l + cv2.GaussianBlur(s, (0, 0), 4)[..., None], os.path.join(B, 'old.exr'))
    os.remove(os.path.join(B, 'old.exr'))
    run(B, os.path.join(d, 'blink_raw'))
    run(B, os.path.join(d, 'blink_calm'), '--calm', '4')
    r = lambda n: float((cv2.imread(os.path.join(d, n, '0005.png'), -1).astype(np.float32)[76:94,
                242:283] / 257).mean())
    a, b, c = r('calm'), r('blink_raw'), r('blink_calm')
    say(b - a > 6 and abs(c - a) < .15 * (b - a),
        'a spot of light in one single picture: %.1f of 255 before, %.1f left' % (b - a, c - a))
    f = os.path.join(d, 't.mp4')
    run(F, f, '--camera', '--greens', '.7')
    c = cv2.VideoCapture(f)
    n = int(c.get(7))
    im = c.read()[1]
    t = subprocess.run([D.FF, '-hide_banner', '-i', f], capture_output=True, text=True).stderr
    c.release()
    say(n == 9 and im is not None and 'bt709, progressive' in t,
        'film file: %d pictures, colours labelled bt709 for every player' % n)
    import greens
    say(greens.test() == 0, 'greens.py: only the greens lose colour')
    print('ALL RIGHT' if not bad else 'FAULTS: %d' % len(bad))
    shutil.rmtree(d, ignore_errors=True) if not keep and not bad else print('pictures in', d)
    sys.exit(len(bad))


if __name__ == '__main__':
    main()
