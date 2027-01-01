"""Writes down what the camera does inside every shot of a film, second by second, and a sheet with one line per shot
to fill in by eye.

`like_this` gives ONE word and the middle speed for a whole shot: a camera that waits for three seconds and then takes
one slow step reads as "push in 0.6 %/s". To make a film like another one, or to check your own slow cameras, one
needs the times.

    python kit.py run camera_path FILM.mp4 OUT [--from 0 --to 90]
            processor only, 48 s of a small film in 25 s
    python kit.py run camera_path --test    made-up shots with known camera moves; ends with ALL RIGHT

    OUT.md, .jpg, .json    as `like_this` writes them
    OUT_path.md            every movement of the camera: from when to when, how far, how fast, how softly it starts
                           and stops
    OUT_watch.md           one line per shot with picture numbers and all measured things, and empty places for what
                           only eyes can tell. Everything guessed gets a ~

    soft start, soft stop    seconds from a tenth to nine tenths of the highest speed. HARD: under .3 s, a machine; a
                             hand or a heavy head needs .5 s and more
    at the cut               it moves already when the shot begins, or still when it ends (goes on across the cut:
                             `cuts`, skill edit)
    drifts                   too slow to be noticed as a movement (under .008 widths a second), but it adds up
    hand                     how much the picture trembles round its smooth way, in pixels of a 4K picture
    cannot tell              a real answer; it is never written as "still"

A turning camera and one that slides sideways look alike when nothing stands near; "travels" is only said when near
things pass faster than far ones. Checked on a shot with a known move from 2.9 to 7.6 s: found 3.0 to 7.4. Not tried
on a clip from a real camera.
"""

# Ideas read in rea-video (Apache 2.0, https://github.com/JuneYaooo/rea-video, commit fc2879f: camera_track.py,
# shots.py, videomd.py): corners evenly from the whole picture; the background is the movement that reaches over the
# picture and its edges; slow movements are read over a longer time; "cannot tell"; ~ for guesses. Code, limits and
# tests are own.

# kit: runs=python card=no test=self:--test from=rea-video

