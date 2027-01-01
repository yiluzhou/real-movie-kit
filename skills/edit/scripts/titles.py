"""Draws words, lines and rings into a picture, exact to a fraction of a pixel, so that nothing shimmers when it
glides.

Programs that set letters on whole pixels make a slow title tremble (ffmpeg's drawtext does, overlay even in steps of
2).

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, titles as T          # KIT = folder of this kit

    T.write(img, "Words", T.F_SB, size, x, baseline, (1, 1, 1), a=.9)
            one line with a soft shadow in the shape of its letters, no box. side="C" or "R": x is the middle or the
            right end; wide=.3: a wide soft shadow more, for bright or restless ground
    T.poly(img, [(x0, y0), (x1, y1)], (1, 1, 1), 6.5, .8)    a line 6.5 pixels thick
    T.ring(img, (x, y), 24, 6, T.hexc("#8fe6f4"), 1)         a ring with a dot
    T.mask("Words", T.F_RG, size)                            the letters as a mask, the row of the baseline, the width

img: float32, rows x columns x 3, red green blue, 0 to 1 as seen on the screen. Draw the letters anew at every size,
do not shrink a picture of them. How long a line has to stand and how it comes in:
references/titles-numbers-motion.md. Shapes of movement: `eases`.

    python kit.py run titles --test    2 s, ends with ALL RIGHT
"""

# kit: runs=module-python card=no test=self:--test

import os
import sys
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# two font files of this computer: for names and numbers, and for everything else
F_SB, F_RG = moviekit.font(bold=True), moviekit.font()


def S(a, b, x):
    """0 up to a, 1 from b on, soft in between"""
    u = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def hexc(h):
    """'#8fe6f4' -> three numbers 0..1"""
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


@lru_cache(64)
def font(path, size):
    return ImageFont.truetype(path, size)


@lru_cache(4096)
def mask(txt, path, size, track=0.0):
    """-> (letters (h, w) 0..1, row of the baseline, width of the text); 10 pixels of room on the left. Drawn four
    times as large, then reduced: right widths at every size"""
    q = 4
    f = font(path, int(round(size * q)))
    asc, desc = f.getmetrics()
    w = sum(f.getlength(c) + track * q for c in txt) - track * q if track else f.getlength(txt)
    W = int(w / q) + 24
    H = int((asc + desc) / q) + 16
    im = Image.new('L', (W * q, H * q), 0)
    d = ImageDraw.Draw(im)
    b = 8 * q + asc
    if track:
        x = 10.0 * q
        for c in txt:
            d.text((int(round(x)), b), c, 255, f, anchor='ls')
            x += f.getlength(c) + track * q
    else:
        d.text((10 * q, b), txt, 255, f, anchor='ls')
    return cv2.resize(np.asarray(im, np.float32) / 255, (W, H), interpolation=cv2.INTER_AREA), b / q, w / q


def _cut(img, x, y, w, h):
    H, W = img.shape[:2]
    return max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)


def stamp(img, m, x, y, col, a=1.0):
    """puts a mask into the picture in one colour; x, y: its upper left corner, may lie between two pixels"""
    x0, y0 = int(np.floor(x)), int(np.floor(y))
    fx, fy = x - x0, y - y0
    if fx > .01 or fy > .01:
        m = cv2.warpAffine(m, np.float32([[1, 0, fx], [0, 1, fy]]), (m.shape[1] + 1, m.shape[0] + 1))
    h, w = m.shape
    X0, Y0, X1, Y1 = _cut(img, x0, y0, w, h)
    if X1 > X0 and Y1 > Y0 and a > 0:
        r = img[Y0:Y1, X0:X1]
        r += (np.asarray(col, np.float32) - r) * (m[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0, None] * np.float32(a))


def darken(img, m, x, y, a):
    """the same as a shadow"""
    x, y = int(round(x)), int(round(y))
    h, w = m.shape
    X0, Y0, X1, Y1 = _cut(img, x, y, w, h)
    if X1 > X0 and Y1 > Y0 and a > 0:
        img[Y0:Y1, X0:X1] *= 1 - m[Y0 - y:Y1 - y, X0 - x:X1 - x, None] * np.float32(a)


_soft = {}


def soften(key, m, k):
    """a breath of shadow in the shape of the letters, so that they can be read on every ground; no box"""
    if key not in _soft:
        p = int(26 * k) + 2
        q = np.pad(m, p)
        _soft[key] = (np.clip(cv2.GaussianBlur(q, (0, 0), 2.4 * k) * 1.19 + cv2.GaussianBlur(q, (0, 0),
                    8.5 * k) * .75, 0, 1), p)
    return _soft[key]


_wide = {}


def wide_shade(key, m, k):
    """a wide, very soft shadow around the words, for a bright or restless ground; it has no edge, so it is no box"""
    if key not in _wide:
        p = int(64 * k) + 2
        q = np.pad(m, p)
        _wide[key] = (np.clip(cv2.GaussianBlur(cv2.blur(q, (int(34 * k) | 1, int(22 * k) | 1)), (0, 0), 17 * k) * 2.1,
                0, 1), p)
    return _wide[key]


