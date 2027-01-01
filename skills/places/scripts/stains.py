"""Paints house walls, concrete slabs and fences with stains that all have a cause (rain, rust, pots, feet, tap).

Real size, 950 picture points a metre (good for 4K from 2.5 m; 700 is enough for HD). Colour, gloss and relief as
pictures, plus the mesh that fits them, American: lap siding, slab with control joints, dog-ear fence. Move the table
and paint again: rust and rings follow.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, stains
    W = stains.Sheet("WALL", "lap", 4.0, 2.6, seed=3, lap=.1016, colour=(.56, .55, .51))
                                                            # metres: x from the left, y up from the ground
    W.cause("soffit").cause("sill", x0=1.2, x1=2.1, y=.95).cause("tap", x=3.1, y=.55).cause("soil", over="slab")
    wall = W.wall(holes=[(1.2, .95, 2.1, 2.1)])             # mesh with the material on it, face towards -y, foot at the
                                                            # origin; then .location, .rotation_euler
    S = stains.Sheet("SLAB", "slab", 4.0, 2.5, seed=4, joints=dict(x=[2.0], y=[1.25]))
    S.cause("lane", way=[(1, 0), (1.5, 2.5)], width=.5).cause("pot", x=3.2, y=2.1, r=.12)
    S.cause("pot", x=2.8, y=2.2, r=.12, was=True)           # the ring of a pot that stood there before
    S.cause("feet", at=[(.5, .5), (.9, .5)]).cause("edge", side="y0", of="lawn").cause("tree", n=9)
    slab = S.slab(thick=.10)                                # upper face at z = 0 of the object
    F = stains.Sheet("FENCE", "boards", 2.4, 1.83, seed=5).cause("rails", y=(.25, .95, 1.62)).cause("soil").cause("top")
    objs = F.fence(post=2.4)                                # pickets towards -y, ground at z = 0; F.posts for lawn.py

Causes for a wall:   soffit, sill (x0, x1, y), nails, tap (x, y), soil (over="slab" or "soil"), lamp (x, y), scuffs (x0,
                     x1, y), joint (x)
for a slab:          lane (way, width), pot (x, y, r, was), feet (at, r, metal), tap (x, y), edge (side x0 x1 y0 y1, of=
                     "lawn" "wall" "bed"), grill (x, y), tree (n), crack (a, b)
for boards:          rails (y), soil, top, sprinkler (y)

Same list and seed = same pictures; they lie in moviekit.made("garden") and are painted only once: a wall of 4.6 x 2.6 m
28 s, a slab of 4.6 x 2.3 m 53 s, about 70 MB each. The fence holds from 3 m; nearer its grain looks a little printed.
"""

# kit: runs=module card=no test=test_garden from=backyard-pov,polyhaven

import json
import math
import os
import zlib
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import garden_base as gb
import numpy as np
from garden_base import field, noise, rng, sdf, smooth

try:
    import bpy
except ImportError:
    bpy = None

VERSION = 9
# colour, how much of it, change of gloss (roughness), height mm
STAIN = {'dirt': ((.082, .072, .056), .70, .12, 0), 'tannin': ((.150, .088, .040), .60, .05, 0), 'green': ((.058, .080, .028), .72, .15, .05), 'black': ((.030, .031, .027), .85, .10, 0),
         'rust': ((.235, .088, .026), .80, .12, 0), 'lime': ((.60, .59, .55), .72, .10, .08), 'grease': ((.040, .034, .027), .75, -.22, 0), 'wood': ((.27, .235, .185), 1.0, .22, -.16),
         'primer': ((.70, .69, .66), .9, .10, -.08), 'patch': ((0, 0, 0), 0, -.10, .05)}