import sys, os, json, math, subprocess, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, cv2, like_this as L
# sideways, up and down (picture widths a second), size (share a second), roll (degrees a second); and what has to
# come together
W = L.W
AX = 5, 8
LIM = np.array([.008, .008, .006, .4])
LEAST = np.array([.008, .008, .010, .5])
NAME = (('left', 'right'), ('up', 'down'), ('push in', 'pull back'), ('rolls left', 'rolls right'))
clock = lambda t: '%d:%04.1f' % (t // 60, t % 60)


# ------------------------------------------------------------------ cuts, also between pictures that look alike
one_step = L.one_step


# ------------------------------------------------------------------ the background's movement between two pictures
def corners(g):
    """the six best corners of each of 40 fields, so that somebody in a patterned shirt does not outnumber the room"""
    h, w = g.shape
    e = cv2.cornerMinEigenVal(g, 5)
    out = []
    for y in range(AX[0]):
        for x in range(AX[1]):
            y0, x0 = y * h // AX[0], x * w // AX[1]
            q = e[y0:(y + 1) * h // AX[0], x0:(x + 1) * w // AX[1]].copy()
            for _ in range(6):
                _, m, _, (a, b) = cv2.minMaxLoc(q)
                if m < 2e-4:
                    break
                out.append((x0 + a, y0 + b))
                q[max(b - 8, 0):b + 9, max(a - 8, 0):a + 9] = 0
    return np.float32(out).reshape(-1, 2)


def ground(a, b):
    """(right, down, growth, turn) of the background, does depth show; or a word why it cannot be told"""
    h, w = a.shape
    p = corners(a)
    if len(p) < 15:
        return 'nothing to follow'
    lk = lambda u, v, z: cv2.calcOpticalFlowPyrLK(u, v, z[:, None], None, winSize=(21, 21), maxLevel=4)
    q, k1, _ = lk(a, b, p)
    r, k2, _ = lk(b, a, q[:, 0])
    good = (k1.ravel() == 1) & (k2.ravel() == 1) & (np.linalg.norm(r[:, 0] - p, axis=1) < .5)
    p, q = p[good], q[good, 0]
    if len(p) < 15:
        return 'lost'
    cell = (np.minimum(p[:, 1] * AX[0] // h, AX[0] - 1) * AX[1] + np.minimum(p[:, 0] * AX[1] // w,
            AX[1] - 1)).astype(int)
    N = AX[0] * AX[1]
    n = np.bincount(cell, minlength=N)
    row, col = np.divmod(np.arange(N), AX[1])
    weight = np.where((row == 0) | (row == AX[0] - 1) | (col == 0) | (col == AX[1] - 1), 2., 1.) * (n > 0)
    way = np.linalg.norm(q - p, axis=1)
    tol = max(.6, .12 * float(np.median(way)))
    G = [(way < .25, np.float64([[1, 0, 0], [0, 1, 0]]))]
    left = np.ones(len(p), bool)
    cv2.setRNGSeed(5)
    for _ in range(3):
        if left.sum() < 12:
            break
        M, _ = cv2.estimateAffinePartial2D(p[left], q[left], method=cv2.RANSAC, ransacReprojThreshold=tol,
            maxIters=1500)
        if M is None:
            break
        m = np.linalg.norm(p @ M[:, :2].T + M[:, 2] - q, axis=1) < tol
        G.append((m, M))
        left &= ~m
    cover = lambda m: float((weight * np.bincount(cell[m], minlength=N) / np.maximum(n, 1)).sum() / weight.sum())
    G = sorted(((cover(m), m, M) for m, M in G if m.sum() > 7), key=lambda g: -g[0])
    if not G or G[0][0] < .35:
        return 'no background'
    c, m, M = G[0]
    depth = False
    for c2, m2, M2 in G[1:]:
        u, v = (p[m2] @ X[:, :2].T + X[:, 2] - p[m2] for X in (M, M2))
        far = float(np.median(np.linalg.norm(u - v, axis=1)))
        if far < 2 * tol or c2 < .3 * c:
            continue
        # near and far things pass the same way at different speed: a camera that travels
        u, v = np.median(u, 0), np.median(v, 0)
        same = u @ v > .8 * np.linalg.norm(u) * np.linalg.norm(v) and min(np.linalg.norm(u), np.linalg.norm(v)) > .4
        if same:
            depth = True
        elif c2 > .7 * c:
            return 'two movements'
    o = np.array([w / 2, h / 2])
    s = M[:, :2] @ o + M[:, 2] - o
    return np.array([s[0] / w, s[1] / w, math.log(max(1e-6, math.hypot(M[0, 0], M[1, 0]))),
            math.degrees(math.atan2(M[1, 0], M[0, 0]))]), depth


def smooth(v, dt, sigma):
    """gaussian over what is known"""
    k = int(math.ceil(3 * sigma / dt))
    g = np.exp(-.5 * (np.arange(-k, k + 1) * dt / sigma) ** 2)
    ok = ~np.isnan(v[:, 0])
    x = np.where(ok[:, None], v, 0)
    f = lambda z: np.convolve(z, g, 'full')[k:k + len(z)]
    return np.stack([f(x[:, c]) for c in range(4)], 1) / np.maximum(f(ok.astype(float)), 1e-9)[:, None]


def runs(k):
    e = [0] + [i for i in range(1, len(k)) if k[i] != k[i - 1]] + [len(k)]
    return list(zip(e[:-1], e[1:]))


# ------------------------------------------------------------------ one shot
def path(get, i0, i1, rate, t0):
    """pieces of the way, share of time in which it cannot be told, trembling, what drifts"""
    k = max(1, round(rate / 12))
    at = list(range(i0, i1 - k, k))
    dt = k / rate
    V, Z, D, why = [], [], [], []
    if len(at) < 5:
        return dict(pieces=[], unknown=0., hand=0., short=True)
    P = {}
    g = lambda i: P.setdefault(i, get(i))
    word = lambda r: isinstance(r, str)
    for i in at:
        r = ground(g(i), g(i + k))
        V.append(np.full(4, np.nan) if word(r) else r[0] / dt)
        D.append(not word(r) and r[1])
        why.append(r if word(r) else '')
        a, b = max(i0, i - 2 * k), min(i1 - 1, i + 2 * k)
        # a slow way is a fraction of a point from picture to picture: read it over a third of a second
        slow = word(r) or np.linalg.norm(r[0][:2]) < .004
        q = ground(g(a), g(b)) if slow else None
        Z.append(V[-1] if q is None or word(q) else q[0] * rate / (b - a))
        D[-1] |= q is not None and not word(q) and q[1]
        [P.pop(j) for j in [j for j in P if j < i - 3 * k]]
        if q is not None and word(q) and q == 'two movements':
            Z[-1] = np.full(4, np.nan)
            why[-1] = q
    V, Z, D = np.array(V), np.array(Z), np.array(D)
    known = ~np.isnan(Z[:, 0])
    T = t0 + (np.array(at) - i0) / rate + dt / 2
    if known.sum() < 5:
        return dict(pieces=[dict(a=t0, b=t0 + (i1 - i0) / rate,
                    say='cannot tell (%s)' % max(set(why), key=why.count))], unknown=1., hand=0.)
    ok = ~np.isnan(V[:, 0])
    X = np.where(ok[:, None], V, np.where(known[:, None], Z, 0))
    tremble = (X - smooth(np.where(ok[:, None], V, np.nan), dt, .5))[ok][:, :2] if ok.sum() > 5 else np.zeros((2, 2))
    hand = float(
        np.sqrt((np.cumsum(tremble - tremble.mean(0), 0) * dt).std(0) @ (np.cumsum(tremble - tremble.mean(0),
                    0) * dt).std(0)) * 3840)
    S = smooth(Z, dt, .5 if hand > 2 else .25)
    K = np.where(np.abs(S) > LIM, np.sign(S), 0).astype(int)
    K[~known] = 0
    # a slow move that swells round the limit is one move, not ten: gaps in which it only gets slower are filled
    for c in range(4):
        R = runs(K[:, c])
        for (a, b), (d, e), (f_, h_) in zip(R, R[1:], R[2:]):
            if K[a, c] and not K[d, c] and K[a, c] == K[f_,
                c] and known[d:e].all() and ((S[d:e, c] * K[a, c]).min() > .25 * LIM[c] or (e - d) * dt < .5):
                K[d:e, c] = K[a, c]
        for a, b in runs(K[:, c]):
            # the turn of a wide lens stretches the picture a little: no zoom
            if K[a,
                c] and (abs(S[a:b, c].sum() * dt) < LEAST[c] * (1 + .5 * (hand > 2)) or c in (2,
                    3) and abs(S[a:b, c].sum() * dt) < (.12, 8.)[c - 2] * np.linalg.norm(S[a:b, :2].sum(0) * dt)):
                K[a:b, c] = 0
    for c in range(4):  # a small move beside a larger one is not worth a line of its own
        for a, b in runs(K[:, c]):
            big = max((abs(S[d:e, j].sum() * dt) * (1, 1,
                        .5)[j] for j in range(3) if j != c for d, e in runs(K[:, j]) if K[d, j] and min(b, e) - max(a,
                        d) > .8 * (b - a)), default=0)
            if K[a, c] and abs(S[a:b, c].sum() * dt) * (1, 1, .5, 0)[c] < min(.035, .4 * big):
                K[a:b, c] = 0
    key = [tuple(q) if o else None for q, o in zip(K, known)]
    while True:  # pieces under .4 s belong to their longer neighbour
        R = runs(key)
        s = [(b - a, a, b) for a, b in R if (b - a) * dt < .4]
        if not s or len(R) == 1:
            break
        _, a, b = min(s)
        n = R.index((a, b))
        m = max((q for q in (n - 1, n + 1) if 0 <= q < len(R)), key=lambda q: R[q][1] - R[q][0])
        key[a:b] = [key[R[m][0]]] * (b - a)
    out = []
    edge = lambda j: t0 if j == 0 else t0 + (i1 - i0) / rate if j == len(at) else float(T[j] - dt / 2)
    for a, b in runs(key):
        q = dict(a=edge(a), b=edge(b))
        if key[a] is None:
            w = [x for x in why[a:b] if x]
            q['say'] = 'cannot tell (%s)' % (max(set(w), key=w.count) if w else 'lost')
        else:
            tot = np.nansum(Z[a:b], 0) * dt
            on = [c for c in range(4) if key[a][c]]
            q.update(shift=[round(float(tot[0]), 4), round(float(tot[1]), 4)], scale=round(math.exp(tot[2]), 4),
                turn=round(float(tot[3]), 2))
            far = D[a:b].mean() > .3
            if not on:
                q['say'] = 'still'
                slow = [NAME[c][0 if tot[c] > 0 else 1] for c in range(3) if abs(tot[c]) > (.006, .006, .010)[c]]
                q['say'] += ', drifts %s' % ' and '.join(('%s %.3fx' % (s,
                            math.exp(tot[2])) if s[:2] in ('pu',) else '%s %.1f %% of the width' % (s,
                            100 * abs(tot[0 if s in NAME[0] else 1]))) for s in slow) if slow else ''
            else:
                say = []
                for c in on:
                    s = NAME[c][0 if key[a][c] > 0 else 1]
                    say.append('%s %.2fx' % (s, math.exp(tot[2])) if c == 2 else '%s %.1f deg' % (s,
                            abs(tot[3])) if c == 3
                        else '%s %s %.0f %% of the width' % (('travels' if far else 'pan' if c == 0 else 'tilt'), s,
                            100 * abs(tot[c])))
                q['say'] = ' + '.join(say)
                q['moves'] = True
        out.append(q)
    # a movement from rest to rest may consist of several pieces: how it starts, how it stops
    size = lambda v: np.maximum(np.linalg.norm(v[:, :2], axis=1), .5 * np.abs(v[:, 2]))
    f = smooth(np.where(known[:, None], np.where(ok[:, None] & (hand < 2), V, Z), np.nan), dt,
        .06 if hand < 2 else .25)
    sp = size(f)
    on = [k_ is not None and any(k_) for k_ in key]
    moves = []
    for a, b in runs(on):
        if not on[a]:
            continue
        top = float(np.percentile(sp[a:b], 90))
        lo = max(0, a - round(1 / dt))
        hi = min(len(sp), b + round(1 / dt))
        mid = a + int(np.argmax(sp[a:b]))
        up, dn = sp[lo:mid + 1], sp[mid:hi]
        j9, k9 = lo + int(np.argmax(up > .9 * top)), mid + len(dn) - 1 - int(np.argmax(dn[::-1] > .9 * top))
        low = np.flatnonzero(sp[lo:j9 + 1] < .1 * top)
        end = np.flatnonzero(sp[k9:hi] < .1 * top)
        first, last = a * dt < .3 and not len(low), (len(sp) - b) * dt < .3 and not len(end)
        m = dict(a=edge(a), b=edge(b), top=round(top, 4),
            start='at the cut' if first else round(float(j9 - lo - (low[-1] if len(low) else 0)) * dt, 2),
            stop='at the cut' if last else round(float(end[0] if len(end) else hi - k9) * dt, 2))
        A, B = (m['a'] if first or not len(low) else edge(lo + int(low[-1]) + 1)), (m['b'] if last or not len(end)
            else edge(k9 + int(end[0])))
        # sharper: where the speed leaves a tenth of its highest, not where the smoothed curve does
        if hand < 2 and A < B:
            for q in out:
                q['a'], q['b'] = (A if abs(q['a'] - m['a']) < 1e-6 else q['a']), (B if abs(q['b'] - m['b']) < 1e-6
                    else q['b'])
            for q in out:
                q['b'], q['a'] = (A if not q.get('moves') and abs(q['b'] - m['a']) < 1e-6 else q['b']), (B
                    if not q.get('moves') and abs(q['a'] - m['b']) < 1e-6 else q['a'])
            m.update(a=A, b=B)
        m['hard'] = [n for n in ('start', 'stop') if m[n] != 'at the cut' and m[n] < .3 and top > .012 and hand < 2]
        moves.append(m)
    for n in (0, -1):  # what is left of a rest at the edge of a shot after sharpening
        if len(out) > 1 and not out[n].get('moves') and 'cannot' not in out[n]['say'] and out[n]['b'] - out[n][
            'a'] < .35:
            x = out.pop(n)
            out[n]['a' if n == 0 else 'b'] = x['a' if n == 0 else 'b']
    turns = [q['a'] for p_, q in zip(moves,
            moves[1:]) for c in range(3)
        if (u := S[int((p_['a'] - t0) / dt):int((p_['b'] - t0) / dt),
                c].sum() * dt) * (v := S[int((q['a'] - t0) / dt):int((q['b'] - t0) / dt), c].sum() * dt) < 0
        and min(abs(u), abs(v)) > 2 * LEAST[c]]
    return dict(pieces=out, moves=moves, unknown=float(1 - known.mean()), hand=round(hand, 1),
        turns_back=sorted(set(turns)))


# ------------------------------------------------------------------ the whole film
def run(film, out, a=0., b=None):
    t, S, pic = L.take_apart(film, a, b)
    fps = L.info(film)[2]
    rate = fps if fps < 48 else fps / 2
    get = lambda i: cv2.cvtColor(cv2.imdecode(pic[min(i, len(pic) - 1)], 1), cv2.COLOR_BGR2GRAY)
    L.write(t, S, pic, out)
    for s in S:
        i0 = int(round((s['at'] - a) * rate))
        i1 = min(len(pic), i0 + int(round(s['s'] * rate)))
        pad = int(.3 * rate) if s['joins'] == 'soft' else 0
        s['path'] = path(get, i0 + pad, i1, rate, s['at'] + pad / rate)
        s['pictures'] = [int(round(s['at'] * fps)), int(round((s['at'] + s['s']) * fps)) - 1]
    num = lambda m, n: m[n] if isinstance(m[n], str) else '%.1f s%s' % (m[n], ' HARD' if n in m['hard'] else '')
    P = ['# %s: the camera inside every shot' % os.path.basename(film), '',
        '| shot | from | to | what the camera does | fastest, widths/s | soft start | soft stop |',
        '|---|---|---|---|---|---|---|']
    note = []
    for s in S:
        p = s['path']
        for q in p['pieces'] or [dict(a=s['at'], b=s['at'] + s['s'], say='too short to tell')]:
            m = max((m for m in p.get('moves', []) if q.get('moves')),
                key=lambda m: min(m['b'], q['b']) - max(m['a'], q['a']), default=None)
            P.append('| %d | %s | %s | %s | %s |' % (s['n'], clock(q['a']), clock(q['b']), q['say'],
                    '%.3f%s | %s | %s' % (m['top'], ' !' if m['top'] > .14 else '', num(m, 'start'),
                        num(m, 'stop')) if m else ' | | '))
        if p.get('hand', 0) > 5:
            note.append(
                'Shot %d trembles round its way by %.0f points of a 4K picture (held in the hand; under 5 it would '
                'be too little to be sure).' % (
                    s['n'], p['hand']))
        if p.get('unknown', 0) > .3:
            note.append('Shot %d: for %.0f %% of the time the camera cannot be told.' % (s['n'], 100 * p['unknown']))
        for x in p.get('turns_back', []):
            note.append('Shot %d turns back at %s: is there a cause in the picture?' % (s['n'], clock(x)))
        if s['joins'] == 'cut?':
            note.append(
                'Shot %d, picture %d: only a small part changes for good in one step. A cut on the same camera '
                'place, or a thing that pops up?' % (
                    s['n'], s['pictures'][0]))
    open(out + '_path.md', 'w', encoding='utf-8').write('\n'.join(P + [''] + ['- ' + n for n in note]) + '\n')
    json.dump(dict(t, table=[{k: v for k, v in s.items() if k != 'mid'} for s in S]), open(out + '.json', 'w'),
        indent=1)
    watch(t, S, out, film)
    return t, S


JOBS = 'opens a question / says where and who / tells something / proves it / turns the story / answers / lets one feel / ends'


def watch(t, S, out, film):
    """after the timeline of VIDEO.md (rea-video, https://github.com/videomd/videomd): one line per shot, seen and
    guessed kept apart"""
    H = ['# %s: one line per shot' % os.path.basename(film), '', '%s, %g pictures a second, %.1f s, %d shots. Fill '
                                                                 'in the empty places with `%s.jpg` beside you, in '
                                                                 'full size where it matters.' % (t['size'], t['fps'], t['seconds'], t['shots'], os.path.basename(out)), '',
         '- Times to a tenth of a second, **@picture number exact**: whoever changes or rebuilds a shot uses the '
         'numbers.', '- **job**: ' + JOBS + '.', '- **point**: the one thing the shot says, in words that would fit '
                                                 'another subject too ("shows the effect before its cause", not '
                                                 '"the oil drips"). These two columns, read from top to bottom, are '
                                                 'what one takes over from a film.',
         '- **seen**: only what one could point at. **who**: whose hand, whose voice, also outside the picture. '
         '**after**: what is different when the shot is over; nothing? then the shot can go.',
             '- **light**: where from, hard or soft edge of the shadow, lamps in the picture. **sound**: what one '
             'hears, on which picture.', '- Whatever is guessed (lens, how it was made, a trick) carries a **~** '
                                         'and how sure one is, 0 to 1. "Cannot tell" is an answer.', '']
    for s in S:
        p = s['path']
        cam = '; '.join(('%.1f to %.1f s ' % (q['a'] - s['at'], q['b'] - s['at']) if len(p['pieces']) > 1 else '')
            + q['say'] for q in p['pieces']) or 'too short'
        H += [
            '**#%02d** %s to %s @%d-%d | %s | camera: %s%s | lives %.1f %% | L* %.0f, near black %.0f %%, warm %+.0f' % (
                s['n'], clock(s['at']), clock(s['at'] + s['s']), *s['pictures'], s['joins'], cam,
                ', hand' if p.get('hand', 0) > 5 else '', 100 * s['acts'], s['L'], 100 * s['dark'], s['warm']),
            '  job:  | point:  | seen:  | who:  | after:  | light:  | sound:  | ~ ', '']
    H += [
        'Whole film: the one open question, opened at / answered at:  | the picture one remembers:  | one rule that '
        'everything in it follows:  | KEEP (in the user\'s own words): ']
    open(out + '_watch.md', 'w', encoding='utf-8').write('\n'.join(H) + '\n')


# ------------------------------------------------------------------ exam
def test():
    g = np.random.default_rng(3)
    r, h = 24, 270
    tex = lambda s: cv2.resize(g.integers(40, 215, (s, s * 15 // 9), dtype=np.uint8), (1500, 900),
        interpolation=cv2.INTER_CUBIC)
    far, near, coat = tex(70), tex(55), tex(110)
    yy, xx = np.mgrid[0:h, 0:W]
    def view(t, x, y, z=1.):
        return cv2.warpAffine(t, np.float32([[z, 0, W / 2 - z * x], [0, z, h / 2 - z * y]]), (W, h),
            flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    def body(p, cx, cy, rad):
        m = (xx - cx) ** 2 + (yy - cy) ** 2 < rad ** 2
        p = p.copy()
        p[m] = view(coat, 750 - cx + W / 2, 450 - cy + h / 2)[m]
        return p
    def way(t, a, b):
        u = min(1, max(0, (t - a) / (b - a)))
        return u * u * (3 - 2 * u)
    dots = [(g.uniform(0, W), g.uniform(0, h), *g.uniform(-60, 60, 2)) for _ in range(90)]
    def crowd(t):
        p = np.full((h, W), 120, np.uint8)
        [cv2.circle(p, (int((x + u * t) % W), int((y + v * t) % h)), 17, int(40 + 23 * i % 180), -1) for i, (x, y, u,
                v) in enumerate(dots)]
        q = view(coat, 700, 400) // 5
        return cv2.add(p, q)
    tr = lambda t: (1.1 * math.sin(2 * math.pi * 1.3 * t) + .6 * math.sin(2 * math.pi * 2.9 * t + 1),
        .9 * math.sin(2 * math.pi * 1.7 * t + 2))
    # nothing but people walking through each other
    F = [(6., lambda t: body(view(far, 500 + .12 * W * way(t, 1.5, 4.5), 450), 250 - 22 * t, 150, 78)),          # rests, pans 12 % of the width to the right between 1.5 and 4.5 s, rests; a large patterned figure walks the other way in the middle
         (5., lambda t: view(far, 900, 400, 1 + .12 * min(1, max(0, (t - 1) / 3)))),                             # push in 1.12x from 1 to 4 s, starts and stops like a machine
         (4., lambda t: view(near, 600 - .012 * W * t, 500)),                                                    # crawls to the left from cut to cut
         (4., lambda t: view(far, 700 + tr(t)[0], 300 + tr(t)[1])),                                              # held in the hand, goes nowhere
         (8., lambda t: view(near, 800, 420, 1 + .024 * t / 8)),                                                 # drifts in by 2.4 % in 8 s
         (3., crowd)]
    # a cut on the same camera place in a pale room: only one thing has moved
    grey = [(2., lambda t: np.uint8(150 + (view(far, 400, 300).astype(float) - 128) * .16)),
        (2.,
            lambda t: np.where((xx - 300) ** 2 + (yy - 150) ** 2 < 42 ** 2, 118,
                np.uint8(150 + (view(far, 400, 300).astype(float) - 128) * .16)).astype(np.uint8))]
    bad = []
    say = lambda ok, w: (print(('  right  ' if ok else '  WRONG  ') + w), None if ok else bad.append(w))
    with tempfile.TemporaryDirectory(dir=moviekit.temp()) as d:
        p = d + '/known.mp4'
        q = subprocess.Popen([L.FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', '%dx%d' % (W, h),
                '-r', str(r), '-i', '-', '-c:v', 'libx264', '-crf', '14', '-preset', 'veryfast', '-threads', '4',
                '-pix_fmt', 'yuv420p', p], stdin=subprocess.PIPE)
        [q.stdin.write(f(k / r).tobytes()) for s, f in F + grey for k in range(int(s * r))]
        q.stdin.close()
        q.wait()
        t, S = run(p, d + '/o')
        X = [s['path'] for s in S]
        starts = list(np.cumsum([0] + [s for s, _ in F + grey])[:-1])
        say(len(S) == 8 and all(abs(s['at'] - x) < .05 for s, x in zip(S, starts)) and S[-1]['joins'] == 'cut?',
            'eight shots at the right pictures, the last one marked "cut?": %s' % [round(s['at'], 2) for s in S])
        if len(S) == 8:
            M = [q for q in X[0]['pieces'] if q.get('moves')]
            say(len(X[0]['pieces']) == 3 and len(M) == 1 and 'right' in M[0]['say'] and abs(M[0]['a'] - 1.6) < .35
                and abs(M[0]['b'] - 4.4) < .35 and abs(-M[0]['shift'][0] - .12) < .012,
                'rests, pans right 12 %% between 1.5 and 4.5 s, rests, although a patterned figure walks through '
                'the middle: %s' % [
                    (round(q['a'], 1), round(q['b'], 1), q['say']) for q in X[0]['pieces']])
            m = X[0]['moves'][0]
            say(.5 < m['start'] < 1.5 and .5 < m['stop'] < 1.5 and abs(m['top'] - .06) < .008,
                'soft start %.2f s, soft stop %.2f s, fastest %.3f (true .060)' % (m['start'], m['stop'], m['top']))
            M = [q for q in X[1]['pieces'] if q.get('moves')]
            say(len(M) == 1 and 'push in' in M[0]['say'] and abs(M[0]['a'] - 7) < .3 and abs(M[0]['b'] - 10) < .3
                and abs(M[0]['scale'] - 1.12) < .01 and X[1]['moves'][0]['hard'] == ['start', 'stop'],
                'push in 1.12x from 1 to 4 s with a HARD start and stop: %s, %s' % (M and M[0]['say'], X[1]['moves']))
            M = [q for q in X[2]['pieces'] if q.get('moves')]
            say(len(M) == 1 and 'left' in M[0]['say'] and abs(M[0]['shift'][0] - .048) < .006
                and X[2]['moves'][0]['start'] == X[2]['moves'][0]['stop'] == 'at the cut',
                'crawls left by 4.8 %% from cut to cut: %s, start %s, stop %s' % (M and M[0]['say'],
                    *(X[2]['moves'][0][k] for k in ('start', 'stop'))))
            say(not any(q.get('moves') for q in X[3]['pieces']) and 4 < X[3]['hand'] < 16,
                'held in the hand and goes nowhere: %s, trembles by %.1f points in 4K (true 8.7)' % ([q['say']
                        for q in X[3]['pieces']], X[3]['hand']))
            say(len(X[4]['pieces']) == 1 and 'drifts push in' in X[4]['pieces'][0]['say']
                and abs(X[4]['pieces'][0]['scale'] - 1.024) < .004,
                'drifts in by 2.4 %% in 8 s: %s' % [q['say'] for q in X[4]['pieces']])
            say(X[5]['unknown'] > .5,
                'a crowd without a background: cannot be told for %.0f %% of the time' % (100 * X[5]['unknown']))
            say(os.path.getsize(d + '/o_watch.md') > 1500, 'sheet written')
    print('ALL RIGHT' if not bad else '%d WRONG' % len(bad))
    return bool(bad)


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda k, d=None: A[A.index(k) + 1] if k in A else d
    if not A:
        sys.exit(__doc__)
    if A[0] == '--test':
        sys.exit(test())
    run(A[0], A[1], float(opt('--from', 0)), float(opt('--to')) if '--to' in A else None)
    print(open(A[1] + '_path.md', encoding='utf-8').read())
