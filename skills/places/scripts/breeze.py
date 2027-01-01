"""Cheap wind for grass, branches and shrubs out of shape keys and plain keyframes that motion blur sees.

No nodes that read the time, no drivers, no simulation in the file.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, breeze
    W = breeze.Wind(direction=(1, .2), base=.22, gusts=[(2.2, .45, .9, 1.8)])
                                           # one wind for the whole film: second, strength, rise, decay of every gust
    breeze.grass(L, W, 1, 240)             # a lawn.py lawn that was grown with wind=W.dir
    breeze.branch(B, W, 1, 240)            # a leaves.py branch: twigs and leaves by the same sum, so nothing tears off;
                                           # leaves turn on their stalks
    breeze.sway(shrub, W, 1, 240, lean=.05, swing=.02, phase=numbers, weight=weights)
                                           # any mesh: a number for each branch, a weight 0 to 1 for each point
    W = breeze.Wind(loop=10)               # everything repeats after 10 s without a jump

The trick: sin(a + b) = sin a cos b + cos a sin b. A pair of shape keys (sine partner, cosine partner) and two curves
give every branch its own phase, however many there are. The rule: the lean follows the strength of the wind to the
power 1.6 and points downwind; the swinging comes on top, its amplitude grows with the wind; time is never multiplied
by the strength.

Strength 1 = about 6 m/s. Short grass moves by 1 to 3 mm in a breeze: not worth it unless there is a gust in the
picture. Measured, but never watched as a finished film: make two seconds small before a long render.

The formula of the wind is the one of headless-cinema (MIT, core/wind.py); Wind.headless() has its numbers, so that
sound, trees and grass of a film made with that project stay together.
"""

# kit: runs=module card=no test=test_garden from=headless-cinema,backyard-pov

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import garden_base as gb
import numpy as np
from garden_base import rng

SWELL = ((.052, .75, .5), (.036, 1.42, 2.0), (.020, 3.15, .3), (.010, 5.20, 1.8))  # strength, radians a second, phase


class Wind:
    """at(t, x, y) = strength 0 to 1 (1 = about 6 m/s); dir = unit vector downwind; veer = change of direction in
    radians. t in seconds, x and y in metres."""
    def __init__(self, direction=(1, 0), base=.22, gusts=((2.2, .44, .9, 1.8), (5.8, .22, .8, 1.5)), swell=SWELL,
        front=3.5, loop=None, shelter=None):
        l = math.hypot(direction[0], direction[1])
        self.dir = (direction[0] / l, direction[1] / l)
        self.base, self.gusts, self.swell, self.front, self.loop, self.shelter = base, tuple(gusts), tuple(
            swell), front, loop, shelter

    @classmethod
    def headless(cls):
        def shelter(x, y):
            s = np.clip(np.asarray(y) * .25, 0, 1)
            return s * s * (3 - 2 * s) * .45 + .55
        w = cls((.92, -.39), .22,
            ((2.2, .44, .9, 1.8), (5.8, .22, .8, 1.5), (8.0, -.07, 1.2, 1.4), (11.6, .30, 1.0, 1.8)), SWELL, 3.5,
            None, shelter)
        w.dir = (.92, -.39)
        return w

    def hz(self, w):
        """An angular speed; with a loop the nearest one that fits a whole number of times into it."""
        if not self.loop:
            return w
        u = 2 * math.pi / self.loop
        return math.copysign(max(round(abs(w) / u), 1), w) * u

    def gust(self, t):
        t = np.asarray(t, float)
        g = self.base + sum(a * np.sin(t * self.hz(f) + p) for a, f, p in self.swell)
        h = 0.0
        for t0, a, rise, decay in self.gusts:
            for k in ((-2, -1, 0, 1) if self.loop else (0,)):
                u = (np.mod(t, self.loop) if self.loop else t) - t0 - (k * self.loop if self.loop else 0)
                q = np.minimum(u, 0) / rise + np.maximum(u, 0) / decay
                h = h + a * np.exp(-q * q)
        return np.clip(h * (1 + .11 * np.sin(t * self.hz(4.1) + 1) + .06 * np.sin(t * self.hz(7.3) + 2.2)) + g, .03,
            1)

    def at(self, t, x=0.0, y=0.0):
        t, x, y = np.asarray(t, float), np.asarray(x, float), np.asarray(y, float)
        a, c = x * self.dir[0] + y * self.dir[1] + 4.0, -x * self.dir[1] + y * self.dir[0]
        late = a / self.front + .18 * np.sin(c * .62 + .5) + .08 * np.sin(c * 1.37 + 2)
        e = .10 * np.sin(1.1 * a + .7 * c + self.hz(.3 - 1.1 * self.front) * t) + .07 * np.sin(2.3 * a - 1.6 * c
            + self.hz(.5 - 2.3 * self.front) * t + 1)
        return np.clip(self.gust(t - late) * (e + .95) * (1 if self.shelter is None else self.shelter(x, y)), .02, 1)

    def veer(self, t, x=0.0, y=0.0):
        return .16 * np.sin(np.asarray(t,
                float) * self.hz(.53) + np.asarray(x) * .21 + .4) + .10 * np.sin(np.asarray(t,
                float) * self.hz(1.21) - np.asarray(y) * .33 + 2)

    def heavy(self, t, x=0.0, y=0.0, tau=.6):
        """The same wind as a thick branch feels it: later and smoother."""
        k = np.exp(-np.arange(9) * .4)
        return sum(w * self.at(np.asarray(t, float) - tau * .4 * i, x, y) for i, w in enumerate(k)) / k.sum()


