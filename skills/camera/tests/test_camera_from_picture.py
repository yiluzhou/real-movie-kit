"""Does camera_from_picture find a camera that is known? OpenCV draws the points, the tool has to find the camera again.

    python kit.py test test_camera_from_picture          3 s; must end with ALL RIGHT
"""

# kit: runs=python

import json
import os
import re
import subprocess
import sys
import tempfile

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

W, H, bad = 1920, 1080, []
P, LOOK, FOV, ROLL = np.array([.82, .95, 1.15]), np.array([1.35, 4.0, .90]), 58.0, .7
KEYS, TURN = np.array([1.25, 2.3]), 24.0                                  # where the keyboard really lies


def say(good, text):
    print('TEST %s  %s' % ('ok ' if good else 'BAD', text))
    good or bad.append(text)


def pixels(X):
    """the judge: OpenCV's own projection"""
    f = (LOOK - P) / np.linalg.norm(LOOK - P)
    r = np.cross(f, (0, 0, 1))
    r /= np.linalg.norm(r)
    u, a = np.cross(r, f), np.radians(ROLL)
    r, u = r * np.cos(a) + u * np.sin(a), u * np.cos(a) - r * np.sin(a)
    R = np.stack([r, -u, f])
    k = W / 2 / np.tan(np.radians(FOV) / 2)
    K = np.array([[k, 0, W / 2], [0, k, H / 2], [0, 0, 1]])
    return cv2.projectPoints(np.asarray(X, float), cv2.Rodrigues(R)[0], -R @ P, K, None)[0].reshape(-1, 2)


FIXED = {'left corner': (-.7, 6, .2), 'right corner': (4.2, 6, 2.1), 'door top': (2.2, 6, 2.03), 'sill': (.1, 5.2, .9),
    'table near': (.85, 2.2, .75), 'table far': (1.9, 3.1, .75), 'lamp': (2.4, 4.0, 1.8), 'floor mark': (1.7, 4.3, 0),
    'picture': (1.2, 6, 1.6), 'chair': (2.9, 4.6, .45)}
BOARD = np.array([(-.07, .222, .024), (-.07, -.222, .024), (.07, .222, .03), (.07, -.222, .03)])      # ahead, left, up
a = np.radians(TURN)
ON = [(KEYS[0] + np.cos(a) * f - np.sin(a) * l, KEYS[1] + np.sin(a) * f + np.cos(a) * l, .75 + z) for f, l, z in BOARD]
A, B = pixels(list(FIXED.values())), pixels(ON)
say(all(0 < x < W and 0 < y < H for x, y in [*A, *B]), 'all marked points lie in the picture')
fixed = [dict(name=n, xyz=list(v), px=[round(float(q), 1) for q in p]) for (n, v), p in zip(FIXED.items(), A)]
fixed[0]['px'][1] = None                                                  # a wall corner: only left or right
task = dict(image='photo.png', guess=dict(p=[1.05, .75, 1.3], look=[1.2, 4.2, .8], fov=62), fixed=fixed,
    objects=[dict(name='keyboard', at=[1.15, 2.4], turn=14, z=.75,
            points=[[list(map(float, q)), [round(float(v), 1) for v in p]] for q, p in zip(BOARD, B)])])


def run(T, folder, *more):
    json.dump(T, open(os.path.join(folder, 'task.json'), 'w'))
    r = subprocess.run([sys.executable, moviekit.skill('camera', 'scripts', 'camera_from_picture.py'),
            os.path.join(folder, 'task.json'), *more], capture_output=True, text=True, encoding='utf-8')
    if r.returncode:
        sys.exit('WRONG: ' + r.stderr[-800:])
    return r.stdout, json.loads(re.search(r'(?m)^camera: (.*)$', r.stdout)[1])


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    cv2.imencode('.png', np.full((H, W, 3), 90, np.uint8))[1].tofile(os.path.join(d, 'photo.png'))
    drawn = os.path.join(d, 'check.jpg')
    out, c = run(task, d, '--draw', drawn, '--drop')
    off = np.linalg.norm(np.array(c['p']) - P)
    say(off < .03, 'eye point right to %.0f mm (the guess was 34 cm off)' % (1000 * off))
    f = np.array(c['look']) - c['p']
    wrong = np.degrees(np.arccos(f @ (LOOK - P) / np.linalg.norm(f) / np.linalg.norm(LOOK - P)))
    say(wrong < .5 and abs(c['fov'] - FOV) < .6 and abs(c['roll'] - ROLL) < .3,
        'direction %.2f degrees off, lens %.2f, tilt %.2f' % (wrong, c['fov'] - FOV, c['roll'] - ROLL))
    found = re.search(r'keyboard stands at x ([-\d.]+), y ([-\d.]+), turned ([-\d.]+)', out)
    x, y, t = (float(v) for v in found.groups())
    say(np.hypot(x - KEYS[0], y - KEYS[1]) < .02 and abs(t - TURN) < 2,
        'a thing of which only the size was known: place %.0f mm, turn %.1f degrees off' % (
            1000 * np.hypot(x - KEYS[0], y - KEYS[1]), t - TURN))
    say(float(re.search(r'largest ([\d.]+) %', out)[1]) < .3 and 'marked wrongly' not in out,
        'no good point is suspected')
    say(float(re.search(r'moves by at most (\d+) cm', out)[1]) < 30 and os.path.getsize(drawn) > 5000,
        'steady without each point in turn, drawing made')
    task['fixed'][9]['px'][0] += 160                                      # one point marked wrongly
    out, c = run(task, d)
    names = re.findall(r'(?m)^  (.+?)\s+off by .*marked wrongly', out)
    say(names == ['chair'] and np.linalg.norm(np.array(c['p']) - P) < .05,
        'a wrongly marked point is named (%s), the camera stays right to %.0f mm' % (
            ', '.join(names), 1000 * np.linalg.norm(np.array(c['p']) - P)))
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.exit(bool(bad))
