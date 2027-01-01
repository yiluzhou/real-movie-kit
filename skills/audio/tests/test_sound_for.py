"""Do the parts of sound_for that need no trained file work: pictures at the right moment, finding sudden sounds, laying
them on wanted moments without a hole?

    python kit.py test test_sound_for              20 s, no graphics card; must end with ALL RIGHT

With --card, run by the Python of the torch environment (python kit.py where python torch), it also makes 4 s of sound
three times for a drawn ball with known landings: a report without a pass mark.
"""

# kit: runs=python

import sys, os, subprocess, numpy as np, cv2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import sound_for as s
T = moviekit.temp("mm_test_%d" % os.getpid())
os.makedirs(T, exist_ok=True)
FF = moviekit.tool("ffmpeg")
bad = 0


def check(n, ok, v=''):
    global bad
    bad += not ok
    print('TEST %s %-66s %s' % ('ok ' if ok else 'BAD', n, v), flush=True)


HITS = (.75, 1.5, 2.25, 3.0)
q = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '640x360', '-r', '30',
        '-i', '-', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', T + '/ball.mp4'], stdin=subprocess.PIPE)
for k in range(120):  # a ball that lands at the seconds HITS
    t = k / 30
    im = np.full((360, 640, 3), (150, 170, 180), np.uint8)
    im[290:] = (60, 80, 110)
    u = (t / .75) % 1
    cv2.circle(im, (320, int(265 - 180 * 4 * u * (1 - u))), 25, (40, 60, 200), -1, cv2.LINE_AA)
    cv2.putText(im, str(k), (10, 40), 0, 1, (0, 0, 0), 2)
    q.stdin.write(im.tobytes())
q.stdin.close()
q.wait()
A, B, sec = s.frames(T + '/ball.mp4', 0, 4)
check('pictures: 8 and 25 a second',
    A.shape == (32, 384, 384, 3) and B.shape == (100, 224, 224, 3) and abs(sec - 4) < .05, (A.shape, B.shape, sec))
A2, B2, _ = s.frames(T + '/ball.mp4', 1.5, 2)
check('starting later: the right moment',
    np.abs(B2[0].astype(int) - B[37].astype(int)).mean() < 3
    or np.abs(B2[0].astype(int) - B[38].astype(int)).mean() < 3)
A3, _, _ = s.frames(T + '/ball.mp4', 0, 1, box=[.25, .1, .5, .8])
check('a piece of the picture',
    A3.shape == (8, 384, 384, 3) and np.abs(A3[0].astype(int) - A[0].astype(int)).mean() > 2)
g = np.random.default_rng(0)
w = g.normal(0, .001, s.SR * 4)
for h in HITS:
    i = int(h * s.SR)
    w[i:i + 4000] += np.exp(-np.arange(4000) / 900) * g.normal(0, .2, 4000)
o = s.onsets(w)
check('finds sudden sounds within 15 ms', len(o) == 4 and all(abs(a - h) < .015 for (a, _), h in zip(o, HITS)),
    [a for a, _ in o])
check('steady noise has none', not s.onsets(g.normal(0, .1, s.SR * 3)))
want = [.4, 1.1, 1.9, 2.6, 3.4]
m, k = s.move_hits(w, want)
q = s.onsets(m)
check('its hits laid on five wanted moments, within 15 ms',
    len(q) == 5 and all(abs(a - t) < .015 for (a, _), t in zip(q, want)), [a for a, _ in q])
L = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
h = [L(m[int(t * s.SR) + 600:int(t * s.SR) + 6000]) for t in HITS if min(abs(t - v) for v in want) > .3]
check('no hole and no rest where a hit was taken away',
    all(abs(v - L(w[int(.2 * s.SR):int(.6 * s.SR)])) < 3 for v in h), [round(v) for v in h])
check('length unchanged', len(m) == len(w))
x = g.normal(0, .004, s.SR * 6)
T2 = np.arange(.4, 5.8, .63)
for t in T2:
    i = int(t * s.SR)
    l = int(.16 * s.SR)
    x[i:i + l] += np.hanning(l) * g.normal(0, .012, l)
b = s.bumps(x)
check('finds soft scuffing steps too',
    len(b) == len(T2) and all(abs((a + c) / 2 / s.SR - t - .08) < .04 for (a, c, _), t in zip(b, T2)),
    (len(b), len(T2)))
if '--card' in sys.argv:
    E = s.Ear()  # a report, no pass mark: nine sounds in four seconds lie near everything by chance
    for k in range(3):
        w = E.hear(T + '/ball.mp4', 0, 4, 'a rubber ball bounces on a wooden floor', 'speech, voices, music', k + 1)
        o = [a for a, _ in s.onsets(w)]
        d = [min((abs(a - h) for a in o), default=9) for h in HITS]
        print('   try %d: %d sounds at %s, away from the landings %s s; pure chance would give about %.2f' % (k + 1,
                len(o), [round(a, 2) for a in o], [round(v, 2) for v in d], 4 / (2 * max(len(o), 1))))
    check('it makes sound at all', np.abs(w).max() > .01)
import shutil
shutil.rmtree(T, ignore_errors=True)
print('ALL RIGHT' if not bad else 'WRONG: %d points' % bad)
sys.exit(bad)
