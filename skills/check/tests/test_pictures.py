"""Do one_picture, flicker and film_vs_pictures find what was built in, and nothing in the good row?

A moving wall with a quick ball, 40 pictures. In one picture a small thing is black, in another the ball is missing.
Then films with a black and with a doubled picture, and walls with a known amount of noise.

    python kit.py test test_pictures          25 s; must end with ALL RIGHT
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

import flicker
import pictures

W, H, N, bad = 640, 360, 40, []
rng = np.random.default_rng(5)
wall = cv2.GaussianBlur((rng.random((H + 80, W + 160, 3)) * 255).astype(np.float32), (0, 0), 7)
wall = np.clip((wall - wall.mean()) * 9 + (120, 135, 150), 30, 225).astype(np.uint8)


def say(good, text):
    print('TEST %s  %s' % ('ok ' if good else 'BAD', text))
    good or bad.append(text)


def picture(f, fault=False):
    im = cv2.warpAffine(wall, np.float32([[1, 0, -1.3 * f], [0, 1, -.6 * f]]), (W, H), flags=cv2.INTER_LINEAR)
    cv2.rectangle(im, (500, 90), (524, 118), (40, 170, 230), -1)                    # a yellow thing that stands still
    if fault and f == 20:
        cv2.rectangle(im, (500, 90), (524, 118), (0, 0, 0), -1)
    if not (fault and f == 33):
        cv2.circle(im, (60 + 11 * f, 250), 22, (50, 40, 200), -1, cv2.LINE_AA)      # a red ball, quick
    return np.clip(im + rng.normal(0, 2, im.shape), 0, 255).astype(np.uint8)


def save(folder, rows, first=1):
    os.makedirs(folder)
    for i, im in enumerate(rows):
        cv2.imencode('.png', im)[1].tofile('%s/%05d.png' % (folder, first + i))
    return folder


def encode(rows, path):
    p = subprocess.Popen([moviekit.tool('ffmpeg'), '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s',
            '%dx%d' % (W, H), '-r', '24', '-i', '-', '-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p', path],
        stdin=subprocess.PIPE)
    p.communicate(b''.join(im.tobytes() for im in rows))
    return path


def run(tool, *a):
    r = subprocess.run([sys.executable, moviekit.skill('check', 'scripts', tool + '.py'), *a], capture_output=True,
        text=True, encoding='utf-8', errors='replace')
    if 'Traceback' in r.stderr:
        sys.exit('WRONG: ' + r.stderr[-900:])
    return r


def spots(source, *more):
    t = run('one_picture', source, *more).stdout
    return [tuple(float(v) for v in q.split()) for q in re.findall(r'(?m)^ *[\d.]+ +\d+  \d+  [\d.]+ [\d.]+$', t)]


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        good, wrong = [picture(f) for f in range(N)], [picture(f, True) for f in range(N)]
        A, B = save(d + '/good', good), save(d + '/bad', wrong)
        # files count from 1, the pictures here from 0
        for name, source, first in (('folder', B, 1), ('film', encode(wrong, d + '/bad.mp4'), 0)):
            S = spots(source, '--sheet', d + '/sheet.jpg')
            two = sorted((int(s[2]) - first, s[3], s[4]) for s in S[:2])
            say([t[0] for t in two] == [20, 33], '%s: the two built-in faults are the strongest spots (%s)' % (name,
                    ', '.join('%d: %.0f' % (s[2], s[0]) for s in S[:4])))
            at = lambda t, x, y: abs(t[1] - x) < .06 and abs(t[2] - y) < .08
            say(len(two) == 2 and at(two[0], .8, .29) and at(two[1], .66, .69), '%s: at the right places' % name)
            rest = max([s[0] for s in S if int(s[2]) - first not in (20, 33)] or [0])
            say(rest < .3 * min(s[0] for s in S[:2]), '%s: nothing else comes near (%.0f)' % (name, rest))
        say(os.path.getsize(d + '/sheet.jpg') > 3000, 'the page is there')
        S = spots(A)
        # noise and the edge of the picture leave 13 to 16; the built-in faults have 76 and 130
        say(not S or S[0][0] < 25, 'good row: nothing that looks like a fault (strongest %.0f)' % (S[0][0] if S else 0))

        r = run('film_vs_pictures', encode(good, d + '/right.mp4'), A)
        say(r.returncode == 0, 'a right film: ' + r.stdout.strip().split('\n')[-1])
        r = run('film_vs_pictures', encode(good[:30] + [good[0] * 0] + good[31:], d + '/black.mp4'), A)
        say(r.returncode == 1 and re.search(r'far from its original: 31$', r.stdout, re.M) is not None,
            'a black picture is named')
        r = run('film_vs_pictures', encode(good[:12] + [good[11]] + good[12:-1], d + '/double.mp4'), A)
        say(r.returncode == 1 and 'neighbour: 13, 14, 15' in r.stdout, 'a doubled picture shifts the rest: from 13 on')

        # noise of known strength on a still wall: middle of |e| = .6745 x s x root(1.5 / 3)
        flat = np.full((H, W, 3), (150, 140, 130), np.float32)
        soft = lambda: cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 14)[..., None] * 100

        def row(patches):
            return [np.clip(flat + rng.normal(0, 4, flat.shape) + (soft() if patches else 0), 0, 255).astype(np.uint8)
                for _ in range(8)]

        q, want = flicker.measure(save(d + '/n4', row(False), 0), 0, 7), .6745 * 4 * .5 ** .5
        say(abs(q['fine'] / want - 1) < .12, 'noise of 4 steps: fine %.2f (calculated %.2f)' % (q['fine'], want))
        p = flicker.measure(save(d + '/z', row(True), 0), 0, 7)
        say(p['blotch'] > 4 * q['blotch'] and abs(p['fine'] / q['fine'] - 1) < .6,
            'crawling patches are told from fine noise: blotch %.2f against %.2f' % (p['blotch'], q['blotch']))
        q = flicker.measure(A, 2, 12)
        say(q['area'] > .3 and q['fine'] < 1.6, 'a moving wall with noise of 2: fine %.2f on %.0f %% of the picture' % (
                q['fine'], 100 * q['area']))
        P = pictures.Pictures(d + '/right.mp4')
        say(len(P.numbers) == N and np.abs(P.read(7).astype(float) - good[7]).mean() < 4, 'the right picture is read')
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    sys.exit(bool(bad))