class Sheet:
    def __init__(self, name, kind, width, height, px=950, seed=1, **opt):
        """kind: lap (painted or vinyl lap siding), slab (broom-finished concrete), boards (weathered cedar pickets).
        opt: lap, colour, joints, grain, board."""
        assert kind in ('lap', 'slab', 'boards'), 'kind is lap, slab or boards'
        self.name, self.kind, self.w, self.h_m, self.px, self.seed, self.opt, self.list = name, kind, width, height, px, seed, opt, []
        self.W, self.H = int(round(width * px)), int(round(height * px))
        bw = opt.get('board', .140)
        self.boards = [((b + .5) * bw, bw) for b in range(int(round(width / bw)))]  # middle and width of every picket

    def cause(self, what, **k):
        if not hasattr(self, '_c_' + what):
            raise ValueError('no such cause: %s. There are: %s' % (what,
                    ', '.join(sorted(n[3:] for n in dir(self) if n.startswith('_c_')))))
        for a, m in (('x', self.w), ('x0', self.w), ('x1', self.w), ('y', self.h_m)):
            if a in k and np.isscalar(k[a]) and not -.3 <= k[a] <= m + .3:
                raise ValueError('%s: %s = %.2f m lies outside the sheet of %.2f x %.2f m' % (what, a, k[a], self.w,
                        self.h_m))
        self.list.append(dict(k, what=what))
        return self

    # -------------------------------------------------------------- brushes; all places in metres
    def _new(self):
        return np.zeros((self.H, self.W), np.float32)

    def _win(self, x0, y0, x1, y1):
        """Window of the picture: (slices, x of its columns, y of its rows)."""
        a, b = max(int(x0 * self.px), 0), min(int(math.ceil(x1 * self.px)), self.W)
        c, d = max(int((self.h_m - y1) * self.px), 0), min(int(math.ceil((self.h_m - y0) * self.px)), self.H)
        if b <= a or d <= c:
            return None
        return (slice(c, d),
            slice(a, b)), ((np.arange(a, b) + .5) / self.px)[None], (self.h_m - (np.arange(c, d) + .5) / self.px)[:,
            None]

    def _over(self, name, s, v):
        m = self.M.setdefault(name, self._new())
        m[s] = 1 - (1 - m[s]) * (1 - np.clip(v, 0, 1))

    def streak(self, name, g, x, y, length, width, strength, step=None):
        """A run of water: starts at (x, y), wanders a little, dries out; at every lap it stops for a moment and goes
        on a bit beside."""
        w = self._win(x - width * 4 - .012, y - length, x + width * 4 + .012, y)
        if w is None:
            return
        s, X, Yy = w
        t = np.clip((y - Yy) / length, 0, 1)
        n = 24
        wob = np.interp(t[:, 0], np.linspace(0, 1, n), np.cumsum(g.normal(0, .0011, n)))[:, None]
        amp = (1 - t) ** g.uniform(.6, 1.6) * np.minimum(t * length / .006,
            1) * (.55 + .9 * np.interp(t[:, 0], np.linspace(0, 1, n), g.random(n))[:, None])
        if step:
            i = np.floor(Yy / step).astype(int)
            k = i - i.min()
            jump, keep = g.normal(0, .0016, k.max() + 2), g.uniform(.45, 1.1, k.max() + 2)
            wob = wob + jump[k]
            low = (Yy - i * step) / step
            amp = amp * keep[k] * (1 + .8 * np.exp(-low * step / .004))  # gathers at the lower edge of the board
        d = np.abs(X - x - wob) / (width * (.7 + .5 * t))
        self._over(name, s, strength * amp * np.exp(-d ** 2.4))

    def specks(self, name, g, x, y, r, strength):
        """Many dots. x, y, r, strength: arrays."""
        m = self.M.setdefault(name, self._new())
        R = np.maximum(r * self.px, .6)
        for cx, cy, q, v in zip(x * self.px, (self.h_m - y) * self.px, R, np.broadcast_to(strength, len(x))):
            k = int(q + 1.5)
            a, b, c, d = max(int(cx) - k, 0), min(int(cx) + k + 1, self.W), max(int(cy) - k, 0), min(int(cy) + k + 1,
                self.H)
            if b > a and d > c:
                u, w = np.arange(a, b) + .5 - cx, np.arange(c, d) + .5 - cy
                e = 1 + .25 * math.sin(q * 77)
                z = np.clip(q + .5 - np.sqrt(u[None] ** 2 * e + w[:, None] ** 2 / e), 0, 1) * v
                m[c:d, a:b] = np.maximum(m[c:d, a:b], z)

    def ring(self, name, g, x, y, r, width, strength, whole=.8):
        w = self._win(x - r - width * 4, y - r - width * 4, x + r + width * 4, y + r + width * 4)
        if w is None:
            return
        s, X, Yy = w
        a, d = np.arctan2(Yy - y, X - x), np.hypot(X - x, Yy - y)
        n = 40
        v = np.interp(a, np.linspace(-math.pi, math.pi, n + 1), np.append(q := g.random(n), q[0]))
        rr = r * (1 + .006 * np.sin(3 * a + g.random() * 6))
        self._over(name, s, strength * np.exp(-((d - rr) / width) ** 2) * smooth(1 - whole - .25, 1 - whole + .3, v))

    def pool(self, name, g, x, y, r, strength, soft=.35, rough=.35):
        """A blot with a wandering edge."""
        w = self._win(x - r * 1.8, y - r * 1.8, x + r * 1.8, y + r * 1.8)
        if w is None:
            return None
        s, X, Yy = w
        X, Yy = np.broadcast_arrays(X, Yy)
        d = np.hypot(X - x, Yy - y) / r + (noise(X, Yy, r * .9, int(g.integers(1e6)), 3) - .5) * rough * 2
        self._over(name, s, strength * (1 - smooth(1 - soft, 1 + .06, d)))
        return s, d

    # -------------------------------------------------------------- the bare surface
    def _coords(self):
        return (np.arange(self.W, dtype=np.float32) + .5) / self.px, self.h_m - (np.arange(self.H,
                dtype=np.float32) + .5) / self.px

    def _base_lap(self, g):
        """Paint on boards or vinyl: bleached by the sun, every board a little different, dirt line under each lap,
        faint rain streaks broken at every lap."""
        H, W, px, lap = self.H, self.W, self.px, self.opt.get('lap', .1016)
        x, y = self._coords()
        c = np.array(self.opt.get('colour', (.56, .55, .51)), np.float32)
        row = np.floor(y / lap).astype(int)
        inn = ((y / lap) - row)[:, None].astype(np.float32)
        val, self.joints = np.ones((H, W), np.float32), []
        for i in range(row.max() + 1):
            q = g.uniform(-3.4, 0)
            r = np.nonzero(row == i)[0]
            while q < self.w:
                l = g.uniform(2.3, 3.7)
                a, b = max(int(q * px), 0), min(int((q + l) * px), W)
                if b > a:
                    val[r[0]:r[-1] + 1, a:b] = 1 + (.022 if g.random() > .08 else .075) * g.standard_normal()
                q += l
                if 0 < q < self.w:
                    self.joints.append((q, i * lap))
        self.C = c * val[..., None]
        sun = smooth(0, .7, self.h_m - y)[:, None, None].astype(np.float32)
        grey = (self.C @ gb.Y.astype(np.float32))[..., None]
        self.C += (grey * 1.05 - self.C) * .22 * sun
        self.C *= 1 - .05 * (1 - sun)
        f = field(H, W, (.40 * px, .011 * px), g, 2) * .6 + field(H, W, (.8 * px, .06 * px), g, 2) * .4
        for i in range(row.max() + 1):  # each lap starts the streaks a bit beside
            r = np.nonzero(row == i)[0]
            f[r[0]:r[-1] + 1] = np.roll(f[r[0]:r[-1] + 1], int(g.normal(0, .004 * px)), 1)
        big = field(H, W, .55 * px, g, 3)
        self.M['dirt'] = np.clip(smooth(.48, .92,
                f) * .20 * (.4 + 1.2 * big) + .42 * np.exp(-(1 - inn) * lap / .0045) * (.5 + big)
            + .16 * np.exp(-inn * lap / .003), 0, 1).astype(np.float32)
        self.C *= (1 + .035 * (field(H, W, .010 * px, g, 2) - .5) + .05 * (field(H, W, .16 * px, g, 2) - .5))[...,
            None]
        self.R = .50 + .10 * (field(H, W, .05 * px, g, 3) - .5) + .07 * sun[..., 0]
        # brush marks or embossed grain run along the board
        self.Z = (field(H, W, (.0014 * px, .055 * px), g, 2) - .5) * 9e-5
        for q, yy in self.joints:  # butt joints: a dark line, the paint lifted beside it
            w = self._win(q - .010, yy, q + .010, yy + lap)
            if w:
                s, X, Yy = w
                self._over('dirt', s, .85 * np.exp(-((X - q) / .0009) ** 2))
                self.Z[s] -= .0009 * np.exp(-((X - q) / .0010) ** 2)

    def _base_slab(self, g):
        """Concrete with a broom finish. The grain comes from a photograph divided by its own blur; everything larger
        is painted here."""
        H, W, px = self.H, self.W, self.px
        x, y = self._coords()
        X, Yy = x[None], y[:, None]
        c = np.array(self.opt.get('colour', (.345, .325, .290)), np.float32)
        n1, n2, n3 = field(H, W, .85 * px, g, 3), field(H, W, .12 * px, g, 3), field(H, W, .0032 * px, g, 2)
        broom = field(H, W, (.35 * px, .0021 * px), g, 2)  # lines that run along y
        self.lane = self._new()
        for k in self.list:
            if k['what'] == 'lane':
                P = k['way']
                d = np.minimum.reduce([sdf([a, b], X, Yy).astype(np.float32) for a, b in zip(P[:-1],
                            P[1:])]) if len(P) > 1 else np.hypot(X - P[0][0], Yy - P[0][1])
                self.lane = np.maximum(self.lane,
                    1 - smooth(k.get('width', .5) * .18, k.get('width', .5) * .85,
                        np.abs(d) + (n2 - .5) * .16)).astype(np.float32)
        v = 1 + .16 * (n1 - .5) + .16 * (n2 - .5) + .09 * (n3 - .5) + .10 * (broom - .5) * (1 - .8 * self.lane)
        self.C = c * v[..., None].astype(np.float32)
        for q, part in ((.5, n1),):  # warm and cool clouds
            self.C *= 1 + (part - q)[..., None] * np.array((.10, 0, -.12), np.float32)
        self.R = .80 + .10 * (n2 - .5) - .10 * self.lane
        self.Z = ((broom - .5) * 4.2e-4 * (1 - .75 * self.lane) + (n3 - .5) * 2.4e-4
            + (n2 - .5) * 6e-4).astype(np.float32)
        photo = self.opt.get('grain', 'concrete_floor_03')
        if photo and bpy:
            p = self._photo(photo, g)
            if p is not None:
                self.C *= np.clip(p, .5, 1.7)[..., None] ** self.opt.get('grit', .42)
                self.Z += (p - 1) * 3e-4
        # worn places show sand and pebbles
        n = int(self.w * self.h_m * 2600)
        px_, py_ = g.random(n) * self.w, g.random(n) * self.h_m
        i, j = np.clip(((self.h_m - py_) * px).astype(int), 0, H - 1), np.clip((px_ * px).astype(int), 0, W - 1)
        k = g.random(n) < .07 + .9 * self.lane[i, j]
        r = np.exp(g.normal(math.log(.0011), .5, n))
        dark = g.random(n) < .5
        self.specks('peb_d', g, px_[k & dark], py_[k & dark], r[k & dark], .55)
        self.specks('peb_l', g, px_[k & ~dark], py_[k & ~dark], r[k & ~dark], .50)
        for m, col in (('peb_d', (.17, .155, .135)), ('peb_l', (.50, .47, .42))):
            t = self.M.pop(m)[..., None]
            self.C += (np.array(col, np.float32) - self.C) * t
        self.film = np.clip(.20 + .9 * smooth(.42, .85, n1 * .55 + n2 * .45), 0, 1) * (1 - .85 * self.lane)
        self.M['dirt'] = (.34 * self.film).astype(np.float32)
        self.M['black'] = (.42 * smooth(.58, .88, n2 * .6 + n1 * .4) * smooth(.35, .75,
                field(H, W, .0045 * px, g, 2)) * (1 - self.lane)).astype(np.float32)
        J = self.opt.get('joints') or {}
        gap = np.full((H, W), 9.0, np.float32)
        for a in J.get('x', []):
            gap = np.minimum(gap, np.abs(X - a))
        for a in J.get('y', []):
            gap = np.minimum(gap, np.abs(Yy - a))
        if J:
            self._over('dirt', (slice(None), slice(None)),
                .85 * np.exp(-(gap / .0042) ** 2) + .30 * np.exp(-gap / .022) * n2 * (1 - .6 * self.lane))
            self._over('green', (slice(None), slice(None)),
                .75 * np.exp(-(gap / .006) ** 2) * smooth(.45, .75,
                    field(H, W, .06 * px, g, 2)) * (1 - .7 * self.lane))

    def _photo(self, name, g):
        """Fine grain of a scan (1 = mean): three random placements and turns, blended by noise, so that no repeat can
        be found."""
        try:
            import objects as lib
            it = lib.info(name)
            a = gb.linear(gb.read(os.path.join(lib.ROOT, it['files']['color']))) @ gb.Y.astype(np.float32)
        except Exception as e:
            print('STAINS without photo grain (%s)' % e)
            return None
        a = a / np.maximum(gb.blur(a, 26), 1e-4)
        own = a.shape[0] / float(it.get('size_m') or 2.0)  # points a metre of the scan
        f = own / self.px
        out, total = np.zeros((self.H, self.W), np.float32), np.zeros((self.H, self.W), np.float32)
        for k in range(3):
            oy, ox = g.integers(0, a.shape[0]), g.integers(0, a.shape[1])
            r, c = ((np.arange(self.H) * f).astype(int) + oy) % a.shape[0], ((np.arange(self.W) * f).astype(int)
                + ox) % a.shape[1]
            b = a[r][:, c[::(1 if k % 2 else -1)]]
            w = smooth(.35, .65, field(self.H, self.W, .22 * self.px, g, 2)).astype(np.float32) + .02
            out, total = out + b * w, total + w
        return out / total

    def _base_boards(self, g):
        """Cedar pickets side by side, each its own piece of wood: growth rings in arches, knots, cracks from the top,
        grey from the sun, never two alike."""
        H, W, px = self.H, self.W, self.px
        bw = self.opt.get('board', .140)
        x, y = self._coords()
        n = int(round(self.w / bw))
        self.C, self.R, self.Z = np.zeros((H, W, 3), np.float32), np.zeros((H, W), np.float32), np.zeros((H, W),
            np.float32)
        fib, fine = field(H, W, (.16 * px, .0011 * px), g, 2), field(H, W, (.05 * px, .0007 * px), g, 1)
        blot = field(H, W, (.22 * px, .05 * px), g, 3)
        for b in range(n):
            a0, a1 = int(b * bw * px), min(int((b + 1) * bw * px), W)
            X, Yy = np.broadcast_arrays((x[a0:a1] - (b + .5) * bw)[None], y[:, None])
            c0, lean = g.normal(0, .035), g.normal(0, .012)
            warp = (noise(X, Yy, .30, int(g.integers(1e6)), 2) - .5) * .018
            u = (X - c0 - lean * Yy + warp) / bw
            v = u * u * g.uniform(9, 26) + Yy * g.uniform(1.0,
                3.4) * g.choice((-1, 1)) + (noise(X * 1.6, Yy, .34, int(g.integers(1e6)), 2) - .5) * .95 + (noise(X,
                    Yy, .035, int(g.integers(1e6)), 2) - .5) * .10
            dark = np.zeros_like(v)
            for _ in range(g.poisson(1.5)):  # knots push the rings aside
                kx, ky, kr = g.uniform(-.42, .42) * bw, g.uniform(.05, self.h_m - .05), g.uniform(.006, .017)
                d = np.sqrt((X - kx) ** 2 + ((Yy - ky) * .72) ** 2)
                v = v + 3.2 * np.exp(-(d / (kr * 2.6)) ** 2)
                dark = np.maximum(dark, (1 - smooth(kr * .7, kr * 1.05, d)) * .85)
            ring = v - np.floor(v)
            # slowly darker, then suddenly light
            late = smooth(.30, .95, ring) ** 1.6 * (1 - smooth(.965, 1, ring)) * (.55 + .9 * blot[:, a0:a1])
            s = (slice(None), slice(a0, a1))
            grey = np.clip(g.uniform(.45, .92) + .30 * (blot[s] - .5) - .30 * smooth(1.0, .0, Yy / self.h_m * 6), 0,
                1)
            brown, silver = np.array((.240, .152, .082)) * g.uniform(.8,
                1.2), np.array((.268, .262, .238)) * math.exp(.12 * g.standard_normal())
            col = brown + (silver - brown) * grey[..., None]
            tone = (1 - .36 * late) * (.72 + .56 * fib[s]) * (.88 + .24 * fine[s]) * (1 - .62 * dark) * g.uniform(.82,
                1.18)
            self.C[s] = col * tone[..., None]
            self.Z[s] = late * 1.6e-4 + (fib[s] - .5) * 2.6e-4 - dark * 1e-4
            for _ in range(g.poisson(2.2)):  # drying cracks along the grain
                q, top = g.uniform(-.45, .45) * bw, g.random() < .45
                l = g.uniform(.08, .45)
                t0 = self.h_m if top else g.uniform(.2, self.h_m)
                t = (t0 - Yy) / l
                path = q + lean * (Yy - t0) + (noise(X[:, :1] * 0, Yy[:, :1], .05, int(g.integers(1e6)),
                        2) - .5) * .006
                wd = g.uniform(.0004, .0011) * np.clip(1 - t, 0, 1) ** .6
                cr = np.where((t > 0) & (t < 1), np.exp(-(np.abs(X - path) / np.maximum(wd, 1e-5)) ** 2), 0)
                self.C[s] *= (1 - .82 * cr)[..., None]
                self.Z[s] -= cr * 1.4e-3
        self.R[:] = .82 + .10 * (blot - .5)
        self.M['dirt'] = (.10 * blot).astype(np.float32)

    # -------------------------------------------------------------- causes on a wall
    def _c_soffit(self, g, k):
        top = k.get('y', self.h_m)
        lap = self.opt.get('lap')
        for _ in range(int(self.w * 9)):
            self.streak('dirt', g, g.random() * self.w, top, g.uniform(.06, .5), g.uniform(.0016, .006),
                g.uniform(.15, .45), lap)
        n = int(self.w * 420)
        self.specks('black', g, g.random(n) * self.w, top - np.abs(g.normal(0, .07, n)),
            np.exp(g.normal(math.log(.0007), .45, n)), .7)

    def _c_sill(self, g, k):
        x0, x1, y, lap = k['x0'], k['x1'], k['y'], self.opt.get('lap')
        for e, s in ((x0, -1), (x1, 1)):  # water leaves a sill at its two ends
            l = g.uniform(.42, .85)  # the two ends are never alike
            for _ in range(g.integers(5, 10)):
                self.streak('dirt', g, e - s * g.exponential(.022) + s * .012, y, l * g.uniform(.25, 1),
                    g.uniform(.0022, .0085), g.uniform(.35, .85), lap)
            for _ in range(g.integers(1, 4)):
                self.streak('black', g, e - s * g.uniform(-.008, .035), y, l * g.uniform(.15, .55),
                    g.uniform(.0015, .0040), g.uniform(.35, .70), lap)
            w = self._win(e - .16, y - l, e + .16, y)
            if w:
                a, X, Yy = w
                t = np.clip((y - Yy) / l, 0, 1)
                self._over('dirt', a,
                    .66 * np.exp(-((X - e + s * .02) / (.022 + .070 * t)) ** 2) * (1 - t) ** 1.2 * (.4
                        + 1.1 * noise(X * 5, Yy, .10, self.seed + 31, 2)))
        for _ in range(int((x1 - x0) * 15)):
            self.streak('dirt', g, g.uniform(x0, x1), y, g.uniform(.04, .26), g.uniform(.0015, .0045),
                g.uniform(.28, .70), lap)
        for _ in range(7):  # paint goes first where the water stands
            px_ = g.choice((x0, x1)) + g.normal(0, .05)
            self._flake(g, px_, y - g.uniform(.01, .16), g.uniform(.006, .020))

    def _flake(self, g, x, y, r):
        if self.opt.get('vinyl'):
            return
        w = self._win(x - 3 * r, y - 2 * r, x + 3 * r, y + 2 * r)
        if w:
            s, X, Yy = w
            X, Yy = np.broadcast_arrays(X, Yy)
            d = np.hypot((X - x) / 1.9, Yy - y) / r + (noise(X, Yy, r * .8, int(g.integers(1e6)), 3) - .5) * 1.5
            self._over('primer', s, 1 - smooth(.92, 1.06, d))
            self._over('wood', s, 1 - smooth(.66, .80, d))

    def _c_nails(self, g, k):
        """Face nails every 40 cm near the lower edge of each board; one in ten bleeds."""
        lap = self.opt.get('lap', .1016)
        for i in range(int(self.h_m / lap)):
            xs = np.arange(g.uniform(.05, .3), self.w, .406)
            xs = xs + g.normal(0, .006, len(xs))
            y = i * lap + .026
            self.specks('dirt', g, xs, np.full(len(xs), y), np.full(len(xs), .0026), .35)
            for x in xs[g.random(len(xs)) < k.get('bleed', .10)]:
                self.specks('rust', g, np.array([x]), np.array([y]), np.array([.0030]), .9)
                self.streak('rust', g, x, y, g.uniform(.02, .11), g.uniform(.0014, .0030), g.uniform(.4, .8), lap)

    def _c_tap(self, g, k):
        x, y = k['x'], k['y']
        if self.kind == 'slab':  # drips: damp, a pale lime edge round it, green in the wet
            r = k.get('r', .17)
            w = self.pool('damp', g, x, y, r, .95, .22, .30)
            if w:
                s, d = w
                X, Yy = np.broadcast_arrays(*self._win(x - r * 1.8, y - r * 1.8, x + r * 1.8, y + r * 1.8)[1:])
                part = smooth(.42, .72, noise(X, Yy, .09, self.seed + 41, 3))
                self._over('lime', s,
                    .42 * np.exp(-((d - 1.10) / .05) ** 2) * part
                    + .20 * np.exp(-((d - 1.34) / .04) ** 2) * (1 - part))
                self._over('green', s, .35 * (1 - smooth(.2, .8, d)) * part)
            return
        lap = self.opt.get('lap')
        # somebody patched the wall round the pipe with nearly the right paint
        w = self._win(x - .11, y - .09, x + .11, y + .09)
        if w:
            s, X, Yy = w
            X, Yy = np.broadcast_arrays(X, Yy)
            e = np.minimum(.095 - np.abs(X - x),
                .075 - np.abs(Yy - y)) + (noise(X, Yy, .02, self.seed, 2) - .5) * .012
            m = smooth(0, .003, e).astype(np.float32)[..., None]
            self.C[s] += (self.C[s] * np.array((.93, .95, .99), np.float32) - self.C[s]) * m
            self.R[s] -= .08 * m[..., 0]
        for _ in range(9):
            self.streak('dirt', g, x + g.normal(0, .016), y - .02, g.uniform(.12, max(y - .02, .15)),
                g.uniform(.003, .010), g.uniform(.3, .7), lap)
        for _ in range(4):
            self.streak('green', g, x + g.normal(0, .018), y - .05, max(y - .05, .1), g.uniform(.006, .016),
                g.uniform(.3, .6), lap)
        for _ in range(3):
            self.streak('lime', g, x + g.normal(0, .010), y - .03, g.uniform(.10, .30), g.uniform(.002, .006),
                g.uniform(.3, .6), lap)
        self.streak('rust', g, x + .004, y - .025, .14, .003, .55, lap)

    def _c_soil(self, g, k):
        """What the rain throws up from the ground: 10 cm over concrete, 20 cm over soil."""
        d = k.get('reach', .10 if k.get('over') == 'slab' else .20)
        y = self._coords()[1][:, None]
        n = field(self.H, self.W, .07 * self.px, g, 3)
        a = (slice(None), slice(None))
        self._over('dirt', a, .75 * np.exp(-y / d) * (.45 + n))
        self._over('green', a,
            .55 * np.exp(-y / (d * .8)) * smooth(.45, .75, field(self.H, self.W, .18 * self.px, g, 3)))
        m = int(self.w * 900)
        self.specks('dirt', g, g.random(m) * self.w, g.exponential(d * 1.1, m),
            np.exp(g.normal(math.log(.0010), .55, m)), .75)

    def _c_lamp(self, g, k):
        x, y = k['x'], k['y']
        self.pool('dirt', g, x, y + .16, .10, .35, .8)
        n = 60
        self.specks('black', g, x + g.normal(0, .05, n), y + g.normal(.02, .07, n),
            np.exp(g.normal(math.log(.0006), .3, n)), .8)
        for _ in range(5):
            self.streak('dirt', g, x + g.normal(0, .03), y - .09, g.uniform(.05, .3), g.uniform(.002, .006),
                g.uniform(.2, .5), self.opt.get('lap'))

    def _c_scuffs(self, g, k):
        for _ in range(k.get('n', 14)):
            x, y, l, a = g.uniform(k['x0'], k['x1']), k['y'] + g.normal(0, .05), g.uniform(.02, .09), g.normal(0, .25)
            t = np.linspace(-1, 1, 24)
            self.specks('dirt', g, x + t * l / 2 * math.cos(a), y + t * l / 2 * math.sin(a) + t * t * .004,
                np.full(24, g.uniform(.0006, .0022)), g.uniform(.3, .7))

    def _c_joint(self, g, k):
        w = self._win(k['x'] - .02, 0, k['x'] + .02, self.h_m)
        s, X, Yy = w
        self._over('dirt', s, .8 * np.exp(-((X - k['x']) / .0016) ** 2) + .2 * np.exp(-np.abs(X - k['x']) / .008))

    # -------------------------------------------------------------- causes on a slab
    def _c_lane(self, g, k):
        pass  # already in the bare surface: cleaner, smoother, worn to the pebbles

    def _c_pot(self, g, k):
        """A clay pot: under it a damp, dirty foot; where it stood before, a whole ring that is left over."""
        x, y, r = k['x'], k['y'], k.get('r', .12)
        if k.get('was'):
            for q, w, v in ((r, .0042, .95), (r * .975, .012, .60), (r * 1.04, .006, .55)):
                self.ring('dirt', g, x, y, q, w, v, .88)
            self.ring('black', g, x, y, r * .99, .0030, .55, .55)
            self.ring('lime', g, x, y, r * 1.05, .0030, .55, .45)
            self.pool('clean', g, x, y, r * .90, .60, .25, .15)
            self.pool('tannin', g, x + r * .3, y - r * .2, r * .60, .45, .7, .5)
        else:
            self.pool('dirt', g, x, y, r * 1.35, .60, .40, .34)
            self.pool('damp', g, x + r * .25, y - r * .3, r * 1.25, .45, .35, .40)
            self.pool('green', g, x, y, r * 1.22, .45, .35, .40)
            self.ring('dirt', g, x, y, r * 1.03, .006, .85, .95)
            self.ring('lime', g, x, y, r * 1.24, .004, .40, .45)
            for _ in range(3):  # what runs out after watering
                a = g.random() * 6.28
                for t in np.linspace(1.0, g.uniform(1.5, 2.3), 7):
                    self.pool('tannin', g, x + r * t * math.cos(a), y + r * t * math.sin(a), r * .13, .16, .9)

    def _c_feet(self, g, k):
        """Iron feet of table and chairs: a rusty print under each, scratches where the chair was pulled back."""
        r = k.get('r', .012)
        for x, y in k['at']:
            if k.get('metal', True):
                self.ring('rust', g, x, y, r, .0024, .90, .9)
                self.pool('rust', g, x, y, r * 1.7, .45, .8)
                self.ring('rust', g, x + g.normal(0, .035), y + g.normal(0, .035), r, .0018, .45, .7)
            a = g.normal(-1.57, .5)
            for _ in range(3):
                l, o = g.uniform(.05, .22), g.normal(0, .010, 2)
                t = np.linspace(0, 1, int(l * 700))
                self.specks('clean', g, x + o[0] + t * l * math.cos(a),
                    y + o[1] + t * l * math.sin(a) + .01 * np.sin(t * 3), np.full(len(t), .0008), .5 * (1 - t))

    def _c_edge(self, g, k):
        """Lawn, wall or bed beside the slab: soil, green and dead matter gather there, and moss where it stays damp."""
        x, y = self._coords()
        d = {'x0': x[None], 'x1': self.w - x[None], 'y0': y[:, None], 'y1': self.h_m - y[:, None]}[k['side']]
        of, a = k.get('of', 'lawn'), (slice(None), slice(None))
        n, f = field(self.H, self.W, .10 * self.px, g, 3), field(self.H, self.W, .012 * self.px, g, 2)
        w = {'lawn': .045, 'wall': .035, 'bed': .09}[of]
        clean = 1 - .55 * self.lane
        self._over('dirt', a, clean * .85 * np.exp(-d / (w * (.4 + 1.3 * n))) * (.55 + .7 * f))
        self._over('green', a, clean * (.65 if of != 'wall' else .5) * np.exp(-d / (w * 1.3)) * smooth(.45, .7, n))
        self._over('black', a, clean * .35 * np.exp(-d / (w * 4)) * smooth(.45, .8, n) * smooth(.4, .7, f))

    def _c_grill(self, g, k):
        n = 46
        self.specks('grease', g, k['x'] + g.normal(0, .13, n), k['y'] + g.normal(0, .11, n),
            np.exp(g.normal(math.log(.0032), .6, n)), g.uniform(.4, .95, n))
        for _ in range(4):
            self.pool('grease', g, k['x'] + g.normal(0, .08), k['y'] + g.normal(0, .07), g.uniform(.012, .035), .5,
                .7)

    def _c_tree(self, g, k):
        """Leaves lay here all autumn: brown prints in the shape of leaves."""
        try:
            import leaves
            shapes = [c['outline'] for c in leaves.species(k.get('leaf', 'maple'))['cards']]
        except Exception:
            shapes = [np.array([(math.cos(t) * .35, .5 + math.sin(t) * .5) for t in np.linspace(0, 6.28, 20)[:-1]])]
        for _ in range(k.get('n', 8)):
            P = np.array(shapes[g.integers(len(shapes))]) * g.uniform(.07, .115)
            P = P[::max(len(P) // 90, 1)]
            a, x, y = g.random() * 6.28, g.random() * self.w, g.random() * self.h_m
            P = np.stack([P[:, 0] * math.cos(a) - P[:, 1] * math.sin(a) + x,
                    P[:, 0] * math.sin(a) + P[:, 1] * math.cos(a) + y], 1)
            w = self._win(P[:, 0].min() - .01, P[:, 1].min() - .01, P[:, 0].max() + .01, P[:, 1].max() + .01)
            if w:
                s, X, Yy = w
                X, Yy = np.broadcast_arrays(X, Yy)
                d = sdf(P, X, Yy)
                n = noise(X, Yy, .03, int(g.integers(1e6)), 3)
                self._over('tannin', s,
                    g.uniform(.25,
                        .7) * ((1 - smooth(-.004, .002, d)) * (.25 + .9 * n)
                        + .5 * np.exp(-((d + .001) / .0022) ** 2)))

    def _c_crack(self, g, k):
        a, b = np.array(k['a'], float), np.array(k['b'], float)
        l = np.hypot(*(b - a))
        n = max(int(l / .012), 8)
        t = np.linspace(0, 1, n)
        e = (b - a) / l
        off = np.cumsum(g.normal(0, .0042, n))
        off -= t * off[-1]
        P = a + t[:, None] * (b - a) + off[:, None] * np.array((-e[1], e[0]))
        q = np.linspace(0, 1, int(l * self.px * 1.5))
        X, Yy = np.interp(q, t, P[:, 0]), np.interp(q, t, P[:, 1])
        r = k.get('width', .0010) * (.4 + .9 * np.interp(q, np.linspace(0, 1, 30), g.random(30))) * (1 - .6 * q)
        self.specks('gap', g, X, Yy, r, 1.0)
        self.specks('dirt', g, X, Yy, r * 5, .35)

    # -------------------------------------------------------------- causes on boards
    def _c_rails(self, g, k):
        """Two nails in every board at every rail, each with a rusty run below."""
        for a, b in self.nails(k['y']):
            self.streak('black', g, a, b, g.uniform(.06, .34), g.uniform(.0030, .0080), g.uniform(.40, .90))
            self.streak('rust', g, a, b, g.uniform(.02, .11), g.uniform(.0015, .0030), g.uniform(.3, .75))

    def nails(self, rails):
        g = rng(self.seed, self.name, 'nails')
        return [(x + s * bw * .28 + g.normal(0, .005),
                y + g.normal(0, .008)) for x, bw in self.boards for y in rails for s in (-1, 1)]

    def _c_top(self, g, k):
        y = self._coords()[1][:, None]
        d = self.h_m - y
        n = field(self.H, self.W, .02 * self.px, g, 3)
        self._over('black', (slice(None), slice(None)), .55 * np.exp(-d / .05) * smooth(.35, .7, n))
        m = int(self.w * 260)
        self.specks('lichen', g, g.random(m) * self.w, self.h_m - g.exponential(.05, m),
            np.exp(g.normal(math.log(.0016), .5, m)), .8)

    def _c_sprinkler(self, g, k):
        y = self._coords()[1][:, None]
        e = k['y'] + (field(1, self.W, .30 * self.px, g, 2) - .5) * .25
        self._over('dirt', (slice(None), slice(None)), .35 * (1 - smooth(-.05, .02, y - e)))
        self._over('lime', (slice(None), slice(None)),
            .25 * np.exp(-((y - e) / .02) ** 2) * field(self.H, self.W, .01 * self.px, g, 2))

    # -------------------------------------------------------------- putting it together
    def key(self):
        return '%08x' % zlib.crc32(json.dumps([VERSION, self.kind, self.w, self.h_m, self.px, self.seed,
                    {k: v for k, v in sorted(self.opt.items())}, self.list], sort_keys=True, default=float).encode())

    def paint(self):
        """Paints everything into arrays: self.C (linear colour), self.R (roughness), self.Z (height in metres),
        self.M (one mask for each kind of stain)."""
        clock = gb.Clock()
        self.M, self.lane = {}, 0
        getattr(self, '_base_' + self.kind)(rng(self.seed, self.name, 'base'))
        for i, k in enumerate(self.list):
            getattr(self,
                '_c_' + k['what'])(rng(self.seed, self.name, k['what'], json.dumps(k, sort_keys=True, default=float)),
                k)
        g = rng(self.seed, self.name, 'mix')
        # no stain is even
        rag = .60 + .80 * (.5 * field(self.H, self.W, .006 * self.px, g, 2) + .5 * field(self.H, self.W,
                .035 * self.px, g, 2))
        clean = self.M.get('clean')
        lum = (self.C @ gb.Y.astype(np.float32))[..., None]
        rel = np.clip(lum / max(float(lum.mean()), 1e-6), .4, 1.8)
        for name, (col, much, gloss, up) in STAIN.items():
            m = self.M.get(name)
            if m is None or not much:
                continue
            solid = name in ('wood', 'primer')
            m = m if solid else np.clip(m * rag, 0, 1)
            if clean is not None and name in ('dirt', 'black', 'green'):
                m = m * (1 - clean)
            a = (m * much)[..., None]
            self.C += (np.array(col, np.float32) * (1 if solid else .35 + .65 * rel) - self.C) * a
            self.R += gloss * m
            self.Z += up * 1e-3 * m
        if 'lichen' in self.M:
            m = self.M['lichen'][..., None]
            self.C += (np.array((.40, .43, .33), np.float32) - self.C) * m * .75
            self.Z += m[..., 0] * 3e-4
        if 'gap' in self.M:
            m = self.M['gap']
            self.C *= (1 - .80 * m)[..., None]
            self.Z -= m * 1.6e-3
        if 'damp' in self.M:
            m = np.clip(self.M['damp'] * (.8 + .4 * rag), 0, 1)
            self.C *= (1 - .50 * m)[..., None] ** np.array((.95, 1, 1.08), np.float32)
            self.R -= .36 * m
        self.C, self.R = np.clip(self.C, .012, .85), np.clip(self.R, .12, .97)
        self.seconds = clock()
        return self

    def files(self):
        """Paints if necessary; dict color, rough, height -> file. Height: 16 bit, middle grey = 0, white = +2 mm."""
        d = os.path.join(gb.CACHE, 'stains')
        f = {k: os.path.join(d, '%s_%s_%s.png' % (self.name, self.key(), k)) for k in ('color', 'rough', 'height')}
        if not all(os.path.exists(p) for p in f.values()):
            self.paint()
            gb.png(f['color'], gb.srgb(self.C))
            gb.png(f['rough'], self.R)
            gb.png(f['height'], self.Z / 4e-3 + .5, 16)
            print('STAINS %s: %d x %d points painted from %d causes in %.1f s' % (self.name, self.W, self.H,
                    len(self.list), self.seconds), flush=True)
        return f

    def material(self, relief=1.0, spec=None):
        f, n = self.files(), gb.Nodes(self.name + '_painted')
        uv = n.new('ShaderNodeTexCoord').outputs['UV']
        h = n.image(gb.picture(f['height'], True), uv, ext='EXTEND')
        nor = n.bump(h, 4e-3 * relief, 1.0)
        return n.out(n.bsdf(n.image(gb.picture(f['color']), uv, ext='EXTEND'),
                n.image(gb.picture(f['rough'], True), uv, ext='EXTEND'), nor,
                spec if spec is not None else {'lap': .45, 'slab': .35, 'boards': .22}[self.kind]))

    # -------------------------------------------------------------- the mesh that fits
    def _object(self, name, S, uv, mats, coll):
        me = S.mesh(name, mats, smooth=False)
        gb.uv_map(me, uv)
        return gb.link(name, me, coll)

    def wall(self, holes=(), out=.0115, coll=None):
        """Lap siding: every board tilted, its lower edge `out` in front of the one below, wavy by a millimetre. holes
        = (x0, y0, x1, y1) for windows and doors."""
        lap, g = self.opt.get('lap', .1016), rng(self.seed, self.name, 'mesh')
        S, UV = gb.Soup(), []
        for i in range(int(math.ceil(self.h_m / lap))):
            y0, y1 = i * lap, min((i + 1) * lap, self.h_m)
            xs = set(np.linspace(0, self.w, int(self.w / .06) + 1).round(4).tolist())
            ys = {y0, y0 + .0022, y0 + .3 * (y1 - y0), y1}
            for a, b, c, d in holes:
                xs |= {v for v in (a, c) if 0 < v < self.w}
                ys |= {v for v in (b, d) if y0 < v < y1}
            xs, ys = np.array(sorted(xs)), np.array(sorted(ys))
            phase = g.random(3) * 6.28
            wav = .0007 * np.sin(xs * 2.1 + phase[0]) + .0005 * np.sin(xs * 5.3 + phase[1]) + g.normal(0, .0006)
            t = (ys - y0) / lap
            dep = out * (1 - t) + .0010 * np.sin(np.pi * t)  # how far in front of the sheathing
            dep[0] -= .0016  # the edge is rounded
            X, Yy = np.meshgrid(xs, ys)
            V = np.stack([X, -(dep[:, None] + wav[None]), Yy + g.normal(0, .0006)], -1)
            n, m = len(ys), len(xs)
            r, c = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij')
            mx, my = (xs[:-1] + xs[1:]) / 2, (ys[:-1] + ys[1:]) / 2
            ok = np.ones((n - 1, m - 1), bool)
            for a, b, cc, d in holes:
                ok &= ~((mx[None] > a) & (mx[None] < cc) & (my[:, None] > b) & (my[:, None] < d))
            Q = np.stack([r * m + c, r * m + c + 1, (r + 1) * m + c + 1, (r + 1) * m + c], -1)[ok]
            S.add(V, Q)
            UV.append(np.stack([X / self.w, Yy / self.h_m], -1).reshape(-1, 2))
            U = np.stack([V[0], V[0] + (0, out * .92, .0)], 0)  # its underside throws the dark line
            q = np.arange(m - 1)
            S.add(U, np.stack([m + q, m + q + 1, q + 1, q], -1)[ok[0]])
            UV.append(np.tile(np.stack([xs / self.w, np.full(m, y0 / self.h_m)], -1), (2, 1)))
        return self._object(self.name + '_wall', S, np.concatenate(UV), [self.material()], coll)

    def slab(self, thick=.10, coll=None):
        """Concrete: rounded edges, control joints 8 mm deep, slightly sunk and uneven. Upper face at z = 0."""
        J, g = self.opt.get('joints') or {}, rng(self.seed, self.name, 'mesh')
        def lines(L, cuts):
            a = set(np.linspace(0, L, int(L / .04) + 1).round(4).tolist()) | {.0025, .006, .012, L - .0025, L - .006,
                L - .012}
            a = {v for v in a if all(abs(v - c) > .011 for c in cuts)}
            for c in cuts:
                a |= {round(c + o, 5) for o in (-.010, -.0055, -.0025, 0, .0025, .0055, .010)}
            return np.array(sorted(v for v in a if 0 <= v <= L))
        xs, ys = lines(self.w, J.get('x', [])), lines(self.h_m, J.get('y', []))
        X, Yy = np.meshgrid(xs, ys)
        Z = (noise(X, Yy, 1.3, self.seed + 1) - .5) * .006 + (noise(X, Yy, .12, self.seed + 2) - .5) * .0011
        for v, cuts in ((X, J.get('x', [])), (Yy, J.get('y', []))):
            for c in cuts:
                Z -= .0085 * np.exp(-((v - c) / .0042) ** 2)
        e = np.minimum(np.minimum(X, self.w - X), np.minimum(Yy, self.h_m - Yy))
        Z -= .010 * (1 - np.sqrt(np.clip(1 - (1 - np.clip(e / .012, 0, 1)) ** 2, 0, 1)))
        n, m = X.shape
        r, c = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij')
        V = np.stack([X, Yy, Z], -1)
        S = gb.Soup().add(V,
            np.stack([r * m + c, r * m + c + 1, (r + 1) * m + c + 1, (r + 1) * m + c], -1).reshape(-1, 4))
        uv = [np.stack([X / self.w, Yy / self.h_m], -1).reshape(-1, 2)]
        rim = np.concatenate([V[0], V[1:, -1], V[-1, -2::-1], V[-2:0:-1, 0]])
        k = len(rim)
        i = np.arange(k)
        S.add(np.concatenate([rim, rim - (0, 0, thick)]), np.stack([i, i + k, (i + 1) % k + k, (i + 1) % k], -1))
        a = np.stack([rim[:, 0] / self.w, rim[:, 1] / self.h_m], -1)
        uv += [a, a]
        ob = self._object(self.name + '_slab', S, np.concatenate(uv), [self.material()], coll)
        ob.data.polygons.foreach_set('use_smooth', np.ones(len(ob.data.polygons), bool))
        return ob

    def fence(self, post=2.4, rails=None, coll=None):
        """Dog-ear pickets (5.5 x 5/8 inches, corners cut), each a little out of line; rails and posts behind them (4
        x 4 inches). self.posts = (x, y) of the posts."""
        g = rng(self.seed, self.name, 'mesh')
        mat = self.material()
        S, UV, H = gb.Soup(), [], self.h_m
        rows = np.array([0, .12, .35, .6, .9, 1.2, 1.5, H - .30, H - .12, H - .032, H])
        cols = np.array([-1, -.94, -.45, 0, .45, .94, 1])
        for b, (x, bw) in enumerate(self.boards):
            w = bw - g.uniform(.002, .009) - (g.random() < .12) * g.uniform(.003, .010)
            t, ear = g.uniform(.0145, .0175), g.uniform(.024, .034)
            lean, tw, bow, cup = g.normal(0, .0045), g.normal(0, .010), g.normal(0, .004), g.normal(.0008, .0012)
            up, back = g.normal(.0, .006) - (g.random() < .06) * g.uniform(.02, .06), g.normal(0, .0012)
            Yy, X = np.meshgrid(rows, cols * w / 2, indexing='ij')
            half = np.where(Yy > H - .0325, np.maximum(w / 2 - ear * np.clip((Yy - (H - .032)) / .032, 0, 1), .01),
                w / 2)
            X = X / (w / 2) * half
            u = X / bw
            dy = back + bow * np.sin(np.pi * Yy / H) + tw * X * (Yy / H - .4) + cup * (1 - (X / (w / 2)) ** 2)
            edge = np.abs(cols)[None] > .97
            F = np.stack([X + x + lean * Yy, -(dy + np.where(edge, -.0012, 0)) - t, Yy + up], -1)
            K = F + (0, t, 0)
            n, m = len(rows), len(cols)
            r, c = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij')
            q = np.stack([r * m + c, r * m + c + 1, (r + 1) * m + c + 1, (r + 1) * m + c], -1).reshape(-1, 4)
            o = n * m
            i, j = np.arange(n - 1), np.arange(m - 1)
            sides = [np.stack([i * m + o, i * m, (i + 1) * m, (i + 1) * m + o], -1), np.stack([i * m + m - 1, i * m + m - 1 + o, (i + 1) * m + m - 1 + o, (i + 1) * m + m - 1], -1),
                     np.stack([(n - 1) * m + j, (n - 1) * m + j + 1, (n - 1) * m + j + 1 + o, (n - 1) * m + j + o], -1), np.stack([j + o, j + 1 + o, j + 1, j], -1)]
            S.add(np.concatenate([F.reshape(-1, 3), K.reshape(-1, 3)]), np.concatenate([q, q[:, ::-1] + o] + sides))
            uf = np.stack([(x + u * bw * .97) / self.w, Yy / H], -1).reshape(-1, 2)
            xb = self.boards[(b * 7 + 3) % len(self.boards)][0]
            UV += [uf, np.stack([(xb - u * bw * .97) / self.w, Yy / H], -1).reshape(-1, 2)]
        rails = rails or next((k['y'] for k in self.list if k['what'] == 'rails'), (.25, .95, 1.62))
        def beam(x0, x1, y0, y1, z0, z1, strip):
            """A squared timber; its long side runs along the grain of one painted board."""
            v = np.array([(a, b, c) for a in (x0, x1) for b in (y0, y1) for c in (z0, z1)], float) + g.normal(0,
                .0015, (8, 3))
            f = np.array([(0, 4, 5, 1), (6, 2, 3, 7), (2, 0, 1, 3), (4, 6, 7, 5), (1, 5, 7, 3), (2, 6, 4, 0)])
            xb, bw = self.boards[strip % len(self.boards)]
            flat = (x1 - x0) > (z1 - z0)
            for q in f:
                p = v[q]
                long = (p[:, 0] - x0) / max(self.h_m, x1 - x0) if flat else (p[:, 2] - z0) / max(self.h_m, z1 - z0)
                across = (p[:, 1] - y0) / (y1 - y0) + (p[:,
                        2] - z0) / (z1 - z0) * (1 if flat else 0) + (0 if flat else (p[:, 0] - x0) / (x1 - x0))
                S.add(p, [(0, 1, 2, 3)])
                UV.append(np.stack([(xb + (across / 2 - .5) * bw * .9) / self.w, np.clip(long, .01, .99)], -1))
        for i, y in enumerate(rails):
            beam(-.02, self.w + .02, .001, .039, y - .0445, y + .0445, i * 3 + 1)
        self.posts = [(x, .040 + .0445) for x in np.arange(0, self.w + .01, post)]
        for i, (x, yy) in enumerate(self.posts):
            beam(x - .0445, x + .0445, yy - .0445, yy + .0445, -.25, H - .05 + g.normal(0, .02), i * 5 + 2)
        ob = self._object(self.name + '_fence', S, np.concatenate(UV), [mat], coll)
        # nail heads
        n = gb.Nodes(self.name + '_nail')
        head = n.out(n.bsdf((.075, .055, .045), .65, None, .4, 1.5, Metallic=0.0))
        N = gb.Soup()
        a = np.linspace(0, 6.283, 9)[:-1]
        for cx, cz in self.nails(rails):
            N.add(np.stack([cx + .0033 * np.cos(a), np.full(8, -.0186), cz + .0033 * np.sin(a)], 1), None,
                [(0, i, i + 1) for i in range(1, 7)])
        return [ob, gb.link(self.name + '_nails', N.mesh(self.name + '_nails', [head], False), coll)]
