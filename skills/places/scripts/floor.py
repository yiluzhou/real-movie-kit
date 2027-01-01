"""A wooden floor of single worn boards on which the light of a window breaks from board to board.

Every board is its own piece of mesh with its own strip of wood, tone, gloss and lean. A map of this very room says
where people walk, where the mop went, where a drop dried, where the sun bleached.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, floor
    f = floor.boards("Floor", (-2, -2), (2.2, 3.4),               # corners of the room in metres; its top lies at z = 0
                     path=[(-1.3, 3.3), (-.6, 1.2), (.9, -.4)],   # where people walk: worn there
                     spots=[(-1.3, 3.2, .35, 1.0)],               # more wear at one place (x, y, radius, how much):
                                                                  # door, before a chair
                     under=[(.4, .9, 1.3, 1.6)],                  # below furniture: dust, no wear
                     sun=[(-1.9, .2, -.4, 1.6)],                  # bleached by years of sun
                     seed=3)
    floor.litter("Crumbs", (-2, -2), (2.2, 3.4), door=(-1.3, 3.3), seed=3)        # grit, crumbs, lint (real mesh)

    kind     "strip" = American strip oak, 2 1/4 inch (57 mm), sanded in place, hardly any groove (default); "plank" =
             5 inch (127 mm), small bevels; "old" = 83 mm, wider gaps
    photos   names of plank or veneer photos of the object library: seams and butt joints in them are found and cut away
    colour   mean colour of the finished floor (0 to 255)
    wear, dirt, haze, scratches, marks       0 = none, 1 = as in a lived-in house
    gloss    roughness of the clean varnish: .14 shiny, .20 satin (default), .36 oiled
    along    "y" or "x": direction of the boards
    tilt     how crooked the boards lie: 1 looked right in our pictures; 0 = one mirror, the sign of a render

What is what: gaps, tilts, steps and hollows are shape; scratches and grain are relief; wear, haze and dirt change gloss
first and colour little.

Looked at in 4K from 0.9 m with a 35 mm lens: holds (the wood has 0.5 mm a pixel). 474 boards for 19 m2: 93,000
triangles, 163 MB of pictures; 55 s the first time on a busy computer, 2 s from then on. Of the kinds "plank" and "old"
only the plans are tested.
"""

# kit: runs=module needs=surfaces-rooms card=no test=test_rooms from=backyard-pov,polyhaven,ambientcg

import json, math, os, time
import bpy
import numpy as np
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import rooms_base as R

KINDS = {'strip': dict(pitch=.0572, gap=(.00028, .00018), bevel=.00045, length=(3.2, .24, .23, 1.55)), 'plank': dict(pitch=.127, gap=(.0004, .0002), bevel=.0011, length=(4.0, .27, .35, 1.60)),
         'old': dict(pitch=.083, gap=(.00075, .0005), bevel=.0009, length=(4.2, .205, .28, 1.60))}
# how deep one can look into a gap
DEPTH = .006
# metres per pixel of the wood
PX = .0005
WOODS = ('wood_floor', 'red_oak_veneer', 'laminate_floor_03')


# ------------------------------------------------------------------ strips of wood out of photos
def _bilinear(a, ys, xs):
    H, W = a.shape[:2]
    y, x = ys - .5, xs - .5
    i, j = np.floor(y).astype(int), np.floor(x).astype(int)
    fy, fx = (y - i)[:, None, None].astype(np.float32), (x - j)[None, :, None].astype(np.float32)
    c = np.concatenate([j % W, (j + 1) % W])[None]
    r = lambda k: a[(k % H)[:, None], c]
    n = len(xs)
    p, q = r(i), r(i + 1)
    p, q = p[:, :n] * (1 - fx) + p[:, n:] * fx, q[:, :n] * (1 - fx) + q[:, n:] * fx
    return p * (1 - fy) + q * fy


def _dark(line, soft, least):
    """Places of a profile that are darker than what surrounds them: seams between planks. Returns their (from, to)."""
    d = R.blur(line[None], (0, soft))[0] - line
    bad = d > max(least, 4.5 * np.median(np.abs(d - np.median(d))))
    i = np.flatnonzero(np.diff(np.concatenate([[0], bad, [0]])))
    return list(zip(i[::2], i[1::2]))


