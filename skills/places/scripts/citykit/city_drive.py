"""Cars in traffic that keep their distance on any lanes, with wheels, springs and brake lights; for city.py.

Used by city.traffic(). Each car follows its lane with the Intelligent Driver Model: it looks 46 m along its own path,
finds the first body in the way (moving or parked, its width included) and keeps a gap that grows with speed. It slows
down for bends and for stop lines. Numbers first (make_cars, simulate, overlaps: no Blender needed), objects afterwards
(rigs). The driver model, the two axles on the path, the body spring and the overlap test come from the original's
traffic.py.
"""

# Adapted from "Cinematic City Blender", source/assets/traffic.py (MIT, Copyright (c) 2026 the Cinematic City Blender
# contributors):
# https://github.com/Prithvi-Web/cinematic-city-blender, commit e507bb4. The licence text lies beside this file.

# kit: runs=module needs=citykit card=no test=test_city from=cinematic-city

import math, numpy as np
from citykit.lib.core import rng
WARM = 6.0  # seconds of driving before the first frame, so queues have formed and nobody starts all at once
KINDS = ('sedan', 'taxi', 'hatch', 'suv', 'taxi_suv', 'minivan', 'police', 'pickup', 'van', 'box', 'cargo', 'bus',
    'school', 'moto', 'cycle')
# length, width, front axle, rear axle
DIM = dict(sedan=(5.06, 1.92, 1.46, -1.36), taxi=(5.06, 1.92, 1.46, -1.36), hatch=(4.28, 1.84, 1.22, -1.28), suv=(4.90, 1.96, 1.45, -1.36), taxi_suv=(4.90, 1.96, 1.45, -1.36), minivan=(5.22, 2.0, 1.55, -1.5), police=(4.96, 1.96, 1.45, -1.36), pickup=(6.02, 2.08, 1.92, -1.75),
           van=(5.98, 2.08, 1.95, -1.55), box=(7.95, 2.50, 2.97, -2.15), cargo=(11.3, 2.64, 4.67, -3.4), bus=(12.9, 2.62, 3.55, -2.75), school=(11.9, 2.52, 4.72, -3.1), moto=(2.1, .85, .72, -.70), cycle=(1.75, .64, .52, -.50))
BIG = ('bus', 'cargo', 'school', 'box')
# paint, metal flake (from the film's cast); weights as cars are sold in America: most are white, black, grey or
# silver
PAINT = dict(white=((.74, .74, .72), 0.), black=(((.0045, .0045, .0055)), .25), grey=((.20, .21, .22), .8), silver=((.48, .49, .50), .9), charcoal=((.040, .043, .048), .7), blue=((.014, .046, .17), .6), navy=((.012, .022, .06), .6), red=((.37, .012, .009), 0.),
             beige=((.36, .30, .22), .8), green=((.02, .07, .045), .5), pearl=((.62, .60, .55), .3), taxi=((.82, .45, .010), 0.), school=((.80, .33, .004), 0.), orange=((.74, .185, .003), 0.))
SOLD = dict(white=25, black=20, grey=17, silver=11, blue=7, navy=4, red=8, charcoal=5, beige=2, green=1.5, pearl=3)
# an American town; cabs, buses and school buses only when asked for
MIX = dict(sedan=5, suv=6, pickup=3, hatch=1.4, minivan=1.6, van=1.2, box=.45)


