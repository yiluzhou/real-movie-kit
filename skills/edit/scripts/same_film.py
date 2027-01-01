"""Answers whether a new version is still the film that was approved, and names every place where the two differ.

Somebody says yes to a small version, days later there is a 4K film. What was praised is locked: every line that
nobody ordered is a question.

    python kit.py run same_film APPROVED.mp4 NEW.mp4 OUT [--rate 4] [--from 0 --to 60] [--without 0,.80,1,.20]
    python kit.py run same_film --test    30 s, ends with ALL RIGHT

    OUT.md       first the time (nothing else can be judged before it fits): seconds that are gone or new, a shot that
                 is another one; then the places that differ, strongest first
    OUT.jpg      approved, new and where, for the twelve strongest
    --without    left, top, width, height as shares of the picture: a strip with words that only one of the two has
    --rate 4     pictures looked at in a second

Other size, sharpness, compression or picture rate does not count. Finer noise, better hair, sharper edges do not
count either: look at single 4K pictures for that. Smallest thing it finds: about a twentieth of the picture's width,
for half a second. On things that move quickly it is nearly blind: there look at rows of pictures (`cuts`,
`film_pages`).

Processor only, reads both films once: 3 minutes in 4K about 2 minutes. Afterwards `two_versions`, the strict second
look: it needs films of the same length, but looks at EVERY picture and at the sound (single bad pictures, small
words, one picture too late). This one copes with seconds that were put in or taken out.
"""

# The order (first the shift in time, then place, amount and light, the worst pictures shown) comes from the check of a
# remake in rea-video (Apache 2.0, https://github.com/JuneYaooo/rea-video, layers.py); code, limits and test are own.

# kit: runs=python card=no test=self:--test from=rea-video