def strips(photos, width, px=PX):
    """Every clean strip of `width` metres that can be cut out of the photos, without seams and butt joints: [(array
    of a photo, metres per pixel, x, y, length in metres)]."""
    out = []
    for name in photos:
        a = R.photo(name)
        g = a @ np.array([.2126, .7152, .0722], np.float32)
        mpp = R.photo_size(name) / a.shape[1]
        # the grain runs down from now on
        if np.abs(np.diff(g, axis=0)).mean() > np.abs(np.diff(g, axis=1)).mean():
            a, g = a.transpose(1, 0, 2), g.T
        H, W = g.shape
        w = width / mpp
        keep = .0022 / mpp
        seams = _dark(g.mean(0), .012 / mpp, .010)
        seams = [(p, q) for p, q in seams if q - p < .012 / mpp]
        edges = [(q + keep, p2 - keep) for (_, q), (p2, _) in zip(seams, seams[1:])] if len(seams) > 1 else [(0, W)]
        for x0, x1 in edges:
            n = int((x1 - x0) // w)
            for k in range(n):
                x = x0 + (x1 - x0 - n * w) * (k + .5) / n + k * w
                ends = _dark(g[:, int(x):int(x + w)].mean(1), .010 / mpp, .016)
                ends = [(p, q) for p, q in ends if q - p < .010 / mpp and p > 2 and q < H - 2]
                # the photos are tiles: a little more than one length does not show
                if not ends:
                    out.append((name, mpp, x, 0.0, H * mpp * (1.0 if H * mpp < 1.3 else 1.18)))
                    continue
                for (_, q), (p2, _) in zip(ends, ends[1:] + [(ends[0][0] + H, 0)]):
                    y, l = q + 2 * keep, p2 - q - 4 * keep
                    if l * mpp > .26:
                        out.append((name, mpp, x, y, l * mpp))
        strips.pictures[name] = a
    return out


strips.pictures = {}


def atlas(photos, width, colour, seed, px=PX, size=4096):
    """One picture full of strips, all of one mean colour and one contrast, and one with their relief. Returns (path
    colour, path relief, [(x, y, length) in pixels], pixels across)."""
    what = dict(photos=photos, width=width, colour=colour, seed=seed, px=px, size=size)
    side = os.path.join(R.MAPS, 'floor_%s.json' % R.key('pieces', what))
    made = {}

    def draw():
        if made:
            return
        g = R.rng('atlas', seed, width)
        S = strips(photos, width, px)
        w, pad = int(round(width / px)), 3
        cols = size // (w + 2 * pad)
        by = {n: [s for s in S if s[0] == n] for n in photos}
        for v in by.values():
            g.shuffle(v)
            v.sort(key=lambda s: -min(s[4], 1.5) * (.6 + .4 * g.random()))
        order = [v[i] for i in range(max(map(len, by.values()))) for v in by.values() if i < len(v)]
        C, Z = np.zeros((size, size, 3), np.float32), np.full((size, size), .5, np.float32)
        P, y, c = [], 0, 0
        i = 0
        tone = np.array(colour, np.float32) / 255
        while c < cols and i < 6 * len(order):
            name, mpp, x, y0, l = order[i % len(order)]
            i += 1
            n = int(min(l / px, size - y - 2 * pad))
            x = x + g.uniform(-.0015, .0015) / mpp * (len(P) > len(order))
            if n * px < .30:
                y, c = 0, c + 1
                continue
            a = strips.pictures[name]
            k = px / mpp
            ys, xs = y0 + (np.arange(-pad, n + pad) + .5) * k, x + (np.arange(-pad, w + pad) + .5) * k
            t = _bilinear(a, ys, xs)
            if k > 1.3:
                t = (t + _bilinear(a, ys + k / 3, xs + k / 3) + _bilinear(a, ys - k / 3, xs - k / 3) + _bilinear(a,
                        ys + k / 3, xs - k / 3) + _bilinear(a, ys - k / 3, xs + k / 3)) / 5
            lum = t @ np.array([.2126, .7152, .0722], np.float32)
            slow = R.blur(lum, .030 / px)
            t = t * (1 - .65 * (slow - lum.mean()) / np.maximum(slow, .05))[..., None]
            m = t.mean((0, 1))
            t = t * (.12 + .88 * tone / m)
            lum = t @ np.array([.2126, .7152, .0722], np.float32)
            fine = lum - R.blur(lum, .012 / px)
            s = float(fine.std())
            t = t + fine[..., None] * (np.clip(.043 / max(s, 1e-4), .75, 2.1) - 1) * (t.mean((0, 1)) / t.mean())
            lum = t @ np.array([.2126, .7152, .0722], np.float32)
            z = .5 + 1.5 * (lum - R.blur(lum, .02 / px)) + 2.4 * (lum - R.blur(lum, 1.6))
            X = c * (w + 2 * pad)
            C[y:y + n + 2 * pad, X:X + w + 2 * pad] = t
            Z[y:y + n + 2 * pad, X:X + w + 2 * pad] = z
            P.append((X + pad, y + pad, n))
            y += n + 2 * pad
            if y > size - .3 / px:
                y, c = 0, c + 1
        made.update(c=C, z=Z)
        os.makedirs(R.MAPS, exist_ok=True)
        json.dump([list(map(int, p)) for p in P], open(side + '.part', 'w'))
        os.replace(side + '.part', side)
        strips.pictures.clear()
    if not os.path.exists(side):
        draw()

    def give(k):
        draw()
        return made[k]
    return R.store('floor_wood', what, lambda: give('c')), R.store('floor_grain', what,
        lambda: give('z')), [tuple(p) for p in json.load(open(side))], int(round(width / px))


# ------------------------------------------------------------------ where the boards lie
def layout(lo, hi, kind='strip', along='y', seed=0, longest=9.0, tilt=1.0):
    """The plan of the floor, one row per board: dict of arrays (x, y = its lower left corner, w, l, slope across and
    along, step, hollow). x is across the boards."""
    K = KINDS[kind]
    g = R.rng('floor', seed, kind)
    (a0, b0), (a1, b1) = (lo, hi) if along == 'y' else (lo[::-1], hi[::-1])
    p = K['pitch']
    k, th, l0, l1 = K['length']
    l1 = min(l1, longest)
    x = a0 - g.uniform(0, .8) * p
    rows, before, older = [], [], []
    r = 0
    while x < a1 - .004:
        y, cuts = b0, []
        first = True
        while y < b1:
            best = None
            for _ in range(60):
                l = float(np.clip(g.gamma(k, th), l0, l1)) * (g.uniform(.45, 1) if first else 1)
                e = y + max(l, .14)
                if e > b1 - .14:
                    e = b1 if b1 - y <= l1 else y + l1 * g.uniform(.6, .95)
                far = min([abs(e - c) for c in before] or [9])
                far2 = min([abs(e - c) for c in older] or [9])
                s = min(far / .15, far2 / .05)
                if e >= b1:
                    s = 9
                if best is None or s > best[0]:
                    best = (s, e)
                if s >= 1:
                    break
            e = best[1]
            rows.append((x, y, p, e - y, r))
            first = False
            if e < b1:
                cuts.append(e)
            y = e
        older, before = before, cuts
        x += p
        r += 1
    B = np.array(rows)
    n = len(B)
    gap, joint = np.clip(np.abs(g.normal(*K['gap'], r + 1)), .00008,
        .0022), np.clip(np.abs(g.normal(K['gap'][0] * .6, K['gap'][1], n)), .00005, None)
    i = B[:, 4].astype(int)
    left, right = np.maximum(B[:, 0] + gap[i] / 2, a0), np.minimum(B[:, 0] + p - gap[i + 1] / 2, a1)
    T = tilt * (.0572 / p) ** .5
    return dict(x=left, y=B[:, 1] + joint / 2, w=right - left, l=B[:, 3] - joint, row=i, across=g.normal(0, .0019 * T, n), along=g.normal(0, .0003 * tilt, n), step=g.normal(0, .00010 * tilt, n), hollow=g.normal(.00004, .00005, n) * tilt * (p / .0572),
                waves=[(float(g.uniform(1.1, 3.0)), float(g.uniform(0, 6.283)), float(g.uniform(0, 6.283)), float(g.uniform(.00010, .00022)) * tilt) for _ in range(4)], pitch=p, across_from=a0, across_to=a1, from_=b0, to=b1)


def faults(L):
    """What a floor layer would object to in a plan of layout(): a list of sentences, empty = all right."""
    bad = []
    end = L['y'] + L['l']
    inner = end < L['to'] - .01
    for r in range(int(L['row'].max()) + 1):
        a = end[(L['row'] == r) & inner]
        for d, least in ((1, .10), (2, .03)):
            b = end[(L['row'] == r + d) & inner]
            if len(a) and len(b) and np.abs(a[:, None] - b[None]).min() < least:
                bad.append('joints of rows %d and %d lie %.0f mm apart' % (r, r + d,
                        1000 * np.abs(a[:, None] - b[None]).min()))
    g = [L['x'][L['row'] == r + 1].min() - (L['x'] + L['w'])[L['row'] == r].max() for r in range(int(L['row'].max()))]
    if min(g) < .00002 or max(g) > .003:
        bad.append('gaps from %.2f to %.2f mm' % (1000 * min(g), 1000 * max(g)))
    s = 1000 * float(np.std(L['across']))
    if not .7 < s < 4:
        bad.append('boards lean by %.2f mm per metre (usual .7 to 4): %s' % (s,
                'one mirror' if s < .7 else 'a ship in a storm'))
    if L['l'].min() < .06 or L['l'].max() > 2.6:
        bad.append('boards from %.2f to %.2f m' % (L['l'].min(), L['l'].max()))
    return bad


def _wave(L, x, y):
    z, dx, dy = 0, 0, 0
    for l, a, f, h in L['waves']:
        k = 6.2832 / l
        q = k * (math.cos(a) * x + math.sin(a) * y) + f
        z = z + h * np.sin(q)
        dx = dx + h * k * math.cos(a) * np.cos(q)
        dy = dy + h * k * math.sin(a) * np.cos(q)
    return z, dx, dy


# ------------------------------------------------------------------ maps: what happened in this room, and small
# things that happen in every room
def _to_line(X, Y, P):
    d = np.full(X.shape, 9.0, np.float32)
    for (ax, ay), (bx, by) in zip(P, P[1:]):
        ux, uy = bx - ax, by - ay
        t = np.clip(((X - ax) * ux + (Y - ay) * uy) / max(ux * ux + uy * uy, 1e-9), 0, 1)
        d = np.minimum(d, np.hypot(X - ax - t * ux, Y - ay - t * uy))
    return d


def room_map(lo, hi, path, spots, under, sun, walls, seed, ppm=400):
    """Red = worn, green = dirty, blue = wiped in arcs and dried drops, fourth = bleached; row 0 = the far side (hi
    y)."""
    ppm = min(ppm, 4096 / max(hi[0] - lo[0], hi[1] - lo[1]))
    g = R.rng('room', seed)
    W, H = min(4096, int((hi[0] - lo[0]) * ppm)), min(4096, int((hi[1] - lo[1]) * ppm))
    X, Y = np.meshgrid(lo[0] + (np.arange(W) + .5) / ppm, hi[1] - (np.arange(H) + .5) / ppm)
    X, Y = X.astype(np.float32), Y.astype(np.float32)
    n1, n2 = R.noise((H, W), .16 * ppm, g, 4), R.noise((H, W), .035 * ppm, g, 4, .6)
    wear = np.zeros((H, W), np.float32)
    if path is not None and len(path) > 1:
        d = _to_line(X, Y, path) + (n1 - .5) * .16
        wear = np.exp(-(np.maximum(d - .11, 0) / .15) ** 2)
    for x, y, r, k in spots:
        wear = np.maximum(wear,
            k * np.exp(-(np.maximum(np.hypot(X - x, Y - y) + (n1 - .5) * .14 - r * .5, 0) / (r * .55)) ** 2))
    d = np.full((H, W), 9.0, np.float32)
    for s, q in (('W', X - lo[0]), ('E', hi[0] - X), ('S', Y - lo[1]), ('N', hi[1] - Y)):
        if s in walls:
            d = np.minimum(d, q)
    dirt = (.85 * np.exp(-d / .035) + .30 * np.exp(-d / .16)) * (.45 + 1.1 * n2)
    for x0, y0, x1, y1 in under:
        q = np.minimum(np.minimum(X - x0, x1 - X), np.minimum(Y - y0, y1 - Y))
        f = R.smooth(q + (n1 - .5) * .10, -.02, .10)
        dirt = np.maximum(dirt, f * (.22 + .34 * n2))
        wear = wear * (1 - f)
    wear = np.clip(wear * (.55 + .75 * n2), 0, 1)
    area = (hi[0] - lo[0]) * (hi[1] - lo[1])
    a = np.zeros((H, W), np.float32)
    # the mop: broad arcs, thin lines of its strings
    for n, l, soft, k in ((int(9 * area), (.35, 1.0), .030, 1.0), (int(48 * area), (.25, 1.1), .0022, .55)):
        x, y, v = R.arcs(g, n, (H, W), (l[0] * ppm, l[1] * ppm), bend=1.1, step=.8)
        s = R.blur(R.splat((H, W), x, y, v * g.uniform(.3, 1, (n, 1))), soft * ppm)
        a += k * R.level(s, 1, 99.7)
    haze = np.clip(a * .5 * (.4 + 1.0 * n1), 0, 1) * (1 - .5 * wear)
    m = np.zeros((H, W), np.float32)
    for _ in range(int(6 * area)):  # dried drops: a rim and a weak film
        r = float(np.exp(g.normal(math.log(.0055), .45))) * ppm
        cx, cy = g.uniform(0, W), g.uniform(0, H)
        k = int(r * 1.5 + 3)
        y0, y1, x0, x1 = max(0, int(cy - k)), min(H, int(cy + k)), max(0, int(cx - k)), min(W, int(cx + k))
        if y1 - y0 < 2 or x1 - x0 < 2:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1]
        th = np.arctan2(yy - cy, xx - cx)
        q = np.hypot(xx - cx, yy - cy) / (r * (1 + .10 * np.sin(2 * th + cx) + .06 * np.sin(5 * th + cy)))
        m[y0:y1, x0:x1] = np.maximum(m[y0:y1, x0:x1],
            float(g.uniform(.35, 1)) * (np.exp(-((q - 1) / (.9 / max(r, 1.5) + .05)) ** 2) + .30 * (q < 1)))
    bleach = np.zeros((H, W), np.float32)
    for x0, y0, x1, y1 in sun:
        q = np.minimum(np.minimum(X - x0, x1 - X), np.minimum(Y - y0, y1 - Y))
        bleach = np.maximum(bleach, R.smooth(q + (n1 - .5) * .35, -.10, .30))
    return np.stack([wear, np.clip(dirt, 0, 1), np.clip(.8 * haze + .65 * m, 0, 1), bleach], 2)