class Path:
    """a lane: points every 25 cm, rounded corners, and a straight piece before and behind it where cars wait unseen
    for their entry"""
    def __init__(self, pts, radius=7.0, ext=0.0):
        P = np.array([(*p[:2], p[2] if len(p) > 2 else 0.) for p in pts], float)
        Q = _round(P, radius)
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(Q[:, :2], axis=0).T))]
        self.len = float(s[-1])
        self.ext = ext
        a, b = Q[0] - Q[1], Q[-1] - Q[-2]
        a, b = a / np.hypot(*a[:2]), b / np.hypot(*b[:2])
        a[2] = b[2] = 0
        Q = np.vstack([Q[0] + a * (ext + 8), Q, Q[-1] + b * (ext + 60)])
        s = np.r_[-ext - 8, s, self.len + ext + 60]
        k = np.arange(s[0], s[-1], .25)
        self.s = k
        self.x, self.y, self.z = (np.interp(k, s, Q[:, i]) for i in range(3))
        self.n = len(k)
        # 0.2 g sideways in bends
        h = np.unwrap(np.arctan2(np.gradient(self.y), np.gradient(self.x)))
        c = np.abs(np.gradient(h, .25))
        c = np.convolve(np.pad(c, 4, 'edge'), np.ones(9) / 9, 'valid')
        v = np.sqrt(2.0 / np.maximum(c, 1e-4))
        # and slow down in time
        for i in range(self.n - 2, -1, -1):
            v[i] = min(v[i], math.sqrt(v[i + 1]**2 + 2 * 1.7 * .25))
        self.v = v
    def at(self, s):
        q = np.clip((np.asarray(s, float) - self.s[0]) / .25, 0, self.n - 1.001)
        i = q.astype(int)
        t = q - i
        return self.x[i] * (1 - t) + self.x[i + 1] * t, self.y[i] * (1 - t) + self.y[i + 1] * t
    def zed(self, s):
        return np.interp(s, self.s, self.z)
    def near(self, p):
        return float(self.s[((self.x - p[0])**2 + (self.y - p[1])**2).argmin()])


def _round(P, rad):
    """polyline with rounded corners (heading blends smoothly, like a turning steering wheel)"""
    out = [P[0]]
    for k in range(1, len(P) - 1):
        u, w = P[k, :2] - P[k-1, :2], P[k+1, :2] - P[k, :2]
        lu, lw = np.hypot(*u), np.hypot(*w)
        u, w = u / lu, w / lw
        h0, h1 = math.atan2(u[1], u[0]), math.atan2(w[1], w[0])
        dh = (h1 - h0 + math.pi) % (2 * math.pi) - math.pi
        if abs(dh) < math.radians(1.5):
            out.append(P[k])
            continue
        n = 60
        t = np.linspace(0, 1, n + 1)
        h = h0 + dh * (3*t**2 - 2*t**3)
        d = np.stack([np.cos(h), np.sin(h)], 1)
        C = np.vstack([[0, 0], np.cumsum((d[1:] + d[:-1]) / 2, 0)]) / n
        c = np.linalg.solve(np.stack([u, w], 1), C[-1])
        L = min(rad, .48 * lu, .48 * lw) / c.mean()
        q = P[k, :2] - u * c[0] * L + C * L
        out += [np.r_[a, P[k, 2]] for a in q]
    return np.array(out + [P[-1]])


class Car:
    def __init__(self, i, lane, kind, s, v0, seed, driver=True, variant=0, color=None):
        self.i, self.lane, self.kind, self.s, self.v0, self.driver, self.variant, self.color = i, lane, kind, s, v0, driver, variant, color
        self.p = lane['p']
        self.L, self.W, self.f, self.r = DIM[kind]
        r = rng(('drv', seed, i))
        self.T, self.a, self.b, self.s0 = r.uniform(.9, 1.35), r.uniform(1.5, 2.1), r.uniform(2.0,
            2.6), r.uniform(1.8, 2.6)
        self.a *= .72 if kind in BIG else 1
    def rect(self, s):
        x1, y1 = self.p.at(s + self.f)
        x0, y0 = self.p.at(s + self.r)
        m = self.r / (self.f - self.r)
        return x0 - (x1 - x0) * m, y0 - (y1 - y0) * m, math.atan2(y1 - y0, x1 - x0)
    def shown(self, s):
        return (s > -self.L / 2) & (s < self.p.len + self.L / 2)


