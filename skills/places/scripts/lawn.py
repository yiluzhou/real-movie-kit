"""A mown home lawn of real grass with cut blades, straw, clover, weeds and longer grass at every edge.

Shoots of three leaves of different age, cut square and torn at mowing height, straw and thatch, soil that looks
through. Plain meshes and copies. Holds from about 0.35 m (HD) or 0.7 m (4K).

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, lawn
    L = lawn.grow(lawn.box(-4, 0, 4, 6),                           # outline of the lawn in metres, soil at z = 0
                  ground=[lawn.thing("slab", lawn.box(-4, -2, 4, 0), top=.03),       # hard: nothing grows inside,
                                                                                     # longer blades hang over its edge
                          lawn.thing("post", lawn.box(1.95, 2.95, 2.05, 3.05), top=1.8),
                          lawn.thing("stone", lawn.disc(1, 2, .12), top=.05),
                          lawn.thing("hose", lawn.box(-1, 1, 0, 1.03), top=.02, soft=True),        # soft: lies ON the
                                                                                     # grass, which is pressed down
                          lawn.lane([(0, 0), (.6, 6)], .45)],      # where people walk: thin, short, bare soil
                  cams=[camera], width=3840, seed=3)               # the cameras decide what is built finely: call it
                                                                   # when they stand; a moving one: frames=range(1, 240)
    print(L.report); print(lawn.check(L))                          # an empty list is good; it names roots in a slab,
                                                                   # bald places, a wrong cut
    L.at(x, y)                                                     # height of the grass there

Three densities by the nearest distance: near while a picture point is smaller than 1.5 mm on the ground, mid up to
3.2 mm, far beyond (35 mm lens, 4K: 5.6 and 12 m).

    cut    mowing height (.064 m = 2.5 inches; American lawns 2.5 to 3.5 inches)
    dry    0 to 1, straw in the sward: the yellow of a real lawn comes from dead matter, NOT from a yellower green
    wind   (1, 0) turns all clumps within 43 degrees of downwind, then breeze.grass(L, wind, ...)

Colour aimed at, beside a white card in the same sun: red/green .8, blue/green .25; brightness comes out at .07 to .09
of the card (the test measures it). Too green in the finished picture? That is the camera's contrast, not the paint:
correct the greens afterwards (skill look: greens, develop --greens .7). Fallen leaves: leaves.litter(L, ...).

109 m2 in HD: 0.81 million own triangles, 8.2 million drawn, 4 s. No 4K picture has been made yet.
"""

# kit: runs=module card=no test=test_garden from=backyard-pov,polyhaven

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import garden_base as gb
import numpy as np
from garden_base import box, disc, noise, rng, sdf, smooth  # noqa: F401  (box and disc are for the caller)

# ------------------------------------------------------------------ numbers
# width mm, spread, colour (share of light thrown back by a leaf in all, before straw)
GRASS = {'blue': (2.3, .4, (.080, .186, .027)), 'rye': (2.9, .6, (.102, .235, .026)), 'tall': (4.6, .8, (.074, .171, .023)),
         'fine': (1.1, .25, (.115, .213, .038)), 'crab': (6.8, 1.0, (.160, .300, .040))}
STRAW = np.array([(.46, .36, .145), (.36, .267, .099), (.26, .184, .065), (.17, .112, .041)])
CLOVER, WEED, SOIL = (.072, .182, .024), (.092, .190, .032), (.052, .036, .024)
# clumps a m2, radius, shoots, stations, columns, blade width x, mats of thatch a m2
LEVEL = {'near': (400, .036, 26, 8, 3, 1.0, 150), 'mid': (84, .078, 94, 5, 2, 1.25, 26),
    'far': (42, .115, 100, 3, 2, 2.1, 0)}
# metres a picture point covers on the ground: border near/mid, mid/far
PIXEL = (.0015, .0032)
FRINGE = {'slab': .055, 'fence': .13, 'wall': .10, 'post': .06, 'stone': .05, 'trunk': .12, 'bed': .06}


def thing(kind, outline, top=.03, soft=False, fringe=None):
    """What stands or lies on the lawn. top = height of its upper face above the soil. hard: no roots inside. soft:
    ball, hose, toy: blades pressed to 38 %."""
    return dict(kind=kind, poly=[tuple(p) for p in outline], top=top, soft=soft,
        fringe=0 if soft else FRINGE.get(kind, .05) if fringe is None else fringe)


def lane(points, width=.45, strength=1.0):
    """A way that feet have worn into the lawn."""
    return dict(kind='lane', way=[tuple(p) for p in points], width=width, strength=strength)


# ------------------------------------------------------------------ blades
def _straw(g, n, dark=1.0):
    t = g.random(n) ** .8 * (len(STRAW) - 1)
    i = np.minimum(t.astype(int), len(STRAW) - 2)
    return (STRAW[i] + (STRAW[i + 1] - STRAW[i]) * (t - i)[:, None]) * (1 + .14 * g.standard_normal(n))[:,
        None] * dark