def curves(ob, names, frames, values):
    """Plain keyframes, one for every picture, on shape keys of a mesh object."""
    K = ob.data.shape_keys
    for n, v in zip(names, values):
        kb = K.key_blocks[n]
        kb.slider_min, kb.slider_max = -10, 10
        kb.keyframe_insert('value', frame=int(frames[0]))
        fc = next(f for f in K.animation_data.action.fcurves if f.data_path == 'key_blocks["%s"].value' % n)
        fc.keyframe_points.clear()
        fc.keyframe_points.add(len(frames))
        fc.keyframe_points.foreach_set('co', np.stack([frames, v], 1).astype(np.float32).ravel())
        fc.keyframe_points.foreach_set('interpolation', np.full(len(frames), 1, np.int32))  # 1 = straight line
        fc.extrapolation = 'LINEAR'
        fc.update()


def shapes(ob, **delta):
    """Shape keys from displacements (n, 3) in metres of the object."""
    me = ob.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    if not me.shape_keys:
        ob.shape_key_add(name='Basis', from_mix=False)
    for n, d in delta.items():
        kb = me.shape_keys.key_blocks.get(n) or ob.shape_key_add(name=n, from_mix=False)
        kb.data.foreach_set('co', (co.reshape(-1, 3) + d).astype(np.float32).ravel())
    return co.reshape(-1, 3)


def _times(first, last, fps, loop):
    f = np.arange(first - 1, last + 2)  # one picture more at both ends: the shutter looks there too
    return f, (f - first) / fps