def make_lanes(lanes, seconds, speed):
    """list of points, or dict(path=, speed=, stop=[(place, first closed frame, last closed frame)], cars=[kinds]);
    place = metres along the lane or a point (x, y) beside it"""
    out = []
    for q in lanes:
        d = dict(q) if isinstance(q, dict) else dict(path=q)
        d.setdefault('speed', speed)
        d['p'] = Path(d['path'], d.get('radius', 7.0), d['speed'] * 1.15 * (seconds + WARM) + 40)
        st = []
        for c in d.get('stop', ()):
            c = c if isinstance(c, (tuple, list)) and len(c) == 3 else (c, -1e9, 1e9)
            st.append((c[0] if isinstance(c[0], (int, float)) else d['p'].near(c[0]), c[1], c[2]))
        d['stops'] = st
        out.append(d)
    return out


def make_cars(lanes, n, seed, kinds=None, variants=None):
    """about n cars on the visible lanes in the first picture, and the same stream behind them. kinds: dict of weights
    or a list of names"""
    r = rng(('cars', seed))
    kinds = kinds or MIX
    kinds = kinds if isinstance(kinds, dict) else {k: kinds.count(k) for k in dict.fromkeys(kinds)}
    K = list(kinds)
    w = np.array([kinds[k] for k in K], float)
    w /= w.sum()
    space = max(sum(d['p'].len for d in lanes) / max(n, 1), 7.0)
    cars = []
    for d in lanes:
        want = list(d.get('cars', ()))
        s = d['p'].len - r.uniform(0, 1) * space - d['speed'] * WARM * (.6 if not d['stops'] else .3)
        last = None
        while s > -d['p'].ext:
            k = want.pop(0) if want else (str(r.choice(K, p=w)) if 'cars' not in d else None)
            if k is None:
                break
            L = DIM[k][0]
            if last is not None:
                s -= max((L + last) / 2 + 4.5, space * r.uniform(.45, 1.55))
            cars.append(Car(len(cars), d, k, s, d['speed'] * r.uniform(.9, 1.1) * (.93 if k in BIG else 1), seed,
                    variant=int(r.integers(0, 60))))
            last = L
    return cars