def write(img, txt, path, size, x, base, col, a=1.0, dark=.6, track=0.0, side='L', k=1.0, wide=0.0):
    """one line; base = height of the baseline; side L, C or R says which end of the text x is.  Returns its width"""
    size, track = round(float(size), 2), round(float(track), 2)
    m, b, w = mask(txt, path, size, track)
    x = x - (0 if side == 'L' else w if side == 'R' else w / 2)
    if a > .003 and wide > .01:
        g, p = wide_shade((txt, path, size, track), m, k / 1.5)
        darken(img, g, x - 10 - p, base - b - p, wide * a)
    if a > .003:
        g, p = soften((txt, path, size, track), m, k)
        darken(img, g, x - 10 - p, base - b - p, dark * a)
        stamp(img, m, x - 10, base - b, col, a)
    return w


def poly(img, pts, col, th, a, shadow=.42):
    """a line through the points, th pixels thick, with soft edges and a breath of shadow"""
    P = np.asarray(pts, float)
    m = int(th * 3 + 14)
    lo = np.floor(P.min(0) - m).astype(int)
    hi = np.ceil(P.max(0) + m).astype(int)
    X0, Y0, X1, Y1 = _cut(img, lo[0], lo[1], hi[0] - lo[0], hi[1] - lo[1])
    if X1 <= X0 or Y1 <= Y0 or a <= 0:
        return
    y, x = np.mgrid[Y0:Y1, X0:X1].astype(np.float32)
    D = np.full(x.shape, 1e9, np.float32)
    for (ax, ay), (bx, by) in zip(P[:-1], P[1:]):
        dx, dy = bx - ax, by - ay
        t = np.clip(((x + .5 - ax) * dx + (y + .5 - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
        D = np.minimum(D, np.hypot(x + .5 - ax - t * dx, y + .5 - ay - t * dy))
    r = img[Y0:Y1, X0:X1]
    r *= 1 - (np.exp(-np.clip(D - th / 2, 0, None) ** 2 / 18) * shadow * a)[..., None]
    r += (np.asarray(col, np.float32) - r) * (np.clip(th / 2 + .5 - D, 0, 1) * a)[..., None]


def ring(img, c, rad, th, col, a, dot=True, shadow=.45):
    """a ring round c, with or without a dot in its middle"""
    m = int(rad + th + 14)
    X0, Y0, X1, Y1 = _cut(img, int(c[0]) - m, int(c[1]) - m, 2 * m, 2 * m)
    if X1 <= X0 or Y1 <= Y0 or a <= 0:
        return
    y, x = np.mgrid[Y0:Y1, X0:X1].astype(np.float32)
    d = np.hypot(x + .5 - c[0], y + .5 - c[1])
    r = img[Y0:Y1, X0:X1]
    r *= 1 - (np.exp(-np.clip(abs(d - rad) - th / 2, 0, None) ** 2 / 26) * shadow * a)[..., None]
    q = np.clip(th / 2 + .5 - abs(d - rad), 0, 1)
    q = np.maximum(q, np.clip(rad * .34 + .5 - d, 0, 1)) if dot else q
    r += (np.asarray(col, np.float32) - r) * (q * a)[..., None]


def test():
    """text that glides: does it move by exactly what it was told, without changing?"""
    bad = []

    def ok(what, good, more=''):
        print('TEST %-4s %s  %s' % ('ok' if good else 'BAD', what, more))
        good or bad.append(what)
    def drawn(x, base=150.0, size=60.0):
        im = np.zeros((300, 900, 3), np.float32)
        write(im, 'gliding words', F_SB, size, x, base, (1, 1, 1), 1.0, dark=0)
        m = im[..., 0]
        yy, xx = np.mgrid[:300, :900]
        return (m * xx).sum() / m.sum(), (m * yy).sum() / m.sum(), m.sum()
    X = np.arange(100, 103, .1)
    P = np.array([drawn(x) for x in X])
    off = np.abs((P[:, 0] - P[0, 0]) - (X - X[0])).max()
    ok('text glides in steps of a tenth of a pixel', off < .03, 'at most %.3f pixels beside its place' % off)
    ok('and keeps its height and its light', np.ptp(P[:, 1]) < .01 and np.ptp(P[:, 2]) / P[0, 2] < .004)
    a, b = mask('The same words', F_RG, 40.0)[2], mask('The same words', F_RG, 80.0)[2]
    ok('twice the size, twice the width', abs(b / a - 2) < .01, '%.1f and %.1f' % (a, b))
    im = np.zeros((200, 400, 3), np.float32)
    poly(im, [(50, 100.3), (350, 100.3)], (1, 1, 1), 6.5, 1.0, shadow=0)
    c = im[:, 200, 0]
    ok('a line is as thick as it was told and lies between two pixels', abs(c.sum() - 6.5) < .05
        and abs((c * (np.arange(200) + .5)).sum() / c.sum() - 100.3) < .02)
    im = np.full((300, 900, 3), .9, np.float32)
    write(im, 'white on white', F_SB, 60, 100, 150, (1, 1, 1), 1.0, dark=.7)
    ok('white words on a bright ground get a shadow', im.min() < .45, 'darkest place %.2f' % im.min())
    im = np.zeros((80, 200, 3), np.float32)
    write(im, 'half outside', F_SB, 60, 150, 20, (1, 1, 1))
    write(im, 'far away', F_SB, 60, 5000, -500, (1, 1, 1))
    ok('words that leave the picture do no harm', im.max() > .5)
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    return bool(bad)


if __name__ == '__main__':
    sys.exit(test() if '--test' in sys.argv else __doc__)
