"""Draws graphs that grow and cannot lie, because line, dot, bar, mark and number all come from the same value.

    python kit.py run graph DATA.json OUT.mp4 [--fps 24] [--height 2160] [--ground #090d12]
            the whole graph as a film on a plain ground; OUT without .mp4: a folder of pictures
    python kit.py run graph DATA.json OUT.mp4 --over FILM.mp4 --from 12.5
            drawn over the pictures of a film, from that second on
    python kit.py run graph --look OUT.jpg    six moments of two examples
    python kit.py run graph --test            height of every drawn value against its number, in 4K and in HD; 15 s,
                                              ends with ALL RIGHT

DATA.json holds the same names as Graph():

    {"points": [[0, 0], [4, -15.9], [7, -27.0], [9, -43.0], [14, -26.8]], "title": "The lake begins to fill again",
     "x": "weeks after the dry summer", "y": "water level, change in cm", "slow": {"3": 1.8}}

    title, x, y, note                    heading, names of the axes, a small line below
    kind                                 "line" (measured values, joined by straight pieces), "dots" (not joined),
                                         "bars"
    slow                                 {number of the point: factor} at the one place that matters
    err                                  one number for each value: the whisker, up and down
    scale                                [second, [low, high], seconds]: the scale is drawn anew while everything on
                                         it moves along
    cut                                  [low, high]: limits by hand
    unit, names, ticks, col, big, box    unit behind the numbers, names instead of x values, marks, colour, size of
                                         all letters, place in a 4K picture

In your own program:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, graph                  # KIT = folder of this kit
    G = graph.Graph([(0, 0), (4, -15.9), (7, -27.0)], title="The lake falls", y="water level, change in cm")
    G.draw(img, t)          # float32, red green blue, 0 to 1; t = seconds since the graph began
    G.events                # [(second, what), ...]: when a value lands: for the voice, for a sound
    graph.replace(img, u, "30 % wrong", "1 % wrong", x, y)        # the old number goes up, small and grey with a line
                                                                  # through it, the new one takes its place

Order and rests, because the viewer needs them: the heading says the FINDING, not the subject. Empty axes stand 1.4 s,
so that one reads what is measured. Then the line goes from value to value, soft start and stop, and rests at each
one; the value gets its number when the line ARRIVES, never before. At the end 2.5 s dead still. No bounce, no
overshoot.

It refuses bars that do not stand on zero, and a number that runs through values nobody measured (running only for a
calculated curve). It says by itself: axis cut off, too few values, words smaller than 3 % of the picture height.
Measured: drawn value and number at most .01 pixels apart; 2 s a picture in 4K, processor only.
"""

# Order of events and rests: ideas from the cards of video-shotcraft (Apache 2.0) and from text-to-lottie (MIT), slowed
# down; own code.

# kit: runs=python card=no test=self:--test from=video-shotcraft,text-to-lottie

import json
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

from titles import S, hexc, mask, write, poly, F_SB, F_RG
WHITE, GREY, LINE = (1., 1., 1.), (.74, .78, .82), '#8fe6f4'


def cruise(u, a=.25):
    """0..1 of the time -> 0..1 of the way: soft start, even speed, soft stop"""
    t, v = float(np.clip(u, 0, 1)), 1 / (1 - a)
    return v * t * t / (2 * a) if t < a else 1 - v * (1 - t) ** 2 / (2 * a) if t > 1 - a else v * (t - a / 2)


def steps(lo, hi, about=5):
    """round marks for an axis"""
    r = (hi - lo) / about
    e = 10 ** np.floor(np.log10(r))
    s = e * min((1, 2, 2.5, 5, 10), key=lambda q: abs(q * e - r))
    return [float(v) for v in np.arange(np.ceil(lo / s - 1e-9) * s, hi + s * 1e-6, s)]


def say(v, digits=None, unit=''):
    """a number as one reads it: true minus sign, no empty digits"""
    d = 0 if v == 0 else digits if digits is not None else (0 if abs(v - round(v)) < 1e-9 else 1)
    s = '%.*f' % (d, abs(v))
    return ('\u2212' if v < 0 and float(s) != 0 else '') + s + unit