def simulate(cars, N, fps, first=0, parked=(), hold=0):
    """-> S arc length, V speed, X (x, y, heading): one row per car, one column per frame; the first `hold` columns
    are the warm-up"""
    n = len(cars)
    dt = 1 / fps
    NF = N + hold
    S, V, X = np.zeros((n, NF)), np.zeros((n, NF)), np.zeros((n, NF, 3))
    look = np.arange(0, 46, 1.) + .01
    s = np.array([c.s for c in cars], float)
    v = np.array([min(c.v0 * (.9 if c.driver else 1),
                1e9 if not c.driver else np.interp(c.s, c.p.s, c.p.v)) for c in cars])
    P = np.array(parked, float).reshape(-1, 5)
    hl = np.r_[[c.L for c in cars], P[:, 3]] / 2
    hw = np.r_[[c.W for c in cars], P[:, 4]] / 2
    lane = np.array([id(c.lane) for c in cars])
    gone = {}
    for k in range(NF):
        f = first + k - hold
        R = np.array([c.rect(s[i]) for i, c in enumerate(cars)]).reshape(-1, 3)
        S[:, k], V[:, k], X[:, k] = s, v, R
        see = np.r_[[bool(c.shown(s[i])) for i, c in enumerate(cars)], np.ones(len(P), bool)].astype(bool)
        bx, by, bh = np.r_[R[:, 0], P[:, 0]], np.r_[R[:, 1], P[:, 1]], np.r_[R[:, 2], P[:, 2]]
        bv = np.r_[v, np.zeros(len(P))]
        cb, sb = np.cos(bh), np.sin(bh)
        acc = np.zeros(n)
        for i, c in enumerate(cars):
            if not c.driver:
                continue
            vi = v[i]
            v0 = min(c.v0, float(np.interp(s[i] + c.f, c.p.s, c.p.v)))
            a = max(c.a * (1 - (max(vi, 0) / v0)**4), -2.6)
            gap = 1e9
            vl = vi
            near = (np.abs(bx - R[i, 0]) + np.abs(by - R[i, 1]) < 75) & (see | np.r_[lane == lane[i],
                    np.zeros(len(P), bool)])
            near[i] = False
            J = np.nonzero(near)[0]
            if len(J):
                px, py = c.p.at(s[i] + look)
                dx, dy = px[None] - bx[J, None], py[None] - by[J, None]
                lx = dx * cb[J, None] + dy * sb[J, None]
                ly = -dx * sb[J, None] + dy * cb[J, None]
                hit = (np.abs(lx) < hl[J, None] + .3) & (np.abs(ly) < hw[J, None] + c.W / 2 + .22)
                for q in np.nonzero(hit.any(1))[0]:
                    t = hit[q].argmax()
                    j = J[q]
                    x1, y1 = c.p.at(s[i] + look[t] + .5)
                    co = math.cos(math.atan2(y1 - py[t], x1 - px[t]) - bh[j])
                    ent = look[t] - ((lx[q, t] * (1 if co > 0 else -1) + hl[j]) / abs(co) if abs(co) > .5 else 1.0)
                    g = ent - c.L / 2
                    # beside me, not in front
                    if ent < -hl[j]:
                        continue
                    if g < gap:
                        gap, vl = g, max(0, bv[j] * co)
            for m, (q, f0, f1) in enumerate(c.lane['stops']):
                g = q - s[i] - c.L / 2
                if not f0 <= f <= f1 or g < -.3 or gone.get((i, m)):
                    continue
                # too late to brake: clear the crossing, as a sensible driver would
                if vi * vi / 6.4 > g + .5:
                    gone[i, m] = True
                    continue
                if g - .4 < gap:
                    gap, vl = g - .2, 0
            if gap < 1e8:
                want = c.s0 + max(0, vi * c.T + vi * (vi - vl) / (2 * math.sqrt(c.a * c.b)))
                a -= c.a * (want / max(gap, .15))**2
            acc[i] = np.clip(a, -5, c.a)
        vn = np.maximum(v + acc * dt, 0)
        s = s + (v + vn) / 2 * dt
        v = vn
    return S, V, X


def overlaps(cars, S, X, parked=(), margin=.10, step=1):
    """every pair at every frame: two rectangles are apart when daylight shows between them in some direction. ->
    [(car, car or 'parked n', first, last, clearance)], columns counted from 0"""
    n = len(cars)
    P = np.array(parked, float).reshape(-1, 5)
    L = np.r_[[c.L for c in cars], P[:, 3]] / 2
    W = np.r_[[c.W for c in cars], P[:, 4]] / 2
    I, J = np.triu_indices(n + len(P), 1)
    ok = I < n
    I, J = I[ok], J[ok]
    out = {}
    vis = np.vstack([[c.shown(S[i]) for i, c in enumerate(cars)],
            np.ones((len(P), X.shape[1]), bool)]) if len(P) else np.array([c.shown(S[i]) for i, c in enumerate(cars)])
    for k in range(0, X.shape[1], step):
        R = np.vstack([X[:, k], P[:, :3]])
        d = R[J, :2] - R[I, :2]
        near = (np.hypot(*d.T) < L[I] + L[J] + 1) & vis[I, k] & vis[J, k]
        i, j, d = I[near], J[near], d[near]
        sep = np.full(len(i), -9.)
        for a, b in ((i, j), (j, i)):
            c, s = np.cos(R[a, 2]), np.sin(R[a, 2])
            r = R[b, 2] - R[a, 2]
            cr, sr = np.abs(np.cos(r)), np.abs(np.sin(r))
            dx, dy = np.abs(d[:, 0] * c + d[:, 1] * s), np.abs(-d[:, 0] * s + d[:, 1] * c)
            sep = np.maximum(sep, np.maximum(dx - L[a] - L[b] * cr - W[b] * sr, dy - W[a] - L[b] * sr - W[b] * cr))
        for q in np.nonzero(sep < margin)[0]:
            key = (int(i[q]), int(j[q]))
            o = out.get(key)
            out[key] = (k if o is None else o[0], k, float(min(sep[q], 9 if o is None else o[2])))
    return [(a, b if b < n else f'parked {b - n}', *v) for (a, b), v in out.items()]


