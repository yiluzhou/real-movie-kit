"""Things that hang or turn on a hinge and hit something, computed with weight and friction, written as plain keyframes.

Lamp on a cord, shop sign, gate, cupboard door, lid, latch, bell with clapper. Nobody guesses such movement right by
hand: hits come at uneven times, a bell's first two hits land on the same side.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, swing

    # a lid that lies closed at 0 and reaches from its hinge towards +Y: falls shut from 70 degrees and bounces. The
    # object's origin must lie on the hinge. (Reaches it towards -Y, it opens with minus: start=-70, down=90.)
    k = swing.hinge(lid, "X", start=70, down=-90, length=.21, stops=[(0, .25)], first=30, frames=120)
    # a gate that somebody pushed: standing hinge, no weight
    k = swing.hinge(gate, "Z", push=65, weight=False, friction=9, stops=[(-2, .1), (88, .3)], first=30, frames=200)
    # a lamp on a cord, origin where the cord is fastened: swings in an ellipse that slowly closes
    k = swing.hang(lamp, length=.9, push=(.35, .1), first=1, frames=240)
    # two bodies that push each other
    k = swing.bell(bell, clapper, "X", pull=[(.0, .31)], first=10, frames=240)
    print(k["say"]); k["hits"]      # [{"t": s after `first`, "film": second of the film, "frame", "speed": m/s,
                                    # "angle", "side"}, ...]
    swing.loud(k["hits"])           # how much quieter AND duller each hit sounds: dB below 1.2 kHz, dB above
    swing.events(k, "hits.json", "lid")       # seconds of the film, for the sound check `sync` (skill audio)

Units: hinge and bell turn, so push is in DEGREES a second there; hang swings along, so push is METRES a second (x, y).

hinge, angles in degrees round the local axis, 0 = hangs straight down (weight pulls there):
    down      the angle at which its centre of mass hangs lowest: a lid that closes downwards from lying open has
              down=-90. Without it a lid floats
    length    hinge to centre of mass, metres
    wide      how far its mass is spread (radius of gyration about its own centre; a board of length L: L/3.46)
    air, friction, spring    share of speed lost per second; degrees per second lost per second (a dry hinge); (pull per
              second^2, angle of rest) for door closers
    stops     [(angle, share of the speed it keeps)];  reach = distance from the hinge to the place that hits
    on_picture=0    moves the whole movement so that hit number 0 falls exactly on a picture

The contact is found inside the step, so pictures per second do not change the result. Checked against the formulas of
physics: time of a swing, energy, equal hits at 24, 30 and 60 pictures a second.

The idea of the bell and the exponents of loud() (speed^.83 below, ^1.5 above 1.2 kHz) come from "Astra 3D Studio"
(0xCodez, no licence: nothing taken but ideas and numbers); formulas and code are our own.
"""

# kit: runs=module card=no test=test_swing from=astra-3d-studio

import math, json
import numpy as np
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

G = 9.81
# keys per picture
SUB = 4


def _run(f, y, stops, T, h=1 / 960):
    """y = [angles..., speeds...] in rad; f(t, y) -> accelerations; stops: [(function(y) -> how far beyond (positive =
    through), function(y) -> (y after the hit, m/s), name)]. Runge-Kutta, the contact is found by halving the step; plain
    numbers, because Blender's Python has no numba"""
    n = len(y) // 2
    N = range(2 * n)

    def step(t, y, h):
        a = [*y[n:], *f(t, y)]
        u = [y[i] + h / 2 * a[i] for i in N]
        b = [*u[n:], *f(t + h / 2, u)]
        u = [y[i] + h / 2 * b[i] for i in N]
        c = [*u[n:], *f(t + h / 2, u)]
        u = [y[i] + h * c[i] for i in N]
        d = [*u[n:], *f(t + h, u)]
        return [y[i] + h / 6 * (a[i] + 2 * b[i] + 2 * c[i] + d[i]) for i in N]
    y = [float(v) for v in y]
    t = 0.0
    O = [(0.0, y)]
    H = []
    while t < T - 1e-12:
        left = h
        for _ in range(12):
            z = step(t, y, left)
            w = [i for i, (g, _, _) in enumerate(stops) if g(z) > 1e-10]
            if not w:
                y = z
                t += left
                break
            i = max(w, key=lambda i: stops[i][0](z))
            g, hit, name = stops[i]
            q, v = hit(z)
            # it lies there: no more hits
            if v < .02:
                y = q
                t += left
                break
            lo, hi = 0.0, left
            for _ in range(30):
                m = (lo + hi) / 2
                if g(step(t, y, m)) > 0:
                    hi = m
                else:
                    lo = m
            z = step(t, y, lo)
            q, v = hit(z)
            H.append((t + lo, v, i, name, z))
            y = q
            t += lo
            left -= lo
            if left < 1e-9:
                break
        O.append((t, y))
    return np.array([a for a, _ in O]), np.array([b for _, b in O]), H


