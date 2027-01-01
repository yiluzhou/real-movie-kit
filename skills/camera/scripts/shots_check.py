"""Says in plain words what a viewer could stumble over in a film, from the numbers that shots_measure wrote.

Covered or cut-off faces, a camera that is too fast, blurred focus, somebody who has vanished from their seat, a bag
that jumps or is gone, people who change sides at a cut, a vehicle that suddenly drives the other way, a sun that jumps.

    python kit.py run shots_check shots.json [more.json ...] [--sheet cuts.jpg] [--film FILM.mp4 | --pictures FOLDER]
        [--text 0.13] [--only s07,s08] [--all] [--json out.json]

    several files   a film that was measured in parts at the same time
    --sheet         the last picture before and the first one after every cut, side by side, with the findings below;
                    the pictures come from --film or --pictures (00000.png ...), without them one gets sketches
    --text 0.13     height of the strip at the bottom that belongs to captions, as a share of the picture: then it finds
                    words that lie over a mouth or a lower lip
    --all           also the small hints (C)

A = very likely a fault, B = look at it, C = a matter of taste. It judges numbers, not pictures: every finding wants one
look at the picture before anything is changed, and an empty list is no proof. The limits are for a calm film that is
sharp from front to back: camera below 0.14 picture widths a second, blur below 4 pixels in the film. It does not see
things that go through each other, what a face expresses, or beauty.
The test has 32 shots with 17 faults built in: all are found, and nothing else.
"""

# kit: runs=python card=no test=test_shots from=ai-video-prompting

import argparse
import collections
import json
import math
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FAST = 0.14  # picture widths a second; more than that smears at 24 pictures a second
# height of the head in picture heights: what counts is whether one can read the face, also with a cartoon's big head
SIZES = ((1.0, 'extreme close-up'), (0.55, 'close-up'), (0.33, 'medium close'), (0.20, 'medium'),
    (0.11, 'full figure'), (0.05, 'wide'), (0.0, 'very wide'))
ap = argparse.ArgumentParser()
A = ap.add_argument
A('json', nargs='+')
A('--sheet', default='')
A('--pictures', default='')
A('--film', default='')
A('--text', type=float, default=0.0)
A('--only', default='')
A('--all', action='store_true')
A('--json', dest='out', default='')
A('--width', type=int, default=3840)
a = ap.parse_args()
P_ = [json.load(open(q, encoding='utf-8')) for q in a.json]
D = P_[0]
FPS, S = D['fps'], sorted({s['id']: s for q in reversed(P_) for s in q['shots']}.values(), key=lambda s: s['f0'])
F = []  # (severity, shot, place in time, text)
say = lambda sev, shot, f, text: F.append((sev, shot, f, text))
clock = lambda f: '%d:%04.1f' % (f / FPS // 60, f / FPS % 60)
deg = math.degrees
ang = lambda u, v: deg(math.acos(max(-1,
            min(1, float(np.dot(u, v)) / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-12)))))


def view(s, i, p):
    """Where a world point lies in the picture i of the shot: x, y from 0 to 1 (0 = left, bottom) and its depth."""
    L, R, lens = np.array(s['cam']['L'][i]), np.array(s['cam']['R'][i]), s['cam']['lens'][i]
    q = (np.asarray(p, float) - L) @ R
    z = -q[2]
    k = lens / max(z, 1e-6)
    return 0.5 + q[0] * k / s['sensor'][0] - s['shift'][0], 0.5 + q[1] * k / s['sensor'][1] - s['shift'][1] * s[
        'sensor'][0] / s['sensor'][1], z