# ================================================================= Blender side
def channels(ob, name):
    """an empty action on an object, ready for curves (Blender 4.4 and later: actions have slots)"""
    import bpy
    act = bpy.data.actions.new(name)
    slot = act.slots.new(id_type=ob.id_type, name=ob.name)
    bag = act.layers.new('Layer').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)
    ad = ob.animation_data_create()
    ad.action = act
    ad.action_slot = slot
    return bag


def curve(bag, path, idx, vals, first, const=False):
    v = np.asarray(vals, float)
    f = np.arange(len(v), dtype=float) + first
    if const:
        keep = np.r_[True, np.diff(v) != 0]
    elif np.ptp(v) < 1e-6:
        keep = np.arange(len(v)) == 0
    else:
        # a straight line needs only its ends
        q = np.r_[False, np.abs(v[:-2] - 2 * v[1:-1] + v[2:]) < 1e-6, False]
        keep = ~q
        keep[0] = keep[-1] = True
    f, v = f[keep], v[keep]
    fc = bag.fcurves.new(path, index=idx)
    n = len(v)
    fc.keyframe_points.add(n)
    fc.keyframe_points.foreach_set('co', np.stack([f, v], 1).ravel())
    fc.keyframe_points.foreach_set('interpolation', np.full(n, 0 if const else 1, np.int32))
    fc.update()
    return fc


def _spring(u, fps, w=8.5, z=.32):
    """damped body spring"""
    x = y = 0.
    out = np.zeros(len(u))
    h = 1 / fps / 4
    for i, q in enumerate(u):
        for _ in range(4):
            y += (w * w * (q - x) - 2 * z * w * y) * h
            x += y * h
        out[i] = x
    return out


def paint(kind, r, color=None):
    """(rgb, metal) of a car: a name from PAINT, a colour (r, g, b), or None for what this kind usually wears"""
    if color is None:
        color = {'taxi': 'taxi', 'taxi_suv': 'taxi', 'school': 'school', 'bus': 'white', 'police': 'white',
            'cargo': 'orange', 'van': 'white', 'box': 'white', 'moto': str(r.choice(['black', 'red', 'blue'])),
            'cycle': str(r.choice(['black', 'red', 'blue', 'white', 'green']))}.get(kind) or str(r.choice(list(SOLD),
                p=np.array(list(SOLD.values())) / sum(SOLD.values())))
    if isinstance(color, str):
        c, m = PAINT[color]
        return tuple(np.clip(np.array(c) * r.uniform(.93, 1.04), 0, .85)), m
    return tuple(color), 0.