def small_map(seed, size=4096, metres=1.6):
    """A tile. Red = hairline scratches and drag marks, green = grains, lint and hairs, blue = the film that a cloth
    leaves behind."""
    g = R.rng('small', seed)
    ppm = size / metres
    S = (size, size)
    q = np.zeros(S, np.float32)
    x, y, v = R.arcs(g, 4200, S, (.006 * ppm, .16 * ppm), bend=.35, step=.7, wander=.0012)
    k = np.minimum(np.exp(g.normal(-1.5, .75, (len(x), 1))), 1)
    q += R.splat(S, x, y, v * k, True)
    for _ in range(70):  # something was dragged: many lines side by side
        n = int(g.integers(5, 16))
        a = g.uniform(0, 6.283)
        L = g.uniform(.05, .32) * ppm
        t = np.arange(int(L / .7)) * .7
        c = g.uniform(0, size, 2)
        o = np.sort(g.uniform(-.006, .006, n)) * ppm * g.uniform(.4, 1.6)
        b = g.normal(0, .25) / L
        th = a + b * t
        px, py = np.cumsum(np.cos(th)) * .7, np.cumsum(np.sin(th)) * .7
        f = np.sin(np.pi * t / L) ** .4
        q += R.splat(S, c[0] + px[None] - np.sin(th)[None] * o[:, None],
            c[1] + py[None] + np.cos(th)[None] * o[:, None], f[None] * g.uniform(.10, .55, (n, 1)) * .7, True)
    n = 15000
    x, y, r = g.uniform(0, size, n), g.uniform(0, size, n), np.exp(g.normal(math.log(.00016), .55, n)) * ppm
    dots = np.zeros(S, np.float32)
    for lo, hi, s in ((0, .5, .45), (.5, 1.0, .75), (1.0, 9, 1.3)):
        i = (r >= lo) & (r < hi)
        dots += R.blur(R.splat(S, x[i], y[i], np.minimum(6.283 * s * s, 9) * g.uniform(.4, 1, i.sum()), True), s,
            True)
    hx, hy, hv = R.arcs(g, 520, S, (.006 * ppm, .045 * ppm), bend=1.3, step=.7, wander=.05)
    dots += R.splat(S, hx, hy, hv * g.uniform(.35, 1, (len(hx), 1)), True) * .9
    # which way the cloth went: soft bows, each place wiped one way only (whole steps: the tile stays a tile)
    film = R.noise(S, .22 * ppm, g, 5, .55, True)
    i = np.arange(size)
    bend = [((R.noise(S, .40 * ppm, g, 2, .5, True) - .5) * .9 * ppm).astype(np.int32) for _ in range(2)]
    one, two = [R.noise((1, size), .016 * ppm, g, 3, .55, True)[0][(i[:, None] * a + i[None] * b + w) % size] for (a,
            b), w in zip(((1, 2), (2, -1)), bend)]
    way = R.smooth(R.noise(S, .30 * ppm, g, 2, .5, True), .44, .56)
    wipe = one * way + two * (1 - way)
    film = R.level(film * (.72 + .28 * R.level(wipe)), 3, 99)
    return np.stack([np.clip(q * 1.15, 0, 1), np.clip(dots, 0, 1), film], 2)