def blades(g, root, head, lean, bend, length, width, colour, cut=None, dead=None, stations=8, columns=3, power=1.6,
    floor=.002, edge=None, tips=.22):
    """Many blades at once -> (Soup.add arguments, heights of the cut tips). root (n, 3); head = compass angle it
    leans to; lean, bend in radians from the vertical;
    cut = height per blade, or inf; edge = (top): the line x = 0 is the side of a thing that is `top` high, blades lie
    on it or are pressed against it."""
    n, F = len(length), 26
    s = np.linspace(0, 1, F)
    dead = np.zeros(n, bool) if dead is None else dead
    th = np.clip(lean[:, None] + bend[:, None] * s ** power, -.3, 2.0)
    psi = head[:, None] + (g.standard_normal(n) * .35)[:, None] * s ** 2 + (g.standard_normal(n) * .5 * dead)[:,
        None] * np.sin(s * 7 + g.random(n)[:, None] * 6)
    tm, pm, ds = (th[:, 1:] + th[:, :-1]) / 2, (psi[:, 1:] + psi[:, :-1]) / 2, length[:, None] / (F - 1)
    zero = np.zeros((n, 1))
    X = root[:, :1] + np.concatenate([zero, np.cumsum(np.sin(tm) * np.cos(pm) * ds, 1)], 1)
    Yy = root[:, 1:2] + np.concatenate([zero, np.cumsum(np.sin(tm) * np.sin(pm) * ds, 1)], 1)
    Z = root[:, 2:3] + np.concatenate([zero, np.cumsum(np.cos(tm) * ds, 1)], 1)
    end = np.ones(n)
    is_cut = np.zeros(n, bool)
    if cut is not None:
        over = Z > cut[:, None]
        is_cut = over.any(1)
        k = np.maximum(over.argmax(1), 1)
        r = np.arange(n)
        f = (cut - Z[r, k - 1]) / np.maximum(Z[r, k] - Z[r, k - 1], 1e-9)
        end = np.where(is_cut, (k - 1 + np.clip(f, 0, 1)) / (F - 1), 1.0)
    q = {8: (0, .10, .24, .40, .57, .75), 5: (0, .25, .55), 3: (0,)}.get(stations,
        tuple(np.linspace(0, .8, stations - 2)))
    tip = np.where(is_cut, g.uniform(.0014, .0036, n) / np.maximum(length * end, 1e-6), .09)
    S = np.concatenate([np.tile(q, (n, 1)), (1 - np.minimum(tip, .2))[:, None], np.ones((n, 1))], 1) * end[:, None]
    i = np.minimum((S * (F - 1)).astype(int), F - 2)
    f = S * (F - 1) - i
    r = np.arange(n)[:, None]
    P = np.stack([A[r, i] * (1 - f) + A[r, i + 1] * f for A in (X, Yy, Z)], -1)
    a, p = th[r, i] * (1 - f) + th[r, i + 1] * f, psi[r, i] * (1 - f) + psi[r, i + 1] * f
    T = np.stack([np.sin(a) * np.cos(p), np.sin(a) * np.sin(p), np.cos(a)], -1)
    S0 = np.stack([-np.sin(p), np.cos(p), np.zeros_like(p)], -1)
    N0 = np.stack([-np.cos(a) * np.cos(p), -np.cos(a) * np.sin(p), np.sin(a)], -1)
    tw = ((g.standard_normal(n) * (.5 + .7 * dead))[:, None] * S ** 1.3)[..., None]
    side, up = S0 * np.cos(tw) + N0 * np.sin(tw), N0 * np.cos(tw) - S0 * np.sin(tw)
    w = width[:, None] * (.55 + .45 * smooth(0, .22, S)) * np.maximum(1 - np.maximum((S - .56) / .44, 0) ** 1.8, .05)
    w = w[..., None]
    fold = (g.uniform(.12, .34, n) * np.where(dead, 1.5, 1))[:, None, None]
    if columns == 3:
        V = np.stack([P + side * w / 2 + up * w * fold, P, P - side * w / 2 + up * w * fold], 2)
    else:
        V = np.stack([P + side * w / 2, P - side * w / 2], 2)
    torn = (g.uniform(-.45, .45, (n, 2)) * width[:, None] * is_cut[:, None])[..., None] * T[:, -1:, :]
    V[:, -1, 0] += torn[:, 0]
    V[:, -1, -1] += torn[:, 1]
    lift = floor + g.random(n)[:, None, None] * .004
    # what hangs down lies on the ground
    V[..., 2] = np.where(V[..., 2] < lift, lift + (V[..., 2] - lift) * .06, V[..., 2])
    if edge is not None:
        x, z = V[..., 0], V[..., 2]
        if edge < .08:  # a low thing: the blade comes to lie on it
            on = (x > -.0005) & (z < edge + .001)
            V[..., 2] = np.where(on, edge + .0008 + .5 * lift, z)
        else:  # a high one: it is pressed against it
            V[..., 0] = np.where((x > -.001) & (z < edge), -.001 - .25 * lift, x)
    # colour
    c = np.repeat(colour[:, None, :], S.shape[1], 1)
    pale = np.array((.21, .25, .085))
    low = ((1 - smooth(0, .26, S)) * .5 * ~dead[:, None])[..., None]
    c = c * (1 - low) + pale * low
    st = _straw(g, n)
    long = np.where((g.random(n) < tips) & ~dead, g.uniform(.10, .45, n), 0)[:, None]
    t = smooth(1 - long, 1 - long * .35 + 1e-6, S / end[:, None]) * (long > 0) * .9
    e = np.zeros_like(S)
    e[:, -1], e[:, -2] = 1, .35
    t = np.maximum(t, e * (is_cut & ~dead)[:, None] * .85)[..., None]
    c = c * (1 - t) + st[:, None, :] * t
    through = np.where(dead[:, None], .40, 1 - .5 * t[..., 0])
    C = np.concatenate([c, through[..., None]], -1)
    K, J = S.shape[1], columns
    u = np.array((-1, 0, 1) if J == 3 else (-1, 1), np.float32)
    bl = np.stack([np.broadcast_to(u, (n, K, J)), np.broadcast_to((S * length[:, None])[..., None], (n, K, J))], -1)
    k, j = np.meshgrid(np.arange(K - 1), np.arange(J - 1), indexing='ij')
    q0 = np.stack([k * J + j, k * J + j + 1, (k + 1) * J + j + 1, (k + 1) * J + j], -1).reshape(-1, 4)
    Q = (np.arange(n)[:, None, None] * (K * J) + q0).reshape(-1, 4)
    return dict(v=V.reshape(-1, 3), quads=Q, tint=np.repeat(C[:, :, None], J, 2).reshape(-1, 4),
        bl=bl.reshape(-1, 2)), P[is_cut, -1, 2]


def _paint(g, n, kinds):
    """A colour for every shoot: brightness spread 16 %, hue spread 9 %, one in eight turning yellow."""
    c = np.array([GRASS[k][2] for k in kinds]) * np.exp(.16 * g.standard_normal(n))[:, None]
    h = .09 * g.standard_normal(n)
    c = c * np.stack([1 + h, np.ones(n), 1 - h], 1)
    y = g.random(n) < .13
    return np.where(y[:, None], c * (1.8, 1.4, 1.05), c)