class Graph:
    def __init__(s, points, title='', x='', y='', note='', unit='', kind='line', err=None, box=(620, 470, 2700, 1290),
        cut=None, col=LINE, digits=None, slow=None, per=1.15, rest=.55, read=1.4, names=None, running=False,
        scale=None, ticks=None, big=1.0):
        s.P = np.asarray(points, float)
        assert s.P.ndim == 2 and len(s.P) >= 1 and (np.diff(s.P[:,
                    0]) > 0).all(), 'values from left to right, each once'
        s.title, s.xl, s.yl, s.note, s.unit = title, x, y, note, unit
        s.kind, s.err, s.box, s.names, s.running, s.scale, s.big = kind, err, box, names, running, scale, big
        s.col = hexc(col) if isinstance(col, str) else np.asarray(col, np.float32)
        s.digits = digits if digits is not None else int((np.abs(s.P[:, 1] - np.round(s.P[:, 1])) > 1e-9).any())
        s.warn = []
        Y = s.P[:, 1]
        E = np.asarray(err if err is not None else np.zeros(len(Y)), float)
        lo, hi = min(0, (Y - E).min()), max(0, (Y + E).max())
        pad = .12 * (hi - lo or 1)
        s.lim = tuple(cut) if cut else (lo - (pad if lo < 0 else 0), hi + (pad if hi > 0 else 0))
        if kind == 'bars' and not s.lim[0] <= 0 <= s.lim[1]:
            raise ValueError('bars must stand on zero: their length IS the value')
        if not s.lim[0] <= 0 <= s.lim[1]:
            s.warn.append('the axis does not contain zero: say so in the picture, a small change looks large')
        if len(Y) < 3 and kind == 'line':
            s.warn.append('a line through %d values: two bars or two numbers say it more honestly' % len(Y))
        if running and kind != 'line':
            raise ValueError('running numbers only for a calculated line')
        w = (s.P[-1, 0] - s.P[0, 0]) or 1
        s.xlim = (s.P[0, 0] - (.10 if kind == 'bars' else .03) * w, s.P[-1, 0] + (.10 if kind == 'bars' else .05) * w)
        s.ticks = ticks
        slow = slow or {}
        s.t0 = .7 + read
        s.arrive, t = [s.t0], s.t0
        s.leave = []
        for i in range(1, len(Y)):
            s.leave.append(t + rest)
            t = t + rest + per * slow.get(i, 1.0)
            s.arrive.append(t)
        s.per = [per * slow.get(i, 1.0) for i in range(len(Y))]
        s.length = t + rest + 2.5 + (scale[2] + 2.0 if scale and scale[0] > t else 0)
        s.events = [(0.0, 'axes')] + [(round(a, 3),
                '%s: %s' % (say(p[0]), say(p[1], s.digits, unit))) for a, p in zip(s.arrive, s.P)]
        for n, q in (('numbers', 78), ('marks and names of the axes', 66), ('note', 60)):
            if q * big / 2160 < .0275:
                s.warn.append('%s are smaller than 3 %% of the picture height' % n)

    # one value for everything
    def limits(s, t):
        if not s.scale:
            return s.lim
        u = cruise((t - s.scale[0]) / s.scale[2])
        return tuple(a + (b - a) * u for a, b in zip(s.lim, s.scale[1]))
    def X(s, x):
        return s.box[0] + (x - s.xlim[0]) / (s.xlim[1] - s.xlim[0]) * s.box[2]
    def Y(s, y, t=0.0):
        lo, hi = s.limits(t)
        return s.box[1] + s.box[3] * (1 - (y - lo) / (hi - lo))
    def value(s, t):
        """where the line has got to: (x, y), and how many values have landed"""
        n = int(sum(a <= t + 1e-9 for a in s.arrive))
        if n == 0:
            return s.P[0], 0
        if n == len(s.P):
            return s.P[-1], n
        u = cruise((t - s.leave[n - 1]) / (s.arrive[n] - s.leave[n - 1]))
        return s.P[n - 1] + (s.P[n] - s.P[n - 1]) * u, n

    def draw(s, img, t, a=1.0):
        k = img.shape[1] / 3840
        g = s.big
        q = k * 1.5
        f = float(S(0, .6, t)) * a
        if f <= .003:
            return
        x0, y0, w, h = s.box
        lo, hi = s.limits(t)
        W = lambda txt, path, size, x, base, col, al, side='L': write(img, txt, path, size * g * k, x * k, base * k,
            col, al, .55, side=side, k=q)
        if s.title:
            W(s.title, F_SB, 112, x0, y0 - 150, WHITE, f)
        for v in (s.ticks or steps(lo, hi)):  # marks travel with the scale and vanish at its edge
            if not lo - 1e-9 <= v <= hi + 1e-9:
                continue
            y = s.Y(v, t)
            e = f * float(S(0, .035, min(v - lo, hi - v) / (hi - lo) + .036))
            poly(img, [(x0 * k, y * k), ((x0 + w) * k, y * k)], GREY, max((7 if v == 0 else 4) * k, 1),
                e * (.75 if v == 0 else .22), shadow=0)
            W(say(v, unit=s.unit), F_RG, 66, x0 - 34, y + 23, GREY, e, 'R')
        if s.yl:
            W(s.yl, F_RG, 66, x0, y0 - 46, GREY, f)
        base = s.Y(0, t) if lo <= 0 <= hi else y0 + h
        bottom = y0 + h + 92
        for i, p in enumerate(s.P):
            W(s.names[i] if s.names else say(p[0]), F_RG, 66, s.X(p[0]), bottom, GREY, f, 'C')
        if s.xl:
            W(s.xl, F_RG, 66, x0 + w, bottom + 96, GREY, f, 'R')
        if s.note:
            W(s.note, F_RG, 60, x0, bottom + 96, GREY, f * .85)
        (x, y), n = s.value(t)
        if s.kind == 'bars':
            b = .30 * w / max(len(s.P) - 1, 1) if len(s.P) > 1 else .2 * w
            b = min(b, 300)
            for i, p in enumerate(s.P):
                u = cruise((t - s.arrive[i] + s.per[i]) / s.per[i]) if i else cruise((t - s.arrive[0] + .9) / .9)
                if u > 0 and t > s.arrive[i] - s.per[i] - .9:
                    _block(img, (s.X(p[0]) - b / 2) * k, (s.X(p[0]) + b / 2) * k, s.Y(0, t) * k, s.Y(p[1] * u, t) * k,
                        s.col, f)
        elif s.kind == 'line' and n:
            L = [(s.X(p[0]) * k,
                    s.Y(p[1], t) * k) for p in s.P[:n]] + ([(s.X(x) * k, s.Y(y, t) * k)] if n < len(s.P) else [])
            len(L) > 1 and poly(img, L, s.col, 13 * g * k, f, shadow=.3)
        for i, p in enumerate(s.P[:n]):
            u = t - s.arrive[i]
            e = f * float(S(0, .30, u))
            px, py = s.X(p[0]), s.Y(p[1], t)
            if s.err is not None and s.err[i] > 0:
                r = s.err[i] * float(S(0, .45, u))
                top, low = s.Y(p[1] + r, t), s.Y(p[1] - r, t)
                [poly(img, [(X1 * k, Y1 * k), (X2 * k, Y2 * k)], WHITE, max(5 * k, 1), e * .8,
                        shadow=0) for X1, Y1, X2, Y2 in ((px, top, px, low), (px - 20, top, px + 20, top),
                        (px - 20, low, px + 20, low))]
            if s.kind != 'bars':
                _dot(img, px * k, py * k, 23 * g * k, s.col, f * float(S(0, .18, u)))
            tx, ty, side = s.place(i, t)
            W(say(p[1], s.digits, s.unit), F_SB, 78, tx, ty, WHITE, e, side)
        if s.running and 0 < n < len(s.P) and s.leave[n - 1] < t:
            W(say(y, s.digits, s.unit), F_SB, 78, s.X(x) + 44, s.Y(y, t) - 34, WHITE, f)

    def place(s, i, t):
        """where the number of value i stands: over a peak, under a valley, in the free corner beside a slope; off the
        whisker, inside the picture"""
        p = s.P
        e = s.err[i] if s.err is not None else 0
        if s.kind == 'bars':
            up = p[i, 1] >= 0
            return s.X(p[i, 0]), s.Y(p[i, 1] + (e if up else -e), t) + (-34 if up else 90) * s.big, 'C'
        a = p[i, 1] - p[i - 1, 1] if i else 0
        b = p[i + 1, 1] - p[i, 1] if i + 1 < len(p) else 0
        up = a > 0
        # the line goes on in the same sense: the free corner beside it
        if 0 < i < len(p) - 1 and a * b > 0:
            x = s.X(p[i, 0])
            return (x + 38, s.Y(p[i, 1], t) - 34 * s.big, 'L') if a < 0 else (x - 38, s.Y(p[i, 1], t) - 34 * s.big,
                'R')
        if i == 0:
            up = b <= 0
        if i == len(p) - 1:
            up = a >= 0
        y = s.Y(p[i, 1] + (e if up else -e), t) + (-50 if up else 112) * s.big
        if y - 60 < s.box[1] and up:
            y = s.Y(p[i, 1] - e, t) + 112 * s.big
        if y > s.box[1] + s.box[3] and not up:
            y = s.Y(p[i, 1] + e, t) - 50 * s.big
        return s.X(p[i, 0]), y, 'C'