# ------------------------------------------------------------------ the surface
def surface(name, wood, grain, room, small, lo, hi, gloss, wear, dirt, haze, scratches, marks, along, relief=1.0):
    a, s, b = R.material(name)
    co = s.new('ShaderNodeTexCoord').outputs['Object']
    uv = s.uv('board')
    w, h = hi[0] - lo[0], hi[1] - lo[1]
    c = s.img(wood, uv, data=False, extend='EXTEND', cubic=True)
    z = s.img(grain, uv, extend='EXTEND', cubic=True)
    tone = s.attr('tone', 'Color')
    own = s.attr('gloss')
    n = s.new('ShaderNodeTexImage', extension='EXTEND')
    n.image = R.image(room)
    s.put(n.inputs[0], s.place(co, (1 / w, 1 / h, 1), 0, (-lo[0] / w, -lo[1] / h, 0)))
    we, di, ha = s.rgb(n.outputs[0])
    sun = n.outputs[1]
    we, di, ha = s.mul(we, wear), s.mul(di, dirt), s.mul(ha, haze)
    worn = s.m('MULTIPLY', we, 1.0, clamp=True)
    # used twice, turned and of another size: the eye finds no repeat
    s1, g1, f1 = s.rgb(s.img(small, s.place(co, (1 / 1.6, 1 / 1.6, 1), 0)))
    s2, g2, f2 = s.rgb(s.img(small, s.place(co, (1 / 2.17, 1 / 2.17, 1), 67, (.31, .17, 0))))
    sc = s.mul(s.m('MAXIMUM', s1, s2), scratches, s.add(.30, s.mul(worn, .9)))
    gr = s.mul(s.m('MAXIMUM', g1, s.mul(g2, .8)), marks)
    film = s.mul(f1, s.add(.5, f2))
    # colour: wood, tone of the board, bleached by the sun, worn grey-brown, dark dirt in the open grain, dirt along
    # the walls
    c = s.mix(1.0, c, tone, 'MULTIPLY')
    hs = s.new('ShaderNodeHueSaturation')
    s.put(hs.inputs['Color'], c)
    s.put(hs.inputs['Value'], s.add(1.0, s.mul(sun, .13), s.mul(worn, .05)))
    s.put(hs.inputs['Saturation'], s.sub(1.0, s.add(s.mul(sun, .16), s.mul(worn, .20))))
    c = hs.outputs[0]
    c = s.mix(s.mul(s.step(z, .52, .30), s.add(.10, s.mul(worn, .62))), c, R.rgba((70, 52, 36)))
    c = s.mix(s.m('MULTIPLY', di, .55, clamp=True), c, R.rgba((88, 76, 60)))
    c = s.mix(s.m('MULTIPLY', gr, .5, clamp=True), c, R.rgba((150, 140, 124)))
    c = s.mix(s.mul(sc, .16), c, R.rgba((196, 172, 140)))
    s.put(b.inputs['Base Color'], c)
    r = s.add(gloss, s.mul(worn, .17), s.mul(ha, .17), s.mul(sc, .22), s.mul(di, .34), s.mul(s.sub(own, .5), .11),
        s.mul(s.sub(.5, z), .12), s.mul(s.sub(film, .45), .13 * haze), s.mul(gr, .45))
    s.put(b.inputs['Roughness'], s.m('MINIMUM', s.m('MAXIMUM', r, .07), .92))
    q = (22, 5, 1) if along == 'y' else (5, 22, 1)
    lacquer = s.noise(s.place(co, q), 1, 2, .5)
    mm = s.add(s.mul(lacquer, .075 * relief), s.mul(z, .085 * relief), s.mul(sc, -.014 * relief), s.mul(gr, .05))
    s.put(b.inputs['Normal'], s.bump(mm))
    s.put(b.inputs['IOR'], 1.5)
    return a