def _pack(tt, Y, H, first, fps, frames, on, slow=.02):
    H = [q for q in H if q[1] > slow]
    sh = 0.0
    if on is not None and len(H) > on:
        c = H[on][0] * fps
        sh = (round(c) - c) / fps
    F = np.arange(0, frames * SUB + 1) / SUB
    t = np.clip(F / fps - sh, 0, None)
    V = np.stack([np.interp(t, tt, Y[:, i]) for i in range(Y.shape[1])], 1)
    hits = [dict(t=round(q[0] + sh, 4), film=round(q[0] + sh + (first - 1) / fps, 4),
            frame=round(first + (q[0] + sh) * fps, 2), speed=round(q[1], 3), side=q[3],
            angle=round(math.degrees(q[4][0]), 1)) for q in H if (q[0] + sh) * fps <= frames]
    return F + first, V, hits


def _keys(o, path, F, V, ids):
    import bpy
    ad = o.animation_data or o.animation_data_create()
    ad.action = ad.action or bpy.data.actions.new(o.name + '_swing')
    if hasattr(ad, 'action_slot') and ad.action_slot is None:
        ad.action_slot = ad.action.slots[0] if len(ad.action.slots) else ad.action.slots.new(o.id_type, o.name)
    for i, v in zip(ids, V.T):
        old = ad.action.fcurves.find(path, index=i)
        if old:
            ad.action.fcurves.remove(old)
        c = ad.action.fcurves.new(path, index=i)
        c.keyframe_points.add(len(F))
        c.keyframe_points.foreach_set('co', np.stack([F, v], 1).ravel())
        c.keyframe_points.foreach_set('interpolation', [1] * len(F))
        c.update()


def _fps(fps):
    if fps:
        return fps
    import bpy
    r = bpy.context.scene.render
    return r.fps / r.fps_base


def _say(what, hits, extra=''):
    return '%s: %s%s' % (what,
        '%d hits: ' % len(hits)
        + ', '.join('second %.2f of the film (picture %.1f) %.2f m/s %s' % (h['film'], h['frame'], h['speed'],
                h['side']) for h in hits[:8]) if hits else 'hits nothing', extra)


def hinge(o, axis='X', start=0, push=0, length=.3, wide=None, weight=True, down=0, air=.15, friction=0, spring=None,
    stops=(), reach=None, first=1, frames=240, fps=None, on_picture=None):
    fps = _fps(fps)
    r = math.radians
    wide = length / 1.73 if wide is None else wide
    J = length ** 2 + wide ** 2
    reach = reach or 1.6 * length
    s = [q if len(q) == 3 else (*q, 'at %g degrees' % q[0]) for q in stops]
    gl, fr, dn, (sp, sr) = (G * length / J if weight else 0), r(friction), r(down), (spring[0],
        r(spring[1])) if spring else (0, 0)

    def f(t, y):
        w = y[1]
        return (-gl * math.sin(y[0] - dn) - air * w - fr * math.tanh(w / .01) - sp * (y[0] - sr),)
    S = []
    for a, b, n in s:
        side = 1 if r(a) > r(start) or (r(a) == r(start) and a == max(q[0] for q in s)) else -1
        S.append((lambda y, a=r(a), side=side: side * (y[0] - a), lambda y, a=r(a),
                b=b: ([a, -b * y[1] if abs(y[1]) * reach > .02 else 0.0], abs(y[1]) * reach), n))
    tt, Y, H = _run(f, [r(start), r(push)], S, frames / fps + .1)
    F, V, hits = _pack(tt, Y, H, first, fps, frames, on_picture)
    if o is not None:
        o.rotation_mode = 'XYZ'
        _keys(o, 'rotation_euler', F, V[:, :1], ['XYZ'.index(axis.upper())])
    T = 2 * math.pi * math.sqrt(J / (G * length)) if weight else 0
    return dict(frames=F, angle=np.degrees(V[:, 0]), hits=hits, period=T,
        say=_say('SWING %s' % (o.name if o else ''), hits,
            '; one small swing to and fro takes %.2f s' % T if weight else ''))