def _dot(img, x, y, r, col, a):
    m = int(r + 4)
    X0, Y0, X1, Y1 = max(int(x) - m, 0), max(int(y) - m, 0), min(int(x) + m + 1, img.shape[1]), min(int(y) + m + 1,
        img.shape[0])
    if X1 <= X0 or Y1 <= Y0 or a <= 0:
        return
    v, u = np.mgrid[Y0:Y1, X0:X1].astype(np.float32)
    d = np.clip(r + .5 - np.hypot(u + .5 - x, v + .5 - y), 0, 1)
    q = img[Y0:Y1, X0:X1]
    q += (np.asarray(col, np.float32) - q) * (d * a)[..., None]


def _block(img, xa, xb, ya, yb, col, a):
    """a filled bar whose ends lie exactly at ya and yb, also between two pixels"""
    y0, y1 = min(ya, yb), max(ya, yb)
    X0, X1, Y0, Y1 = int(np.floor(xa)), int(np.ceil(xb)), int(np.floor(y0)), int(np.ceil(y1))
    if Y1 <= Y0 or a <= 0:
        return
    cx = np.clip(np.minimum(np.arange(X0, X1) + 1, xb) - np.maximum(np.arange(X0, X1), xa), 0, 1)
    cy = np.clip(np.minimum(np.arange(Y0, Y1) + 1, y1) - np.maximum(np.arange(Y0, Y1), y0), 0, 1)
    q = img[Y0:Y1, X0:X1]
    q += (np.asarray(col, np.float32) - q) * (cy[:, None] * cx[None] * a)[..., None].astype(np.float32)


