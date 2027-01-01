"""Do ruler and row find numbers that are known beforehand?

    python kit.py test test_ruler             5 s, no graphics card; must end with ALL RIGHT

1 a drawn picture with known shares of white, black and empty surface, 2 a shadow drawn 1.30 stops darker and 1.20 times bluer,
3 the table of real photos, 4 row names a change that did not arrive, and counts what lies inside the range of the photos.
"""

# kit: runs=python

import os
import shutil
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import ruler

bad = []
D = moviekit.temp("test_ruler")


def ok(name, good, more=''):
    print('TEST %-4s %s  %s' % ('ok' if good else 'BAD', name, more))
    good or bad.append(name)


def screen(x):
    """linear light -> 8 bit sRGB, blue green red"""
    y = np.where(x <= .0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)
    return (np.clip(y, 0, 1) * 255 + .5).astype(np.uint8)[..., ::-1]


def one_numbers():
    g = np.random.default_rng(1)
    im = np.full((540, 960, 3), 120, np.uint8)
    im[:54] = 255
    im[54:162] = 10
    # the right half gets a pattern full of edges, the left half stays empty
    im[162:, 480:] = np.repeat(np.repeat(g.integers(60, 200, (63, 80, 1)), 6, 0), 6, 1)
    m = ruler.measure(im)
    ok('10 % white, 20 % black', abs(m['blown'] - 10) < .1 and abs(m['black'] - 20) < .1,
        '%.1f and %.1f' % (m['blown'], m['black']))
    # 11 x 20 fields of 48 pixels: 20 above the first border, 20 between both borders, 70 in the left half below are empty
    ok('half of the fields are empty surface', abs(m['empty'] - 50) < .1, '%.1f %%' % m['empty'])
    ok('grey has no colour and no cast', m['colour'] < .5 and abs(m['yellow']) < .5)
    warm = np.full((540, 960, 3), (90, 120, 150), np.uint8)
    ok('warm picture: colour 40 %, yellow cast', abs(ruler.measure(warm)['colour'] - 40) < 1
        and ruler.measure(warm)['yellow'] > 10)


def two_shadow():
    for axis in 'yx':
        sun = np.array([.50, .42, .34])
        dark = sun * 2 ** -1.3 * np.array([.94, 1.0, .94 * 1.2])
        dark *= (sun @ [.2126, .7152, .0722]) * 2 ** -1.3 / (dark @ [.2126, .7152, .0722])
        g = np.random.default_rng(2)
        edge = (540 + 30 * np.sin(np.arange(1920) / 90))[None]
        u = np.clip((np.arange(1080)[:, None] - edge) / 8 + .5, 0, 1)[..., None]
        x = (sun * (1 - u) + dark * u) * (1 + .03 * g.standard_normal((1080, 1920, 1)))
        box = (400, 400, 1500, 680)
        if axis == 'x':
            x = np.pad(x.transpose(1, 0, 2), ((0, 0), (0, 840), (0, 0)), mode='edge')
            box = (400, 400, 680, 1500)
        ev, blue, li, sh, n = ruler.shadow_of(screen(x), box, axis)
        ok('shadow along %s: 1.30 stops darker, 1.20 times bluer' % axis, abs(ev - 1.3) < .04 and abs(blue - 1.2) < .03,
            'found %.2f and %.2f at %d places' % (ev, blue, n))


def three_table():
    for k in ruler.KINDS:
        name, R = ruler.reference(k)
        ok('photos of kind %s' % k, len(R) == 9 and all(a <= b <= c for a, b, c in R.values()), name)


def four_row():
    g = np.random.default_rng(3)
    a = np.repeat(np.repeat(g.integers(20, 150, (90, 160, 3)), 6, 0), 6, 1).astype(np.uint8)
    b = np.clip(a.astype(int) + 40, 0, 255).astype(np.uint8)
    for n, im in (('original', a), ('+nothing', a), ('+lamp', b)):
        cv2.imwrite('%s/%s.png' % (D, n), im)
    r = subprocess.run([sys.executable, moviekit.skill('look', 'scripts', 'row.py'), D + '/row.jpg', D + '/original.png',
            D + '/+nothing.png', D + '/+lamp.png', '--like', 'hall'], capture_output=True, text=True,
        env=moviekit.child_env())
    t = r.stdout
    ok('a change that did not arrive is named', '+nothing.png: EQUAL' in t and '+lamp.png: differs' in t, r.stderr[-300:])
    ok('every picture is counted against the photos', t.count('of 9 as in real photos') == 3)
    page = cv2.imread(D + '/row.jpg')
    ok('the page is there', page is not None and page.shape[1] > 1500)


if __name__ == '__main__':
    one_numbers()
    two_shadow()
    three_table()
    four_row()
    shutil.rmtree(D, ignore_errors=True)
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    sys.exit(bool(bad))