def _proto(seed, name, level, mix, cut, dead=.16, tall=1.0):
    """One clump of shoots: Soup, roots, tip heights. Roots lie inside a lumpy patch, headings are pulled a little to
    one side, so it is never a star."""
    g = rng(seed, 'clump', name)
    _, R, m, st, col, wide, _ = LEVEL[level]
    a = g.random(m) * 2 * np.pi
    r = R * np.sqrt(g.random(m)) * (1 + .22 * np.cos(3 * a + g.random() * 6))
    root = np.stack([r * np.cos(a), r * np.sin(a), np.zeros(m)], 1)
    kinds = g.choice(list(mix), m, p=np.array(list(mix.values())) / sum(mix.values()))
    n = m * 3
    age = np.tile((0, 1, 2), m)
    ki = np.repeat(kinds, 3)
    head = np.repeat(g.random(m) * 2 * np.pi, 3) + age * np.pi + .4 * g.standard_normal(n)
    D, w = g.random() * 2 * np.pi, g.uniform(.2, .65)
    head = np.arctan2((1 - w) * np.sin(head) + w * np.sin(D), (1 - w) * np.cos(head) + w * np.cos(D))
    lean = np.radians(np.array((13, 31, 54))[age] + 12 * g.standard_normal(n))
    bend = np.radians(np.array((28, 60, 72))[age] * g.uniform(.2, 1.9, n))
    down = g.random(n) < .14
    lean = np.where(down, np.radians(g.uniform(62, 88, n)), np.abs(lean))
    L = np.array((1.62, 1.78, 1.46))[age] * cut * tall * np.exp(.24 * g.standard_normal(n))
    W = np.array([GRASS[k][0] for k in ki]) * wide * 1e-3 * np.clip(1 + .18 * g.standard_normal(n), .6, 1.5)
    hd = g.random(n) < dead * np.array((.35, .8, 1.85))[age]  # the oldest leaf dies first
    C = np.where(hd[:, None], _straw(g, n),
        np.repeat(_paint(g, m, kinds), 3, 0) * np.exp(.07 * g.standard_normal(n))[:, None])
    top = cut * (1.03 + .055 * g.standard_normal(n))
    top = np.where(g.random(n) < .78, top, np.inf)
    b, tips = blades(g, np.repeat(root, 3, 0) + g.normal(0, .0012, (n, 3)) * (1, 1, 0), head, lean, bend, L,
        W * np.where(hd, .72, 1), C, top, hd, st, col)
    S = gb.Soup().add(**b)
    k = g.integers(0, 4)  # loose ribbons of straw in the sward
    if k and level != 'far':
        rr = np.concatenate([g.normal(0, R * .7, (k, 2)), g.uniform(.004, cut * .7, (k, 1))], 1)
        S.add(**blades(g, rr, g.random(k) * 6.28, np.radians(g.uniform(55, 95, k)), np.radians(g.uniform(-30, 30, k)), g.uniform(.03, .13, k), g.uniform(.0012, .003, k) * wide,
                       _straw(g, k), None, np.ones(k, bool), st, col)[0])
    return S, root, tips


def _edge(seed, name, level, cut, top, width):
    """A piece of 12 cm of fringe: roots at x < 0, the thing begins at x = 0. Longer than the lawn, floppy, a quarter
    dead, most of it leaning over the thing."""
    g = rng(seed, 'edge', name)
    st, col, wide = LEVEL[level][3:6]
    m = 46 if level == 'near' else 30
    root = np.stack([-.0025 - g.random(m) ** 1.25 * width, g.uniform(-.062, .062, m), np.zeros(m)], 1)
    n, age = m * 3, np.tile((0, 1, 2), m)
    kinds = g.choice(['blue', 'rye', 'tall'], m, p=(.5, .3, .2))
    over = g.random(n) < .66
    head = np.where(over, g.normal(0, .75, n), g.random(n) * 6.28)
    lean = np.radians(np.abs(np.array((9, 24, 44))[age] + 11 * g.standard_normal(n)))
    bend = np.radians(np.array((40, 72, 84))[age] * g.uniform(.3, 1.8, n))
    L = np.array((1.9, 2.0, 1.6))[age] * cut * np.exp(.27 * g.standard_normal(n))
    W = np.array([GRASS[k][0] for k in np.repeat(kinds, 3)]) * 1e-3 * wide * np.clip(1 + .2 * g.standard_normal(n),
        .6, 1.5)
    hd = g.random(n) < .27 * np.array((.5, 1, 1.5))[age]
    C = np.where(hd[:, None], _straw(g, n, .9), np.repeat(_paint(g, m, kinds), 3, 0))
    # the mower's edge
    lim = np.where(np.repeat(root[:, 0], 3) < -.6 * width, cut * 1.25, np.inf) * (1 + .1 * g.standard_normal(n))
    b, tips = blades(g, np.repeat(root, 3, 0), head, lean, bend, L, W, C, np.abs(lim), hd, st, col, edge=top)
    return gb.Soup().add(**b), root, tips


def _thatch(seed, name, level):
    """Dead stems that lie between the shoots, a tenth of them clippings of the last mowing."""
    g = rng(seed, 'thatch', name)
    R, m = (.085, 105) if level == 'near' else (.17, 120)
    st, col, wide = min(LEVEL[level][3], 5), 2, LEVEL[level][5]
    a, r = g.random(m) * 6.28, R * np.sqrt(g.random(m))
    root = np.stack([r * np.cos(a), r * np.sin(a), g.uniform(.001, .013, m)], 1)
    green = g.random(m) < .1
    thin = g.random(m) < .5
    W = np.where(thin, g.uniform(.0004, .0009, m), g.uniform(.0010, .0026, m)) * wide
    C = np.where(green[:, None], _paint(g, m, ['blue'] * m) * 1.2, _straw(g, m, .82))
    b, _ = blades(g, root, g.random(m) * 6.28, np.radians(g.uniform(76, 97, m)), np.radians(g.uniform(-16, 16, m)), np.where(green, g.uniform(.008, .03, m), g.uniform(.014, .075, m)), W, C,
                  None, ~green, st, col)
    return gb.Soup().add(**b)