def boards(name, lo, hi, kind='strip', photos=WOODS, colour=(166, 126, 86), along='y', path=None, spots=(), under=(),
    sun=(), walls='NESW', gloss=.20, wear=1.0, dirt=1.0, haze=1.0, scratches=1.0, marks=1.0, contrast=1.0, tilt=1.0,
    relief=1.0, seed=0):
    """The floor; returns the object. Its top is z = 0, it is 6 mm thick with a dark ground below. See the head of
    this file."""
    t0 = time.time()
    photos = tuple(photos) if not isinstance(photos, str) else (photos,)
    L = None
    K = KINDS[kind]
    wood, grain, P, wpx = atlas(photos, K['pitch'], tuple(colour), 0)
    size = 4096
    longest = sorted(p[2] for p in P)[-min(4, len(P))] * PX
    L = layout(lo, hi, kind, along, seed, longest, tilt)
    g = R.rng('boards', seed)
    n = len(L['x'])
    bev = K['bevel']
    V, N, U, T, G, F = [], [], [], [], [], []
    at = 0
    PL = np.array([p[2] for p in P]) * PX
    last = {}
    value = np.exp(g.normal(0, .115 * contrast, n)) * np.where(g.random(n) < .06, 1 - .18 * contrast, 1)
    warm = g.normal(0, 1, n) * contrast
    own = np.clip(g.normal(.5, .30, n), 0, 1)
    for i in range(n):
        w, l = L['w'][i], L['l'][i]
        if w < .002:
            continue
        b = min(bev * g.uniform(.7, 1.4), w / 5)
        d = DEPTH
        k = max(2, int(math.ceil(l / .22)) + 1)
        mid = np.linspace(b, l - b, k)
        u = np.array([0, 0, .3 * b, b, w * .22, w * .5, w * .78, w - b, w - .3 * b, w, w])
        du = np.array([d, b, .3 * b, 0, 0, 0, 0, 0, .3 * b, b, d])
        au = np.array([-90, -80, -45, 0, 0, 0, 0, 0, 45, 80, 90])
        v = np.concatenate([[0, 0, .3 * b], mid, [l - .3 * b, l, l]])
        dv = np.concatenate([[d, b, .3 * b], np.zeros(k), [.3 * b, b, d]])
        av = np.concatenate([[-90, -80, -45], np.zeros(k), [45, 80, 90]])
        uu, vv = np.meshgrid(u, v)
        x, y = L['x'][i] + uu, L['y'][i] + vv
        z, zx, zy = _wave(L, x, y)
        q = 2 * uu / w - 1
        z = z + L['step'][i] + L['across'][i] * (uu - w / 2) + L['along'][i] * (vv - l / 2) + L['hollow'][i] * (
            q * q - .33)
        zx = zx + L['across'][i] + L['hollow'][i] * 4 * q / w
        zy = zy + L['along'][i]
        drop = np.maximum(du[None], dv[:, None])
        z = z - drop
        tx, ty = np.where(du[None] >= dv[:, None], au[None], 0), np.where(dv[:, None] > du[None], av[:, None], 0)
        nx, ny = np.sin(np.radians(tx)), np.sin(np.radians(ty))
        nz = np.sqrt(np.maximum(1 - nx * nx - ny * ny, 1e-4))
        flat = drop < 1e-9
        nx, ny = np.where(flat, -zx, nx), np.where(flat, -zy, ny)
        ok = np.flatnonzero(PL >= min(l, PL.max()))
        ok = [j for j in ok if j not in last.values()] or list(ok)
        j = int(ok[g.integers(len(ok))])
        last[L['row'][i] % 3, 0 if i % 2 else 1] = j
        X, Y, m = P[j]
        o = g.uniform(0, max(m - l / PX, 0))
        a = uu / w if g.random() < .5 else 1 - uu / w
        e = vv if g.random() < .5 else l - vv
        U.append(np.stack([(X + a * wpx * min(1, w / K['pitch'])) / size, 1 - (Y + np.clip(o + e / PX, 0, m)) / size],
                2).reshape(-1, 2))
        V.append(np.stack([x, y, z], 2).reshape(-1, 3))
        N.append(np.stack([nx, ny, nz], 2).reshape(-1, 3))
        c = value[i] * np.array([1 + .024 * warm[i], 1, 1 - .055 * warm[i]])
        T.append(np.tile(c, (uu.size, 1)))
        G.append(np.full(uu.size, own[i]))
        r, k = uu.shape
        q = (np.arange(r - 1)[:, None] * k + np.arange(k - 1)[None]).ravel() + at
        F.append(np.stack([q, q + 1, q + k + 1, q + k], 1))
        at += uu.size
    V, N, U, T, G, F = (np.concatenate(q) for q in (V, N, U, T, G, F))
    if along == 'x':
        V, N, F = V[:, [1, 0, 2]], N[:, [1, 0, 2]], F[:, ::-1]
    where = dict(lo=lo, hi=hi, path=path, spots=spots, under=under, sun=sun, walls=walls, seed=seed)
    room = R.store('floor_room', where, lambda: room_map(lo, hi, path, spots, under, sun, walls, seed))
    small = R.store('floor_small', dict(seed=0, bows=1), lambda: small_map(0))
    m = surface(name, wood, grain, room, small, lo, hi, gloss, wear, dirt, haze, scratches, marks, along, relief)
    o = R.mesh(name, V, [F], m, N)
    R.uv_map(o, 'board', U)
    me = o.data
    a = me.attributes.new('tone', 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set('color', np.concatenate([T, np.ones((len(T), 1))], 1).astype(np.float32).ravel())
    a = me.attributes.new('gloss', 'FLOAT', 'POINT')
    a.data.foreach_set('value', G.astype(np.float32))
    dark, _, bd = R.material(name + '_below')
    bd.inputs['Base Color'].default_value, bd.inputs['Roughness'].default_value = R.rgba((38, 31, 25)), .9
    (x0, y0), (x1, y1) = lo, hi
    below = R.mesh(name + '_below',
        [(x0, y0, -DEPTH + .0008), (x1, y0, -DEPTH + .0008), (x1, y1, -DEPTH + .0008), (x0, y1, -DEPTH + .0008)],
        [[(0, 1, 2, 3)]], dark)
    below.parent = o
    o['boards'] = int(n)
    boards.plan = L
    R.cost(name, [o, below], t0, '%d boards, longest %.2f m' % (n, L['l'].max()))
    return o


def litter(name, lo, hi, door=None, walls='NESW', amount=1.0, seed=0):
    """What the broom missed: grit and crumbs of 0.4 to 2.4 mm (half of them along the walls, a third at the door) and
    threads of lint. Returns [crumbs, lint]."""
    t0 = time.time()
    g = R.rng('litter', seed)
    area = (hi[0] - lo[0]) * (hi[1] - lo[1])
    n = int(55 * area * amount)
    f = (1 + 5 ** .5) / 2
    I = np.array([(-1, f, 0), (1, f, 0), (-1, -f, 0), (1, -f, 0), (0, -1, f), (0, 1, f), (0, -1, -f), (0, 1, -f),
            (f, 0, -1), (f, 0, 1), (-f, 0, -1), (-f, 0, 1)]) / math.hypot(1, f)
    Q = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
            (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11),
            (6, 2, 10), (8, 6, 7), (9, 8, 1)])

    def spread(k, wall=.5, at_door=.3):
        x, y = g.uniform(lo[0], hi[0], k), g.uniform(lo[1], hi[1], k)
        how = g.random(k)
        d = np.minimum(g.exponential(.045, k) + .003, .5)
        s = g.choice(list(walls), k) if walls else np.array(['-'] * k)
        for w, q in (('W', 0), ('E', 0), ('S', 1), ('N', 1)):
            i = (how < wall) & (s == w)
            if q == 0:
                x[i] = lo[0] + d[i] if w == 'W' else hi[0] - d[i]
            else:
                y[i] = lo[1] + d[i] if w == 'S' else hi[1] - d[i]
        if door is not None:
            i = (how >= wall) & (how < wall + at_door)
            r, a = np.abs(g.normal(0, .45, i.sum())), g.uniform(0, 6.283, i.sum())
            x[i], y[i] = door[0] + r * np.cos(a), door[1] + r * np.sin(a)
        return np.clip(x, lo[0] + .002, hi[0] - .002), np.clip(y, lo[1] + .002, hi[1] - .002)
    x, y = spread(n)
    r = np.clip(np.exp(g.normal(math.log(.00042), .45, n)), .0002, .0012)
    P = I[None] * g.uniform(.65, 1.25, (n, 12, 1))
    P = P * np.stack([g.uniform(.7, 1.4, n), g.uniform(.7, 1.1, n), g.uniform(.5, .9, n)], 1)[:, None]
    a = g.uniform(0, 6.283, n)[:, None]
    P = np.stack([P[..., 0] * np.cos(a) - P[..., 1] * np.sin(a), P[..., 0] * np.sin(a) + P[..., 1] * np.cos(a),
            P[..., 2]], 2) * r[:, None, None]
    P[..., 2] -= P[..., 2].min(1, keepdims=True)
    P += np.stack([x, y, np.full(n, -.00005)], 1)[:, None]
    m, s, b = R.material(name)
    h = s.attr('shade')
    s.put(b.inputs['Base Color'], s.mix(h, R.rgba((70, 58, 46)), R.rgba((196, 176, 146))))
    b.inputs['Roughness'].default_value = .85
    o = R.mesh(name, P.reshape(-1, 3), [(Q[None] + 12 * np.arange(n)[:, None, None]).reshape(-1, 3)], m, smooth=False)
    q = o.data.attributes.new('shade', 'FLOAT', 'POINT')
    q.data.foreach_set('value', np.repeat(g.random(n) ** 1.5, 12).astype(np.float32))
    k = int(3.2 * area * amount) + 3
    x, y = spread(k, .55, .1)
    c = bpy.data.hair_curves.new(name + '_lint')
    c.add_curves([14] * k)
    L = np.exp(g.normal(math.log(.018), .5, k))
    th = g.uniform(0, 6.283, k)[:, None] + np.cumsum(g.normal(0, .42, (k, 14)), 1)
    px, py = x[:, None] + np.cumsum(np.cos(th), 1) * L[:, None] / 14, y[:, None] + np.cumsum(np.sin(th), 1) * L[:,
        None] / 14
    pz = .0002 + .0012 * np.abs(np.sin(np.linspace(0, 6, 14)[None] * g.uniform(.4, 1.3, k)[:, None]))
    c.points.foreach_set('position', np.stack([px, py, pz], 2).astype(np.float32).ravel())
    q = c.attributes.new('radius', 'FLOAT', 'POINT')
    q.data.foreach_set('value', np.repeat(g.uniform(.00006, .00016, k), 14).astype(np.float32))
    m2, _, b2 = R.material(name + '_lint')
    b2.inputs['Base Color'].default_value, b2.inputs['Roughness'].default_value = R.rgba((168, 162, 156)), .9
    c.materials.append(m2)
    u = bpy.data.objects.new(name + '_lint', c)
    bpy.context.scene.collection.objects.link(u)
    R.cost(name, [o, u], t0, '%d crumbs, %d threads' % (n, k))
    return [o, u]