def sway(ob, wind, first, last, fps=24, lean=.05, swing=.018, flutter=0.0, hz=.8, leaf_hz=3.6, weight=None,
    phase=None, leaf=None, leaf_weight=None, place=None, late=.4, seed=1, down=None):
    """Moves one mesh object. lean = metres at the freest point in full wind (box .05, tall grass .5), swing = own
    swinging, flutter = leaves.
    weight (n) 0 to 1, default (height)^1.7; phase (n) = number of the branch; leaf (n) = number of the leaf. Returns
    the largest step from picture to picture in metres."""
    me = ob.data
    P = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', P)
    P = P.reshape(-1, 3)
    z = P[:, 2] - P[:, 2].min()
    top = max(float(z.max()), 1e-6)
    w = (z / top) ** 1.7 if weight is None else np.asarray(weight, float)
    R = np.array(ob.matrix_world.to_3x3().inverted())
    d = R @ np.array((*(down or wind.dir), 0.0))
    c = R @ np.array((-(down or wind.dir)[1], (down or wind.dir)[0], 0.0))
    g = rng(seed, 'sway')
    phase = np.zeros(len(P), int) if phase is None else np.asarray(phase, int)
    ids, at = np.unique(phase, return_inverse=True)
    ph, mixd, amp = g.random(len(ids)) * 2 * math.pi, g.uniform(-.8, .8, len(ids)), g.uniform(.6, 1.3, len(ids))
    ph[0] = 0
    b = (d * np.cos(mixd)[at][:, None] + c * np.sin(mixd)[at][:, None]) * (swing * w * amp[at])[:, None]
    delta = dict(lean=d * (lean * w)[:, None] - np.array((0, 0, 1)) * ((lean * w) ** 2 / (2 * top))[:, None],
        branch_sin=b * np.cos(ph)[at][:, None], branch_cos=b * np.sin(ph)[at][:, None])
    if flutter:
        leaf = phase if leaf is None else np.asarray(leaf, int)
        _, la = np.unique(leaf, return_inverse=True)
        lp = g.random(la.max() + 1) * 2 * math.pi
        n = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('normal', n)
        q = n.reshape(-1, 3) * (flutter * (w if leaf_weight is None else np.asarray(leaf_weight, float)))[:, None]
        delta.update(leaf_sin=q * np.cos(lp)[la][:, None], leaf_cos=q * np.sin(lp)[la][:, None])
    shapes(ob, **delta)
    x, y = place if place is not None else tuple(ob.matrix_world.translation)[:2]
    f, t = _times(first, last, fps, wind.loop)
    s, h = wind.at(t, x, y), wind.heavy(t, x, y, late)
    o, lo = wind.hz(2 * math.pi * hz), wind.hz(2 * math.pi * leaf_hz)
    V = [h ** 1.6, (.12 + h) * np.sin(o * t), (.12 + h) * np.cos(o * t)]
    if flutter:
        u = np.clip((s - .10) / .5, 0, 1)
        V += [u * np.sin(lo * t), u * np.cos(lo * t)]
    curves(ob, list(delta), f, V)
    step = sum(np.abs(np.diff(v)).max() * np.linalg.norm(q, axis=1).max() for v, q in zip(V, delta.values()))
    return float(step)


def _branch_shift(flex, twig, wind, seed, lean, swing):
    """Displacements (lean, sine, cosine) of a place on a twig: the same for bark and for the leaves that hang there."""
    g = rng(seed, 'twigs')
    n = int(max(twig.max(), 0)) + 1
    ph, side, amp = g.random(n) * 2 * math.pi, g.uniform(-1.1, 1.1, n), g.uniform(.6, 1.35, n)
    ph[0], amp[0] = 0, .8
    d, c, up = np.array((*wind.dir, 0.0)), np.array((-wind.dir[1], wind.dir[0], 0.0)), np.array((0, 0, 1.0))
    main = np.minimum(flex, 1.0)[:, None]
    # the main twig swings with one phase; a side twig adds its own from its joint on (flex counts on there), so
    # nothing jumps at the joint
    own = np.where(twig > 0, np.maximum(flex, 0), 0)
    a = (d * lean) * main - up * (lean * main) ** 2 * .6
    b = (up * .8 + c * .35) * swing * main
    e = (up * np.cos(side)[twig][:, None] + c * np.sin(side)[twig][:, None]) * (swing * .55 * own * amp[twig])[:,
        None]
    return a, b + e * np.cos(ph)[twig][:, None], e * np.sin(ph)[twig][:, None]