def _leaf(g, L, W, profile, colour, stations=9, columns=5, arch=.5, fold=.25, wave=.1, ribs=0, chevron=0):
    """One broad leaf along +x with its base at 0: used for clover, plantain, dandelion. profile(t) = half width, 0 to
    1."""
    t, u = np.meshgrid(np.linspace(0, 1, stations), np.linspace(-1, 1, columns), indexing='ij')
    x, hw = t * L, profile(t) * W / 2
    y = u * hw
    z = np.abs(u) * hw * fold + np.sin(t * 9 + u * 2 + g.random() * 6) * wave * hw + ribs * np.cos(u * 9.4) * W * .02
    a = arch * t  # bends down along its length
    X = np.where(arch > 1e-3, np.sin(a) / max(arch, 1e-3) * L, x) - z * np.sin(a)
    Zz = -(1 - np.cos(a)) / max(arch, 1e-3) * L + z * np.cos(a)
    c = np.array(colour) * np.exp(.08 * g.standard_normal())
    C = np.tile(c, (stations, columns, 1)) * (1 + .25 * (np.abs(u) < .1))[...,
        None] * (1 - .12 * ribs * (np.abs(np.cos(u * 4.7)) < .3))[..., None]
    if chevron:
        k = np.exp(-((t - (.62 - .28 * np.abs(u))) / .10) ** 2)[..., None] * chevron
        C = C * (1 - k) + np.array((.150, .245, .070)) * k
    i, j = np.meshgrid(np.arange(stations - 1), np.arange(columns - 1), indexing='ij')
    q = np.stack([i * columns + j, (i + 1) * columns + j, (i + 1) * columns + j + 1, i * columns + j + 1],
        -1).reshape(-1, 4)
    return np.stack([X, y, Zz], -1).reshape(-1, 3), q, np.concatenate([C, np.full((stations, columns, 1), .8)],
        -1).reshape(-1, 4), np.stack([u, x], -1).reshape(-1, 2)


def _place(S, leaf, at, yaw, pitch=0, roll=0):
    v, q, c, bl = leaf
    S.add(gb.turn(np.broadcast_to(gb.quat(yaw, pitch, roll), (len(v), 4)), v) + np.asarray(at), q, tint=c, bl=bl)


def _clover(seed, name, cut):
    g = rng(seed, 'clover', name)
    S, m = gb.Soup(), g.integers(9, 17)
    heart = lambda t: np.sqrt(np.clip(np.sin(np.pi * np.clip(t, 0, 1) ** 1.25), 0, 1)) * (1 - .25 * smooth(.9, 1,
            t)) + .02
    root = np.concatenate([g.normal(0, .022, (m, 2)), np.zeros((m, 1))], 1)
    head, h = np.arctan2(root[:, 1], root[:, 0]) + .6 * g.standard_normal(m), cut * g.uniform(.55, 1.12, m)
    b, _ = blades(g, root, head, np.abs(g.normal(.18, .15, m)), g.uniform(.1, .7, m), h * 1.12, np.full(m, .0011),
        np.tile((.10, .13, .055), (m, 1)), None, None, 5, 2, tips=0)
    V = b['v'].reshape(m, 5, 2, 3)[:, -1].mean(1)
    S.add(**b)
    for i in range(m):
        size, turn, tilt, droop = g.uniform(.0105, .019), g.random() * 6.28, g.normal(0, .3), g.uniform(-.1, .35)
        col = np.array(CLOVER) * np.exp(.14 * g.standard_normal()) * (1 + .3 * (g.random() < .1), 1, 1)
        for k in range(3):
            lf = _leaf(g, size, size * .86, heart, col, 7, 5, .35, .28 + .1 * g.standard_normal(), .05, chevron=.50)
            _place(S, lf, V[i], turn + k * 2.094 + .1 * g.standard_normal(),
                droop + tilt * math.cos(turn + k * 2.094), tilt * math.sin(turn + k * 2.094))
    if g.random() < .35:  # a white head, brown petals hang below
        f, r = np.array((g.normal(0, .02), g.normal(0, .02), cut * g.uniform(.95, 1.25))), g.uniform(.006, .009)
        S.add(**blades(g, np.array([(f[0], f[1], 0)]), np.zeros(1), np.full(1, .02), np.full(1, .03), f[2:3],
                np.full(1, .0014), np.array([(.09, .12, .05)]), None, None, 3, 2, tips=0)[0])
        k = 80
        z = 1 - 2 * (np.arange(k) + .5) / k
        a = np.arange(k) * 2.39996
        d = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
        old = (z < -.35)[:, None]
        for q in range(k):
            lf = _leaf(g, r * .95, r * .36, lambda t: np.sin(np.pi * np.clip(t * .85 + .12, 0, 1)),
                np.where(old[q], (.30, .22, .13), (.62, .60, .52)), 3, 3, .3, .5, 0)
            _place(S, lf, f + d[q] * r * .35, math.atan2(d[q, 1], d[q, 0]), -math.asin(np.clip(d[q, 2] + .25, -1, 1)))
    return S


def _weed(seed, name, cut):
    """Dandelion rosettes (jagged) and broadleaf plantain (oval, ribbed): what grows in American lawns."""
    g = rng(seed, 'weed', name)
    S = gb.Soup()
    if g.random() < .6:
        m, saw = g.integers(9, 15), g.uniform(3.5, 5.5)
        for i in range(m):
            L, ph = g.uniform(.055, .125), g.random()
            f = lambda t, ph=ph: (np.interp(t, (0, .25, .7, .9, 1),
                    (.10, .28, .85, .75, .03))) * (.38 + .62 * np.abs(((t * saw + ph) % 1)))
            _place(S,
                _leaf(g, L, L * .27, f, np.array(WEED) * np.exp(.15 * g.standard_normal()), 26, 3, g.uniform(.2, 1.1),
                    .22, .25), (0, 0, .004 + .0012 * i), i * 2.4 + .3 * g.standard_normal(), -g.uniform(.05, .75))
    else:
        for i in range(g.integers(5, 9)):
            L = g.uniform(.05, .09)
            f = lambda t: np.interp(t, (0, .22, .32, .6, .85, 1), (.10, .11, .55, 1, .62, .03))
            _place(S,
                _leaf(g, L, L * .56, f, np.array(WEED) * (.95, 1.05, 1) * np.exp(.12 * g.standard_normal()), 12, 7,
                    g.uniform(.2, .9), .12, .12, ribs=1), (0, 0, .004 + .0015 * i),
                i * 2.4 + .3 * g.standard_normal(), -g.uniform(.05, .6))
    return S


