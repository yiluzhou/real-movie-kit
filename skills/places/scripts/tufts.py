"""Rugs, door mats and bath mats out of real tufts that stand, lean, are trodden down or pressed flat by furniture.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, tufts
    tufts.rug("Rug", (1.7, 2.4), at=(.3, .2), turn=4, picture="tribal", path=[(1.9, -2.3), (-.4, 1.4)],
              feet=[(.42, .98, .022)], nearest=1.4, seed=2)
    tufts.rug("Mat", (.75, .45), at=(-1.3, 1.6), kind="door", nearest=1.0)               # coir, 15 mm, trodden down
    tufts.rug("Bath", (.80, .50), at=(0, 0), kind="bath", colour=(214, 212, 204))        # soft cotton loops

    size      (across, along) in metres; the fringe hangs at the two ends of `along`. at = middle in the room, turn in
              degrees; it lies on z = 0
    picture   colours of the knots: a file, an array (rows, columns, 3; 0 to 1), "tribal" (own pattern in here),
              "stripes" or None (one `colour`). A photo of a real rug gives more life than "tribal"
    path      where people walk (room coordinates): the pile gets shorter there, darker, and is stroked to and fro
    feet      [(x, y, radius)] furniture feet: pressed flat. tufts.feet_of(chair) finds them
    nearest   how close the camera comes (metres, 35 mm lens, 4K): chooses the threads of each knot: 1 from 1.5 m on, 3
              from 0.7 m on, 6 nearer. More than `most` threads are never made
    edge      "fringe" (ends) with an overcast cord along the sides, "cord" (all round), "none"
    faded     raise it when the rug is too dark: a rug in a room should give back 20 to 35 % of the light, ours 17 to 20

For a rug far away take the flat sheet with the same pattern: flat(). Curves are drawn round
(scene.cycles_curves.shape = "THICK", set here). The pile does not move when somebody walks on it.

Looked at from 1.3 m (mats) and 2.5 m (rug), not nearer, and never in motion (test for flicker). 1.7 x 2.4 m at
nearest=1.4: 940,000 threads, 1.9 million curve pieces, 2.4 s to build. An example room with a small rug of 174,000
threads took 2.4 GB of graphics memory in all.
"""

# kit: runs=module card=no test=test_rooms from=backyard-pov

import math, time
import bpy
import numpy as np
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import rooms_base as R

# knots apart, pile, radius of a knot, lean, spread, own colour
KINDS = {'rug': dict(knot=.0036, pile=.0088, thick=.0019, lean=.42, spread=.30, colour=(150, 120, 92)),
    'door': dict(knot=.0031, pile=.0150, thick=.0013, lean=.10, spread=.34, colour=(172, 150, 118)),
    'bath': dict(knot=.0060, pile=.0190, thick=.0026, lean=.55, spread=.75, colour=(206, 204, 196))}