def people(s, K):
    """Everybody at one look: place in the picture, share of the picture height, turn of the head, what is covered."""
    i = K['f'] - s['f0']
    eye = np.array(s['cam']['L'][i])
    lens = s['cam']['lens'][i]
    out = {}
    for n, p in K['people'].items():
        x, y, z = view(s, i, p['c'])
        if z <= 0.02:
            continue
        to = eye - np.array(p['c'])
        head = 2 * p['r'] * lens / z / s['sensor'][1]
        w = head / 2 / D['aspect']
        turn = ang(p['fw'], to)
        out[n] = dict(x=x, y=y, z=z, head=head, w=w, fig=p['tall'] * lens / z / s['sensor'][1], turn=turn,
            up=deg(math.asin(max(-1, min(1, to[2] / np.linalg.norm(to))))), at=np.array(p['c']), cov=p['covered'],
            inside=-0.02 < x < 1.02 and -0.02 < y < 1.02)
        out[n]['mouth'], out[n]['lip'] = (view(s, i,
                p[k] if k in p else np.array(p['c']) + (0.9 * np.array(p['fw']) - h * np.array(p['up'])) * p['r'])[1]
            for k, h in (('mouth', 0.50), ('lip', 0.62)))
        out[n]['seen'] = out[n]['inside'] and p['covered'] is not None and sum(not v
            for v in p['covered'].values()) >= 2
    return out


def travel(s):
    """What the camera does: growth of the subject, way across the picture, turn round the subject, and its speed in widths a second at every picture."""
    L, R, lens = np.array(s['cam']['L']), np.array(s['cam']['R']), np.array(s['cam']['lens'])
    n = len(L)
    rides = False
    if n > 3 and all(K.get('with') for K in s['looks']):
        at = np.array([K['f'] - s['f0'] for K in s['looks']])
        M = np.array([K['with'] for K in s['looks']])
        M[:, :3, :3] = np.eye(3) if max(ang(M[k, :3, 0], M[k + 1, :3, 0]) for k in range(len(M) - 1)) > 40 else M[:,
            :3, :3]
        inv = np.linalg.inv(M)
        Q = np.einsum('kij,kj->ki', inv[:, :3, :3], L[at]) + inv[:, :3, 3]
        U = inv[:, :3, :3] @ R[at]
        way = lambda P: np.linalg.norm(np.diff(P, axis=0), axis=1).sum()
        # the camera drives along: seen from the thing in the middle of the picture it hardly moves
        if way(M[:, :3, 3]) > 0.5 and way(Q) < 0.4 * way(L[at]):
            rides = True
            L = np.stack([np.interp(np.arange(n), at, Q[:, k]) for k in range(3)], 1)
            R = np.stack([np.interp(np.arange(n), at, U.reshape(-1, 9)[:, k]) for k in range(9)], 1).reshape(-1, 3, 3)
            R /= np.linalg.norm(R, axis=1, keepdims=True)
    fl = lens / s['sensor'][0]
    q = [k['ahead'] for k in s['looks'] if k['ahead']]
    main = [min((p['z'] for p in people(s, k).values() if p['seen']), default=None) for k in s['looks']]
    m = [x for x in main if x]
    far = float(np.median(m or q or [5.0]))
    r, u, w = R[:, :, 0], R[:, :, 1], -R[:, :, 2]
    if n < 3:
        return dict(name='still', speed=np.zeros(n), D=far, two=False)
    dL, dw = np.gradient(L, axis=0), np.gradient(w, axis=0)
    pan, tilt = (dw * r).sum(1) * fl, (dw * u).sum(1) * fl
    side, rise, push = (dL * r).sum(1) / far * fl, (dL * u).sum(1) / far * fl, (dL * w).sum(1) / far
    zoom = np.gradient(np.log(lens))
    smooth = lambda x: np.convolve(np.pad(x, 6, mode='edge'), np.ones(13) / 13, 'valid') if n > 13 else x
    near = np.hypot(smooth(pan + side), smooth(tilt + rise)) * FPS
    back = np.hypot(smooth(pan), smooth(tilt)) * FPS
    edge = 0.5 * np.abs(smooth(push + zoom)) * FPS
    t = lambda x: float(x.sum())
    grow = math.exp(t(push))
    zf = math.exp(t(zoom))
    P0, P1 = (L[k] + w[k] * far for k in (0, -1))
    mid = (P0 + P1) / 2
    az = [math.atan2(*(L[k] - mid)[[1, 0]]) for k in (0, -1)]
    orbit = deg((az[1] - az[0] + math.pi) % (2 * math.pi) - math.pi)
    M = [(abs(math.log(grow)) / 0.06, ('push in x%.2f' if grow > 1 else 'pull back x%.2f') % grow),
        (abs(math.log(zf)) / 0.06, ('zoom in x%.2f' if zf > 1 else 'zoom out x%.2f') % zf),
        (abs(t(pan + side)) / 0.06,
            '%s %s %.2f' % ('pan' if abs(t(pan)) > abs(t(side)) else 'glide',
                'right' if t(pan + side) > 0 else 'left', abs(t(pan + side)))),
        (abs(t(tilt + rise)) / 0.05,
            '%s %s %.2f' % ('tilt' if abs(t(tilt)) > abs(t(rise)) else 'rise', 'up' if t(tilt + rise) > 0 else 'down',
                abs(t(tilt + rise)))),
        (abs(orbit) / 10 if np.linalg.norm(P1 - P0) < 0.5 * far else 0, 'orbit %d deg' % round(orbit))]
    M = sorted(M, reverse=True)
    big = [x for k, x in M if k >= 1]
    return dict(name=('drives along, ' if rides else '') + (' + '.join(big[:2]) or 'still'),
        speed=np.maximum(near, back) + edge * 0, near=near, back=back, edge=edge, D=far,
        two=len([k for k, _ in M if k >= 2.5]) >= 2, L=L, w=w, r=r)


