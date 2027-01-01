"""Draws the floor plan of a furnished room with the names of its things, seen from above, 1 m grid, cameras in green.

    python kit.py run room_plan AI57_009 [--out PLAN.jpg] [--box x0,y0,x1,y1] [--low .1] [--high 2.2]

Look at it before you place anybody: the names are the ones room.seat(), room.near() and room.group() want. Beside the
picture lies a .json with every thing and its corners. --box: only this piece, metres; --low, --high: only things
between these heights. Left out: a room has to be unpacked (room_unpack), not built. Names are the maker's own (Hoker
= bar stool).
"""

# kit: runs=python card=no from=evermotion-rooms

import sys, os, json, re, numpy as np, cv2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import room_list

if len(sys.argv) < 2:
    sys.exit(__doc__)
a = sys.argv
g = lambda k, d: a[a.index(k) + 1] if k in a else d
R = room_list.folder(a[1])
d = json.load(open(f'{R}/plain/room.json', encoding='utf8'))
C = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
L = []
low, high = float(g('--low', .1)), float(g('--high', 2.2))
for q in d['scene']:
    if q['tag'] == 'shape' and q['type'] == 'packed':
        s = d['shapes'][q['v']['index']]
        M = C @ np.array(q['v']['to_world'])
        b = np.array(s['box'])
        P = np.array([[b[i >> 0 & 1, 0], b[i >> 1 & 1, 1], b[i >> 2 & 1, 2], 1] for i in range(8)]) @ M.T
        L.append((s['name'].split('-')[0], P[:, :3].min(0), P[:, :3].max(0), P))
cams = [(np.array(q['v']['to_world']), q['v']['fov']) for q in d['scene'] if q['tag'] == 'sensor']
box = [float(x) for x in g('--box', '').split(',')] if '--box' in a else None
W = [x for x in L if 'Floor' in x[0] or 'floor' in x[0]]
box = box or [min(x[1][0] for x in W) - .3, min(x[1][1] for x in W) - .3, max(x[2][0] for x in W) + .3,
    max(x[2][1] for x in W) + .3]
k = min(1900 / (box[2] - box[0]), 1900 / (box[3] - box[1]))
X = lambda x, y: (int((x - box[0]) * k), int((box[3] - y) * k))
I = np.full((int((box[3] - box[1]) * k), int((box[2] - box[0]) * k), 3), 250, np.uint8)
for v in range(int(box[0]) - 1, int(box[2]) + 2):
    cv2.line(I, X(v, box[1]), X(v, box[3]), (225, 225, 225), 1)
    cv2.putText(I, str(v), (X(v, 0)[0] + 3, 14), 0, .5, (150, 150, 150), 1)
for v in range(int(box[1]) - 1, int(box[3]) + 2):
    cv2.line(I, X(box[0], v), X(box[2], v), (225, 225, 225), 1)
    cv2.putText(I, str(v), (3, X(0, v)[1] - 3), 0, .5, (150, 150, 150), 1)
used = []
out = []
for n, lo, hi, P in sorted(L, key=lambda x: -np.prod((x[2] - x[1])[:2])):
    if hi[2] < low or lo[2] > high or (hi - lo)[:2].max() > 9 or (hi - lo)[:2].max() < .12:
        continue
    h = hi[2]
    c = (200, 170, 120) if h < .6 else (120, 170, 200) if h < 1.2 else (140, 140, 140)
    H = cv2.convexHull(np.array([X(*p[:2]) for p in P], np.int32))
    o = I.copy()
    cv2.fillPoly(o, [H], c)
    I = cv2.addWeighted(o, .45, I, .55, 0)
    cv2.polylines(I, [H], True, (70, 70, 70), 1)
    m = (lo + hi) / 2
    out.append((n, lo.round(2).tolist(), hi.round(2).tolist()))
    x, y = X(m[0], m[1])
    t = re.sub(r'^(AI\d+_\d+_|AM\d+_)', '', n)[:20]
    if (hi - lo)[:2].max() > .28 and not any(abs(x - u) < 60 and abs(y - w) < 11 for u, w in used):
        used.append((x, y))
        cv2.putText(I, t, (x - 4 * len(t) // 2 - 6, y + 4), 0, .36, (20, 20, 160), 1, cv2.LINE_AA)
for i, (M, f) in enumerate(cams):
    M = C @ M
    p = M[:3, 3]
    v = M[:3, 2]
    w = np.degrees(np.arctan2(v[1], v[0]))
    for s in (-.5, .5):
        e = np.radians(w + s * f)
        cv2.line(I, X(p[0], p[1]), X(p[0] + 2.5 * np.cos(e), p[1] + 2.5 * np.sin(e)), (0, 120, 0), 2)
    cv2.putText(I, 'Cam%d' % (i + 1), X(p[0], p[1]), 0, .6, (0, 120, 0), 2)
O = g('--out', R + '/plan.jpg')
cv2.imwrite(O, I, [1, 90])
json.dump(out, open(os.path.splitext(O)[0] + '.json', 'w'))
print(O, 'box', np.round(box, 1), len(out), 'things drawn')