def hang(o, length=.9, push=(.3, .08), lean=(0, 0), air=.10, twist=8, first=1, frames=240, fps=None, seed=1):
    """origin of the object = where the cord is fastened. push: metres per second at the lamp; lean: where it starts,
    degrees; twist: slow turning round the cord, degrees"""
    fps = _fps(fps)
    n = int((frames / fps + .1) * 960)
    p = np.array([math.sin(math.radians(lean[0])), math.sin(math.radians(lean[1])), 0.0]) * length
    p[2] = -math.sqrt(length ** 2 - p[0] ** 2 - p[1] ** 2)
    v = np.array([push[0], push[1], 0.0])
    v -= p * (v @ p) / length ** 2
    h = 1 / 960
    g = np.array([0, 0, -G])
    P = [p.copy()]
    acc = lambda p, v: (lambda a: a - p * ((a @ p + v @ v) / length ** 2))(g - air * v)
    for _ in range(n):
        a = acc(p, v)
        q, w = p + v * h / 2, v + a * h / 2
        b = acc(q, w)
        p, v = p + w * h, v + b * h
        p *= length / np.linalg.norm(p)
        v -= p * (v @ p) / length ** 2
        P.append(p.copy())
    P = np.array(P)
    F = np.arange(0, frames * SUB + 1) / SUB
    t = F / fps
    X = np.stack([np.interp(t, np.arange(len(P)) / 960, P[:, i]) for i in range(3)], 1) / length
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 6.28)
    tw = np.radians(twist) * np.exp(-t * air / 2) * np.sin(2 * math.pi * t / (5.3 + rng.uniform(0, 2)) + ph)
    # turns the straight-down cord to X
    rx = np.arcsin(np.clip(X[:, 1], -1, 1))
    ry = np.arctan2(-X[:, 0], -X[:, 2])
    if o is not None:
        from mathutils import Euler, Matrix
        o.rotation_mode = 'XYZ'
        E = []
        last = None
        for a, b, c in zip(rx, ry, tw):
            e = (Matrix.Rotation(b, 3, 'Y') @ Matrix.Rotation(a, 3, 'X') @ Matrix.Rotation(c, 3, 'Z')).to_euler('XYZ',
                last) if last else (Matrix.Rotation(b, 3, 'Y') @ Matrix.Rotation(a, 3, 'X') @ Matrix.Rotation(c, 3,
                    'Z')).to_euler('XYZ')
            E.append(tuple(e))
            last = e
        _keys(o, 'rotation_euler', F + first, np.array(E), (0, 1, 2))
    return dict(frames=F + first, path=X * length, hits=[], period=2 * math.pi * math.sqrt(length / G),
        say='SWING %s: swings at most %.1f cm to the side, one to and fro %.2f s' % (o.name if o else '',
            100 * length * np.hypot(X[:, 0], X[:, 1]).max(), 2 * math.pi * math.sqrt(length / G)))


def bell(o, clapper, axis='X', pull=((0, .31),), strength=12, heavy=2.8, centre=.136, inertia=.068, c_heavy=.164,
    c_centre=.129, c_inertia=.0029, c_hinge=.062, limit=32, bounce=.38, arm=.25, first=1, frames=240, fps=None,
    on_picture=None):
    """a hand pulls (from, to seconds) with `strength` newton on an arm; the clapper hangs c_hinge below the axle of the
    bell and must be its child, origin on its own hinge. limit: degrees between bell and clapper when it touches"""
    fps = _fps(fps)
    r = math.radians
    m, d, l, J = c_heavy, c_hinge, c_centre, c_inertia
    I = inertia
    A, L, wB, wC = I + m * d * d, r(limit), (heavy * centre + m * d) * G, m * l * G

    def solve(y, p, q):
        c = m * d * l * math.cos(y[0] - y[1])
        D = A * J - c * c
        return (J * p - c * q) / D, (A * q - c * p) / D

    def f(t, y):
        q = m * d * l * math.sin(y[0] - y[1])
        F = sum(strength * min(1, max(0, (t - a) / .18)) * (t < b) for a, b in pull)
        return solve(y, -wB * math.sin(y[0]) - q * y[3] ** 2 - .095 * y[2] + F * arm,
            -wC * math.sin(y[1]) + q * y[2] ** 2 - .0029 * (y[3] - y[2]))

    def hit(y, k):
        v = k * (y[3] - y[2])
        u = solve(y, -k, k)
        p = -(1 + (bounce if abs(v) > .15 else 0)) * v / (k * (u[1] - u[0])) if v > 0 else 0
        return [y[0], y[0] + k * L, y[2] + u[0] * p, y[3] + u[1] * p], abs(v) * l
    S = [(lambda y, k=k: k * (y[1] - y[0]) - L, lambda y, k=k: hit(y, k), n) for k, n in ((1, 'one side'),
            (-1, 'other side'))]
    tt, Y, H = _run(f, [0.0] * 4, S, frames / fps + .1)
    F, V, hits = _pack(tt, Y, H, first, fps, frames, on_picture)
    if o is not None:
        i = ['XYZ'.index(axis.upper())]
        o.rotation_mode = clapper.rotation_mode = 'XYZ'
        _keys(o, 'rotation_euler', F, V[:, :1], i)
        _keys(clapper, 'rotation_euler', F, V[:, 1:2] - V[:, :1], i)
    return dict(frames=F, angle=np.degrees(V[:, :2]), hits=hits, say=_say('SWING bell', hits))


def loud(hits):
    """(dB of the low tones, dB above 1.2 kHz) of every hit against the hardest one: a soft hit is not only quieter, it
    is duller"""
    v = np.array([h['speed'] for h in hits])
    q = v / v.max()
    return [(round(20 * .83 * math.log10(a), 1), round(20 * 1.5 * math.log10(a), 1)) for a in q]


def events(k, path, what='hit', offset=0.0):
    json.dump([dict(t=round(h['film'] + offset, 4), what='%s %d' % (what, i + 1)) for i, h in enumerate(k['hits'])],
        open(path, 'w'))
