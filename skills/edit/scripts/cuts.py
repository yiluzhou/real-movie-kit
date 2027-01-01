"""Looks at every cut of a finished film or a preview, and at the whole film as small as on a phone.

    python kit.py run cuts FILM.mp4 OUT [--fast] [--from 0 --to 60]
            processor only; about real time for 4K at 60 pictures a second, --fast (every second picture) half of it
    python kit.py run cuts --test    10 s, ends with ALL RIGHT

    OUT_cuts.jpg     a strip across every cut, 0.2 s before to 0.2 s after: flashes, single foreign pictures, jumps,
                     two shots that look the same
    OUT_phone.jpg    one picture of every shot, 360 pixels wide = as large as on a phone held upright. Can every label
                     be read? Is it clear at once what the picture shows?

Printed: how the picture moves before and after each cut, in picture widths a second. The eye keeps the movement
across a cut:

    TURNS ROUND    left before, right after (or zoom in, then zoom out) with nothing in the picture that causes it:
                   looks like a mistake. Give the next shot the same direction, or let it begin at rest
    STOPS          a fast move is cut to a shot that stands still: fine on a hit, otherwise it bumps

Moves below 0.03 widths a second count as rest; in calm films most cuts go from rest to rest, and that is right. Cuts
between pictures that look alike (grey models, one room seen twice) are found too. Dissolves are not cuts: `like_this`
(skill story) names them.
"""

# Idea and names: the "motion doctrine" of HyperFrames by HeyGen (Apache 2.0,
# https://github.com/heygen-com/hyperframes); code and measuring are own.

# kit: runs=python card=no test=self:--test from=hyperframes,rea-video

import sys, os, subprocess, math
import numpy as np, cv2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import like_this  # its rule for cuts between pictures that look alike
FF = moviekit.tool("ffmpeg")
W, H = 480, 270


def frames(p, a=0, b=None, step=1):
    c = [FF, '-v', 'error', *(['-ss', str(a)] if a else []), *(['-to', str(b)] if b else []), '-i', p, '-an', '-vf',
        ('select=not(mod(n\\,%d)),' % step if step > 1 else '') + 'scale=%d:%d:flags=area' % (W, H),
        *(['-fps_mode', 'passthrough'] if step > 1 else []), '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-']
    q = subprocess.Popen(c, stdout=subprocess.PIPE, bufsize=W * H * 30)
    while True:
        d = q.stdout.read(W * H * 3)
        if len(d) < W * H * 3:
            break
        yield np.frombuffer(d, np.uint8).reshape(H, W, 3)
    q.stdout.close()
    q.wait()


def rate(p):
    v = cv2.VideoCapture(p)
    f = v.get(cv2.CAP_PROP_FPS) or 24
    v.release()
    return f


def move(P, fps):
    """(right, down, zoom) of what the picture shows, in picture widths a second (zoom: share a second), from a few
    pictures in a row"""
    out = []
    for a, b in zip(P, P[1:]):
        a, b = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), cv2.cvtColor(b, cv2.COLOR_BGR2GRAY)
        q = cv2.goodFeaturesToTrack(a, 200, .01, 8)
        if q is None or len(q) < 8:
            continue
        r, ok, _ = cv2.calcOpticalFlowPyrLK(a, b, q, None, winSize=(21, 21))
        ok = ok.ravel() == 1
        if ok.sum() < 8:
            continue
        M, _ = cv2.estimateAffinePartial2D(q[ok], r[ok], ransacReprojThreshold=1.0)
        if M is None:
            continue
        s = math.hypot(M[0, 0], M[1, 0])
        c = M[:, :2] @ [W / 2, H / 2] + M[:, 2] - [W / 2, H / 2]
        out.append((c[0] / W * fps, c[1] / W * fps, (s - 1) * fps))
    return np.median(out, 0) if out else np.zeros(3)