def blur(s, i, d):
    """Diameter of the blur circle in pixels of the film for a thing at the distance d."""
    if s['cam']['focus'] is None or not s['fstop']:
        return 0.0
    f, foc = s['cam']['lens'][i] / 1000, max(s['cam']['focus'][i], 0.05)
    return f * f / (s['fstop'] * max(foc - f, 1e-4)) * abs(d - foc) / d / (s['sensor'][0] / 1000) * a.width


T, told = {}, set()
for s in S:  # ---------------- every shot for itself
    sid, f0 = s['id'], s['f0']
    W = [people(s, K) for K in s['looks']]
    c = travel(s)
    n = len(W)
    names = list(dict.fromkeys(k for w in W for k in w))
    score = {
        k: float(
            np.mean([(w[k]['head'] * (1.0 if w[k]['turn'] < 75 else 0.5) * (1 - min(abs(w[k]['x'] - 0.5), 0.5)))
                    if k in w and w[k]['seen'] else 0 for w in W])) for k in names}
    main = max(score, key=score.get) if score and max(score.values()) > 0 else None
    q = [w[main] for w in W if main in w] if main else []
    near = float(np.median([x['head'] for x in q])) if q else 0
    up = float(np.median([x['up'] for x in q])) if q else deg(math.asin(max(-1,
                min(1, float(-c['w'][len(c['w']) // 2][2]))))) if 'w' in c else 0
    turn = float(np.median([x['turn'] for x in q])) if q else None
    T[sid] = dict(W=W, c=c, main=main, size=next(t for k, t in SIZES if near >= k) if main else 'no face', head=near,
        angle='from the top' if up > 55 else 'high' if up > 20 else 'low' if up < -12 else 'eye level',
        side='' if turn is None else 'front' if turn < 30 else 'three-quarter' if turn < 65 else 'profile'
        if turn < 115 else 'back', up=up)
    big = max([x['head'] for w in W for x in w.values() if x['seen']] or [0])
    for k in names:
        # part: also a head of which only a piece is in the picture
        X = [w[k] for w in W if k in w and w[k]['inside']]
        part = [w[k] for w in W if k in w and -0.7 * w[k]['w'] < w[k]['x'] < 1 + 0.7 * w[k]['w'] and 0 < w[k]['y'] < 1
            + 0.35 * w[k]['head']]
        head = float(np.median([x['head'] for x in X or part])) if X or part else 0
        if not head or head < 0.07:
            continue
        # far in front of the face: they are simply behind something
        look = [x for x in X if x['turn'] < 75 and x['cov'] is not None]
        shut = [x for x in look if all(x['cov'].values()) and min(v[1] for v in x['cov'].values()) > 4]
        if len(shut) >= 0.8 * n:
            say('C', sid, f0, '%s is hidden the whole time, behind %s' % (k, shut[0]['cov']['nose'][0].split('.')[0]))
            continue
        for spots, word in ((('eyeL', 'eyeR'), 'eyes'), (('mouth',), 'mouth')):
            hid = [x for x in look if all(x['cov'][q] for q in spots)]
            by = collections.Counter(x['cov'][q][0].split('.')[0] for x in hid for q in spots).most_common(1)
            who = by[0][0] if by else ''
            other = any(who.startswith(q + '_') for q in names if q != k)
            mine = who.startswith('own ')
            if len(hid) >= max(2, 0.4 * n):
                say('C' if head < 0.6 * big and not mine else 'A' if len(hid) >= 0.8 * n and head > 0.14 and not other
                    else 'B' if head > (0.22 if other else 0.10) or (mine and head > 0.08) else 'C', sid, f0,
                    "%s's %s cannot be seen in %d of %d looks, covered by %s" % (k, word, len(hid), n, by[0][0]))
        flat = [x for x in X if 79 < x['turn'] < 101]
        if head > 0.16 and len(flat) >= 0.6 * n:
            say('B' if head > 0.25 else 'C', sid, f0,
                '%s is seen in strict profile (%d deg): one eye only, and round cartoon eyes look wrong from there' % (
                    k, np.median([x['turn'] for x in flat])))
        for test, where in ((lambda x: x['x'] < 0.45 * x['w'], 'left'),
            (lambda x: x['x'] > 1 - 0.45 * x['w'], 'right'), (lambda x: x['y'] > 1 - 0.30 * x['head'], 'upper')):
            cut = [x for x in part if test(x) and x['turn'] < 100]
            if len(cut) >= 0.6 * n and (where != 'upper' or head < 0.75):
                say('B' if head > 0.12 else 'C', sid, f0,
                    "the %s edge of the picture cuts through %s's face" % (where, k))
        if a.text and head > 0.1:
            low, lip = ([x for x in X if x['turn'] < 75 and x[q] < a.text and 0.12 < x['x'] < 0.88] for q in ('mouth',
                    'lip'))
            if len(low) >= 0.6 * n:
                say('B', sid, f0, "%s's mouth lies in the strip of the words" % k)
            elif len(lip) >= 0.4 * n:
                say('B' if head > 0.2 else 'C', sid, f0,
                    "the words reach over %s's lower lip when the mouth is open (%d of %d looks, up to %.1f %% of the picture height)" % (
                        k, len(lip), n, 100 * max(a.text - x['lip'] for x in lip)))
    for k in names:
        if not any(w[k]['inside'] for w in W if k in w):
            say('C', sid, f0, '%s takes part in the shot but is never in the picture' % k)
    # who could be seen in the shot before, and whose place is in this picture without them
    gone = collections.defaultdict(list)
    for K in s['looks']:
        for k, (was, spot, r) in K['empty'].items():
            x, y, z = view(s, K['f'] - f0, spot)
            gone[k].append((was, x, 2 * r * s['cam']['lens'][K['f'] - f0] / z / s['sensor'][1]))
    gone = {k: v for k, v in gone.items() if len(v) >= 0.6 * n and np.median([q[2] for q in v]) > 0.05}
    if gone:
        x = [np.median([q[1] for q in v]) for v in gone.values()]
        say('A' if len(gone) > 1 else 'B', sid, f0,
            '%s could be seen in %s; %s in this picture (%s), and nobody is there' % (', '.join(sorted(gone)),
                next(iter(gone.values()))[0][0], 'the same places are' if len(gone) > 1 else 'the same place is',
                ' and '.join(dict.fromkeys('left' if q < 0.33 else 'right' if q > 0.67 else 'middle'
                        for q in sorted(x)))))
    lost = collections.Counter((t, was, who) for K in s['looks'] for t, (was, who) in K.get('lost', {}).items())
    for (t, was, who), k in lost.items():
        k >= 0.6 * n and (t, was) not in told and (told.add((t, was)) or True) and say('B', sid, f0,
            'the %s stood beside %s in %s; %s is still there, the %s is not' % (t, who, was, who, t))
    v = c['speed']
    long = int(0.4 * FPS)
    peak = np.array([v[i:i + long].min() for i in range(max(len(v) - long, 1))]) if len(v) > long else v
    if len(peak) and peak.max() > FAST:
        i = int(peak.argmax())
        say('A' if peak.max() > 1.5 * FAST else 'B', sid, f0 + i,
            'the camera sweeps too fast: %.2f picture widths a second around %s (limit %.2f)' % (v[i:i + long].max(),
                clock(f0 + i), FAST))
    if len(v) > 12:
        jerk = np.abs(v[3:] - v[:-3])
        jerk.max() > 0.10 and say('B', sid, f0 + int(jerk.argmax()),
            'the camera starts or stops with a jolt at %s' % clock(f0 + int(jerk.argmax())))
    if c['two']:
        say('C', sid, f0, 'two camera moves at once: %s' % c['name'])
    if s['cam']['focus'] is not None:
        i = len(v) // 2
        near, back = max((blur(s, w[main]['f'] if 'f' in w[main] else i,
                    w[main]['z']) for w in W if main and main in w), default=0), blur(s, i, 200.0)
        if near > 2:
            say('A', sid, f0, '%s is out of focus: a blur of %.0f pixels in the film' % (main, near))
        if back > 4:
            say('A' if back > 12 else 'B', sid, f0,
                'the background is blurred by %.0f pixels in the film; everything should be sharp from front to back' % back)
    R = np.array(s['cam']['R'][len(v) // 2])
    roll = deg(math.asin(max(-1, min(1, R[2, 0]))))
    if abs(roll) > 2 and abs(R[2, 2]) < 0.9:
        say('C', sid, f0, 'the horizon is tilted by %.0f degrees' % roll)
way, held = {}, {}
for j, (p, s) in enumerate(zip([None] + S[:-1], S)):  # ---------------- every cut
    sid, f0 = s['id'], s['f0']
    B0 = T[sid]['W'][0]
    for n in {k for K in s['looks'] for k in K['things']}:  # which way does the vehicle go across the picture?
        P = [(K['f'], np.array(K['things'][n])) for K in s['looks'] if n in K['things']]
        d = (P[-1][1] - P[0][1]) / max(P[-1][0] - P[0][0], 1) * FPS
        r = np.array(s['cam']['R'][len(s['cam']['R']) // 2])[:, 0]
        k = float(d @ r) / (np.linalg.norm(d) + 1e-9)
        if np.linalg.norm(d) > 0.3 and abs(k) > 0.35:
            if n in way and way[n][0] * k < 0 and len(S) and j - way[n][2] <= 3:
                say('B', sid, f0,
                    'the %s goes to the %s, in %s it went to the %s' % (n, 'right' if k > 0 else 'left', way[n][1],
                        'left' if k > 0 else 'right'))
            way[n] = (k, sid, j)
    H = s.get('holds', {})
    # something in the hand before and after, but not in between
    for n in {k for K in s['looks'] for k in K['people']}:
        now = {x.split('.')[0] for x in H.get(n, [])}
        held.setdefault(n, []).append((j, sid, now))
        Q = held[n][-3:]
        if len(Q) == 3 and Q[2][0] - Q[0][0] == 2 and (Q[0][2] & Q[2][2]) - Q[1][2]:
            say('B', Q[1][1], S[Q[1][0]]['f0'],
                '%s holds %s in %s and in %s, but not here' % (n, ', '.join(sorted((Q[0][2] & Q[2][2]) - Q[1][2])),
                    Q[0][1], Q[2][1]))
    if p is None:
        continue
    pid = p['id']
    same = p['place'] == s['place'] and p['mood'] == s['mood']
    E, G = p['looks'][-1], s['looks'][0]
    # a loose thing that stood beside somebody and is suddenly somewhere else
    for t in E.get('loose', {}) if same else ():
        if t not in G.get('loose', {}):
            continue
        u, w = E['loose'][t]['c'], G['loose'][t]['c']
        shown = all(any(t in K['loose'] and math.dist(K['loose'][t]['c'],
                    q) < 0.3 and K['loose'][t]['seen'] >= 0.2 for K in x['looks']) for x, q in ((p, u), (s, w)))
        far = lambda K, q, k: math.dist(K['people'][k]['c'][:2], q[:2])
        who = min((k for k in E['people'] if k in G['people']), key=lambda k: far(E, u, k), default=None)
        if shown and who and far(E, u, who) < 0.9 and far(G, w, who) > max(1.25,
            far(E, u, who) + 0.6) and math.dist(u, w) > 0.6:
            say('B', sid, f0,
                'the %s stood beside %s at the end of %s (%.1f m) and now stands %.1f m away%s' % (t, who, pid,
                    far(E, u, who), far(G, w, who),
                    (lambda k: ', beside ' + k if k != who else '')(min(G['people'], key=lambda k: far(G, w, k)))))
    A1 = T[p['id']]['W'][-1]
    both = [n for n in A1 if n in B0 and A1[n]['seen'] and B0[n]['seen']]
    if both:
        n = max(both, key=lambda k: min(A1[k]['head'], B0[k]['head']))
        x, y = A1[n], B0[n]
        ratio = float(np.median([B0[k]['head'] / A1[k]['head'] for k in both]))
        e1, e2 = np.array(p['cam']['L'][-1]) - x['at'], np.array(s['cam']['L'][0]) - y['at']
        turned = ang(e1, e2)
        step = lambda k: math.hypot(B0[k]['x'] - A1[k]['x'], (B0[k]['y'] - A1[k]['y']) / D['aspect'])
        moved = step(n)
        group = float(np.median([step(k) for k in both]))
        alike = {k for k in A1 if A1[k]['seen'] and A1[k]['head'] > 0.08} == {k for k in B0 if B0[k]['seen']
            and B0[k]['head'] > 0.08}
        if 0.77 < ratio < 1.3 and turned < 25 and group < 0.15 and alike and min(x['head'], y['head']) > 0.08:
            say('B', sid, f0,
                'the cut from %s can look like a jump: %s has nearly the same size (x%.2f), the camera stands only %.0f degrees further on' % (
                    pid, n if len(both) == 1 else 'everybody', ratio, turned))
        P = [(u,
                v) for i, u in enumerate(both) for v in both[i + 1:] if abs(A1[u]['x'] - A1[v]['x']) > 0.08
            and abs(B0[u]['x'] - B0[v]['x']) > 0.08 and min(A1[u]['head'], A1[v]['head'], B0[u]['head'],
                B0[v]['head']) > 0.08]
        X = [(u, v) for u, v in P if (A1[u]['x'] - A1[v]['x']) * (B0[u]['x'] - B0[v]['x']) < 0]
        if P and len(X) > 0.5 * len(P):
            round_ = ang(np.array(p['cam']['R'][-1])[:, 2], np.array(s['cam']['R'][0])[:, 2]) > 75
            say('B' if same else 'C', sid, f0,
                ('%s change sides at the cut from %s: '
                    + ('the camera has crossed the line between them' if round_ else 'they have changed places')) % (
                    ' and '.join(X[0]) if len(X) == 1 else '%d of %d pairs (%s and %s ...)' % (len(X), len(P), *X[0]),
                    pid))
        if moved > 0.45:
            say('C', sid, f0,
                'the eye has to jump: %s stands %.0f %% of the width further %s than in %s' % (n, 100 * moved,
                    'right' if y['x'] > x['x'] else 'left', pid))
    s1, s2 = p['looks'][-1].get('sun'), s['looks'][0].get('sun')
    if same and s1 and s2:
        d = ang(s1[1:], s2[1:])
        d > 20 and say('B', sid, f0, 'same place, but the sun stands %.0f degrees elsewhere than in %s' % (d, pid))
        k = s2[0] / s1[0]
        (k > 1.6 or k < 0.62) and say('B', sid, f0, 'same place, but the sun is x%.1f as strong as in %s' % (k, pid))
run = 1
for p, s in zip(S, S[1:]):  # ---------------- the whole film
    same = all(T[p['id']][k] == T[s['id']][k] for k in ('size', 'angle', 'side')) and T[s['id']]['main']
    run = run + 1 if same else 1
    if run == 5:
        say('C', s['id'], s['f0'],
            'the fifth shot in a row with the same framing (%s, %s, %s)' % tuple(T[s['id']][k] for k in ('size',
                    'angle', 'side')))
only = set(a.only.split(',')) - {''}
F = [f for f in F if (not only or f[1] in only)]
order = {s['id']: i for i, s in enumerate(S)}
F.sort(key=lambda f: (order[f[1]], f[0]))
print('%-6s %-7s %5s  %-17s %-12s %-14s %-9s %-34s %5s  %s' % ('shot', 'from', 'sec', 'size', 'angle', 'side', 'whom',
        'camera', 'speed', 'place'))
for s in S:
    if only and s['id'] not in only:
        continue
    t = T[s['id']]
    print('%-6s %-7s %5.1f  %-17s %-12s %-14s %-9s %-34s %5.2f  %s' % (s['id'], clock(s['f0']),
            (s['f1'] - s['f0']) / FPS, t['size'], t['angle'], t['side'], t['main'] or '-', t['c']['name'],
            float(np.max(t['c']['speed'])) if len(t['c']['speed']) else 0, ' '.join((s['place'], s['mood']))))
print('\nFINDINGS (A very likely a fault, B look at it%s)' % (', C taste' if a.all
        else '; %d small hints with --all' % sum(f[0] == 'C' for f in F)))
for sev, sid, f, text in F:
    if sev != 'C' or a.all:
        print('%s %-6s %-7s %s' % (sev, sid, clock(f), text))
if not [f for f in F if f[0] != 'C']:
    print('nothing')
c = collections.Counter(T[s['id']]['size'] for s in S)
c = collections.Counter({k: c[k] for k in [t for _, t in SIZES] + ['no face'] if c[k]})
ang_ = collections.Counter(T[s['id']]['angle'] for s in S)
L = [(s['f1'] - s['f0']) / FPS for s in S]
print(
    '\nTHE FILM: %d shots, %.1f to %.1f s, middle %.1f; sizes: %s; angles: %s; %d of %d shots with a still camera' % (
        len(S), min(L), max(L), np.median(L), ', '.join('%s %d' % x for x in c.items()),
        ', '.join('%s %d' % x for x in ang_.most_common()), sum(T[s['id']]['c']['name'].endswith('still') for s in S),
        len(S)))
if a.out:
    json.dump([dict(severity=x[0], shot=x[1], picture=x[2], text=x[3]) for x in F],
        open(a.out, 'w', encoding='utf-8'), indent=1)


def picture(f, W, H):
    from PIL import Image
    if a.pictures:
        for ext in ('png', 'jpg'):
            q = os.path.join(a.pictures, '%05d.%s' % (f, ext))
            if os.path.exists(q):
                im = Image.open(q)
                ext == 'jpg' and im.draft('RGB', (W, H))
                return im.convert('RGB').resize((W, H), Image.LANCZOS)
    if a.film:
        r = subprocess.run([moviekit.tool("ffmpeg"), '-v', 'error', '-ss', '%.4f' % max((f - 0.4) / FPS, 0),
                '-i', a.film, '-frames:v', '1', '-vf', 'scale=%d:%d:flags=area' % (W, H), '-f', 'rawvideo',
                '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
        if len(r) == W * H * 3:
            return Image.frombytes('RGB', (W, H), r)


if a.sheet:
    from PIL import Image, ImageDraw, ImageFont
    from concurrent.futures import ThreadPoolExecutor
    W, H = 300, round(300 / D['aspect'])
    cols = 4
    C = [(p, s) for p, s in zip(S, S[1:]) if not only or p['id'] in only or s['id'] in only]
    font = lambda k: ImageFont.truetype(moviekit.font(), k)
    color = lambda n: tuple(90 + (hash_ >> k) % 150 for k in (0, 5,
            10)) if (hash_ := sum(ord(x) * 7919 ** i for i, x in enumerate(n))) else (200,) * 3
    note = {s['id']: [f for f in F if f[1] == s['id'] and (f[0] != 'C' or a.all)] for s in S}
    cell, tall = 2 * W + 6, H + 96
    with ThreadPoolExecutor(6) as ex:
        P = list(ex.map(lambda q: picture(q, W, H),
                [f for p, s in C for f in (p['f1'] - 1, s['f0'])])) if a.pictures or a.film else [None] * (2 * len(C))
    I = Image.new('RGB', (cols * (cell + 14) + 14, -(-len(C) // cols) * (tall + 12) + 12), (28, 30, 34))
    d = ImageDraw.Draw(I)
    for j, (p, s) in enumerate(C):
        x0, y0 = 14 + j % cols * (cell + 14), 12 + j // cols * (tall + 12)
        for k, (q, K, im) in enumerate(((p, T[p['id']]['W'][-1], P[2 * j]), (s, T[s['id']]['W'][0], P[2 * j + 1]))):
            x = x0 + k * (W + 6)
            im = im or Image.new('RGB', (W, H), (70, 78, 90))
            I.paste(im, (x, y0))
            if not (a.pictures or a.film):
                for n, h in sorted(K.items(), key=lambda t: -t[1]['z']):
                    if h['inside']:
                        r = h['head'] * H / 2
                        u, v = x + h['x'] * W, y0 + (1 - h['y']) * H
                        d.ellipse((max(u - r, x), max(v - r, y0), min(u + r, x + W), min(v + r, y0 + H)),
                            fill=color(n) if h['seen'] else None, outline=color(n), width=2)
                        d.text((max(u - 8, x), max(min(v - 8, y0 + H - 16), y0)), n, font=font(12),
                            fill=(20, 20, 20) if h['seen'] else color(n))
            d.text((x + 2, y0 + H + 1), '%s  %s' % (q['id'], T[q['id']]['size']), font=font(13), fill=(235, 235, 235))
        line, y = '', y0 + H + 20
        for sev, _, _, text in note[s['id']][:3]:
            words, rows = (sev + '  ' + text).split(), ['']
            for w in words:
                rows[-1:] = [rows[-1] + w + ' '] if d.textlength(rows[-1] + w,
                    font=font(12)) < cell - 6 else [rows[-1], w + ' ']
            for r in rows[:2]:
                d.text((x0 + 2, y), r, font=font(12),
                    fill={'A': (255, 120, 100), 'B': (255, 205, 110), 'C': (160, 170, 180)}[sev])
                y += 15
            if y > y0 + tall - 14:
                break
    I.save(a.sheet, quality=88)
    print('look at', a.sheet)