import sys, os, re, subprocess, tempfile
import numpy as np, cv2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")
W, H = 160, 90
cv2.setNumThreads(4)
clock = lambda t: '%d:%04.1f' % (t // 60, t % 60)
# fields in which differences are looked for; both films are read three times as densely, so that what moves quickly
# can be laid exactly
GX, GY, FINE = 20, 11, 3


def read(p, rate, a=0., b=None):
    r = subprocess.run([FF, '-v', 'error', '-threads', '4', *(['-ss', str(a)] if a else []),
            *(['-t', str(b - a)] if b else []), '-i', p, '-an', '-vf',
            'fps=%g:round=near,scale=%d:%d:flags=area,format=bgr24' % (rate, W, H), '-f', 'rawvideo', '-'],
        capture_output=True)
    x = np.frombuffer(r.stdout, np.uint8).reshape(-1, H, W, 3)
    if not len(x):
        sys.exit('cannot read %s: %s' % (p, r.stderr.decode('utf8', 'replace')[-300:]))
    return x


def match(A, B, rate, band=40., gap=.05, turn=.25):
    """which picture of B belongs to which of A: a way through both films that goes straight on as long as it can;
    seconds that only one of them has cost little, turning off costs more"""
    a, b = (np.array([cv2.resize(x, (16, 9), interpolation=cv2.INTER_AREA) for x in F]).astype(np.float32)
        for F in (A, B))
    a, b = (x - .5 * (x.mean((1, 2), keepdims=True) - 110) for x in (a, b))
    n, m = len(a), len(b)
    K = int(band * rate)
    INF = 1e9
    # 0 both go on, 1 only A goes on, 2 only B goes on
    lo = lambda i: max(0, int(i * 1.) - K - max(0, n - m))
    hi = lambda i: min(m, i + K + max(0, m - n))
    S = [np.full(m + 1, INF) for _ in range(3)]
    S[0][0] = 0
    S[2][1:] = turn + gap * np.arange(1, m + 1)
    back = []
    for i in range(1, n + 1):
        c = np.full(m + 1, INF)
        l, h = lo(i), hi(i)
        c[l + 1:h + 1] = np.abs(b[l:h] - a[i - 1]).mean((1, 2, 3)) / 255
        prev = np.stack([np.r_[INF, s[:-1]] for s in S])
        w0 = prev.argmin(0)
        s0 = prev.min(0) + c
        up = np.stack([S[0] + turn, S[1], S[2] + turn])
        w1 = up.argmin(0)
        s1 = up.min(0) + gap
        s2 = np.full(m + 1, INF)
        w2 = np.zeros(m + 1, np.int8)
        base = np.minimum(s0, s1) + turn
        best = INF
        run = base - gap * np.arange(m + 1)
        j0 = np.minimum.accumulate(run)
        s2[1:] = j0[:-1] + gap * np.arange(1, m + 1)
        w2[1:] = np.where(run[:-1] <= j0[:-1] + 1e-9, np.where(s0[:-1] <= s1[:-1], 0, 1), 2)
        back.append((w0.astype(np.int8), w1.astype(np.int8), w2))
        S = [s0, s1, s2]
    k = int(np.argmin([s[m] for s in S]))
    i, j = n, m
    way = []
    while i > 0 or j > 0:
        if i == 0:
            k = 2
        elif j == 0:
            k = 1
        q = back[i - 1][k][j] if i else 2
        if k == 0:
            way.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif k == 1:
            way.append((i - 1, None))
            i -= 1
        else:
            way.append((None, j - 1))
            j -= 1
        k = int(q)
    return way[::-1]


def pieces(way):
    """[(kind, first, last of A, first, last of B)]"""
    out = []
    for i, j in way:
        k = 'both' if i is not None and j is not None else 'gone' if j is None else 'new'
        if out and out[-1][0] == k and (k != 'both' or j - i == out[-1][3] - out[-1][1]):
            out[-1][2], out[-1][4] = i, j
        else:
            out.append([k, i, i, j, j])
    return out


def compare(F, N, way, hide=None):
    """for every pair: light and colour of the whole, and the fields that differ by more than their own movement in a
    twelfth of a second explains (a turning windmill one picture later is not another windmill)"""
    R = []
    keep = np.ones((H, W), bool)
    f = lambda x: cv2.GaussianBlur(x.astype(np.float32), (0, 0), 1.0)
    if hide:
        x, y, w, h = hide
        keep[int(y * H):int(np.ceil((y + h) * H)), int(x * W):int(np.ceil((x + w) * W))] = False
    for i, j in way:
        if i is None or j is None:
            continue
        i3 = i * FINE
        a = f(F[i3])
        best = None
        fields = lambda d: cv2.resize(d.max(2) * keep, (GX, GY), interpolation=cv2.INTER_AREA)
        moves = np.max([fields(np.abs(f(X[z]) - f(X[m]))) for X, m in ((F, i3), (N, j * FINE)) for z in (m - 1,
                    m + 1) if 0 <= z < len(X)] or [np.zeros((GY, GX))], axis=0)
        for q in (0, -1, 1, -2, 2):  # what moves quickly may be a sixth of a second off
            q += j * FINE
            if not 0 <= q < len(N):
                continue
            b = f(N[q])
            s = np.median((b - a)[keep], 0) if keep.any() else np.zeros(3)
            c = fields(np.abs(b - s - a))
            if best is None:
                best, shift = c, s
            else:
                best = np.minimum(best, c)
        R.append((i, j, shift, np.maximum(best - 1.2 * moves, 0)))
    return R


def run(pa, pb, out, rate=4., a=0., b=None, hide=None):
    # both read alike: ffmpeg's fps filter gives the LAST picture of every interval, at 4 a second up to an eighth of
    # a second later than at 12
    F, N = read(pa, rate * FINE, a, b), read(pb, rate * FINE, a, b)
    A, B = F[::FINE], N[::FINE]
    way = match(A, B, rate)
    P = pieces(way)
    R = compare(F, N, way, hide)
    L = ['# Is `%s` still `%s`?' % (os.path.basename(pb), os.path.basename(pa)), '',
        'Approved %.1f s, new %.1f s, looked at %g times a second.' % (len(A) / rate, len(B) / rate, rate), '',
        '## Time', '']
    T = lambda i: clock(a + i / rate)
    found = []
    skip = -1
    for z, (k, i0, i1, j0, j1) in enumerate(P):
        o = P[z + 1] if z + 1 < len(P) else None
        if z == skip:
            continue
        if k != 'both' and o and o[0] not in ('both',
            k) and abs(
            ((i1 if k == 'gone' else j1) - (i0 if k == 'gone' else j0)) - ((o[2] if o[0] == 'gone' else o[4]) - (o[1]
                    if o[0] == 'gone' else o[3]))) <= 1:
            g = (k, i0, i1) if k == 'gone' else ('gone', o[1], o[2])
            skip = z + 1
            found.append(('other', g[1] / rate, (g[2] + 1) / rate))
            L.append('- **%s to %s: ANOTHER PICTURE in the same place** (%.1f s)' % (T(g[1]), T(g[2] + 1),
                    (g[2] + 1 - g[1]) / rate))
        elif k == 'both':
            found.append((k, i0 / rate, (i1 + 1) / rate, j0 / rate, (j1 + 1) / rate))
            L.append('- %s to %s: the same film%s' % (T(i0), T(i1 + 1),
                    ', at the same time' if i0 == j0 else ', %.2f s %s in the new one' % (abs(j0 - i0) / rate,
                        'later' if j0 > i0 else 'earlier')))
        elif k == 'gone':
            found.append((k, i0 / rate, (i1 + 1) / rate))
            L.append('- **%s to %s of the approved film is GONE** (%.1f s)' % (T(i0), T(i1 + 1),
                    (i1 + 1 - i0) / rate))
        else:
            found.append((k, j0 / rate, (j1 + 1) / rate))
            L.append('- **%s to %s of the new film is NEW** (%.1f s)' % (T(j0), T(j1 + 1), (j1 + 1 - j0) / rate))
    usual = np.median([c for *_, c in R], axis=0) if R else np.zeros((GY, GX))
    M = np.array([np.maximum(c - usual, 0) for *_, c in R])
    s = np.array([x[2] for x in R])
    ev = []
    # differences in one place that last: joined over time and over neighbouring fields
    # a line ends where the shot ends
    hot = M > 11
    n = 0
    g = F[:, ::6, ::6].astype(np.float32)
    step = np.r_[0, np.abs(np.diff(g, axis=0)).mean((1, 2, 3))]
    shot = np.cumsum([step[z] > 12 and step[z] > 3 * np.median(np.r_[1, step[max(z - 4, 0):z], step[z + 1:z + 5]])
            for z in range(len(step))])[::FINE]
    while n < len(hot):
        if not hot[n].any():
            n += 1
            continue
        e = n
        while e + 1 < len(hot) and shot[R[e + 1][0]] == shot[R[n][0]] and (hot[e + 1].any() or e + 2 < len(hot)
            and hot[e + 2].any()) and R[e + 1][0] - R[e][0] == 1 and R[e + 1][1] - R[e][1] == 1:
            e += 1
        Q = hot[n:e + 1].sum(0)
        c, lab, st, _ = cv2.connectedComponentsWithStats((Q >= max(2, .02 * (e - n))).astype(np.uint8),
            connectivity=8)
        for z in range(1, c):
            on = np.flatnonzero((hot[n:e + 1] & (lab == z)).any((1, 2)))
            for q in np.split(on, np.flatnonzero(np.diff(on) > 2) + 1):
                if len(q) < 2:
                    continue
                u, v = n + q[0], n + q[-1]
                y, x = np.nonzero((hot[u:v + 1] & (lab == z)).any(0))
                top = float(M[u:v + 1][:, lab == z].max())
                ev.append(dict(a=R[u][0] / rate + a, b=(R[v][0] + 1) / rate + a,
                        box=tuple(float(v) for v in (x.min() / GX, y.min() / GY, (x.max() + 1) / GX,
                                (y.max() + 1) / GY)), size=top, share=float((hot[u:v + 1] & (lab == z)).mean()),
                        at=u + int(M[u:v + 1][:, lab == z].max(1).argmax()), kind='place'))
        n = e + 1
    # light and colour of whole stretches
    lum = s @ np.array([.114, .587, .299]) if len(s) else np.zeros(0)
    warm = (s[:, 2] - s[:, 0]) if len(s) else lum
    light = []
    for val, up, down, lim in ((lum, 'lighter', 'darker', 4.), (warm, 'warmer', 'cooler', 5.)):
        g = np.where(val > lim, 1, np.where(val < -lim, -1, 0))
        u = 0
        while u < len(g):
            v = u
            while v + 1 < len(g) and g[v + 1] == g[u] and R[v + 1][0] - R[v][0] == 1:
                v += 1
            if g[u] and v - u + 1 >= rate * .75:
                light.append((R[u][0] / rate + a, (R[v][0] + 1) / rate + a, up if g[u] > 0 else down,
                        float(np.median(val[u:v + 1])), (u + v) // 2))
            u = v + 1
    ev.sort(key=lambda q: -q['size'] * q['share'] ** .5)
    L += ['', '## Light and colour (of 255)',
        ''] + (['- %s to %s: the whole picture is %s by %.0f' % (clock(p), clock(q), w,
                abs(z)) for p, q, w, z, _ in light] or ['- the same everywhere (within 4)'])
    L += ['', '## Places that differ, strongest first (time of the approved film)', '']
    where = lambda b: ('%s %s' % (('top', 'middle', 'bottom')[min(2, int((b[1] + b[3]) / 2 * 3))],
            ('left', 'centre', 'right')[min(2, int((b[0] + b[2]) / 2 * 3))]))
    L += ['%d. %s to %s, %s: strength %.0f' % (n + 1, clock(q['a']), clock(q['b']),
            'nearly the whole picture (other camera, other place?)' if (M[q['at']] > 11).mean() > .5
            else '%s (%.0f to %.0f %% from the left, %.0f to %.0f %% from the top)' % (where(q['box']),
                100 * q['box'][0], 100 * q['box'][2], 100 * q['box'][1], 100 * q['box'][3]),
            q['size']) for n, q in enumerate(ev[:40])] or ['none above the limit']
    if len(ev) > 40:
        L.append('... and %d weaker ones' % (len(ev) - 40))
    L += ['',
        'For every line: was it ordered? Write KEPT, CHANGED AS ORDERED or QUESTION behind it. A line nobody '
        'ordered goes to the user or back into the film.']
    rows = []
    for q in ev[:12]:
        i, j, sh, c = R[q['at']]
        x, y = (cv2.resize(z, (480, 270), interpolation=cv2.INTER_CUBIC) for z in (A[i], B[j]))
        d = cv2.applyColorMap(
            np.uint8(np.clip(cv2.resize(M[q['at']], (480, 270), interpolation=cv2.INTER_NEAREST) * 5, 0, 255)),
            cv2.COLORMAP_INFERNO)
        b4 = [int(v) for v in (q['box'][0] * 480, q['box'][1] * 270, q['box'][2] * 480, q['box'][3] * 270)]
        for z in (x, y):
            cv2.rectangle(z, (b4[0], b4[1]), (b4[2] - 1, b4[3] - 1), (0, 220, 255), 1)
        r = np.hstack([x, y, d])
        cv2.putText(r, clock(i / rate + a) + ' approved', (6, 18), 0, .5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(r, clock(i / rate + a) + ' approved', (6, 18), 0, .5, (0, 220, 255), 1, cv2.LINE_AA)
        cv2.putText(r, clock(j / rate + a) + ' new', (486, 18), 0, .5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(r, clock(j / rate + a) + ' new', (486, 18), 0, .5, (0, 220, 255), 1, cv2.LINE_AA)
        rows.append(r)
    if rows:
        cv2.imwrite(out + '.jpg', np.vstack(rows), [1, 88])
    open(out + '.md', 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    return found, light, ev


def made_up(path, seconds=50., fps=24, w=640, h=360):
    """a film of seven shots: painted grounds that pan slowly, a few things that wander about"""
    g = np.random.default_rng(4)
    starts = [0, 7.5, 16, 25, 31.5, 38, 46]
    q = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '%dx%d' % (w, h), '-r',
            str(fps), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-pix_fmt', 'yuv420p', path],
        stdin=subprocess.PIPE)
    ground, things = [], []
    for _ in starts:
        x = sum(cv2.GaussianBlur(g.standard_normal((h + 80, w + 320, 3)).astype(np.float32), (0, 0), s) * s * k
            for s, k in ((3, .5), (12, 1), (50, 1.5)))
        ground.append(np.uint8(np.clip(g.uniform(90, 150, 3) + 26 * x, 0, 255)))
        things.append([(g.uniform(.1, .9), g.uniform(.1, .9), g.uniform(-.03, .03), g.uniform(-.02, .02),
                    g.uniform(.03, .07), g.uniform(20, 235, 3)) for _ in range(4)])
    for i in range(int(seconds * fps)):
        t = i / fps
        n = max(k for k, s in enumerate(starts) if s <= t)
        u = t - starts[n]
        x0 = int(round(20 + 12 * u * (1 if n % 2 else 2)))
        im = ground[n][40:40 + h, x0:x0 + w].copy()
        for x, y, vx, vy, r, c in things[n]:
            cv2.circle(im, (int((x + vx * u) * w), int((y + vy * u) * h)), int(r * w), c.tolist(), -1, cv2.LINE_AA)
        q.stdin.write(im.tobytes())
    q.stdin.close()
    assert q.wait() == 0


def test():
    """a made-up film, changed on purpose in five ways"""
    bad = []
    say = lambda ok, w: (print(('  right  ' if ok else '  WRONG  ') + w), None if ok else bad.append(w))
    near = lambda x, y, tol=.6: abs(x - y) <= tol
    with tempfile.TemporaryDirectory(dir=moviekit.temp()) as d:
        ff = lambda *z: subprocess.run([FF, '-v', 'error', '-y', '-threads', '4', *z], check=True)
        SRC = d + '/source.mp4'
        made_up(SRC)
        ff('-i', SRC, '-t', '44', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '27', d + '/a.mp4')
        ff('-i', SRC, '-filter_complex',
            "[0:v]trim=0:12,setpts=PTS-STARTPTS[p];[0:v]trim=13.5:20,setpts=PTS-STARTPTS[q];[0:v]trim=47:49,"
            "setpts=PTS-STARTPTS[r];[0:v]trim=20:32,setpts=PTS-STARTPTS,drawbox=x=iw*.30:y=ih*.45:w=iw*.09:h=ih*.16:"
            "color=0x553311:t=fill:enable='between(t,4,6)'[s];[0:v]trim=32:44,setpts=PTS-STARTPTS,"
            "eq=brightness=0.05[t];[p][q][r][s][t]concat=n=5:v=1[o]",
            '-map', '[o]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', d + '/b.mp4')
        F, light, ev = run(d + '/a.mp4', d + '/b.mp4', d + '/o')
        gone, new = [f for f in F if f[0] == 'gone'], [f for f in F if f[0] == 'new']
        say(len(gone) == 1 and near(gone[0][1], 12) and near(gone[0][2], 13.5), '1.5 s taken out at 12.0: %s' % gone)
        say(len(new) == 1 and near(new[0][1], 18.5) and near(new[0][2], 20.5),
            '2 s put in at 18.5 of the new film: %s' % new)
        # a cut lies at 25 s: two lines
        say(len(light) >= 1 and light[0][2] == 'lighter' and near(light[0][0], 32, 1) and near(light[-1][1], 44, 1),
            'a lighter stretch from 32 to 44: %s' % [(round(q[0], 1), round(q[1], 1), q[2],
                    round(q[3])) for q in light])
        hit = [q for q in ev if q['a'] > 23.4 and q['b'] < 26.6 and q['box'][0] < .345 < q['box'][2]
            and q['box'][1] < .53 < q['box'][3]]
        say(bool(hit) and ev[0] in hit and near(min(q['a'] for q in hit), 24) and near(max(q['b'] for q in hit), 26),
            'a brown thing that was not there, 24 to 26 s, is the first line: %s' % [(round(q['a'], 1),
                    round(q['b'], 1), [round(v, 2) for v in q['box']]) for q in ev[:3]])
        say(len(ev) <= 3, 'hardly anything else is named: %d lines' % len(ev))
        F, light, ev = run(d + '/a.mp4', d + '/a.mp4', d + '/p')
        say(len(F) == 1 and not light and not ev, 'the same film twice: no difference')
        ff('-i', d + '/a.mp4', '-vf', 'scale=1280:720,noise=alls=7:allf=t', '-c:v', 'libx264', '-preset', 'veryfast',
            '-crf', '20', '-r', '30', d + '/c.mp4')
        F, light, ev = run(d + '/a.mp4', d + '/c.mp4', d + '/q')
        say(len(F) == 1 and not light and len(ev) == 0,
            'other size, 30 pictures a second, grain: still the same film (%d pieces, %d lines)' % (len(F), len(ev)))
    print('ALL RIGHT' if not bad else '%d WRONG' % len(bad))
    return bool(bad)


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda k, d=None: A[A.index(k) + 1] if k in A else d
    if not A:
        sys.exit(__doc__)
    if A[0] == '--test':
        sys.exit(test())
    run(A[0], A[1], A[2], float(opt('--rate', 4)), float(opt('--from', 0)),
        float(opt('--to')) if '--to' in A else None,
        tuple(map(float, opt('--without').split(','))) if '--without' in A else None)
    print(open(A[2] + '.md', encoding='utf-8').read())
