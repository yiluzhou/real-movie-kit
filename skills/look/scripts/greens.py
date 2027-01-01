"""Measures whether the greens of a picture or film are as dull as in real life, and takes colour out of the greens
only.

Skin, sky, wood, clothes and the brightness of everything stay as they are. Lawn and trees that are too green are the
first thing that gives a computed garden away.

    python kit.py run greens PICTURE|FILM|FOLDER [...]    how strong is the middle green, how strong the strongest
                                                          tenth
    python kit.py run greens --dull .7 IN OUT             the greens keep 70 % of their colour; a picture, a folder of
                                                          pictures or a film (its sound is kept)
    python kit.py run greens --test                       1 s, ends with ALL RIGHT

Better earlier: `develop --greens .7` (on the pure light, before haze and camera look) or `ordinary` (in the materials
of the scene). Not for films that are meant to be colourful.

Measured on 9 real photos of fields, parks and forests: middle green .18 to .57, nine tenths below .69. Two sunny
gardens of ours had .60 to .66 and .93 to .95: no real photo is like that. With less than 4 % of green in the picture
it says so and judges nothing.
"""

# kit: runs=python card=no test=self:--test from=muse-realism-studio,nanolize

import sys, os
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# middle and strongest tenth of the greens in real photos: not above these
MID, TOP = .57, .69


def _parts(x):
    mx, mn = x.max(2), x.min(2)
    d = np.maximum(mx - mn, 1e-6)
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    return np.where(mx == g, 60 * (b - r) / d + 120,
        np.where(mx == r, (60 * (g - b) / d) % 360, 60 * (r - g) / d + 240)), d / np.maximum(mx, 1e-6), mx


def measure(x):
    """x: picture as one sees it (rows, columns, red green blue), 0 to 1. Returns share of green, middle, strongest
    tenth, sentence"""
    x = np.asarray(x, np.float32)[..., :3]
    h, s, v = _parts(x)
    m = (h > 45) & (h < 165) & (v > .12) & (v < .95) & (s > .06)
    if m.mean() < .04:
        return float(m.mean()), 0., 0., 'hardly any green in the picture'
    a, b = [float(q) for q in np.percentile(s[m], (50, 90))]
    k = min(1., MID / a, TOP / b)
    return float(
        m.mean()), a, b, 'greens: middle %.2f, strongest tenth above %.2f (real photos: .18 to .57, below .69): %s' % (
        a, b, 'as in reality' if k > .97 else 'TOO STRONG, try --greens %.2f' % (k ** 1.15))


def dull(x, k):
    """takes colour out of the greens (yellow green, as grass in warm sun, to blue green; soft at both ends);
    brightness stays. Works on pure light and on finished pictures.
    They fade towards the colour of dry straw, not towards grey, and it begins already at yellow (36 degrees):
    otherwise a lawn turns blue green with orange patches of straw in it"""
    if k >= 1:
        return x
    h, s, _ = _parts(x)
    st = lambda a, b, v=h: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))
    m = st(36, 50) * (1 - st(148, 169)) * st(.04, .18, s)
    Y = np.float32([.2126, .7152, .0722])
    straw = np.float32([1.06, 1.0, .80])
    g = (x @ Y)[..., None] * straw / (straw @ Y)
    return (x + (g - x) * ((1 - k) * m)[..., None]).astype(np.float32)


