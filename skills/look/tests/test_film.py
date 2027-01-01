"""Is the computed cinema film right?

    python kit.py test test_film                        about a minute, no graphics card; must end with ALL RIGHT
    python skills/look/tests/test_film.py grain halo    only the parts with these words in their name

1 the numbers of the original program (spektrafilm 0.3.3, five cases kept by SOLBE), 2 fast way = exact way, 3 grey
stays grey and brighter light is never darker, 4 grain seen through a hole of 48 micrometres = data sheet of the
maker, 5 the halo takes no light away, 6 the same picture number gives the same grain, the next one other grain, 7
white balance read out of the table of a scene, 8 `develop --film` on a small film of light.
"""

# GPL-3.0 like the two files it tests (scripts/film/LICENSE-GPL-3.0.txt, scripts/film/NOTICE.md).

# kit: runs=python needs=film-profiles slow=70s

import os, sys, json, time, subprocess, shutil

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, cv2, film, stock as S
from numba import get_num_threads, set_num_threads
set_num_threads(min(4, get_num_threads()))
cv2.setNumThreads(4)
good = []


def check(what, ok, say=''):
    good.append(bool(ok))
    print('TEST', 'ok ' if ok else 'BAD', what, say, flush=True)


def one_original():
    for c in json.load(open(moviekit.store('film-profiles', 'test_data', 'baselines.json')))['cases']:
        x, y = (np.array(c[k]).reshape(-1, 3) for k in ('input_rgb', 'live_python_output'))
        f, p, q = c['film_profile'], c['print_profile'], c['params']
        z = np.log10(np.maximum(S.expose(x, f, q['input_color_space'], q['apply_hanatos2025_adaptation_surface']),
                0) + 1e-10)
        if c['output_mode'] != 'film_raw':
            z = S.develop(z, f)
        if c['output_mode'] == 'print_rgb':
            z = S.srgb(S.to_screen(S.look_at(S.interp3(S.onto_print(z, f, p), S.stock(p)['loge'], S.print_curves(p)),
                        p), p))
        check('original program: ' + c['case_id'], np.abs(z - y).max() < 1e-4,
            'largest difference %.1e' % np.abs(z - y).max())


def two_fast():
    g = np.random.default_rng(1)
    x = (S.GREY * 2 ** g.uniform(-7, 6, (200, 300, 1)) * 2 ** g.normal(0, .7, (200, 300, 3))).astype(np.float32)
    plain = dict(grain=0, halo=0, soft=0, edge=0)
    for f, p in (('250d', '2383'), ('500t', '2383'), ('portra400', 'endura'), ('ektachrome', None)):
        F = film.Film(f, p, room=1, tint=1, colour=1, **plain)
        d = S.develop(np.log10(np.maximum(S.expose(x.reshape(-1, 3), F.film), 0) + 1e-10), F.film)
        a, b = F.a0, F.a1
        n = F.L.shape[0]
        from scipy.interpolate import RegularGridInterpolator as R
        y = F(x, 1)
        fine = film._seen(F.film, F.paper, a, b, 97, 0., 1., 1., 1., None)
        g97 = np.linspace(a, b, 97)
        e = np.stack([R((g97,) * 3, fine[..., c])(np.clip(d, a, b)) for c in range(3)], -1).reshape(y.shape)
        q = np.abs(y - e) * 255
        check('fast way %s: %d colours for the table are enough' % (f, n ** 3),
            q.mean() < .15 and np.percentile(q, 99) < .6,
            'middle %.3f, 99 %% %.2f of 255' % (q.mean(), np.percentile(q, 99)))


def three_grey():
    ev = np.arange(-8, 8.01, .25)
    x = np.repeat((S.GREY * 2 ** ev)[None, :, None], 3, 2).astype(np.float32)
    x = np.repeat(x, 4, 0)
    for f in ('250d', '50d', '500t', 'verita'):
        y = film.Film(f, grain=0, halo=0, soft=0, edge=0)(x, 1)[0] * 255
        m = np.abs(ev) < 1.6
        check('grey card %s' % f,
            115 < y[ev == 0].mean() < 128 and np.ptp(y[ev == 0]) < 1.5 and np.diff(y,
                axis=0).min() > -.1 and np.ptp(y[m], axis=1).max() < 14,
            'comes out as %s; brightest %s, 2 stops darker %s (a print is a little blue-green there), 5 stops %s' % tuple(
                np.round(y[i]).astype(int) for i in (32, -1, 24, 12)))


def four_grain():
    """the dyes themselves, not the picture: the last table is replaced by one that gives the density back"""
    F = film.Film('500t', grain=1., halo=0, soft=0, edge=0)
    n = F.L.shape[0]
    g = np.linspace(F.a0, F.a1, n)
    F.L = np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).astype(np.float32)
    worst = 0
    told = []
    for w in (3840, 7680):  # 13.7 and 6.8 micrometres a pixel
        um = F.wide * 1000 / w
        r = 24 / um
        k = int(np.ceil(r + 1))
        q = (np.arange(-(2 * k + 1) * 8, (2 * k + 1) * 8) + .5) / 16
        X, Y = np.meshgrid(q, q)
        K = (X ** 2 + Y ** 2 < r * r).astype(np.float32).reshape(2 * k + 1, 16, 2 * k + 1, 16).mean((1, 3))
        K /= K.sum()
        for ev in (-1.5, 1., 3.5):
            im = np.full((500, w, 3), S.GREY * 2 ** ev, np.float32)
            d = F(im, 3)[:, :1600]
            hole = cv2.filter2D(d, -1, K)[20:-20, 20:-20]
            for c in range(3):
                want = np.interp(d[..., c].mean(), film.AT, film.RMS[F.film][c])
                got = hole[..., c].std() * 1000
                worst = max(worst, abs(got / want - 1))
                told.append('%.1f/%.1f' % (got, want))
    check('grain of 500T through a hole of 48 um = data sheet', worst < .06,
        'worst %.0f %% off; computed/measured: %s' % (worst * 100, ' '.join(told)))
    a, b = (film.Film('250d', grain=v, halo=0, soft=0, edge=0)(np.full((400, 700, 3), S.GREY, np.float32),
            1) for v in (0, 1))
    check('grain does not make the picture brighter or darker', np.abs((a - b).mean((0, 1))).max() * 255 < 1.2,
        np.round((b - a).mean((0, 1)) * 255, 2))