def replace(img, u, old, new, x, y, size=150, col=LINE, stay=1.6):
    """old number or old belief alone (stay seconds), then in .8 s it goes up, small and grey with a line through it,
    and the new one stands in its place. x, y: left end of the baseline in 4K pixels"""
    k = img.shape[1] / 3840
    g = float(S(stay, stay + .8, u))
    z = size * (1 - .54 * g)
    c = np.array(WHITE) * (1 - g) + np.array((.60, .64, .68)) * g
    Y = y - g * size * 1.15
    w = mask(old, F_SB, round(z * k, 2))[2]
    write(img, old, F_SB, z * k, x * k, Y * k, c, float(S(0, .35, u)), .5, k=k * 1.5)
    if g > .45:
        q = float(S(.45, 1, g))
        poly(img, [(x * k, (Y - z * .30) * k), (x * k + w * q, (Y - z * .30) * k)], c, max(8 * k, 1), 1.0, shadow=0)
    write(img, new, F_SB, size * k, x * k, y * k, hexc(col), float(S(stay + .55, stay + 1.0, u)), .5, k=k * 1.5)


EXAMPLE = dict(points=[(0, 0), (4, -15.9), (7, -27.0), (9, -43.0), (14, -26.8)], title='The lake begins to fill again',
    x='weeks after the dry summer', y='water level, change in cm', note='example with made-up numbers', slow={3: 1.6})


