"""Does recap take exactly the stretches it was asked for, out of one film and out of a folder with pieces?

    python kit.py test test_recap             7 s, no graphics card; must end with ALL RIGHT

Every second of a made-up film has a grey of its own, so each picture of the recap tells from which second it came.
"""

# kit: runs=python

import json
import os
import shutil
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")
D = moviekit.temp("test_recap")
RATE, W, H, LONG = 24, 640, 360, 40
bad = []


def ok(name, good, more=''):
    print('TEST %-4s %s  %s' % ('ok' if good else 'BAD', name, more))
    good or bad.append(name)


def grey(second):
    return 20 + 5 * int(second)


def film(path, first, last):
    """pictures first..last - 1 of the made-up film"""
    q = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', '%dx%d' % (W, H), '-r',
            str(RATE), '-i', '-', '-c:v', 'libx264', '-crf', '8', '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
    for i in range(first, last):
        q.stdin.write(np.full((H, W), grey(i / RATE), np.uint8).tobytes())
    q.stdin.close()
    assert q.wait() == 0


def pictures(path):
    c = cv2.VideoCapture(path)
    out = []
    while True:
        good, a = c.read()
        if not good:
            return np.array(out)
        out.append(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY))


os.makedirs(D + '/pieces', exist_ok=True)
film(D + '/film.mp4', 0, LONG * RATE)
for a in range(0, LONG, 10):
    film(D + '/pieces/%05d.mkv' % (a * RATE), a * RATE, (a + 10) * RATE)
# the first stretch lies inside one piece, the second runs over the border at 30 s
PLAN = {'rate': RATE, 'dissolve': .5,
    'shots': [{'from': 3.0, 'to': 6.0, 'text': 'First line'}, {'from': 28.0, 'to': 32.0}],
    'card': {'behind': 35.2, 'seconds': 5, 'title': 'Remember',
        'points': [{'at': 1.5, 'text': 'One'}, {'at': 3, 'text': 'Two'}]}}
both = []
for name, source in (('one film', D + '/film.mp4'), ('folder with pieces', D + '/pieces')):
    json.dump(dict(PLAN, film=source), open(D + '/plan.json', 'w'))
    r = subprocess.run([sys.executable, moviekit.skill('edit', 'scripts', 'recap.py'), D + '/plan.json', D + '/out.mp4',
            '--h', '360', '--fps', str(RATE)], capture_output=True, text=True, env=moviekit.child_env(cpu=True))
    P = pictures(D + '/out.mp4') if r.returncode == 0 else np.zeros((0, H, W))
    want = 3 + 4 + 5 - 2 * .5
    ok('%s: %g s long' % (name, want), abs(len(P) / RATE - want) < .1, '%.2f s  %s' % (len(P) / RATE, r.stderr[-300:]))
    if not len(P):
        continue
    # (second of the recap, second of the film); the second stretch begins at 2.5 s
    told = [(t, s, float(np.median(P[int(t * RATE)][:120]))) for t, s in ((.3, 3.3), (1.5, 4.5), (2.4, 5.4), (3.5, 29.0),
            (4.2, 29.7), (5.1, 30.6), (5.9, 31.4))]
    wrong = [q for q in told if abs(q[2] - grey(q[1])) > 2.1]
    ok('%s: every picture comes from the right second' % name, not wrong, wrong or '7 places')
    line = P[int(1.5 * RATE)][300:350].max() - np.median(P[int(1.5 * RATE)])
    ok('%s: a line stands below the first stretch, none below the second' % name, line > 60
        and P[int(4.5 * RATE)][300:350].std() < 2, '%.0f brighter than the picture' % line)
    card = P[int(9.5 * RATE)]
    back = float(np.median(card))
    ok('%s: the card is a dark picture of the film with its words' % name, 10 < back < .5 * grey(35) and card.max() > 200,
        'background %.0f, was %d' % (back, grey(35)))
    both.append(P)
if len(both) == 2:
    n = min(map(len, both))
    ok('both ways give the same recap', np.abs(both[0][:n].astype(float) - both[1][:n]).mean() < 1)
shutil.rmtree(D, ignore_errors=True)
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.exit(bool(bad))