def test():
    bad = 0
    def ok(n, v, w):
        nonlocal bad
        bad += not v
        print('%-74s %s %s' % (n, 'ok' if v else 'WRONG', w))
    c = lambda *q: np.float32([[q]])
    g = dull(c(.2, .5, .1), .5)[0, 0]
    ok('green loses nearly half its colour, brightness stays',
        .19 < g.max() - g.min() < .25
        and abs(g @ [.2126, .7152, .0722] - (.2 * .2126 + .5 * .7152 + .1 * .0722)) < 1e-4, np.round(g, 3))
    for n, q in (('skin', (.75, .55, .45)), ('sky', (.35, .5, .8)), ('terracotta', (.6, .3, .2)),
        ('grey', (.5, .5, .5)), ('jeans', (.1, .3, .5)), ('wood in the sun', (.62, .48, .34)),
        ('straw, dry leaf', (.7, .55, .3))):
        d = float(np.abs(dull(c(*q), .5)[0, 0] - q).max())
        ok(n + ' stays as it is', d < .004, round(d, 4))
    s_ = dull(c(.42, .40, .12), .6)[0, 0]
    ok('yellow blades fade with the green ones, no orange left over', s_.max() - s_.min() < .24 and s_[2] > .15,
        np.round(s_, 3))
    r = np.random.default_rng(1)
    x = np.float32([.25, .4, .1]) * r.uniform(.6, 1.6, (90, 90, 1)).astype(np.float32)
    a = measure(x)
    b = measure(dull(x, .6))
    ok('strong greens are named, corrected ones pass', 'TOO STRONG' in a[3] and 'as in reality' in b[3],
        (round(a[1], 2), round(b[1], 2)))
    ok('no green, no judgement', 'hardly' in measure(np.full((9, 9, 3), .5))[3], '')
    print('ALL RIGHT' if not bad else '%d WRONG' % bad)
    return bad


def main(A):
    import cv2, subprocess, glob
    FF = moviekit.tool("ffmpeg")
    film = lambda p: p.lower().endswith(('.mp4', '.mov', '.mkv', '.webm'))
    rd = lambda p: (lambda a: a[...,
            2::-1].astype(np.float32) / (65535 if a.dtype == np.uint16 else 255))(cv2.imread(p, cv2.IMREAD_UNCHANGED))
    if A[0] == '--dull':
        k, i, o = float(A[1]), A[2], A[3]
        if film(i):
            c = cv2.VideoCapture(i)
            w, h, r = int(c.get(3)), int(c.get(4)), c.get(5)
            q = subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-s',
                    '%dx%d' % (w, h), '-r', '%.6f' % r, '-i', '-', '-i', i, '-map', '0:v', '-map', '1:a?', '-c:a',
                    'copy', '-vf',
                    'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p,'
                    'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv',
                    '-c:v', 'libx264', '-crf', '14', '-threads', '4', '-colorspace', 'bt709', '-color_primaries',
                    'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', o], stdin=subprocess.PIPE)
            while True:
                ok, a = c.read()
                if not ok:
                    break
                q.stdin.write((np.clip(dull(a[..., ::-1].astype(np.float32) / 255, k), 0,
                            1) * 65535 + .5).astype(np.uint16).tobytes())
            q.stdin.close()
            assert q.wait() == 0
        else:
            P = [(i, o)] if os.path.isfile(i) else [(p,
                    os.path.join(o, os.path.basename(p)))
                for p in sorted(glob.glob(i + '/*.png') + glob.glob(i + '/*.jpg'))]
            [os.makedirs(o, exist_ok=True) for _ in range(os.path.isdir(i))]
            for p, u in P:
                z = np.clip(dull(rd(p), k), 0, 1)[..., ::-1]
                cv2.imwrite(u,
                    (z * 255 + .5).astype(np.uint8) if u.endswith('.jpg') else (z * 65535 + .5).astype(np.uint16))
        A = [o]
    for p in A:
        if not os.path.exists(p):
            print('not there:', p)
            continue
        if film(p):
            c = cv2.VideoCapture(p)
            n = int(c.get(7))
            I = []
            [(c.set(1, int(n * t)), I.append(c.read()[1])) for t in (.05, .3, .5, .7, .95)]
            x = np.concatenate([a[::2, ::2, ::-1].astype(np.float32) / 255 for a in I if a is not None])
        elif os.path.isdir(p):
            F = sorted(glob.glob(p + '/*.png') + glob.glob(p + '/*.jpg'))
            x = np.concatenate([rd(F[int((len(F) - 1) * t)])[::2, ::2] for t in (0, .3, .5, .7, 1)])
        else:
            x = rd(p)
        print('%-40s %3.0f %% green; %s' % (p.replace('\\', '/').split('/')[-1], 100 * measure(x)[0], measure(x)[3]))


if __name__ == '__main__':
    sys.exit(__doc__) if len(sys.argv) < 2 else sys.exit(test()) if sys.argv[1] == '--test' else main(sys.argv[1:])
