"""Measures pictures with the same ruler as real photos, so that "it looks fake" becomes a number one can correct.

Nine numbers for every picture (burnt-out white, near black, middle brightness, darkest 5 %, strength and cast of
colour, fine detail, empty surface) beside the range that real photos of such a place have; HIGH and LOW name what
lies outside.

    python kit.py run ruler look MINE.png [...] --photos FOLDER
            against 5 to 10 real photos of such a place in the same kind of light
    python kit.py run ruler look MINE.png [...] --like yard     against 52 photos that are measured already
    python kit.py run ruler kinds                               their eight kinds (one old farm in China: hall,
                                                                kitchen, yard ...)
    python kit.py run ruler shadow PICTURE x0,y0,x1,y1 [x|y]    how much darker and bluer a shadow is than the sunlit
                                                                ground beside it

The box for "shadow" is counted at 1920 pixels width and lies across the edge of ONE shadow on ONE material; y: the
edge runs roughly from left to right (default), x: roughly up and down. Real shadows are 0.7 to 1.8 stops darker and a
little bluer.

Photos are only measured, they never go into the film. Compare pictures of the same size, at least 960 pixels wide,
with the same samples: small or noisy pictures seem to have more fine detail. The numbers say WHERE something is
wrong, the eye says which cure is better: correct the light first, then the materials.
"""

# Method, and the code of load() and measure(), adapted from "江南老家" (gary-hometown-3d),
# https://github.com/garycaogan/gary-hometown-3d (MIT, Copyright (c) 2026 Gary (曹淦)). The photo numbers in
# data/photo_stats.csv: same maker, CC BY 4.0 (data/PHOTO_STATS.md).

# kit: runs=python card=no test=test_ruler from=gary-hometown-3d

import argparse
import csv
import glob
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# all: one farm in China, 52 photos
SAY = dict(doorway='looking out of a dark room through its open door',
    hall='main room of an old farmhouse, dim daylight', kitchen='old kitchen with a clay stove, darker still',
    yard='farmyard by day', ground='looking down at feet and ground', backlit_tree='tree against the sun, from below',
    house_front='front of an old one-storey house', old_door='old wooden door and its threshold')
KINDS = dict(doorway='1_暗屋看门口', hall='2_堂屋内景', kitchen='3_土灶灶间', yard='4_农村小院', ground='5_低头脚和地面',
    backlit_tree='6_仰拍逆光柿子树', house_front='7_老平房正面', old_door='8_门槛旧木门')
# our name: (in words, column of the table)
WHAT = dict(blown=('burnt-out white, % of the picture', '死白%(≥250)'),
    black=('nearly black, % of the picture', '亮度<40%'), middle=('middle brightness, 0-255', '中位亮度'),
    dark5=('brightness of the darkest 5 %', 'p5'), colour=('colour strength, middle, %', '饱和中位%'),
    colour90=('colour strength, strongest 10 %, %', '饱和90分位%'), yellow=('yellow (+) or blue (-) cast, Lab b*', 'b*'),
    edges=('fine detail: share of edges, %', '边缘%'), empty=('nearly empty surface, %', '空块%'))


def load(p, longest=960):
    im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)
    if im is None:
        raise SystemExit('cannot read ' + p)
    h, w = im.shape[:2]
    s = longest / max(h, w)
    return cv2.resize(im, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else im


def measure(im):
    """im: picture as OpenCV reads it (8 bit, blue green red). Returns {name in WHAT: number}"""
    Y = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype('f4')
    S = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)[..., 1]
    lab = cv2.cvtColor(im.astype('f4') / 255, cv2.COLOR_BGR2LAB)
    m = (Y > 25) & (Y < 245)
    m = m if m.any() else np.ones_like(m)
    e = cv2.Canny(cv2.GaussianBlur(Y.astype('u1'), (0, 0), 1.), 25, 70) > 0
    b = 48
    h, w = e.shape
    t = np.array([e[y:y + b, x:x + b].mean() for y in range(0, h - b + 1, b) for x in range(0, w - b + 1, b)])
    return dict(blown=(im.max(2) >= 250).mean() * 100, black=(Y < 40).mean() * 100, middle=float(np.median(Y)),
        dark5=float(np.percentile(Y, 5)), colour=np.median(S[m]) / 2.55, colour90=np.percentile(S[m], 90) / 2.55,
        yellow=float(lab[..., 2][m].mean()), edges=e.mean() * 100, empty=(t < .01).mean() * 100)


def reference(like='yard', photos=''):
    """(name, {measure: (lowest, middle, highest)}) of the photos in a folder, or of one of the measured kinds"""
    if photos:
        rows = [measure(load(p))
            for p in sorted(
                sum((glob.glob(os.path.join(photos, '*' + x)) for x in ('.jpg', '.jpeg', '.png', '.JPG')), []))]
        name = '%d photos in %s' % (len(rows), photos)
    else:
        q = [r
            for r in csv.DictReader(open(moviekit.skill('look', 'data', 'photo_stats.csv'),
                    encoding='utf-8-sig')) if r['类'] == KINDS[like]]
        rows = [{k: float(r[c]) for k, (_, c) in WHAT.items()} for r in q]
        name = '%d real photos, kind "%s"' % (len(rows), like)
    if len(rows) < 3:
        raise SystemExit('at least three reference photos are needed')
    return name, {k: (min(r[k] for r in rows), float(np.median([r[k] for r in rows])),
            max(r[k] for r in rows)) for k in WHAT}