def test():
    bad = []
    ok = lambda what, q, more='': (print('TEST %-4s %s  %s' % ('ok' if q else 'BAD', what, more)),
        q or bad.append(what))
    for W in (3840, 1920):
        H = W * 9 // 16
        k = W / 3840
        worst = 0
        G = Graph(col=(1, 0, 0), kind='dots', **EXAMPLE)
        for i, (t, p) in enumerate(zip(G.arrive, G.P)):  # the drawn dot: middle of all red pixels right there
            im = np.zeros((H, W, 3), np.float32)
            G.names = [''] * 5
            G.place = lambda i, t: (-900, -900, 'C')
            G.draw(im, t + .5)
            cx, cy = G.X(p[0]) * k, G.Y(p[1], t) * k
            r = int(23 * k) + 2
            a = im[int(cy) - r:int(cy) + r + 1, int(cx) - r:int(cx) + r + 1]
            m = np.clip(a[..., 0] - a[..., 1], 0, 1)
            yy = (np.arange(m.shape[0])[:, None] * m).sum() / m.sum() + int(cy) - r + .5
            lo, hi = G.lim
            seen = lo + (1 - (yy / k - G.box[1]) / G.box[3]) * (hi - lo)
            worst = max(worst, abs(seen - p[1]) / (hi - lo) * G.box[3] * k)
        ok('line at %d: every dot stands where its number says' % W, worst < 1.0,
            'at most %.2f pixels beside it' % worst)
        B = Graph([(1, 30.1), (2, 1.2), (3, 12.5)], kind='bars', col=(1, 0, 0), unit=' %')
        B.place = lambda i, t: (-900, -900, 'C')
        im = np.zeros((H, W, 3), np.float32)
        B.draw(im, B.length)
        worst = 0
        for p in B.P:
            c = np.clip(im[:, int(B.X(p[0]) * k), 0] - im[:, int(B.X(p[0]) * k), 1], 0, 1)
            worst = max(worst, abs(c.sum() - (B.Y(0) - B.Y(p[1])) * k))
        ok('bars at %d: length = value' % W, worst < 1.0, 'at most %.2f pixels' % worst)
    G = Graph(**EXAMPLE)
    T = np.arange(0, G.length, 1 / 24)
    V = np.array([G.value(t)[0] for t in T])
    ok('the line never passes a value and comes back',
        all(min(G.P[i][1], G.P[i + 1][1]) - 1e-9 <= y <= max(G.P[i][1], G.P[i + 1][1]) + 1e-9 for (x,
                y) in V for i in [min(int(np.searchsorted(G.P[:, 0], x, 'right')) - 1, 3)]))
    ok('no number before its value has landed',
        all(G.value(a - .02)[1] == i for i, a in enumerate(G.arrive))
        and all(G.value(a)[1] == i + 1 for i, a in enumerate(G.arrive)))
    im1, im2 = (np.zeros((540, 960, 3), np.float32) for _ in 'ab')
    G.draw(im1, G.length - 1.2)
    G.draw(im2, G.length - .2)
    ok('dead still at the end', np.array_equal(im1, im2))
    wide = lambda p: mask(say(p[1]), F_SB, 78.0)[2]
    boxes = [(x - wide(p) * dict(L=0, C=.5, R=1)[c], y - 62, x + wide(p) * dict(L=1, C=.5, R=0)[c],
            y + 14) for i, p in enumerate(G.P) for x, y, c in [G.place(i, 99)]]
    hit = [(i, j) for i, b in enumerate(boxes) for j in range(4) for u in np.linspace(0, 1,
            60)
        for X, Y in [(G.X(G.P[j][0]) * (1 - u) + G.X(G.P[j + 1][0]) * u,
                G.Y(G.P[j][1]) * (1 - u) + G.Y(G.P[j + 1][1]) * u)] if b[0] < X < b[2] and b[1] < Y < b[3]]
    ok('no number lies on the line', not hit, hit[:2] or '')
    N = Graph([(0, 1), (1, 2), (2, 3)], scale=(9.0, (0, 40), 3.0))
    ok('new scale: marks, line and numbers move together',
        abs((N.Y(3, 99) - N.Y(0, 99)) / (N.Y(3, 0) - N.Y(0, 0)) - N.lim[1] / 40) < 1e-9 and N.Y(0, 0) == N.Y(0, 99))
    for what, f in (('bars that do not stand on zero',
            lambda: Graph([(1, 80), (2, 82), (3, 84)], kind='bars', cut=(78, 85))),
        ('numbers that run through values nobody measured',
            lambda: Graph([(1, 80), (2, 82), (3, 84)], kind='dots', running=True))):
        try:
            f()
            ok('refuses ' + what, False)
        except ValueError as e:
            ok('refuses ' + what, True, str(e))
    ok('warns about a cut axis and too few values', len(Graph([(0, 97), (1, 99)], cut=(95, 100)).warn) == 2)
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    sys.exit(1 if bad else 0)


