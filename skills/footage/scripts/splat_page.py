"""Writes one web page, without internet, in which one walks through a place of splats, on a PC or a phone (WebGL 2).

    python kit.py run splats page PLACE.ply OUT.html --at x,y,z --to x,y,z ["Title"] [--most 80000]
    splat_page.page(ply, out, at, to, title, most=0, way=None, text="...", box=None)         in your own script

    way     [(x, y, z, yaw, pitch)], the places of a round tour
    box     (x0, y0, x1, y1), in which one may walk
    most    at most so many spots: 79,000 make a file of 2.3 MB and 60 pictures a second on a PC

The colours do not change with the direction here: shine on a floor looks a little duller than in `splats shoot`.
The way of drawing (packed numbers in a texture, a sorter in the background, soft ellipses from front to back) is that
of "splat" by Kevin Kwok (MIT). The page itself: splat_page.html beside this file.
"""

# kit: runs=module-python card=no test=test_splat_page from=splat-viewer
# The shader and the sorter of the page are adapted from splat, https://github.com/antimatter15/splat
# (MIT, Copyright (c) 2023 Kevin Kwok; the terms: LICENSE of that project).

import base64, json, html, numpy as np
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def pack(S):
    from splats import turning, C0
    lo, hi = S['x'].min(0), S['x'].max(0)
    R = turning(S['q'])
    A = R * np.exp(S['s'])[:, None, :]
    V = A @ A.transpose(0, 2, 1)
    six = np.stack([V[:, 0, 0], V[:, 0, 1], V[:, 0, 2], V[:, 1, 1], V[:, 1, 2], V[:, 2, 2]], 1)
    big = float(np.abs(six).max()) / 30000
    big = max(big, 1e-9)
    o = 1 / (1 + np.exp(-S['o']))
    k = np.concatenate([np.clip(S['c'] * C0 + .5, 0, 1), o[:, None]], 1)
    return b''.join([np.round((S['x'] - lo) / np.maximum(hi - lo, 1e-9) * 65535).astype('<u2').tobytes(),
            (six / big).astype('<f2').tobytes(), (k * 255 + .5).astype('u1').tobytes()]), lo, hi, big


def page(ply, out, at, to, title='The place', most=0, way=None, text='Drag to look round. Arrows to walk.', dense=1.5,
    pace=1.1, box=None):
    """way: [(x, y, z, yaw, pitch)] for the round tour; box: (x0, y0, x1, y1) in which one may walk"""
    from splats import load
    S = load(ply)
    o = 1 / (1 + np.exp(-S['o']))
    far = np.linalg.norm(S['x'] - np.median(S['x'], 0), axis=1)
    k = (o > .03) & (far < np.percentile(far, 99.7) * 1.5)
    if most and k.sum() > most:
        w = o * np.exp(S['s']).prod(1) ** (2 / 3)
        k &= w >= np.sort(w[k])[-most]
    S = {q: v[k] for q, v in S.items()}
    raw, lo, hi, big = pack(S)
    d = np.subtract(to, at).astype(float)
    d /= np.linalg.norm(d)
    way = [list(map(float, q)) for q in (way or [])]
    P = np.array([w[:3] for w in way] or [at], float)
    box = box or (*(P.min(0)[:2] - .25), *(P.max(0)[:2] + .25))
    info = dict(n=int(k.sum()), lo=lo.tolist(), hi=hi.tolist(), at=list(map(float, at)),
        yaw=float(np.arctan2(d[1], d[0])), pitch=float(np.arcsin(d[2])), way=way, wa=[float(q) for q in box[:2]],
        wb=[float(q) for q in box[2:]], pace=pace, dense=dense)
    med = float(np.median(np.linalg.norm(S['x'] - np.asarray(at, np.float32), axis=1)))
    with open(moviekit.skill('footage', 'scripts', 'splat_page.html'), encoding='utf-8') as f:
        t = f.read()
    for k, v in dict(TITLE=html.escape(title), TEXT=html.escape(text), INFO=json.dumps(info), NEAR='%.5f' % (.01 * med),
        SHAPE='%.9e' % big, DATA=base64.b64encode(raw).decode()).items():
        t = t.replace('KIT_' + k, v)
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(t)
    print('%d spots, %.1f MB, %s' % (info['n'], os.path.getsize(out) / 1e6, out))