def word(m, rest=.03):
    x, y, z = m
    w = []
    if math.hypot(x, y) > rest:
        w.append(('right' if x > 0 else 'left') if abs(x) >= abs(y) else ('down' if y > 0 else 'up'))
        w[-1] += ' %.2f' % math.hypot(x, y)
    if abs(z) > rest:
        w.append('zoom %s %.2f' % ('in' if z > 0 else 'out', abs(z)))
    return ' + '.join(w) or 'rest'


def judge(a, b, rest=.03):
    va, vb = np.array(a[:2]), np.array(b[:2])
    na, nb = np.linalg.norm(va), np.linalg.norm(vb)
    if na > 2 * rest and nb > 2 * rest and va @ vb < -.5 * na * nb:
        return 'TURNS ROUND'
    if abs(a[2]) > 2 * rest and abs(b[2]) > 2 * rest and a[2] * b[2] < 0:
        return 'TURNS ROUND (zoom)'
    if max(na, abs(a[2])) > .25 and max(nb, abs(b[2])) < rest:
        return 'STOPS'
    return ''


def run(film, out, step=1, a=0, b=None):
    fps = rate(film) / step
    n = max(4, round(.2 * fps))
    buf = []
    d = []
    small = None
    F = []
    cand = []
    tiny = []
    # once through: small pictures of all, larger ones only round the cuts
    for i, im in enumerate(frames(film, a, b, step)):
        s = cv2.resize(im, (96, 54), interpolation=cv2.INTER_AREA).astype(np.float32).mean(2)
        d.append(0 if small is None else float(np.abs(s - small).mean()))
        small = s
        tiny.append(s)
        F.append(cv2.imencode('.jpg', im, [1, 92])[1])
    if not F:
        sys.exit('no pictures in ' + film)
    d = np.array(d)
    cuts = [i for i in range(1,
            len(d)) if d[i] > 9 and d[i] > 4 * np.median(np.r_[.5, d[max(i - 8, 1):i], d[i + 1:i + 9]])]
    cuts = sorted(cuts
        + [i for i, c in like_this.one_step(np.array(tiny)) if c >= .06 and all(abs(i - j) > 2 for j in cuts)])
    cuts = [c for k, c in enumerate(cuts) if k == 0 or c - cuts[k - 1] > 2]
    at = lambda i: cv2.imdecode(F[min(max(i, 0), len(F) - 1)], 1)
    clock = lambda i: '%d:%05.2f' % ((a + i / fps) // 60, (a + i / fps) % 60)
    rows = []
    res = []
    for c in cuts:
        A, B = [at(i) for i in range(max(c - 6, 0), c)], [at(i) for i in range(c, min(c + 6, len(F)))]
        ma, mb = move(A, fps), move(B, fps)
        j = judge(ma, mb)
        res.append((c, ma, mb, j))
        print('CUT %s  before: %-22s after: %-22s %s' % (clock(c), word(ma), word(mb), j))
        idx = np.unique(np.linspace(c - n, c + n - 1, 8).round().astype(int))
        r = np.hstack([cv2.resize(at(i), (240, 135), interpolation=cv2.INTER_AREA) for i in idx]
            + [np.zeros((135, 240 * (8 - len(idx)), 3), np.uint8)])
        x = int(np.searchsorted(idx, c)) * 240
        cv2.line(r, (x, 0), (x, 134), (0, 220, 255), 2)
        cv2.putText(r, '%s %s' % (clock(c), j), (6, 18), 0, .5, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(r, '%s %s' % (clock(c), j), (6, 18), 0, .5, (0, 220, 255), 1, cv2.LINE_AA)
        rows.append(r)
    for k in range(0, len(rows), 14):
        cv2.imwrite('%s_cuts%s.jpg' % (out, '' if len(rows) <= 14 else '_%d' % (k // 14 + 1)),
            np.vstack(rows[k:k + 14]), [1, 88])
    E = [0] + cuts + [len(F)]
    S = []
    for p, q in zip(E, E[1:]):
        i = (p + q) // 2
        im = cv2.resize(at(i), (360, 202), interpolation=cv2.INTER_AREA)
        cv2.putText(im, clock(i), (4, 12), 0, .35, (0, 0, 0), 2, cv2.LINE_AA)
        cv2.putText(im, clock(i), (4, 12), 0, .35, (255, 255, 255), 1, cv2.LINE_AA)
        S.append(cv2.copyMakeBorder(im, 3, 3, 3, 3, cv2.BORDER_CONSTANT, value=(30, 30, 30)))
    while len(S) % 5:
        S.append(np.full_like(S[0], 30))
    rows = [np.hstack(S[k:k + 5]) for k in range(0, len(S), 5)]
    for k in range(0, len(rows), 9):
        cv2.imwrite('%s_phone%s.jpg' % (out, '' if len(rows) <= 9 else '_%d' % (k // 9 + 1)),
            np.vstack(rows[k:k + 9]), [1, 92])
    bad = [r for r in res if r[3]]
    print(
        '%d cuts, %d shots of %.1f s on average; %s. Look at %s_cuts*.jpg and %s_phone*.jpg at full size' % (
            len(cuts), len(cuts) + 1, len(F) / fps / (len(cuts) + 1),
            '%d to look at: %s' % (len(bad),
                ', '.join(clock(r[0]) for r in bad)) if bad else 'the movement goes on well at every cut', out, out))
    return [(c / fps, j) for c, _, _, j in res]


def test():
    import tempfile, shutil
    t = tempfile.mkdtemp(dir=moviekit.temp())
    g = np.random.default_rng(1)
    fps = 30
    S = []
    ok = True
    for k in range(5):
        a = np.zeros((700, 1300), np.float32)
        [a.__iadd__(cv2.GaussianBlur(g.standard_normal(a.shape).astype(np.float32), (0, 0), s) * s) for s in (2, 6,
                20)]
        a = (a - a.min()) / np.ptp(a)
        S.append(cv2.merge([np.uint8(np.clip(a * 255 * c + 20 * k, 0, 255)) for c in g.uniform(.5, 1, 3)]))
    v = cv2.VideoWriter(t + '/f.mp4', cv2.VideoWriter_fourcc(*'mp4v'), fps, (640, 360))
    want = [('left', .15, 0), ('left', .12, 0), ('right', .15, 0), ('in', 0, .15), ('out', 0, -.15)]
    for k, (n, s, z) in enumerate(want):
        for i in range(45):
            q = (1 + z * i / fps)
            x = 650 + (s * 640 * i / fps if n == 'left' else -s * 640 * i / fps)
            M = np.float32([[q, 0, 320 - q * x], [0, q, 180 - q * 350]])
            v.write(cv2.warpAffine(S[k], M, (640, 360), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT))
    v.release()
    r = run(t + '/f.mp4', t + '/o')
    T = [q[0] for q in r]
    J = [q[1] for q in r]
    for c, m in ((len(r) == 4 and max(abs(a - b) for a, b in zip(T, (1.5, 3, 4.5, 6))) < .04,
            'all four cuts found at the right second %s' % np.round(T, 2)),
        (J[:2] == ['', 'TURNS ROUND'], 'left to left is fine, left to right is named'),
        (J[3:] == ['TURNS ROUND (zoom)'], 'zoom in to zoom out is named'),
        (os.path.exists(t + '/o_cuts.jpg') and os.path.exists(t + '/o_phone.jpg'), 'both pages are there')):
        print('ok   ' if c else 'WRONG', m)
        ok &= bool(c)
    shutil.rmtree(t, ignore_errors=True)
    print('ALL RIGHT' if ok else 'WRONG')
    sys.exit(not ok)


if __name__ == '__main__':
    v = sys.argv[1:]
    opt = lambda n, d: float(v[v.index(n) + 1]) if n in v else d
    if '--test' in v:
        test()
    if len(v) < 2:
        sys.exit(__doc__)
    run(v[0], v[1], 2 if '--fast' in v else 1, opt('--from', 0), opt('--to', 0) or None)