# ------------------------------------------------------------------ patterns (own, drawn knot by knot)
def tribal(w, l, knot=.0036):
    """A small village rug: borders with stepped flowers, a field with a lattice, three medallions. Returns (rows,
    columns, 3), sRGB 0 to 1, row 0 = far end."""
    n, m = int(w / knot), int(l / knot)
    x, y = np.meshgrid((np.arange(n) + .5) / n * w, (np.arange(m) + .5) / m * l)
    C = np.array([(126, 44, 40), (42, 50, 76), (206, 192, 162), (172, 126, 70), (150, 78, 52), (104, 120, 126),
            (58, 44, 38)], np.float32) / 255
    red, navy, ivory, ochre, rust, grey, dark = range(7)
    # everything in steps, as a loom does
    q = np.full((m, n), red)
    d = np.minimum(np.minimum(x, w - x), np.minimum(y, l - y))
    X, Y = x - w / 2, y - l / 2
    s = lambda v, k: np.round(v / k) * k
    dia = lambda px, py, a, b: (np.abs(s((px + a / 2) % a - a / 2, .0072)) / a
        + np.abs(s((py + b / 2) % b - b / 2, .0072)) / b)
    k = dia(X, Y, .118, .150)
    q[k < .20] = navy
    q[k < .13] = ochre
    q[k < .055] = ivory
    q[(k > .455) & (k < .5)] = rust
    q[dia(X + .059, Y + .075, .118, .150) < .06] = grey
    for cy, sc in ((-.27 * l, .8), (0, 1.0), (.27 * l, .8)):
        t = np.abs(s(X, .0108)) * 1.0 + np.abs(s(Y - cy, .0108)) * .82
        r = .21 * sc * min(1, w / 1.5)
        for a, c in ((1.0, dark), (.96, ivory), (.90, navy), (.62, ochre), (.57, red), (.34, ivory), (.29, grey),
            (.13, dark), (.09, ochre)):
            q[t < r * a] = c
        hook = (np.abs((s(X, .0072) * 9 + s(Y - cy, .0072) * 9) % .24 - .12) < .034) & (t < r * .87) & (t > r * .66)
        q[hook] = ivory
    along = np.where(np.minimum(x, w - x) < np.minimum(y, l - y), y - l / 2, x - w / 2)
    for a, b, c in ((0, .012, dark), (.012, .040, navy), (.040, .047, ivory), (.047, .182, ivory), (.182, .189, dark),
        (.189, .214, ochre), (.214, .221, dark)):
        q[(d >= a) & (d < b)] = c
    b = (d >= .012) & (d < .040)
    q[b & (((along + .012) % .024) < .010) & (d > .019) & (d < .033)] = rust
    b = (d >= .189) & (d < .214)
    q[b & (((along + .020) % .040) < .018)] = navy
    b = (d >= .047) & (d < .182)
    e = d - .1145
    k = np.abs(s((along + .0675) % .135 - .0675, .0072)) + np.abs(s(e, .0072))
    q[b & (k < .054)] = red
    q[b & (k < .040)] = navy
    q[b & (k < .024)] = ochre
    q[b & (k < .011)] = red
    k = np.abs(s(along % .135 - .0675, .0072)) + np.abs(s(np.abs(e) - .030, .0072))
    q[b & (k < .017)] = grey
    q[b & (k < .008)] = rust
    return C[q]


def stripes(w, l, knot=.0036, seed=0):
    g = R.rng('stripes', seed)
    m, n = int(l / knot), int(w / knot)
    C = np.array([(196, 186, 164), (112, 122, 124), (160, 118, 78), (72, 76, 84), (178, 164, 138)], np.float32) / 255
    out, i = np.zeros((m, n, 3), np.float32), 0
    while i < m:
        k = int(g.integers(4, 34))
        out[i:i + k] = C[g.integers(len(C))]
        i += k
    return out


def _colours(picture, w, l, knot, colour, faded, seed):
    """The picture as wool: a little faded, no knot far from its surroundings. rows from the near end up; linear
    colours."""
    if picture is None:
        return None
    if isinstance(picture, str):
        P = tribal(w, l, knot) if picture == 'tribal' else stripes(w, l, knot,
            seed) if picture == 'stripes' else R.read(picture)
    else:
        P = np.asarray(picture, np.float32)[..., :3]
    n, m = int(w / knot), int(l / knot)
    if P.shape[0] > 1.6 * m:
        P = np.stack([R.blur(P[..., i], .4 * P.shape[0] / m) for i in range(3)], 2)
    P = P[np.clip((np.arange(m) + .5) / m * P.shape[0], 0, P.shape[0] - 1).astype(int)][:,
        np.clip((np.arange(n) + .5) / n * P.shape[1], 0, P.shape[1] - 1).astype(int)]
    y = (P @ np.array([.2126, .7152, .0722], np.float32))[..., None]
    P = y + (P - y) * (1 - .30 * faded)
    P = P * (1 - .14 * faded) + .10 * faded
    return R.to_lin(P[::-1] * 255).astype(np.float32)


