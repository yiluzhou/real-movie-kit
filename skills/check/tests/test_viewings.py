"""Does viewings.py find what is wrong in time? A small film with known faults, and the same one without.

    python kit.py test test_viewings          25 s, processor only; must end with ALL RIGHT
    python kit.py run test_viewings FOLDER    keeps films and pages there, to look at them
"""

# kit: runs=python

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

OUT = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
FF = moviekit.tool("ffmpeg")
os.makedirs(OUT, exist_ok=True)
W, H, FPS, N = 960, 540, 60, 360
rng = np.random.default_rng(4)
big = cv2.GaussianBlur((rng.random((H + 60, W + 60, 3)) * 255).astype(np.uint8), (0, 0), 5)
big = np.clip((big.astype(float) - 127) * 5 + 120, 20, 230).astype(np.uint8)
ball = cv2.GaussianBlur((rng.random((90, 90, 3)) * 255).astype(np.uint8), (0, 0), 3)
ball = np.clip((ball.astype(float) - 127) * 6 + 90, 0, 255).astype(np.uint8)


def film(name, bad):
    p = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '%dx%d' % (W, H),
            '-r', str(FPS), '-i', '-', '-i', os.path.join(OUT, name + '.wav'), '-c:v', 'libx264', '-crf', '14',
            '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', os.path.join(OUT, name + '.mp4')],
        stdin=subprocess.PIPE)
    for f in range(N):
        # slow camera, no whole-pixel steps
        u = f / N
        im = cv2.warpAffine(big, np.float32([[1, 0, -30 * u], [0, 1, -20 * u]]), (W, H), flags=cv2.INTER_CUBIC)
        x = 150 + 300 * (3 * u ** 2 - 2 * u ** 3)
        y = 260 + 20 * math.sin(f / 25)
        # the ball jumps
        if bad and f >= 150:
            x += 26
        m = np.float32([[1, 0, x], [0, 1, y]])
        al = cv2.warpAffine(np.float32(np.pad(np.ones((86, 86)), 2)), m, (W, H))[..., None]
        im = (im * (1 - al) + cv2.warpAffine(ball, m, (W, H), flags=cv2.INTER_CUBIC) * al).astype(np.uint8)
        t = f / FPS
        # these hands know 24 pictures a second
        if bad:
            t = math.floor(t * 24) / 24
        hx, hy = 740 + 60 * math.sin(t * 5), 380 + 40 * math.cos(t * 7)
        q = lambda *v: tuple(int(round(z * 16)) for z in v)
        cv2.ellipse(im, q(hx, hy), q(46, 26), 20, 0, 360, (90, 130, 200), -1, cv2.LINE_AA, 4)
        cv2.ellipse(im, q(hx - 20, hy + 6), q(14, 8), 0, 0, 360, (40, 60, 120), -1, cv2.LINE_AA, 4)
        # a lamp blinks for one picture
        if bad and f == 220:
            im[60:120, 600:680] = np.clip(im[60:120, 600:680].astype(int) + 70, 0, 255)
        # a sign falls down: with its sound in the good film
        if f >= 270:
            cv2.rectangle(im, (330, 30), (460, 130), (30, 30, 200), -1)
        p.stdin.write(im.tobytes())
    p.stdin.close()
    p.wait()


def wav(name, times):
    import wave
    a = .004 * np.random.default_rng(1).standard_normal(48000 * N // FPS)
    for t in times:
        i = int(t * 48000)
        n = 9000
        a[i:i
            + n] += .6 * np.exp(-np.arange(n) / 1500) * np.random.default_rng(2).standard_normal(n)[:len(a[i:i + n])]
    with wave.open(os.path.join(OUT, name + '.wav'), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes((np.clip(a, -1, 1) * 32000).astype(np.int16).tobytes())


def run(name, bad, bang):
    wav(name, [bang])
    film(name, bad)
    r = subprocess.run([sys.executable, moviekit.skill('check', 'scripts', 'viewings.py'), os.path.join(OUT, name + '.mp4'),
            os.path.join(OUT, name), '--subject', '0.20,0.47,0.10,0.18@0:01.5'], capture_output=True, text=True,
        encoding='utf8')
    return '---- %s\n%s%s' % (name, r.stdout[-1800:],
        r.stderr[-1500:]), json.load(open(os.path.join(OUT, name + '_viewings.json')))


ok = True
with ThreadPoolExecutor(2) as pool:
    (t1, r1), (t2, r2) = pool.map(lambda a: run(*a), [('bad', True, 1.0), ('good', False, 4.5)])
print(t1)
print(t2)


def want(rows, word, t, tol=.06, view=None):
    global ok
    hit = any(word in r['text'] and (t is None or abs(r['time'] - t) <= tol) for r in rows)
    ok &= hit
    print('TEST %s  found: %s %s' % ('ok ' if hit else 'BAD', word, '' if t is None else 'at %.2f s' % t))


r = r1
want(r, 'jumps by', 2.5)
want(r, 'moves with only about 2', None)
want(r, 'blinks for one picture', 220 / 60)
want(r, 'loud sound', 1.0)
want(r, 'nothing is heard', 4.5)
r = r2
for x in r:
    if 'loud sound' not in x['text']:
        ok = False
        print('TEST BAD  false alarm', x)
want(r, 'loud sound', 4.5)
print('ALL RIGHT' if ok else 'WRONG', OUT)
# nothing stays behind, unless there is something to look at
if ok and len(sys.argv) < 2:
    shutil.rmtree(OUT, ignore_errors=True)