# ------------------------------------------------------------------ material
def blade_material(name='LAWN_blade'):
    """Reads tint (colour, light through), bl (across, along) and, for every copy, dry, tone. 45 % of the light that
    is not mirrored goes through a live blade, 20 % through straw."""
    n = gb.Nodes(name)
    tint, bl = n.new('ShaderNodeAttribute', attribute_name='tint'), n.new('ShaderNodeSeparateXYZ')
    n.put(bl.inputs[0], n.attr('bl', out='Vector'))
    u, v = bl.outputs[0], bl.outputs[1]
    dry, tone = n.attr('dry', 'INSTANCER'), n.attr('tone', 'INSTANCER')
    lum = n.new('ShaderNodeRGBToBW')
    n.put(lum.inputs[0], tint.outputs['Color'])
    straw = n.vec('SCALE', (1.42, 1.06, .56), scale=n.math('MULTIPLY', lum.outputs[0], 1.25))
    c = n.mix(n.math('MULTIPLY', dry, .62), tint.outputs['Color'], straw)
    rib = n.ramp(n.math('ABSOLUTE', u), .06, .16, 1.16, 1.0)
    streak = n.new('ShaderNodeCombineXYZ')
    n.put(streak.inputs[0], n.math('MULTIPLY', u, 2.6))
    n.put(streak.inputs[1], n.math('MULTIPLY', v, 55.0))
    n.put(streak.inputs[2], n.math('MULTIPLY', tone, 40.0))
    fine = n.noise(streak.outputs[0], 1.6, 2)
    c = n.vec('SCALE', c, scale=n.math('MULTIPLY', n.math('MULTIPLY', n.ramp(fine, .25, .75, .84, 1.16), rib), tone))
    back = n.new('ShaderNodeNewGeometry').outputs['Backfacing']
    live = tint.outputs['Alpha']
    thr = n.vec('MULTIPLY', c, (2.15, 2.15, .80))
    veins = n.bump(n.math('SINE', n.math('MULTIPLY', u, 22.0)), .00005, .7)
    f = n.math('MULTIPLY', live, .45)
    a = n.bsdf(n.vec('SCALE', c, scale=1.28), n.mixf(back, .40, .58), veins, n.mixf(back, .46, .26), 1.42)
    return n.out(n.mix_shader(f, a, n.translucent(n.vec('MINIMUM', thr, (.85, .85, .85)))))


def soil_material(name='LAWN_soil', photo='farm_soil'):
    """Photographed soil (CC0, from the library) in two sizes, dark under the grass, lighter and drier where it lies
    bare (point attribute `bare`)."""
    import objects as lib
    n = gb.Nodes(name)
    pos = n.new('ShaderNodeNewGeometry').outputs['Position']
    try:
        files = lib.info(photo)['files']
        f = {k: os.path.join(lib.ROOT, files[k]) for k in ('color', 'disp') if k in files}
    except Exception:
        f = {}
    bare = n.attr('bare')
    if 'color' in f:
        a = n.image(gb.picture(f['color']), n.vec('SCALE', pos, scale=1 / 1.3))
        turn = n.new('ShaderNodeVectorRotate', rotation_type='Z_AXIS')
        n.put(turn.inputs['Vector'], pos)
        turn.inputs['Angle'].default_value = 1.1
        b = n.image(gb.picture(f['color']), n.vec('SCALE', turn.outputs[0], scale=1 / .87))
        c = n.mix(n.ramp(n.noise(pos, 3.1), .42, .58), a, b)
        g = n.new('ShaderNodeRGBToBW')
        n.put(g.inputs[0], c)
        c = n.vec('MULTIPLY', n.mix(.5, c, n.vec('SCALE', (1.35, 1.0, .72), scale=g.outputs[0])), 1.0)
    else:
        c = n.vec('SCALE', tuple(3 * v for v in SOIL), scale=n.ramp(n.noise(pos, 60, 4, .65), .3, .7, .6, 1.4))
    c = n.vec('SCALE', c, scale=n.mixf(bare, .34, .92))
    h = n.math('ADD', n.math('MULTIPLY', n.noise(pos, 130, 4, .62), .7),
        n.math('MULTIPLY', n.noise(pos, 700, 2), .16))
    return n.out(n.bsdf(c, .92, n.bump(h, .006, .9), .25))