def feet_of(o, high=.006, apart=.05):
    """The places where a thing stands: [(x, y, radius)] in room coordinates, for feet=. Points lower than `high`
    above its lowest one, gathered in groups."""
    bpy.context.view_layer.update()
    M = np.array(o.matrix_world)
    P = R.points(o) @ M[:3, :3].T + M[:3, 3]
    P = P[P[:, 2] < P[:, 2].min() + high][:, :2]
    out = []
    while len(P):
        near = np.hypot(*(P - P[0]).T) < apart
        q = P[near]
        c = (q.min(0) + q.max(0)) / 2
        out.append((float(c[0]), float(c[1]), float(max(np.hypot(*(q - c).T).max() * .85, .008))))
        P = P[~near]
    return out


# ------------------------------------------------------------------ the thing itself
def _hair(name, pts, radius, colour, mat, at, turn):
    """Curves with the same number of points each. pts (n, k, 3), radius (n, k), colour (n, 3) linear."""
    n, k = pts.shape[:2]
    c = bpy.data.hair_curves.new(name)
    c.add_curves([k] * n)
    c.points.foreach_set('position', pts.astype(np.float32).ravel())
    a = c.attributes.new('radius', 'FLOAT', 'POINT')
    a.data.foreach_set('value', radius.astype(np.float32).ravel())
    a = c.attributes.new('wool', 'FLOAT_COLOR', 'CURVE')
    a.data.foreach_set('color', np.concatenate([colour, np.ones((n, 1))], 1).astype(np.float32).ravel())
    c.materials.append(mat)
    o = bpy.data.objects.new(name, c)
    bpy.context.scene.collection.objects.link(o)
    o.location = (*at, 0)
    o.rotation_euler = (0, 0, math.radians(turn))
    return o


def wool(name, root=.50, sheen=.12):
    a, s, b = R.material(name)
    h = s.new('ShaderNodeHairInfo')
    c = s.attr('wool', 'Color')
    f = s.step(h.outputs['Intercept'], 0.0, .85, root, 1.0, 'LINEAR')
    f = s.mul(f, s.step(h.outputs['Random'], 0, 1, .90, 1.10, 'LINEAR'))
    n = s.new('ShaderNodeVectorMath', operation='SCALE')
    s.put(n.inputs[0], c)
    s.put(n.inputs['Scale'], f)
    s.put(b.inputs['Base Color'], n.outputs[0])
    b.inputs['Roughness'].default_value, b.inputs['Sheen Weight'].default_value, b.inputs[
        'Sheen Roughness'].default_value, b.inputs['Specular IOR Level'].default_value = .85, sheen, .4, .25
    return a


