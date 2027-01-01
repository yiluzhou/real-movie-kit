"""Finds where the camera stood, where it looked and how wide its lens was, from ONE photo or video frame.

Then the same view can be built in Blender: to rebuild a real place, or to put a filmed person into a built set.
You mark points in the picture whose place or size is known.

    python kit.py run camera_from_picture TASK.json [--draw OUT.jpg] [--drop]

    --draw OUT.jpg   green ring = the point you marked, red cross = where the found camera sees it
    --drop           solves again without each point in turn; the camera should move less than 0.3 m

    TASK.json        metres, +X east, +Y north, +Z up; pixels of the picture from its upper left corner; null = this
                     direction cannot be judged (a wall corner says only left or right)

    {"image": "photo.jpg",
     "guess":   {"p": [0.8, 0.9, 1.1], "look": [1.2, 3.0, 0.85], "fov": 62},
     "fixed":   [{"name": "wall corner", "xyz": [0, 10.6, 1.8], "px": [430, null]}],
     "objects": [{"name": "keyboard", "at": [0.62, 1.7], "turn": 0, "z": 0.75, "weight": 1,
                  "points": [[[-0.07, 0.222, 0.024], [248, 661]], [[-0.07, -0.222, 0.024], [655, 640]]]}],
     "trust":   {"p": 0.4, "fov": 5, "roll": 2, "at": 0.15, "turn": 12}}

    guess     roughly: eye point, point looked at, horizontal angle of view in degrees
    fixed     things whose place is known
    objects   things of which only the size is known (keyboard 0.44 m, door 2.03 m, American STOP sign 0.76 m). Their
              points are [ahead, left, up] on the thing itself; its place and turn are found too
    trust     optional: how far the guess may be off (metres, degrees)

Good enough: near things within 2 % of the picture's width, far corners within 3 %. At least 6 points, spread over the
picture and over near and far. A point that never fits is usually marked wrongly, or drawn wrongly if the picture comes
from an AI: lower its "weight". Measured with exact points: eye point right to 3 mm, lens to 0.04 degrees. One point 160
pixels wrong: named, and the camera still right to 3 cm in most places; but if it is the ONLY near one, nothing is named
and the camera lands 20 cm beside. So mark two or three near things, and use --drop.
When nothing in the picture has a known size: photo3d (skill footage) estimates lens, height and distances by itself.
"""

# Adapted from match_camera.py and pinhole.py of gary-hometown-3d, https://github.com/garycaogan/gary-hometown-3d
# (MIT, Copyright (c) 2026 Gary)

# kit: runs=python card=no test=test_camera_from_picture from=gary-hometown-3d

import json
import os
import sys

import cv2
import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

SOFT = .012  # errors above 1.2 % of the width count less and less: perhaps a wrong point


def axes(yaw, pitch, roll):
    """yaw from north towards east, pitch up positive -> front, right, up"""
    f = np.array([np.sin(yaw) * np.cos(pitch), np.cos(yaw) * np.cos(pitch), np.sin(pitch)])
    r = np.cross(f, [0, 0, 1.])
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    c, s = np.cos(roll), np.sin(roll)
    return f, r * c + u * s, u * c - r * s


def angles(c):
    d = np.subtract(c['look'], c['p']).astype(float)
    return np.arctan2(d[0], d[1]), np.arctan2(d[2], np.hypot(d[0], d[1])), np.radians(c.get('roll', 0))


def to_pixels(c, X, size):
    w, h = size
    F, R, U = axes(*angles(c))
    d = np.asarray(X, float) - np.asarray(c['p'], float)
    z = np.maximum(d @ F, .02)
    k = w / 2 / np.tan(np.radians(c['fov']) / 2)
    return np.stack([w / 2 + k * (d @ R) / z, h / 2 - k * (d @ U) / z], -1)


def camera(q):
    f = axes(q[3], q[4], 0)[0]
    return dict(p=np.asarray(q[:3]), look=np.asarray(q[:3]) + f * 2, fov=np.degrees(q[6]), roll=np.degrees(q[5]))


def points(T, q):
    rows = [(p['name'], p['xyz'], p['px'], p.get('weight', 1.)) for p in T.get('fixed', [])]
    for i, o in enumerate(T.get('objects', [])):
        x, y, a = q[7 + 3 * i:10 + 3 * i]
        c, s = np.cos(a), np.sin(a)
        rows += [(f"{o['name']}.{k + 1}", [x + c * f - s * l, y + s * f + c * l, o.get('z', 0) + z], px,
                o.get('weight', 1.)) for k, ((f, l, z), px) in enumerate(o['points'])]
    return rows