def rigs(cars, S, V, X, hold, first, fps, coll, seed, z=0.0, name='car'):
    """keyframed cars: root (place, heading) > body (nose dips, leans, brake lights), front wheels (steer, roll), rear
    axle (rolls)"""
    from citykit.assets import vehicles as VH
    A = np.gradient(V, 1 / fps, axis=1) if len(cars) else V
    k = np.ones(5) / 5
    t = np.arange(X.shape[1]) / fps
    out = []
    for i, c in enumerate(cars):
        show = c.shown(S[i])
        if not show[hold:].any():
            out.append(None)
            continue
        a = np.convolve(np.pad(A[i], 2, 'edge'), k, 'valid')
        r = rng(('veh', seed, i))
        col, metal = paint(c.kind, r, c.color)
        g = VH.rig(c.kind, coll, f'{name}{i:03d}_{c.kind}', col, c.variant, metal, r.uniform(.1, .8))
        ro, bo = g['root'], g['body']
        g.update(kind=c.kind, index=i)
        yaw = np.unwrap(X[i, :, 2])
        yr = np.gradient(yaw, 1 / fps)
        big = c.kind in BIG + ('van',)
        two = c.kind in ('moto', 'cycle')
        H = slice(hold, None)
        q = channels(ro, ro.name)
        [curve(q, 'location', j, u[H], first) for j, u in enumerate((X[i, :, 0], X[i, :, 1], c.p.zed(S[i]) + z))]
        curve(q, 'rotation_euler', 2, yaw[H], first)
        slope = -np.arctan2(c.p.zed(S[i] + 1.5) - c.p.zed(S[i] - 1.5), 3.0)
        if np.abs(slope).max() > 1e-4:
            curve(q, 'rotation_euler', 1, slope[H], first)
        q = channels(bo, bo.name)
        mv = np.clip(V[i] / 4, 0, 1)
        ph = r.uniform(0, 9, 3)
        if two:
            curve(q, 'rotation_euler', 0,
                (-np.arctan(V[i] * yr / 9.81)
                    + (.030 * np.sin(t * 2.3 + ph[0]) * mv if c.kind == 'cycle' else .01 * np.sin(t * 1.3 + ph[0])))[
                    H], first)
        else:
            curve(q, 'rotation_euler', 1,
                (_spring(-a * (.0065 if big else .0095), fps) + .0012 * np.sin(t * 7.1 + ph[0]) * mv)[H], first)
            curve(q, 'rotation_euler', 0,
                (_spring(V[i] * yr * (.019 if big else .014), fps, 7) + .0016 * np.sin(t * 5.3 + ph[1]) * mv)[H],
                first)
            curve(q, 'location', 2, (.004 * np.sin(t * 8.3 + ph[2]) * mv)[H], first)
        on = False
        br = np.zeros(len(a))
        for j in range(len(br)):
            on = (a[j] < -.18 or V[i, j] < .25) if on else (a[j] < -.55 or V[i, j] < .15)
            br[j] = on
        curve(q, 'color', 3, br[H], first, True)
        ah = np.array([c.p.at(s + np.arange(0, 24, 2.)) for s in S[i]])
        hd = np.unwrap(np.arctan2(np.diff(ah[:, 1], axis=1), np.diff(ah[:, 0], axis=1)), axis=1)
        tr = hd[:, -1] - hd[:, 0]
        blink = (np.abs(tr) > .5) & ((t * 1.45 + ph[0]) % 1 < .52)
        if blink[H].any():
            curve(q, 'pass_index', 0, np.where(blink, np.where(tr > 0, 1, 2), 0)[H], first, True)
        bags = [(bo, q)]
        if g['fl']:
            x1, y1 = c.p.at(S[i] + c.f + .4)
            x0, y0 = c.p.at(S[i] + c.f - .4)
            st = np.clip((np.arctan2(y1 - y0, x1 - x0) - yaw + math.pi) % (2 * math.pi) - math.pi, -.65, .65)
            sp = S[i] / g['d'].r
            sp = sp - sp[hold]
            for o, sg, off in ((g['fl'], 1, 0), (g['fr'], -1, math.pi)):
                q = channels(o, o.name)
                curve(q, 'rotation_euler', 2, st[H] + off, first)
                curve(q, 'rotation_euler', 1, sg * sp[H], first)
                bags.append((o, q))
            q = channels(g['rear'], g['rear'].name)
            curve(q, 'rotation_euler', 1, sp[H], first)
            bags.append((g['rear'], q))
        if not show[hold:].all():
            [curve(q, p, 0, (~show[H]).astype(float), first, True) for _, q in bags for p in ('hide_render',
                    'hide_viewport')]
        out.append(g)
    return out