def outside(v, lo, hi):
    """'HIGH', 'LOW' or '': a little slack, because a handful of photos does not show the whole range"""
    slack = .08 * (hi - lo) + .5
    return 'HIGH' if v > hi + slack else 'LOW' if v < lo - slack else ''


def look(a):
    name, R = reference(a.like, a.photos)
    M = [measure(load(p)) for p in a.pictures]
    print('Reference:', name,
        '\n' + ' ' * 42 + 'real: from  middle  to   |  '
        + '  '.join(os.path.basename(p)[:12].rjust(12) for p in a.pictures))
    for k, (text, _) in WHAT.items():
        lo, mid, hi = R[k]
        print('%-42s %10.0f %7.0f %5.0f   |  ' % (text, lo, mid, hi)
            + '  '.join(('%.0f %s' % (m[k], outside(m[k], lo, hi))).strip().rjust(12) for m in M))


def shadow_of(im, box, axis='y', gap=10.):
    """im: picture as OpenCV reads it. Returns (stops darker, blue against red in the shadow as a multiple of the
    sunlit side, Lab of the sunlit side, Lab of the shadow, number of places)"""
    im = im[..., ::-1].astype('f4') / 255
    I = np.where(im <= .04045, im / 12.92, ((im + .055) / 1.055) ** 2.4)
    k = I.shape[1] / 1920
    x0, y0, x1, y1 = [int(float(v) * k) for v in box]
    R = I[y0:y1, x0:x1]
    R = R.transpose(1, 0, 2) if axis == 'x' else R
    W = np.array([.2126, .7152, .0722])
    gap, th = max(2, int(gap * k)), max(3, int(14 * k))
    L = np.log2(cv2.GaussianBlur((R @ W).astype('f4'), (0, 0), 1.5 * max(1, k)) + 1e-5)
    H = R.shape[0]
    s4 = max(4, int(4 * k))
    q, S, D = [], [], []
    for c in range(0, R.shape[1], 2):
        d = np.abs(L[s4:, c] - L[:-s4, c])
        d[:gap + th] = 0
        d[H - s4 - gap - th:] = 0
        if d.max() < np.log2(1.25):
            continue
        e = int(d.argmax()) + s4 // 2
        p, r = R[e - gap - th:e - gap, c].mean(0), R[e + gap:e + gap + th, c].mean(0)
        s, l = (p, r) if p @ W < r @ W else (r, p)
        q.append(s / np.maximum(l, 1e-6))
        S.append(s)
        D.append(l)
    if len(q) < 8:
        raise SystemExit('no clear shadow edge in this box')
    q = np.median(q, 0)
    lab = lambda v: cv2.cvtColor((np.where(v <= .0031308, 12.92 * v,
                1.055 * np.clip(v, 1e-9, 1) ** (1 / 2.4) - .055)).astype('f4')[None, None], cv2.COLOR_RGB2LAB)[0, 0]
    return -float(np.log2(q @ W)), float(q[2] / q[0]), lab(np.median(D, 0)), lab(np.median(S, 0)), len(S)


def shadow(a):
    im = cv2.imdecode(np.fromfile(a.picture, np.uint8), cv2.IMREAD_COLOR)
    if im is None:
        raise SystemExit('cannot read ' + a.picture)
    ev, blue, li, sh, n = shadow_of(im, a.box.split(','), a.axis, a.gap)
    print('shadow is %.2f stops darker than the sunlit side (real walls and ground: 0.7 to 1.8)%s; blue against red '
          'in the '
        'shadow %.2f times that of the sunlit side (real: above 1, bluish)%s   [%d places]' % (
            ev, '  TOO DARK' if ev > 2.1 else '  VERY PALE' if ev < .5 else '', blue,
            '' if blue > 1 else '  YELLOWISH', n))
    print('  sunlit L* %.0f b* %+.0f, shadow L* %.0f b* %+.0f (b* below 0 = bluish)' % (li[0], li[2], sh[0], sh[2]))


def kinds(a):
    print('\n'.join('%-14s %s' % (k, SAY[k]) for k in KINDS))
    print('All photos show one old farm in China. For any other place: --photos FOLDER with 5 to 10 real photos of '
          'such '
        'a place.')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='do', required=True)
    p = sub.add_parser('look')
    p.add_argument('pictures', nargs='+')
    p.add_argument('--like', choices=KINDS, default='yard')
    p.add_argument('--photos', default='')
    p = sub.add_parser('shadow')
    p.add_argument('picture')
    p.add_argument('box')
    p.add_argument('axis', nargs='?', default='y', choices='xy')
    p.add_argument('--gap', type=float, default=10)
    sub.add_parser('kinds')
    a = ap.parse_args()
    {'look': look, 'shadow': shadow, 'kinds': kinds}[a.do](a)


if __name__ == '__main__':
    main()