def five_halo():
    F = film.Film('250d', grain=0)
    im = np.full((600, 1920, 3), .02, np.float32)
    im[280:320, 900:940] = 60.
    e = film.layers(im, F.M, F.T)
    um = F.wide * 1000 / 1920
    a = np.array(film.HALO['strong'], np.float32)
    q = (e
        + a * sum(v / 1.75 * film.soft(e, 50 / um * np.sqrt(k)) for k, v in ((1, 1.), (2, .5),
                (3, .25))).astype(np.float32)) / (1 + a)
    check('halo keeps the light', np.abs(q.sum((0, 1)) / e.sum((0, 1)) - 1).max() < .005,
        np.round(q.sum((0, 1)) / e.sum((0, 1)), 4))
    y, n = (film.Film('250d', grain=0, halo=v, soft=0, edge=0)(im, 1) for v in (1, 0))
    ring = (y - n)[300, 942:945].mean(0) * 255
    check('halo is red first', ring[0] > ring[1] + 3 > ring[2] + 3 and ring[0] > 5,
        'just beside a lamp: red %+.0f green %+.0f blue %+.0f of 255' % tuple(ring))


def six_same():
    F = film.Film('250d', wide=12.5, grain=1)
    im = np.full((300, 500, 3), .184, np.float32)
    a, b, c = F(im, 5), F(im, 5), F(im, 6)
    check('same picture number, same grain; next number, other grain',
        np.array_equal(a, b) and np.abs(a - c).mean() * 255 > 1,
        'difference %.1f of 255' % (np.abs(a - c).mean() * 255))


def seven_white():
    g = 2. ** np.linspace(-14, 10, 65)
    X = np.stack(np.meshgrid(g, g, g, indexing='ij'), -1)
    w = np.array([2.4, 2.0, 1.5])
    x = X / w
    T = (x / (x + .184) * .921).astype(np.float32)
    W = film.white_of(T)
    check('white balance and exposure out of the table of a scene', np.abs(W / w / .184 - 1).max() < .02,
        '%s, right is %s' % (np.round(W, 3), np.round(w * .184, 3)))
    y = film.Film('250d', white=w, grain=0, halo=0, soft=0, edge=0)(np.tile(w.astype(np.float32), (4, 4, 1)), 1)[0,
        0] * 255
    check('that light comes out as neutral grey', np.ptp(y) < 3.5 and 115 < y.mean() < 128, np.round(y, 1))


def eight_develop():
    import OpenEXR
    d = moviekit.temp('test_film')
    g = 2. ** np.linspace(-14, 10, 65)
    X = np.stack(np.meshgrid(g, g, g, indexing='ij'), -1)
    np.save(d + '/look.npy', np.clip((X / (X + .184) * .921), 0, 1).astype(np.float32))
    M = np.eye(4).tolist()
    json.dump(dict(w=320, h=180, fps=24, mist=10, frames={str(f): dict(m=M, f=1., sx=0, sy=0) for f in range(0, 5)}),
        open(d + '/camera.json', 'w'))
    for f in (1, 2, 3):
        im = np.full((180, 320, 4), .184, np.float16)
        im[60:120, 100:200, :3] = (.5, .2, .1)
        OpenEXR.File({'compression': OpenEXR.ZIP_COMPRESSION, 'type': OpenEXR.scanlineimage},
            {'ViewLayer.Combined.RGBA': im, 'ViewLayer.Depth.Z': np.full((180, 320), 3., np.float32),
                'ViewLayer.Mist.Z': np.full((180, 320), .3, np.float32)}).write(d + '/f%04d.exr' % f)
    r = subprocess.run([sys.executable, moviekit.skill('look', 'scripts', 'develop.py'), d, d + '/out',
            '--film', '250d', '--stock', 'wide=24.9,grain=1', '--camera', '--threads', '4'], capture_output=True,
        text=True, env=moviekit.child_env(cpu=True))
    P = [cv2.imread(d + '/out/%04d.png' % f, cv2.IMREAD_UNCHANGED) for f in (1, 2, 3)]
    ok = r.returncode == 0 and all(p is not None for p in P)
    y = P[0][80:100, 20:80].mean((0, 1))[::-1] / 257 if ok else None
    check('develop.py --film',
        ok and 112 < y.mean() < 130 and np.ptp(y) < 5 and np.abs(P[0].astype(float) - P[1]).mean() > 50,
        (np.round(y, 1) if ok else r.stderr[-400:]))
    shutil.rmtree(d)


if __name__ == '__main__':
    t = time.time()
    want = sys.argv[1:]
    for f in (one_original, two_fast, three_grey, four_grain, five_halo, six_same, seven_white, eight_develop):
        if not want or any(w in f.__name__ for w in want):
            f()
    print('ALL RIGHT' if all(good) else 'WRONG', '%d checks, %.0f s' % (len(good), time.time() - t))
