"""Does rhythm find the cuts, the dead stretch and the moment in which the viewers leave?

    python kit.py test test_rhythm            10 s, no graphics card; must end with ALL RIGHT

A made-up film of 60 s: cuts at 6, 12, 18, 40, 46 and 53 s; from 18 to 40 s nothing moves and the sound stays level; the
audience drops at 30 s.
"""

# kit: runs=python

import os
import re
import shutil
import subprocess
import sys

import cv2
import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")
D = moviekit.temp("test_rhythm")
CUTS, LONG, FPS, W, H = [6, 12, 18, 40, 46, 53], 60, 12, 480, 270
bad = []


def ok(name, good, more=''):
    print('TEST %-4s %s  %s' % ('ok' if good else 'BAD', name, more))
    good or bad.append(name)


g = np.random.default_rng(3)
ground = []
for _ in range(len(CUTS) + 1):
    x = sum(cv2.GaussianBlur(g.standard_normal((H, W + 400, 3)).astype(np.float32), (0, 0), s) * s * k
        for s, k in ((4, 1), (20, 1.5)))
    ground.append(np.uint8(np.clip(g.uniform(70, 180, 3) + 30 * x, 0, 255)))
sr = 16000
t = np.arange(LONG * sr) / sr
# lively sound, but for the dead stretch
sound = .2 * g.standard_normal(len(t)) * np.where((t >= 18) & (t < 40), .1, .02 + np.abs(np.sin(1.7 * t)) ** 6)
sf.write(D + '/s.wav', sound, sr)
q = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '%dx%d' % (W, H), '-r', str(FPS),
        '-i', '-', '-i', D + '/s.wav', '-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'aac',
        D + '/f.mp4'], stdin=subprocess.PIPE)
for i in range(LONG * FPS):
    s = i / FPS
    n = sum(s >= c for c in CUTS)
    u = s - ([0] + CUTS)[n]
    x = 0 if n == 3 else int(30 * u)
    q.stdin.write(ground[n][:, x:x + W].tobytes())
q.stdin.close()
q.wait()
with open(D + '/a.csv', 'w') as f:
    f.write('second,share\n')
    for s in range(0, LONG + 1):
        f.write('%d,%.1f\n' % (s, 100 - .3 * s - 6 * min(1, max(0, (s - 30) / 3))))
r = subprocess.run([sys.executable, moviekit.skill('story', 'scripts', 'rhythm.py'), D + '/f.mp4', D + '/o', '--audience',
        D + '/a.csv'], capture_output=True, text=True, env=moviekit.child_env(cpu=True))
T = r.stdout
ok('six cuts', ', 6 cuts,' in T, T.split('\n')[0] or r.stderr[-400:])
ok('first cut at 6 s', 'first cut at 0:06.0' in T)
m = re.search(r'nothing new for 8 s or more: (\d+):([\d.]+) to (\d+):([\d.]+)$', T, re.M)
a, b = (60 * int(m[1]) + float(m[2]), 60 * int(m[3]) + float(m[4])) if m else (0, 0)
ok('one dead stretch, 18 to 40 s', abs(a - 18) < .8 and abs(b - 40) < .8, '%.1f to %.1f' % (a, b))
m = re.search(r'more leave than usual at: (\d+):([\d.]+) \(', T)
ok('viewers leave at 30 s', bool(m) and abs(60 * int(m[1]) + float(m[2]) - 30) < 2, T.strip().split('\n')[-2])
ok('both pages are there', all(os.path.exists(D + '/o_' + n) for n in ('opening.jpg', 'curve.png')))
shutil.rmtree(D, ignore_errors=True)
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.exit(bool(bad))