def errors(T, q):
    rows = points(T, q)
    seen = to_pixels(camera(q), [r[1] for r in rows], T['size'])
    want = np.array([[np.nan if v is None else v for v in r[2]] for r in rows], float)
    return rows, seen, np.nan_to_num(seen - want)


def solve(T):
    g = T['guess']
    q0 = np.array([*g['p'], *angles(g),
            np.radians(g['fov'])]
        + [v for o in T.get('objects', []) for v in (*o['at'], np.radians(o.get('turn', 0)))], float)
    w = T['size'][0]
    s = dict(p=.4, fov=5, roll=2, at=.15, turn=12)
    s.update(T.get('trust', {}))

    def res(q):
        rows, _, e = errors(T, q)
        W = np.array([r[3] for r in rows])[:, None]
        r = [(e / (w * SOFT) * W).ravel(), (q[:3] - q0[:3]) / s['p'] * .3,
            [(q[6] - q0[6]) / np.radians(s['fov']) * .3, q[5] / np.radians(s['roll']) * .3]]
        for i in range(len(T.get('objects', []))):
            k = 7 + 3 * i
            r += [(q[k:k + 2] - q0[k:k + 2]) / s['at'] * .3, [(q[k + 2] - q0[k + 2]) / np.radians(s['turn']) * .3]]
        return np.concatenate([np.ravel(x) for x in r])
    return least_squares(res, q0, loss='soft_l1').x


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    T = json.load(open(sys.argv[1], encoding='utf-8'))
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    p = T['image'] if os.path.isabs(T['image']) else os.path.join(base, T['image'])
    im = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)
    T['size'] = im.shape[1::-1]
    q = solve(T)
    c = camera(q)
    w, h = T['size']
    rows, seen, e = errors(T, q)
    size = np.linalg.norm(e, axis=1) / w * 100
    for r, x, s in zip(rows, e, size):
        print('  %-18s off by %+5.0f, %+5.0f pixels  %.1f %%%s' % (r[0], x[0], x[1], s,
                '   <- marked wrongly?' if s > 4 else ''))
    print('middle error %.1f %% of the width, largest %.1f %%' % (np.median(size), size.max()))
    r = lambda v: [round(float(x), 3) for x in v]
    print('camera:',
        json.dumps(dict(p=r(c['p']), look=r(c['look']), fov=round(float(c['fov']), 2),
                roll=round(float(c['roll']), 2))))
    for i, o in enumerate(T.get('objects', [])):
        x, y, a = q[7 + 3 * i:10 + 3 * i]
        print('  %s stands at x %.3f, y %.3f, turned %.1f degrees' % (o['name'], x, y, np.degrees(a)))
    print(
        'in Blender:\n  from mathutils import Vector, Quaternion; import math\n  cam.data.sensor_fit = "HORIZONTAL"; cam.data.angle = math.radians(%.3f); cam.location = %s; cam.rotation_mode = "QUATERNION"\n  cam.rotation_quaternion = (Vector(%s) - cam.location).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(%.3f))\n  scene.render.resolution_x, scene.render.resolution_y = %d, %d' % (
            c['fov'], tuple(r(c['p'])), tuple(r(c['look'])), c['roll'], w, h))
    if '--draw' in sys.argv:
        for row, at in zip(rows, seen):
            u, v = [int(at[k] if row[2][k] is None else row[2][k]) for k in (0, 1)]
            a, b = int(at[0]), int(at[1])
            cv2.line(im, (u, v), (a, b), (255, 255, 255), 1, cv2.LINE_AA)
            cv2.circle(im, (u, v), 7, (80, 255, 80), 2, cv2.LINE_AA)
            cv2.drawMarker(im, (a, b), (60, 60, 255), cv2.MARKER_TILTED_CROSS, 13, 2, cv2.LINE_AA)
        out = sys.argv[sys.argv.index('--draw') + 1]
        cv2.imencode('.jpg', im, [1, 92])[1].tofile(out)
        print('drawn:', out)
    if '--drop' in sys.argv:
        P = [camera(solve({**T, 'fixed': T['fixed'][:i] + T['fixed'][i + 1:]}))['p']
            for i in range(len(T.get('fixed', [])))]
        print('without one point each time the camera moves by at most %.0f cm%s' % (np.ptp(P, axis=0).max() * 100,
                '' if np.ptp(P, axis=0).max() < .3 else ': too few points, or all in one corner'))


if __name__ == '__main__':
    main()