def film(G, out, fps=24., height=2160, ground='#090d12', over=None, start=0.):
    """the whole graph as a film (.mp4) or as numbered pictures (a folder): on a plain ground, or over the pictures of
    a film from second `start` on"""
    import cv2
    W, H, n = height * 16 // 9, height, int(round(G.length * fps)) + 1
    plain = np.zeros((H, W, 3), np.float32) + hexc(ground)
    c = cv2.VideoCapture(over) if over else None
    if c:
        c.set(cv2.CAP_PROP_POS_MSEC, 1000 * start)
    pipe, last = None, plain
    if out.lower().endswith(('.mp4', '.mov')):
        pipe = subprocess.Popen([moviekit.tool("ffmpeg"), '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                '-s', '%dx%d' % (W, H), '-r', '%g' % fps, '-i', '-', '-vf',
                'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p,'
                'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv', '-c:v', 'libx264', '-crf',
                '14', '-preset', 'medium', '-threads', '4', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    else:
        os.makedirs(out, exist_ok=True)
    for f in range(n):
        if c:
            good, a = c.read()
            if good:
                last = cv2.resize(a, (W, H), interpolation=cv2.INTER_AREA)[..., ::-1].astype(np.float32) / 255
        im = last.copy()
        G.draw(im, f / fps)
        im = np.uint8(np.clip(im, 0, 1) * 255 + .5)
        if pipe:
            pipe.stdin.write(im.tobytes())
        else:
            cv2.imwrite('%s/%04d.png' % (out, f + 1), im[..., ::-1])
    if pipe:
        pipe.stdin.close()
        assert pipe.wait() == 0
    return n


def look(out):
    """six moments of two examples on one page"""
    from PIL import Image
    G = Graph(**EXAMPLE)
    B = Graph([(1, 24.5), (2, 9.8), (3, 14.0), (4, 3.2)], kind='bars', names=['A', 'B', 'C', 'D'],
        title='A is the strongest of four', y='example with made-up numbers, %', unit=' %', col='#ffd27a')
    page = np.zeros((3 * 540, 2 * 960, 3), np.float32)
    for i, (g, t) in enumerate(((G, 1.6), (G, G.arrive[2] + .3), (G, G.arrive[3] - .5), (G, G.length),
            (B, B.arrive[2] - .4), (B, B.length))):
        im = np.zeros((1080, 1920, 3), np.float32) + np.float32([.035, .05, .07])
        g.draw(im, t)
        y, x = i // 2 * 540, i % 2 * 960
        page[y:y + 540, x:x + 960] = im.reshape(540, 2, 960, 2, 3).mean((1, 3))
    Image.fromarray(np.uint8(np.clip(page, 0, 1) * 255 + .5)).save(out, quality=92)
    print('lands:', G.events, 'length %.1f s' % G.length, G.warn)


def main(A):
    opt = lambda k, d: type(d)(A[A.index(k) + 1]) if k in A else d
    if '--test' in A:
        test()
    elif '--look' in A:
        look(A[A.index('--look') + 1])
    elif len(A) >= 2:
        k = json.load(open(A[0], encoding='utf-8'))
        k['slow'] = {int(i): v for i, v in (k.get('slow') or {}).items()}
        G = Graph(**k)
        n = film(G, A[1], opt('--fps', 24.), opt('--height', 2160), opt('--ground', '#090d12'),
            opt('--over', '') or None, opt('--from', 0.))
        print('%s: %d pictures, %.1f s' % (A[1], n, G.length))
        print('\n'.join('  %6.2f s  %s' % q for q in G.events))
        print('\n'.join('  CAREFUL: ' + q for q in G.warn))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