def branch(B, wind, first, last, fps=24, lean=.045, swing=.018, flutter=.30, hz=.78, leaf_hz=3.1, seed=1):
    """Moves a leaves.py branch. lean and swing in metres at its tip in full wind, flutter = how far a leaf turns on
    its stalk (radians). Prints the largest step."""
    me = B.wood.data
    n = len(me.vertices)
    flex, tw = np.empty(n, np.float32), np.empty(n, np.float32)
    me.attributes['flex'].data.foreach_get('value', flex)
    me.attributes['phase'].data.foreach_get('value', tw)
    pts = B.leaves.data
    m = len(pts.vertices)
    fl, lt = np.empty(m, np.float32), np.empty(m, np.int32)
    pts.attributes['flex'].data.foreach_get('value', fl)
    pts.attributes['twig'].data.foreach_get('value', lt)
    # flex of a leaf = flex of the bark where it hangs: taken from the nearest point of its own twig
    P, Q = np.empty(n * 3, np.float32), np.empty(m * 3, np.float32)
    me.vertices.foreach_get('co', P)
    pts.vertices.foreach_get('co', Q)
    P, Q = P.reshape(-1, 3), Q.reshape(-1, 3)
    for i in range(m):
        k = np.nonzero(tw.astype(int) == lt[i])[0]
        fl[i] = flex[k[np.argmin(((P[k] - Q[i]) ** 2).sum(1))]]
    x, y = float(P[:, 0].mean()), float(P[:, 1].mean())
    f, t = _times(first, last, fps, wind.loop)
    h, s = wind.heavy(t, x, y, .5), wind.at(t, x, y)
    o = wind.hz(2 * math.pi * hz)
    V = [h ** 1.6, (.15 + h) * np.sin(o * t), (.15 + h) * np.cos(o * t)]
    names, step = ('lean', 'branch_sin', 'branch_cos'), 0
    for ob, a, b in ((B.wood, flex, tw.astype(int)), (B.leaves, fl, lt)):
        D = _branch_shift(a.astype(float), b, wind, seed, lean, swing)
        shapes(ob, **dict(zip(names, D)))
        curves(ob, names, f, V)
        step = max(step, sum(np.abs(np.diff(v)).max() * np.linalg.norm(q, axis=1).max() for v, q in zip(V, D)))
    # every leaf turns on its stalk: about its long axis and up and down
    g = rng(seed, 'flutter')
    u = np.clip((s - .12) / .55, 0, 1)
    for i, ob in enumerate(sorted(B.store.objects, key=lambda o: o.name)):
        me = ob.data
        P = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', P)
        P = P.reshape(-1, 3)
        a = np.empty(len(P), np.float32)
        me.attributes['hold'].data.foreach_get('value', a)
        w = a ** 1.5
        roll, nod = g.uniform(.6, 1.2), g.uniform(.2, .6)
        r = np.stack([-P[:, 2], 0 * w, P[:, 0]], 1) * (flutter * roll * w)[:, None]
        k = np.stack([0 * w, -P[:, 2], P[:, 1]], 1) * (flutter * nod * w)[:, None]
        shapes(ob, leaf_sin=r, leaf_cos=k)
        o, p = wind.hz(2 * math.pi * leaf_hz * g.uniform(.75, 1.3)), g.random() * 6.28
        curves(ob, ('leaf_sin', 'leaf_cos'), f,
            [u * np.sin(o * t + p), u * np.cos(o * t + p * 1.7) * .8 - .3 * h ** 1.6])
    print('BREEZE branch: largest step %.1f mm a picture, wind %.2f to %.2f' % (step * 1000, s.min(), s.max()),
        flush=True)
    return float(step)


def grass(L, wind, first, last, fps=24, lean=.021, swing=.004):
    """Moves a lawn: every prototype gets three shape keys; five groups of them hear the wind at five places along the
    gust, so gusts run over the lawn.
    lean = metres at mowing height in full wind (a breeze moves short grass by 1 to 3 mm: hardly visible, spend
    nothing on it if the lawn is far away)."""
    x0, y0 = L.outline.mean(0)
    f, t = _times(first, last, fps, wind.loop)
    step = 0
    g = rng(L.seed, 'grass wind')
    for key, (c, _) in L.protos.items():
        if key.startswith('thatch'):
            continue
        for i, ob in enumerate(sorted(c.objects, key=lambda o: o.name)):
            me = ob.data
            P = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get('co', P)
            P = P.reshape(-1, 3)
            w = np.clip(P[:, 2] / L.cut, 0, 2) ** 1.7
            q = i % 5 * .9
            x, y = x0 + wind.dir[0] * q, y0 + wind.dir[1] * q
            s = wind.at(t, x, y)
            o = wind.hz(2 * math.pi * g.uniform(1.6, 2.4))
            ph = P[:, 0] * 60 + P[:, 1] * 41  # neighbours in a clump swing a little apart
            D = dict(lean=np.stack([lean * w, 0 * w, -(lean * w) ** 2 / (2 * L.cut)], 1), branch_sin=np.stack([.8 * np.cos(ph), .6 * np.cos(ph * 1.3), 0 * w], 1) * (swing * w)[:, None],
                     branch_cos=np.stack([.8 * np.sin(ph), .6 * np.sin(ph * 1.3), 0 * w], 1) * (swing * w)[:, None])
            shapes(ob, **D)
            V = [s ** 1.6, s * np.sin(o * t), s * np.cos(o * t)]
            curves(ob, list(D), f, V)
            step = max(step,
                sum(np.abs(np.diff(v)).max() * np.linalg.norm(k, axis=1).max() for v, k in zip(V, D.values())))
    print('BREEZE lawn: largest step %.1f mm a picture' % (step * 1000), flush=True)
    return float(step)