def rug(name, size=(1.7, 2.4), at=(0, 0), turn=0.0, kind='rug', picture=None, colour=None, path=None, feet=(),
    edge=None, nearest=1.4, lens=35, worn=1.0, faded=1.0, ruck=.004, most=1300000, seed=0):
    """Returns [tufts, backing, edge ...]; see the head of this file. The first object is the parent of the others."""
    t0 = time.time()
    K = KINDS[kind]
    g = R.rng('rug', seed, kind)
    w, l = size
    knot, pile, thick = K['knot'], K['pile'], K['thick']
    pixel = nearest * 36 / lens / 3840
    per = 1 if pixel > .00038 else 3 if pixel > .00018 else 6
    per = {'rug': per, 'door': max(per, 3) + 1, 'bath': 1 if per == 1 else 3}[kind]
    n, m = int(w / knot), int(l / knot)
    if n * m * per > most:
        per = max(1, int(most / (n * m)))
    if n * m * per > most:
        knot *= math.sqrt(n * m / most)
        n, m = int(w / knot), int(l / knot)
        thick *= knot / K['knot']
    a = math.radians(turn)
    into = lambda p: ((p[0] - at[0]) * math.cos(a) + (p[1] - at[1]) * math.sin(a),
        -(p[0] - at[0]) * math.sin(a) + (p[1] - at[1]) * math.cos(a))
    wave = [(g.uniform(1.2, 3.2), g.uniform(0, 6.283), g.uniform(.0012, .0035)) for _ in range(6)]

    def lie(x, y):
        """A rug is never a rectangle: its outline swings by some millimetres, and it does not lie quite flat."""
        s = min(1.0, w / 1.2)
        X = x + s * sum(h * np.sin(y * k + f) for k, f, h in wave[:3])
        Y = y + s * sum(h * np.sin(x * k + f) for k, f, h in wave[3:])
        r = (x * .8 + y * .45 - .12 * w) / .045
        z = ruck * np.exp(-r * r) * R.smooth(np.sin(x * 2.1 + y * 1.3 + wave[0][1]), -.2, .8) if ruck else 0 * x
        return X, Y, z
    X, Y = np.meshgrid((np.arange(n) + .5) / n * w - w / 2, (np.arange(m) + .5) / m * l - l / 2)
    X, Y = X.ravel(), Y.ravel()
    S = (m, n)
    soft = R.noise(S, .16 / knot, g, 3).ravel()
    mid = R.noise(S, .035 / knot, g, 3).ravel()
    tone = 1 + .09 * (R.noise((m, 1), .05 / knot, g, 2)[:, 0].repeat(n) - .5) * 2 + g.normal(0, .055, n * m)
    walked = np.zeros(n * m)
    if path is not None and len(path) > 1:
        from floor import _to_line
        d = _to_line(X.astype(np.float32), Y.astype(np.float32), [into(p) for p in path])
        walked = np.exp(-(np.maximum(d + (soft - .5) * .14 - .10, 0) / .15) ** 2) * worn
    elif kind == 'door':
        walked = np.exp(-((X / (w * .32)) ** 2 + (Y / (l * .30)) ** 2) ** 1.5) * (.6 + .7 * soft) * worn
    press, px, py = np.zeros(n * m), np.zeros(n * m), np.zeros(n * m)
    for x, y, r in feet:
        x, y = into((x, y))
        d = np.hypot(X - x, Y - y) + 1e-6
        q = 1 - R.smooth(d, r + .001, r + .013)
        new = q > press
        press = np.maximum(press, q)
        px, py = np.where(new, (X - x) / d, px), np.where(new, (Y - y) / d, py)
    c = _colours(picture, w, l, knot, colour, faded, seed)
    c = np.tile(R.to_lin(colour or K['colour']), (n * m, 1)) if c is None else c.reshape(-1, 3)
    c = c * tone[:, None]
    y_ = c @ np.array([.2126, .7152, .0722])
    f = np.clip(.42 * walked * (.5 + mid), 0, .5)[:, None]
    c = c * (1 - f) + f * (np.array(R.to_lin((112, 96, 76))) * .55 + .45 * y_[:, None])
    # threads of each knot
    k = per
    I = np.repeat(np.arange(n * m), k)
    N = len(I)
    jit = knot * .28
    x, y = X[I] + g.normal(0, jit * .55, N), Y[I] + g.normal(0, jit * .55, N)
    rad = thick * {1: 1.0, 2: .74, 3: .60, 4: .50, 5: .46, 6: .42, 7: .39}.get(k, .36) * g.uniform(.85, 1.15, N)
    if k > 1:
        ang = g.uniform(0, 6.283, N)
        q = thick * .55
        x, y = x + q * np.cos(ang), y + q * np.sin(ang)
    # the nap leans one way; feet and brooms have stroked patches of it the other way
    side = np.where(R.noise(S, .11 / knot, g, 2).ravel()[I] + .35 * walked[I] * (mid[I] - .2) > .60, 1.0, -1.0)
    h = pile * (1 - .42 * walked[I] * (.6 + .8 * mid[I])) * (1 + .10 * (soft[I] - .5)) * g.uniform(.86, 1.10, N)
    lean = K['lean'] * (1 + .5 * walked[I])
    sp = K['spread'] * (1 if k == 1 else 1.35)
    dx, dy = g.normal(0, sp, N) + .25 * lean * side, side * lean + g.normal(0, sp, N)
    p = press[I]
    dx, dy = dx * (1 - p) + p * (px[I] * 2.2 + g.normal(0, .8, N)), dy * (1 - p) + p * (py[I] * 2.2 + g.normal(0, .8,
            N))
    flat = pile * .16 + g.uniform(0, .0004, N)
    H = h * (1 - p) + np.minimum(flat, h) * p
    reach = np.minimum(h * .85, pile) / np.sqrt(1 + dx * dx + dy * dy)
    up = np.where(p > .5, H, H / np.sqrt(1 + .55 * (dx * dx + dy * dy)))
    bx, by, bz = lie(x, y)
    bz = bz * (1 - p)
    lift = .0012
    if kind == 'bath':  # a loop of soft yarn: up, over, down
        t = np.array([0, .45, .85, .95, .55])
        u = np.array([0, .55, .95, .80, .42])
        P = np.stack([bx[:, None] + dx[:, None] * reach[:, None] * t, by[:, None] + dy[:, None] * reach[:, None] * t,
                bz[:, None] + lift + up[:, None] * u], 2)
        P[:, 3:, 0] += (g.normal(0, .0022, N))[:, None]
        rr = rad[:, None] * np.array([.8, 1, 1, .95, .6])
    elif kind == 'door':
        P = np.stack([np.stack([bx + dx * reach * q, by + dy * reach * q, bz + lift + up * u], 1) for q, u in ((0, 0),
                    (.42, .55), (1, 1))], 1)
        rr = rad[:, None] * .42 * np.array([1, 1, .55])
    else:
        P = np.stack([np.stack([bx + dx * reach * q, by + dy * reach * q, bz + lift + up * u], 1) for q, u in ((0, 0),
                    (.32, .60), (1, 1))], 1)
        rr = rad[:, None] * np.array([.86, 1.0, .50])
    P[:, :, 2] = np.where((p > .5)[:, None], np.minimum(P[:, :, 2], lift + (flat + .0002)[:, None]), P[:, :, 2])
    m1 = wool(name + '_wool', {'rug': .50, 'door': .66, 'bath': .72}[kind], .12 if kind != 'door' else .03)
    o = _hair(name, P, rr, c[I] * g.uniform(.93, 1.07, N)[:, None], m1, at, turn)
    parts = [o]
    # backing: the rug's own outline
    u, v = np.meshgrid(np.linspace(-w / 2 - .001, w / 2 + .001, 34), np.linspace(-l / 2 - .001, l / 2 + .001, 46))
    bx, by, bz = lie(u.ravel(), v.ravel())
    i = (np.arange(45)[:, None] * 34 + np.arange(33)[None]).ravel()
    mb, _, bb = R.material(name + '_back')
    mean = np.clip(c.mean(0) * .35, 0, 1)
    bb.inputs['Base Color'].default_value, bb.inputs['Roughness'].default_value = (*mean, 1), .95
    back = R.mesh(name + '_back', np.stack([bx, by, bz + .0014], 1), [np.stack([i, i + 1, i + 35, i + 34], 1)], mb)
    s = back.modifiers.new('thick', 'SOLIDIFY')
    s.thickness, s.offset = .0013, -1
    back.parent = o
    parts.append(back)
    edge = edge or {'rug': 'fringe', 'door': 'none', 'bath': 'none'}[kind]
    if edge != 'none':
        # overcast cord: threads wound round the edge, one beside the other
        line = []
        hw, hl = w / 2, l / 2
        tc = np.linspace(-1, 1, max(8, int(l / .0017)))
        for sx in (-1, 1):
            line.append((np.full(len(tc), sx * hw), tc * hl, np.tile((sx, 0.0), (len(tc), 1))))
        if edge == 'cord':
            tw = np.linspace(-1, 1, max(8, int(w / .0017)))
            line += [(tw * hw, np.full(len(tw), sy * hl), np.tile((0.0, sy), (len(tw), 1))) for sy in (-1, 1)]
        ex, ey, en = (np.concatenate([q[i] for q in line]) for i in range(3))
        r = .0040
        th = np.linspace(-.6, 3.7, 7)
        bx, by, bz = lie(ex, ey)
        E = np.stack([bx[:, None] + en[:, :1] * r * (.55 + np.sin(th)) + en[:, 1:] * .0009 * (th - 1.5),
                by[:, None] + en[:, 1:] * r * (.55 + np.sin(th)) - en[:, :1] * .0009 * (th - 1.5),
                bz[:, None] + r * (1.02 + np.cos(th))], 2) + g.normal(0, .00018, (len(ex), 7, 3))
        dark = np.quantile(c, .25, axis=0) * .9 + .01
        parts.append(_hair(name + '_cord', E, np.full(E.shape[:2], .00095) * g.uniform(.85, 1.15, (len(ex), 1)),
                np.tile(dark, (len(ex), 1)) * g.uniform(.75, 1.25, (len(ex), 1)), m1, (0, 0), 0))
    if edge == 'fringe':
        F, col = [], []
        step = .0085
        q = 11
        for sy in (-1, 1):
            tx = np.arange(-w / 2 + .004, w / 2 - .002, step)
            lost = R.smooth(R.noise((1, len(tx)), 16, g, 2)[0], .18, .30)
            drift = (R.noise((1, len(tx)), 9, g, 2)[0] - .5) * 1.5
            for i, x0 in enumerate(tx):
                if g.random() > .30 + .70 * lost[i]:
                    continue
                L = g.uniform(.042, .062) * (.5 + .5 * lost[i])
                b = drift[i] + g.normal(0, .28)
                s_ = np.linspace(0, 1, 8)
                mx = x0 + L * (b * s_ + .25 * g.normal() * s_ ** 2)
                my = sy * (l / 2 + L * s_ * math.cos(min(1.1, abs(b)) * .7))
                tight = .0011 + .0042 * s_ ** 2
                ph = g.uniform(0, 6.283, q)
                ra = np.sqrt(g.random(q))
                fx = mx[None] + tight[None] * (ra * np.cos(ph))[:, None] + g.normal(0, .0006, (q, 8)) * s_
                fy = my[None] + sy * s_[None] * g.uniform(-.006, .004, (q, 1))
                fz = .0042 * (1 - s_[None]) ** 2 + .0006 + tight[None] * .55 * (ra * np.abs(np.sin(ph)))[:, None]
                X_, Y_, _ = lie(fx, fy)
                F.append(np.stack([X_, Y_, fz], 2))
                col.append(np.full(q, g.uniform(.80, 1.12)))
        F, col = np.concatenate(F), np.concatenate(col)
        base = R.to_lin((186, 174, 150))
        parts.append(_hair(name + '_fringe', F, np.full(F.shape[:2], .00042),
                base[None] * (col * g.uniform(.9, 1.1, len(col)))[:, None], wool(name + '_cotton', .9, .05), (0, 0),
                0))
    for q in parts[2:]:
        q.parent = o
    bpy.context.scene.cycles_curves.shape = 'THICK'
    R.cost(name, parts, t0,
        '%s knots, %d thread%s each, gives back %.0f %% of the light' % (format(n * m, ','), per,
            's' if per > 1 else '', 100 * float((c @ np.array([.2126, .7152, .0722])).mean())))
    return parts


def flat(name, size=(1.7, 2.4), at=(0, 0), turn=0.0, picture='tribal', faded=1.0, seed=0):
    """The usual way, for far away: the pattern as a picture on a thin sheet."""
    w, l = size
    C = _colours(picture, w, l, .0036, None, faded, seed)[::-1]
    p = R.store('rug_flat', dict(size=size, picture=str(picture), faded=faded, seed=seed), lambda: R.to_srgb(C))
    a, s, b = R.material(name)
    s.put(b.inputs['Base Color'], s.img(p, s.uv('flat'), data=False))
    b.inputs['Roughness'].default_value = .9
    V = [(x * w / 2, y * l / 2, z) for z in (0.0005, .009) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    o = R.mesh(name, V, [[(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]], a, smooth=False)
    R.uv_map(o, 'flat', [(x / w + .5, y / l + .5) for x, y, _ in V])
    o.location, o.rotation_euler = (*at, 0), (0, 0, math.radians(turn))
    return o
