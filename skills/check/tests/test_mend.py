"""Does mend make a lost picture so that one does not see it? A slow move past a thing in front of a far wall.

    python kit.py test test_mend          15 s, processor only; must end with ALL RIGHT
"""

# kit: runs=python

import os
import re
import subprocess
import sys
import tempfile

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

W, H, bad = 960, 540, []
rng = np.random.default_rng(8)


def cloudy(h, w, soft, strong, middle):
    a = cv2.GaussianBlur((rng.random((h, w, 3)) * 255).astype(np.float32), (0, 0), soft)
    return np.clip((a - a.mean()) * strong + middle, 15, 240)


far, near = cloudy(H + 60, W + 120, 3, 6, (120, 140, 150)), cloudy(190, 190, 2, 4, (70, 90, 170))


def say(good, text):
    print('TEST %s  %s' % ('ok ' if good else 'BAD', text))
    good or bad.append(text)


def picture(f):
    """wall glides by 2.5 pixels a picture, a round thing in front of it by 7"""
    a = cv2.warpAffine(far, np.float32([[1, 0, -2.5 * f], [0, 1, -.8 * f]]), (W, H), flags=cv2.INTER_CUBIC)
    m = np.float32([[1, 0, 200 + 7 * f], [0, 1, 170 + 1.5 * f]])
    disc = np.zeros((190, 190), np.float32)
    cv2.circle(disc, (95, 95), 80, 1, -1, cv2.LINE_AA)
    k = cv2.warpAffine(disc, m, (W, H))[..., None]
    return np.clip(a * (1 - k) + cv2.warpAffine(near, m, (W, H), flags=cv2.INTER_CUBIC) * k, 0, 255).astype(np.uint8)


def run(*a):
    r = subprocess.run([sys.executable, moviekit.skill('check', 'scripts', 'mend.py'), *a], capture_output=True,
        text=True, encoding='utf-8')
    if r.returncode:
        sys.exit('WRONG: ' + r.stderr[-900:])
    return r.stdout.strip()


read = lambda p: cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR).astype(float)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    T = {f: picture(f) for f in range(1, 11)}
    for f, im in T.items():
        cv2.imencode('.png', im)[1].tofile('%s/%04d.png' % (d, f))
    t = run('test', d, '5')
    numbers = re.search(r'out: ([\d.]+) of 255.*?repeated: ([\d.]+).*?mix: ([\d.]+)', t)
    own, repeated, mix = (float(v) for v in numbers.groups())
    say(own < 1.6 and own < .5 * min(repeated, mix), 'its own test: %.2f of 255 off; repeated %.2f, mixed %.2f' % (
            own, repeated, mix))
    cv2.imencode('.png', T[5] * 0)[1].tofile(d + '/0005.png')
    run('make', d, '5')
    e = np.abs(read(d + '/0005.png') - T[5])[20:-20, 20:-20]
    say(e.mean() < 1.6 and np.percentile(e, 99) < 14, 'a black picture made again: %.2f of 255 off, 99 %% below %.1f'
        % (e.mean(), np.percentile(e, 99)))
    say(read(d + '/0005_spoiled.png').max() == 0, 'the old one is kept as _spoiled')
    os.remove(d + '/0007.png')
    os.remove(d + '/0008.png')
    run('make', d, '7,8')
    e = [np.abs(read('%s/%04d.png' % (d, f)) - T[f])[20:-20, 30:-30].mean() for f in (7, 8)]
    say(max(e) < 2.5, 'two missing in a row: %.2f and %.2f off' % tuple(e))
    for f in range(6, 11):                                                # a cut before picture 6
        cv2.imencode('.png', 255 - T[f])[1].tofile('%s/%04d.png' % (d, f))
    os.remove(d + '/0006.png')
    say('different shots' in run('make', d, '6') and not os.path.exists(d + '/0006.png'), 'refuses across a cut')
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.exit(bool(bad))