# ------------------------------------------------------------------ where it is seen
def pixel_size(cams, x, y, z=.03, width=3840, frames=None, never=1e9):
    """Metres that one picture point covers at every place of the ground, the smallest over all cameras and pictures
    IN WHICH THE PLACE LIES INSIDE THE PICTURE."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view  # noqa: F401
    sc, out = bpy.context.scene, np.full(x.shape, float(never))
    now = sc.frame_current
    for f in (frames or [now]):
        if frames:
            sc.frame_set(f)
        bpy.context.view_layer.update()
        for cam in cams:
            M = np.array(cam.matrix_world.inverted())
            p = np.stack([x, y, np.full(x.shape, z), np.ones(x.shape)], -1) @ M.T
            d = -p[..., 2]
            ang = cam.data.sensor_width / cam.data.lens
            asp = sc.render.resolution_y / sc.render.resolution_x
            seen = (d > .05) & (np.abs(p[..., 0]) < d * ang * .56 + .15) & (np.abs(p[..., 1]) < d * ang * asp * .56
                + .15)
            dist = np.sqrt((p[..., :3] ** 2).sum(-1))
            out = np.where(seen, np.minimum(out, dist * ang / width), out)
    if frames:
        sc.frame_set(now)
    return out


def check(L, things=None):
    """Looks at a finished lawn and names what cannot be: roots inside a slab or post, blades inside a slab, bald or
    furry places, a lawn that was never cut. Returns a list of sentences."""
    out, hard = [], [t for t in (things if things is not None else L.ground) if t['kind'] != 'lane' and not t['soft']]
    P, K = L.roots()
    for t in hard:
        n = int((sdf(t['poly'], P[:, 0], P[:, 1]) < -.0005).sum())
        if n:
            out.append('%d shoots grow inside the %s' % (n, t['kind']))
    near = np.char.startswith(K.astype(str), 'clumps_near')
    if near.any():
        a = .1
        x0, y0, x1, y1 = L.outline[:, 0].min(), L.outline[:, 1].min(), L.outline[:, 0].max(), L.outline[:, 1].max()
        X, Yy = np.meshgrid(np.arange(x0 + a / 2, x1, a), np.arange(y0 + a / 2, y1, a))
        free = (sdf(L.outline, X, Yy) < -.12) & (L.maps['hard'](X, Yy) > .16) & (L.maps['wear'](X,
                Yy) < .1) & (L.maps['pressed'](X, Yy) > .99) & (L.maps['level'](X, Yy) == 0)
        H = np.histogram2d(P[near, 1], P[near, 0],
            [np.arange(y0, y0 + a * (X.shape[0] + .5), a), np.arange(x0, x0 + a * (X.shape[1] + .5), a)])[0] / a ** 2
        if free.any():
            L.per_m2, L.spread = float(H[free].mean()), float(H[free].std() / max(H[free].mean(), 1e-9))
            if not 6500 < L.per_m2 < 14000:
                out.append('%.0f shoots a square metre near by; a home lawn has 7,000 to 13,000' % L.per_m2)
            if (H[free] < 1500).mean() > .03:
                out.append('bald places: %.0f %% of the lawn that should be whole' % (100 * (H[free] < 1500).mean()))
    t = L.tips()
    if len(t) < 50:
        out.append('hardly any blade was cut')
    elif abs(np.median(t) / L.cut - 1) > .15:
        out.append('cut at %.0f mm instead of %.0f' % (np.median(t) * 1000, L.cut * 1000))
    return out


class Lawn:
    """layers: what was planted (for tests, wind, litter). at(x, y) = height of the grass there."""
    def __init__(self):
        self.layers, self.objects, self.report, self.protos = [], [], '', {}

    def roots(self):
        """World places (n, 2) of all shoots, with the names of their layers."""
        P, K = [], []
        for l in self.layers:
            if l['roots'] is None:
                continue
            for i in np.unique(l['pick']):
                w = np.nonzero(l['pick'] == i)[0]
                r = l['roots'][i]
                v = np.tile(r, (len(w), 1)) * np.repeat(l['size'][w], len(r), 0)
                P.append((gb.turn(np.repeat(l['turn'][w], len(r), 0), v) + np.repeat(l['at'][w], len(r), 0))[:, :2])
                K.append(np.full(len(v), l['name']))
        return np.concatenate(P), np.concatenate(K)

    def tips(self):
        """Heights of the cut tips above the soil, metres (normal lawn only)."""
        return np.concatenate([np.concatenate([l['tips'][i] * l['size'][k, 2] for k, i in enumerate(l['pick'])])
                for l in self.layers if l['name'].startswith('clumps')])


def _grid(g, x0, y0, x1, y1, per_m2):
    """Places at random but never two on top of each other."""
    a = 1 / math.sqrt(per_m2)
    X, Yy = np.meshgrid(np.arange(x0, x1 + a, a), np.arange(y0, y1 + a, a))
    return X.ravel() + g.uniform(-.5, .5, X.size) * a, Yy.ravel() + g.uniform(-.5, .5, X.size) * a


def grow(outline, ground=(), cams=(), width=3840, frames=None, seed=1, cut=.064, dry=.30, clover=.35, weeds=.5,
    wind=None, level=None, soil=True, density=1.0, name='LAWN', coll=None):
    """See the top of the file. level='near' builds everything finely; without cams everything is 'near'. density 1 =
    10,000 shoots a square metre near by."""
    import bpy
    clock = gb.Clock()
    out = Lawn()
    top = gb.collection(name, coll)
    things, lanes = [t for t in ground if t['kind'] != 'lane'], [t for t in ground if t['kind'] == 'lane']
    hard, soft = [t for t in things if not t['soft']], [t for t in things if t['soft']]
    O = np.asarray(outline, float)
    x0, y0, x1, y1 = O[:, 0].min(), O[:, 1].min(), O[:, 0].max(), O[:, 1].max()
    mat = blade_material(name + '_blade')

    # ---- maps, all of them functions of the place
    def d_hard(x, y):
        d = np.full(np.shape(x), 9.0)
        for t in hard:
            d = np.minimum(d, sdf(t['poly'], x, y))
        return d

    def wear(x, y):
        w = np.zeros(np.shape(x))
        for l in lanes:
            P = l['way']
            d = np.min([sdf([a, b], x, y) for a, b in zip(P[:-1], P[1:])], 0) if len(P) > 1 else np.hypot(x - P[0][0],
                y - P[0][1])
            d = d + (noise(x, y, .45, seed + 5) - .5) * l['width'] * .8
            w = np.maximum(w, l['strength'] * (1 - smooth(l['width'] * .12, l['width'] * .75, np.abs(d))))
        return np.clip(w * (.55 + .9 * noise(x, y, .13, seed + 6)), 0, 1)

    def dryness(x, y):
        big, small = noise(x, y, 1.9, seed + 1), noise(x, y, .42, seed + 2)
        edge = np.zeros(np.shape(x))
        for t in hard:
            if t['kind'] in ('slab', 'stone'):
                edge = np.maximum(edge, 1 - smooth(.02, .15, sdf(t['poly'], x, y)))
        return np.clip(dry * (.25 + 2.2 * smooth(.35, .8, big * .6 + small * .4)) + .16 * edge + .35 * wear(x, y), 0,
            1)

    def high(x, y):
        return 1 + .30 * (noise(x, y, .7, seed + 3) - .5) + .26 * (noise(x, y, .18, seed + 4) - .5) - .38 * wear(x, y)

    def pressed(x, y):
        p = np.ones(np.shape(x))
        for t in soft:
            p = np.minimum(p, .34 + .66 * smooth(-.002, .065, sdf(t['poly'], x, y)))
        return p

    def level_of(x, y):
        if level or not cams:
            return np.full(np.shape(x), {'near': 0, 'mid': 1, 'far': 2}[level or 'near'])
        s = pixel_size(list(cams), x, y, width=width, frames=frames) * (.9 + .2 * noise(x, y, .3, seed + 7))
        return (s > PIXEL[0]).astype(int) + (s > PIXEL[1])
    out.maps = dict(wear=wear, dry=dryness, high=high, pressed=pressed, level=level_of, hard=d_hard)
    out.cut, out.seed, out.outline, out.ground, out.coll, out.material = cut, seed, O, list(ground), top, mat
    out.at = lambda x, y: cut * high(np.asarray(x, float), np.asarray(y, float)) * pressed(np.asarray(x, float),
        np.asarray(y, float))

    def yaw(g, n):
        return g.random(n) * 2 * np.pi if wind is None else math.atan2(wind[1], wind[0]) + g.uniform(-.75, .75, n)

    def deal(g, x, y, count):
        """Which prototype stands where. With wind: groups of five that hear it one after the other along the gust."""
        if wind is None:
            return g.integers(0, count, len(x))
        strip = np.floor((x * wind[0] + y * wind[1]) / (.9 * math.hypot(*wind)) + .5 * noise(x, y, .5,
                seed + 15)).astype(int) % 5
        return strip + 5 * g.integers(0, count // 5, len(x))

    def store(key, make, count):
        """Prototypes are made once and only when they are needed."""
        if key not in out.protos:
            c, info = gb.collection('%s_store_%s' % (name, key), hidden=True), []
            for i in range(count):
                r = make('%s_%02d' % (key, i))
                S, roots, tips = r if isinstance(r, tuple) else (r, None, np.zeros(0))
                gb.link('%s_%s_%02d' % (name, key, i), S.mesh('%s_%s_%02d' % (name, key, i), [mat]), c)
                info.append((roots, tips))
            out.protos[key] = (c, info)
        return out.protos[key]

    def plant(layer, key, x, y, z, pick, q, size, tone, dr):
        c, info = out.protos[key]
        n = len(x)
        if not n:
            return
        at = np.stack([x, y, np.broadcast_to(z, n)], 1)
        size = np.asarray(size, float)
        size = np.repeat(size[:, None], 3, 1) if size.ndim == 1 else size
        out.objects.append(gb.many('%s_%s' % (name, layer), c, at, pick, q, size, top, dry=np.clip(dr, 0, 1),
                tone=tone))
        out.layers.append(dict(name=layer, at=at, pick=np.asarray(pick), turn=q, size=size,
                roots=[i[0] for i in info] if info[0][0] is not None else None, tips=[i[1] for i in info]))

    inside = lambda x, y: sdf(O, x, y) < 0
    mixes = [{'blue': .72, 'rye': .28}, {'blue': .45, 'rye': .55}, {'blue': 1.0}, {'blue': .5, 'tall': .5},
        {'fine': .6, 'blue': .4}]
    weed_at = np.zeros((0, 2))
    g = rng(seed, 'weeds')
    if weeds > 0:
        wx, wy = _grid(g, x0, y0, x1, y1, max(weeds * 1.5, .05))
        ok = inside(wx,
            wy) & (d_hard(wx, wy) > .05) & (g.random(len(wx)) < .25 + 1.1 * smooth(.45, .75,
                noise(wx, wy, 1.1, seed + 9)))
        weed_at = np.stack([wx[ok], wy[ok]], 1)

    # ---- the sward
    for li, lv in enumerate(('near', 'mid', 'far')):
        per, R, _, _, _, _, mats = LEVEL[lv]
        g = rng(seed, 'sward', lv)
        x, y = _grid(g, x0, y0, x1, y1, per * density)
        k = level_of(x, y) == li
        x, y = x[k], y[k]
        if not len(x):
            continue
        d = d_hard(x, y)
        s = high(x, y) * np.exp(.05 * g.standard_normal(len(x)))
        w = wear(x, y)
        keep = inside(x, y) & (g.random(len(x)) > w * .9)
        # no root reaches into a hard thing; coarser clumps are cut below
        keep &= d > R * 1.24 if lv == 'near' else d > R * .85
        for a, b in weed_at:  # broad leaves push the grass aside
            keep &= g.random(len(x)) < .1 + .9 * smooth(.02, .085, np.hypot(x - a, y - b))
        x, y, s, d, w = x[keep], y[keep], s[keep], d[keep], w[keep]
        kinds = 10 if lv == 'near' else 5
        for m, mix in enumerate(mixes):
            store('%s%d' % (lv, m), lambda nm, mix=mix: _proto(seed, nm, lv, mix, cut, .16 if lv != 'far' else .07),
                kinds)
        # species grow in patches: the mix is chosen by slow noise, not by the dice
        f = noise(x, y, 1.4, seed + 11) + .10 * g.standard_normal(len(x))
        which = np.digitize(f, (.36, .5, .60, .70))  # noqa
        which = np.array((4, 1, 0, 2, 3))[which]
        pr = pressed(x, y)
        flat = np.stack([s * (1 + .4 * (1 - pr)), s * (1 + .4 * (1 - pr)), s * pr], 1)
        # clumps whose patch would still touch a hard thing are drawn together
        lim = np.clip(d / (R * 1.24), .25, 1)
        flat[:, :2] *= lim[:, None]
        dr, tn = dryness(x,
            y), np.exp(.13 * g.standard_normal(len(x))) * (1.06 - .22 * noise(x, y, .55, seed + 12)) * (1 - .1 * w)
        q = gb.quat(yaw(g, len(x)), g.normal(0, .05, len(x)), g.normal(0, .05, len(x)))
        for m in range(len(mixes)):
            c = which == m
            plant('clumps_%s%d' % (lv, m), '%s%d' % (lv, m), x[c], y[c], 0, deal(g, x[c], y[c], kinds), q[c], flat[c],
                tn[c], dr[c])
        if mats:
            store('thatch_' + lv, lambda nm: _thatch(seed, nm, lv), 12)
            x, y = _grid(g, x0, y0, x1, y1, mats * density)
            k = (level_of(x, y) == li) & inside(x,
                y) & (d_hard(x, y) > (.02 if lv == 'near' else .06)) & (g.random(len(x)) < .35 + .9 * dryness(x,
                    y) + .3 * wear(x, y))
            x, y = x[k], y[k]
            plant('thatch_' + lv, 'thatch_' + lv, x, y, g.uniform(0, .004, len(x)), g.integers(0, 12, len(x)),
                gb.quat(g.random(len(x)) * 6.28), g.uniform(.7, 1.15, len(x)), g.uniform(.75, 1.15, len(x)),
                np.full(len(x), .3))
        if clover > 0 and lv != 'far':
            store('clover', lambda nm: _clover(seed, nm, cut), 14)
            x, y = _grid(g, x0, y0, x1, y1, 110 if lv == 'near' else 40)
            p = smooth(1 - .75 * clover, 1.02 - .45 * clover,
                noise(x, y, .85, seed + 13) * .7 + noise(x, y, .22, seed + 14) * .3)
            k = (level_of(x, y) == li) & inside(x,
                y) & (d_hard(x, y) > .06) & (g.random(len(x)) < p) & (wear(x, y) < .5)
            x, y = x[k], y[k]
            plant('clover_' + lv, 'clover', x, y, 0, g.integers(0, 14, len(x)), gb.quat(yaw(g, len(x))),
                high(x, y) * pressed(x, y) * g.uniform(.85, 1.15, len(x)), np.exp(.12 * g.standard_normal(len(x))),
                dryness(x, y) * .3)
    if len(weed_at):
        store('weed', lambda nm: _weed(seed, nm, cut), 10)
        n = len(weed_at)
        plant('weeds', 'weed', weed_at[:, 0], weed_at[:, 1], 0, g.integers(0, 10, n), gb.quat(g.random(n) * 6.28),
            g.uniform(.8, 1.25, n), np.exp(.1 * g.standard_normal(n)), np.zeros(n))

    # ---- fringe along everything that stands there
    for ti, t in enumerate(hard):
        if not t['fringe']:
            continue
        P = np.asarray(t['poly'], float)
        area = .5 * float((P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]).sum())
        P = P if area > 0 else P[::-1]  # anticlockwise: outside is to the right
        g = rng(seed, 'fringe', ti)
        A = []
        for a, b in zip(P, np.roll(P, -1, 0)):
            l = float(np.hypot(*(b - a)))
            m = max(int(round(l / .075)), 1)
            u = (np.arange(m) + .5 + g.uniform(-.2, .2, m)) / m
            nx, ny = (b - a)[1] / max(l, 1e-9), -(b - a)[0] / max(l, 1e-9)
            A.append(np.stack([a[0] + (b - a)[0] * u, a[1] + (b - a)[1] * u, np.full(m, math.atan2(-ny, -nx)),
                        np.full(m, min(1, l / .124))], 1))
        A = np.concatenate(A)
        probe = A[:, :2] - np.stack([np.cos(A[:, 2]), np.sin(A[:, 2])], 1) * .02
        others = [q for q in hard if q is not t]
        ok = inside(probe[:, 0], probe[:, 1])
        for q in others:
            ok &= sdf(q['poly'], probe[:, 0], probe[:, 1]) > t['fringe'] * .5
        ok &= g.random(len(A)) > wear(probe[:, 0], probe[:, 1]) * .8
        A = A[ok]
        lv = level_of(A[:, 0], A[:, 1])
        for li, ln in enumerate(('near', 'mid', 'far')):
            B = A[lv == li]
            if not len(B):
                continue
            key = 'edge_%s_%03d_%02d' % (ln, round(min(t['top'], .2) * 1000), round(t['fringe'] * 100))
            store(key, lambda nm: _edge(seed, nm, ln, cut, t['top'], t['fringe']), 15)
            n = len(B)
            s = np.stack([g.uniform(.85, 1.1, n), B[:, 3], np.ones(n)], 1)
            plant('fringe%d_%s' % (ti, ln), key, B[:, 0], B[:, 1], 0, deal(g, B[:, 0], B[:, 1], 15), gb.quat(B[:, 2]),
                s, np.exp(.1 * g.standard_normal(n)), np.clip(dryness(B[:, 0], B[:, 1]) + .05, 0, 1))
    # ---- soil
    if soil:
        a = .02 if (x1 - x0) * (y1 - y0) < 120 else .05
        X, Yy = np.meshgrid(np.arange(x0 - .1, x1 + .1 + a, a), np.arange(y0 - .1, y1 + .1 + a, a))
        j = rng(seed, 'soil')
        X, Yy = X + j.uniform(-.3, .3, X.shape) * a, Yy + j.uniform(-.3, .3, X.shape) * a
        W = wear(X, Yy)
        Z = (noise(X, Yy, .16, seed + 21) - .5) * .009 + (noise(X, Yy, .045, seed + 22) - .5) * .006 - .003 - .004 * W
        h, w = X.shape
        i, k = np.meshgrid(np.arange(h - 1), np.arange(w - 1), indexing='ij')
        Q = np.stack([i * w + k, i * w + k + 1, (i + 1) * w + k + 1, (i + 1) * w + k], -1).reshape(-1, 4)
        S = gb.Soup().add(np.stack([X, Yy, Z], -1).reshape(-1, 3), Q, bare=np.clip(W * 1.3, 0, 1).ravel())
        out.soil = gb.link(name + '_soil', S.mesh(name + '_soil', [soil_material(name + '_soil')]), top)
        out.objects.append(out.soil)
    bpy.context.view_layer.update()
    c = gb.cost(out.objects)
    out.cost, out.seconds = c, clock()
    P, K = out.roots()
    out.report = 'LAWN  %s shoots; %s triangles of its own, %s drawn, %s copies, %.0f MB of pictures, built in %.1f s' % (
        format(len(P), ','), format(c['tris_unique'], ','), format(c['tris_drawn'], ','), format(c['instances'], ','), c['images_mb'], out.seconds)
    print(out.report, flush=True)
    return out
