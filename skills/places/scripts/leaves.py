"""Leaves cut out of scanned sheets as solid meshes, a branch that carries them, far crowns, fallen leaves on the ground.

No see-through cards: no black fringes, no flat paper. Near leaves hold at arm's length, from about 0.25 m (4K sheet,
maple), mid from 1.5 m, far from 5 m.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, leaves
    B = leaves.branch("maple", start=(1.2, 0, 1.9), towards=(-1, .1, -.1), length=.9, sun=direction_to_the_sun,
                      camera=cam, sun_gap=.085, seed=4)       # no leaf cuts through another; sun_gap keeps one ray free
    print(B.report)                                           # B.objects: twigs, leaves; B.twist: for breeze.branch()
    leaves.crown("beech", (3, 9, 0), height=6, radius=2.2)    # a neighbour's tree, from 6 m away
    leaves.litter(L, "fallen", per_m2=3, seed=2)              # fallen leaves on a lawn.py lawn
    leaves.lay("fallen", places, z=.03)                       # on a slab; not nearer than 3 m: they stand on their tips
    ob = leaves.one("maple", at=(0, 0, 1.5), seed=7)          # a single leaf

Species: maple, beech (stands for any oval leaf), fallen (dry maple). Another one: fetch its sheet (library get
"acg:LeafSet... res=4k") and write one line in SPECIES: where the scan comes from (ambientCG, CC0) and the colours aimed
at, as true shares of light: thrown back by the upper face, by the lower face, let through.

The scan gives only the pattern (it is divided by its own mean). A second picture, made from the scan, is used for the
light that comes through: there the veins are DARKER than the blade. Veins are creases of the mesh, the blade bulges
between them. Faults: holes with a brown rim, bites, tar spots, yellow neighbours. The shine has a ceiling (10 % above,
2 % below); the usual shader turns leaves against a low sun into scraps of white paper.

The first use of a species prepares its pictures once (10 to 40 s) in moviekit.made("garden"). A branch of 74 leaves:
25,000 triangles, 10 s; a far tree 15,000 triangles, 12,000 copies, 2 s. Leaves flat against the sun are still a little
grey; no bark close up.
"""

# kit: runs=module needs=surfaces-garden card=no test=test_garden from=backyard-pov,ambientcg

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import garden_base as gb
import numpy as np
from garden_base import rng, smooth

try:
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import delaunay_2d_cdt
except ImportError:
    pass

# sheet, blade length m, upper face, lower face, light through, gloss upper and lower, stalk (share of the blade), in
# pairs or one by one
SPECIES = {
    'maple': dict(sheet='LeafSet010', length=.105, up=(.044, .084, .023), low=(.150, .218, .104), thr=(.084, .152, .0085), rough=(.52, .78), stalk=(.45, .75, 1.05), pairs=True, fold=.22),
    'beech': dict(sheet='LeafSet024', length=.080, up=(.036, .078, .022), low=(.125, .185, .085), thr=(.080, .160, .0100), rough=(.50, .76), stalk=(.10, .14, .18), pairs=False, fold=.30),
    'fallen': dict(sheet='LeafSet027', length=.090, up=(.200, .112, .044), low=(.255, .170, .092), thr=(.060, .026, .0045), rough=(.55, .66), stalk=(.35, .6, .8), pairs=True, fold=.35, dead=True)}
# outline tolerance, spacing of inner points, spacing along veins (share of the blade)
LEVEL = {'near': (.0016, .036, .021), 'mid': (.010, .14, .10), 'far': (.030, .5, .30)}
_ready = {}


# ------------------------------------------------------------------ from the scan to outlines
def _files(sheet):
    import objects as lib
    name = 'acg_' + sheet.lower()
    try:
        it = lib.info(name)
    except KeyError:
        raise RuntimeError('this leaf sheet is not here. After the yes of your user:\n'
            '  python kit.py get surfaces-garden --yes              all that lawn, leaves and stains use\n'
            '  python kit.py run library get "acg:%s res=4k"' % sheet)
    return {k: os.path.join(lib.ROOT, v) for k, v in it['files'].items() if k in ('color',
            'opacity')}, lib.cards(name)


def _box(m, r):
    """Mean over a square of 2 r + 1 pixels."""
    a = np.pad(m.astype(np.float64), r + 1)
    c = a.cumsum(0).cumsum(1)
    n = 2 * r + 1
    return ((c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / (n * n))[:m.shape[0],
        :m.shape[1]].astype(np.float32)


def _region(m, y, x):
    """The part of a mask that hangs together with the pixel (y, x), grown in big steps."""
    k = np.zeros_like(m)
    k[max(y - 2, 0):y + 3, max(x - 2, 0):x + 3] = m[max(y - 2, 0):y + 3, max(x - 2, 0):x + 3]
    n = k.sum()
    while True:
        for _ in range(8):
            k[1:] |= k[:-1]
            k[:-1] |= k[1:]
            k[:, 1:] |= k[:, :-1]
            k[:, :-1] |= k[:, 1:]
            k &= m
        if k.sum() == n:
            return k
        n = k.sum()


def _trace(m):
    """Longest outline of a mask as pixel corners (x, y)."""
    p = np.pad(m, 1)
    nxt = {}
    for (dy, dx), (a, b) in {(-1, 0): ((0, 0), (0, 1)), (0, 1): ((0, 1), (1, 1)), (1, 0): ((1, 1), (1, 0)),
        (0, -1): ((1, 0), (0, 0))}.items():
        ys, xs = np.nonzero(p & ~np.roll(p, (-dy, -dx), (0, 1)))
        for y, x in zip(ys.tolist(), xs.tolist()):
            nxt.setdefault((x + a[1], y + a[0]), []).append((x + b[1], y + b[0]))
    best = []
    while nxt:
        s = c = next(iter(nxt))
        loop = []
        while c in nxt:
            loop.append(c)
            v = nxt[c]
            d = v.pop()
            if not v:
                del nxt[c]
            c = d
            if c == s:
                break
        best = max(best, loop, key=len)
    return np.array(best, float) - 1


def _simplify(P, tol):
    """Douglas and Peucker for a closed line."""
    n = len(P)
    far = int(np.argmax(((P - P[0]) ** 2).sum(1)))
    keep, todo = {0, far}, [(0, far), (far, n)]
    Q = np.concatenate([P, P[:1]])
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        e, w = Q[b] - Q[a], Q[a + 1:b] - Q[a]
        l = np.hypot(*e)
        d = np.abs(e[0] * w[:, 1] - e[1] * w[:, 0]) / l if l > 1e-9 else np.hypot(w[:, 0], w[:, 1])
        i = int(np.argmax(d))
        if d[i] > tol:
            keep.add(a + 1 + i)
            todo += [(a, a + 1 + i), (a + 1 + i, b)]
    return P[sorted(keep)]


def _veins(L, m, s):
    """Pixels on the crest of the bright veins, strongest first: (y, x, strength). s = half width of a main vein in
    pixels."""
    w = gb.blur(m.astype(np.float32), s) + 1e-3
    a = gb.blur(L * m, s) / w
    big = gb.blur(L * m, s * 5) / (gb.blur(m.astype(np.float32), s * 5) + 1e-3)
    a = a - big
    gy, gx = np.gradient(a)
    yy, _ = np.gradient(gy)
    xy, xx = np.gradient(gx)
    t = .5 * (xx + yy)
    r = np.sqrt(.25 * (xx - yy) ** 2 + xy ** 2)
    k = -(t - r)  # strongest downward bend
    vx, vy = xy, (t - r) - xx
    n = np.hypot(vx, vy) + 1e-12
    vx, vy = vx / n, vy / n
    off = (gx * vx + gy * vy) / np.maximum(k, 1e-9)
    inner = _box(m, int(s * 2.2)) > .995
    ok = inner & (k > 0) & (np.abs(off) < .75)
    lim = np.percentile(k[inner], 96)
    y, x = np.nonzero(ok & (k > lim * .55))
    o = np.argsort(-k[y, x])
    return y[o], x[o], k[y, x][o]


def species(name):
    """Prepares a species once: dict with `cards` (outline, vein points, base, map to the picture; blade length = 1,
    along +y) and two pictures."""
    if name in _ready:
        return _ready[name]
    sp = dict(SPECIES[name], name=name)
    d = os.path.join(gb.CACHE, 'leaves', sp['sheet'].lower())
    npz, tint, thr = os.path.join(d, 'cards.npz'), os.path.join(d, 'tint.png'), os.path.join(d, 'through.png')
    if not all(os.path.exists(p) for p in (npz, tint, thr)):
        clock = gb.Clock()
        files, cards = _files(sp['sheet'])
        col, opa = gb.linear(gb.read(files['color'])), gb.read(files['opacity'], 1)
        H, W = opa.shape
        lum = col @ gb.Y.astype(np.float32)
        full, T, out, k = np.zeros((H, W, 3), np.float32), np.ones((H, W), np.float32), {}, 0
        for c in cards:
            u0, v0, u1, v1 = c['uv']
            pad = int(.006 * W)
            x0, x1, y0, y1 = max(int(u0 * W) - pad, 0), min(int(u1 * W) + pad, W), max(int((1 - v1) * H) - pad,
                0), min(int((1 - v0) * H) + pad, H)
            f = max(1, int(round((y1 - y0) / 820)))  # working size: about 820 pixels
            h, w = (y1 - y0) // f, (x1 - x0) // f
            small = lambda a: a[y0:y0 + h * f, x0:x0 + w * f].reshape(h, f, w, f).mean((1, 3))
            m, l = small(opa) > .5, np.log(small(lum) + .004)
            cy, cx = [int(v.mean()) for v in np.nonzero(m)]
            m = _region(m, cy, cx) if m[cy, cx] else m
            # the stalk is what hangs at the foot of the large part into which a square of this size fits
            r = max(int(.017 * h), 3)
            fat = _box(_box(m, r) > .999, r) > 1e-4
            F = np.argwhere(fat)
            by, bx = [int(v) for v in F[np.argmin(((F - (cy, cx)) ** 2).sum(1))]]
            thin = m & ~_region(fat, by, bx)
            ys, xs = np.nonzero(m)
            foot = np.argmax(ys)
            stalk = _region(thin, ys[foot], xs[foot]) if thin[ys[foot], xs[foot]] else np.zeros_like(m)
            blade = _region(m & ~stalk, by, bx)
            near = _box(blade, 2) > 0
            yy, xx = np.nonzero(stalk & near)
            base = np.array((xx.mean(), yy.mean())) if len(xx) else np.array(((c['pivot'][0] * W - x0) / f,
                    (H - c['pivot'][1] * H - y0) / f))
            P = _trace(blade)
            for _ in range(2):
                P = (np.roll(P, 1, 0) + P * 2 + np.roll(P, -1, 0)) / 4
            up = np.argmax(-(P[:, 1]) - .25 * np.abs(P[:, 0] - base[0]))  # the tip
            axis = P[up] - base
            size = float(np.hypot(*axis))
            ay = axis / size
            ax = np.array((-ay[1], ay[0]))  # to the right, picture rows run down
            to = lambda q: np.stack([(q - base) @ ax, (q - base) @ ay], -1) / size
            vy, vx, vk = _veins(l, blade, max(size * .0060, 2))
            vein = to(np.stack([vx + .5, vy + .5], 1).astype(float))
            line = np.stack([np.zeros(40), np.linspace(.0, .93, 40)], 1)  # the midrib is always there
            out['outline%d' % k], out['vein%d' % k], out['vk%d' % k] = to(P), np.concatenate([line,
                    vein])[:4000], np.concatenate([np.full(40, 9.0), vk / max(vk.max(), 1e-9)])[:4000]
            # leaf (x, y) -> picture (u, v)
            sx = np.array((f / W, -f / H))
            org = np.array(((x0 + base[0] * f) / W, 1 - (y0 + base[1] * f) / H))
            out['map%d' % k] = np.stack([org, ax * sx * size, ay * sx * size])
            # pictures: the pattern divided by its mean, leaking outwards past the cut
            M = np.repeat(np.repeat(blade, f, 0), f, 1)
            cut = (slice(y0, y0 + h * f), slice(x0, x0 + w * f))
            C = col[cut]
            mean = C[M].mean(0)
            core = _box(M, 3) > .995
            pat = C / mean
            q, wgt = pat * core[..., None], core.astype(np.float32)
            fill, total = np.zeros_like(pat), np.zeros_like(wgt)
            for s in (4, 14, 50):
                b, a = np.stack([gb.blur(q[..., i], s) for i in range(3)], -1), gb.blur(wgt, s)
                g = (total < .02) & (a > .003)
                fill[g], total[g] = b[g] / a[g][:, None], 1
            full[cut] = np.where(core[..., None], pat, np.where(total[..., None] > 0, fill, 1))
            ll = np.log(np.maximum(np.where(core, C @ gb.Y.astype(np.float32), 0), 0) + .004)
            ll = np.where(core, ll, ll[core].mean())
            e = f / 2.0
            v1_, v2_, v3_ = gb.blur(ll, max(1, e * .8)), gb.blur(ll, 9 * e), gb.blur(ll, 34 * e)
            v = (ll - v2_) * .55 + (v1_ - v3_) * .75
            t = np.exp(-np.clip(v, -.5, .8) * 1.9)
            T[cut] = np.where(core, t / t[core].mean(), 1)
            k += 1
        os.makedirs(d, exist_ok=True)
        gb.png(tint, gb.srgb(full / 2.5))
        gb.png(thr, T / 2.0)
        np.savez_compressed(npz, n=k, **out)
        print('LEAVES prepared %s: %d leaves, %.0f s' % (name, k, clock()), flush=True)
    z = np.load(npz)
    sp['cards'] = [dict(outline=z['outline%d' % i], vein=z['vein%d' % i], vk=z['vk%d' % i],
            map=z['map%d' % i]) for i in range(int(z['n']))]
    sp['tint'], sp['through'] = tint, thr
    _ready[name] = sp
    return sp


# ------------------------------------------------------------------ one leaf
def _inside(P, q):
    return gb.sdf(P, q[:, 0], q[:, 1]) < 0


def _spread(q, d, first=None):
    """Keeps points that are at least d apart, the first ones win."""
    cell, keep = {}, []
    for i, (x, y) in enumerate((first if first is not None else [])):
        cell.setdefault((int(x // d), int(y // d)), []).append((x, y))
    for i, (x, y) in enumerate(q):
        a, b = int(x // d), int(y // d)
        if all((x - u) ** 2 + (y - v) ** 2 >= d * d for i_ in (-1, 0, 1) for j_ in (-1, 0,
                1) for u, v in cell.get((a + i_, b + j_), ())):
            cell.setdefault((a, b), []).append((x, y))
            keep.append(i)
    return keep


def shape(sp, card, level, seed, faults=1.0, stalk=None):
    """One leaf as numbers (blade length 1, foot of its stalk at 0, stalk and blade along +y, upper face +z): dict v,
    tris, uv, rim, wood, blade (which triangles)."""
    g = rng(seed, sp['name'], card, 'shape')  # the same leaf in every level
    c = sp['cards'][card % len(sp['cards'])]
    tol, gap, vgap = LEVEL[level]
    P = c['outline'].copy()
    dead = sp.get('dead', False)
    # bites out of the edge
    for _ in range(g.choice(3, p=(1 - .55 * faults, .38 * faults, .17 * faults))):
        i, r, n = g.integers(len(P)), g.uniform(.025, .075), len(P)
        q = P[i]
        if q[1] < .12 or q[1] > .92:
            continue
        P = np.roll(P, n // 2 - i, 0)
        into = np.hypot(*(P - q).T) < r
        a = b = n // 2
        while a > 0 and into[a - 1]:
            a -= 1
        while b < n - 1 and into[b + 1]:
            b += 1
        A, B = P[a] - q, P[b] - q
        t0, t1 = math.atan2(A[1], A[0]), math.atan2(B[1], B[0])
        best = None
        for t in (t1, t1 + 2 * math.pi, t1 - 2 * math.pi):
            if abs(t - t0) < 2 * math.pi:
                mid = q + r * .8 * np.array((math.cos((t0 + t) / 2), math.sin((t0 + t) / 2)))
                if _inside(P, mid[None])[0]:
                    best = t
        if best is not None:
            t = np.linspace(t0, best, 14)[1:-1]
            arc = q + (r * (1 + .10 * np.sin(t * 7 + g.random() * 6)))[:, None] * np.stack([np.cos(t), np.sin(t)], 1)
            P = np.concatenate([P[:a + 1], arc, P[b:]])
    P = _simplify(P, tol)
    holes = []
    for _ in range(g.choice(4, p=(1 - .65 * faults, .35 * faults, .20 * faults, .10 * faults))):
        q, r = np.array((g.normal(0, .22), g.uniform(.15, .75))), g.uniform(.007, .030)
        m = int(g.integers(7, 12))
        t = np.arange(m) / m * 2 * np.pi
        h = q + (r * (1 + .28 * g.standard_normal(m)))[:, None] * np.stack([np.cos(t), .8 * np.sin(t)], 1)
        if abs(q[0]) > 1.6 * r + .02 and gb.sdf(P, h[:, 0],
            h[:, 1]).max() < -.02 and level != 'far' and all(np.hypot(*(q - a[0])) > r + a[1] + .03 for a in holes):
            holes.append((q, r * 1.4, h))
    # inner points: first along the veins, then between them
    order = np.argsort(-c['vk'], kind='stable')
    V = c['vein'][order]
    V = V[_inside(P, V)]
    V = V[gb.sdf(P, V[:, 0], V[:, 1]) < -.4 * vgap]
    if level != 'near':
        V = V[np.abs(V[:, 0]) < .012] if level == 'far' else V[:1500]
    V = V[_spread(V, vgap)]
    x0, y0, x1, y1 = *P.min(0), *P.max(0)
    F = np.stack([g.uniform(x0, x1, 2600), g.uniform(y0, y1, 2600)], 1)
    F = F[_inside(P, F)]
    F = F[gb.sdf(P, F[:, 0], F[:, 1]) < -.45 * gap]
    F = F[_spread(F, gap, V)]
    I = np.concatenate([V, F])
    for q, r, h in holes:
        I = I[np.hypot(*(I - q).T) > r + .006]
    pts, edges = [Vector(p) for p in P], [(i, (i + 1) % len(P)) for i in range(len(P))]
    for _, _, h in holes:
        s = len(pts)
        pts += [Vector(p) for p in h]
        edges += [(s + i, s + (i + 1) % len(h)) for i in range(len(h))]
    pts += [Vector(p) for p in I]
    vs, _, fs, _, _, _ = delaunay_2d_cdt(pts, edges, [], 1, 1e-6)
    q2, T = np.array([tuple(v) for v in vs]), np.array([tuple(f) for f in fs if len(f) == 3])
    mid = q2[T].mean(1)
    for _, _, h in holes:
        T = T[~_inside(h, mid)]
        mid = q2[T].mean(1)
    a, b, cc = q2[T[:, 0]], q2[T[:, 1]], q2[T[:, 2]]
    area = (b[:, 0] - a[:, 0]) * (cc[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (cc[:, 0] - a[:, 0])
    T = np.where((area < 0)[:, None], T[:, ::-1], T)
    # relief
    x, y = q2[:, 0], q2[:, 1]
    # a living leaf bends in one or two soft curves; only a dry one crumples
    amp, wave = (1.7, 3.0) if dead else (1.0, 1.0)
    strong = c['vein'][c['vk'] > .30]
    d = np.sqrt(((q2[:, None] - strong[None, ::max(len(strong) // 700, 1)]) ** 2).sum(-1)).min(1)
    z = g.uniform(.010,
        .019) * amp * wave ** .5 * (1 - np.exp(-(d / .055) ** 1.4)) * (.6 + .5 * gb.noise(x, y, .22, seed))
    fold = sp['fold'] * g.uniform(.25, 1.5) * amp
    z = z + np.abs(x) * math.tan(min(fold, .9)) * smooth(0, .12, np.abs(x)) * (1 - .3 * y)
    rr = np.hypot(x, y - .45) / .6
    z = z - g.uniform(.01, .055) * amp * rr ** 2.0
    a1, a2 = g.random() * 6.28, g.random() * 6.28
    z = z + wave * (g.uniform(.003, .010) * np.sin(x * 3.6 + y * 2.2 + a1) + g.uniform(.001,
            .0035) * np.sin(y * 8 - x * 4 + a2))
    tw = g.normal(0, .16) * amp * y
    x, z = x * np.cos(tw) - z * np.sin(tw), x * np.sin(tw) + z * np.cos(tw)
    if g.random() < .5:  # half of them mirrored
        x, T = -x, T[:, ::-1]
    # stalk: a thin tube that carries the blade; then the blade bends down along its length
    st = sp['stalk'][int(g.integers(len(sp['stalk'])))] * g.uniform(.9, 1.1) if stalk is None else stalk
    a0, a1 = g.uniform(.10, .38), -g.uniform(.15, .75) * (1.3 if dead else 1)  # rises, then droops
    n = 9 if level == 'near' else 5
    s = np.linspace(0, 1, n)
    ang = a0 * (1 - 1.7 * s ** 1.5)
    cy, cz = np.concatenate([[0], np.cumsum(np.cos(ang[1:]))]) * st / (n - 1), np.concatenate([[0],
            np.cumsum(np.sin(ang[1:]))]) * st / (n - 1)
    end = ang[-1] - g.uniform(.05, .55)  # the blade hangs from the stalk at an angle
    an = end + a1 * np.clip(y, 0, 1.2) / 2
    yb, zb = y * np.cos(an) - z * np.sin(an) + cy[-1], y * np.sin(an) + z * np.cos(an) + cz[-1]
    v = np.stack([x, yb, zb], 1)
    uv = c['map'][0] + q2[:, :1] * c['map'][1] + q2[:, 1:] * c['map'][2]
    rim = np.zeros(len(v))
    for q, r, h in holes:
        rim = np.maximum(rim, 1 - smooth(r * .75, r * 1.5 + .012, np.hypot(*(q2 - q).T)))
    k = {'near': 6, 'mid': 4, 'far': 3}[level]
    t = np.arange(k) / k * 2 * np.pi
    rad = .0085 * (1.55 - .75 * np.minimum(s * 4, 1) + .45 * smooth(.85, 1, s)) * (.8 if st < .3 else 1)
    N = np.stack([-np.sin(ang), np.cos(ang)], 1)
    ring = np.stack([np.cos(t)[None] * rad[:, None], cy[:, None] + np.sin(t)[None] * rad[:, None] * N[:, :1],
            cz[:, None] + np.sin(t)[None] * rad[:, None] * N[:, 1:]], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(k), indexing='ij')
    A, B_, C_, D_ = i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j
    tube = np.concatenate([np.stack([A, D_, C_], -1).reshape(-1, 3),
            np.stack([A, C_, B_], -1).reshape(-1, 3)]) + len(v)
    out = np.concatenate([v, ring])
    base_uv = c['map'][0] + .04 * c['map'][2]
    return dict(v=out, tris=np.concatenate([T, tube]), blade=len(T), uv=np.concatenate([uv, np.tile(base_uv, (len(ring), 1))]), rim=np.concatenate([rim, np.zeros(len(ring))]),
                wood=np.concatenate([np.zeros(len(v)), np.ones(len(ring))]), hold=np.concatenate([np.full(len(v), 1.0), np.repeat(s, k)]), stalk=st, mid=v.mean(0), points=len(P))


def material(name):
    sp = species(name)
    key = 'LEAF_' + name
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    n = gb.Nodes(key)
    uv = n.new('ShaderNodeTexCoord').outputs['UV']
    pat = n.vec('SCALE', n.image(gb.picture(sp['tint']), uv), scale=2.5)
    # more contrast than the scan: against the light veins are really dark
    th = n.math('MULTIPLY',
        n.math('POWER', n.math('MULTIPLY', n.math('MINIMUM', n.image(gb.picture(sp['through'], True), uv), .66), 2.0),
            1.5), .98)
    tone, age = n.attr('tone', 'INSTANCER'), n.attr('age', 'INSTANCER')
    rim, wood = n.attr('rim'), n.attr('wood')
    back = n.new('ShaderNodeNewGeometry').outputs['Backfacing']
    grey = n.new('ShaderNodeRGBToBW')
    n.put(grey.inputs[0], pat)
    soft = n.mix(.55 if not sp.get('dead') else .8, pat, grey.outputs[0])  # less of the photo's own colour swings
    up, low = n.vec('MULTIPLY', soft, sp['up']), n.vec('MULTIPLY', n.mix(.45, grey.outputs[0], (1, 1, 1)), sp['low'])
    thr = n.vec('MULTIPLY', n.vec('SCALE', sp['thr'], scale=th), n.mix(.35, (1, 1, 1), soft))
    # yellowing begins between the veins
    y = n.ramp(n.math('ADD', age, n.math('MULTIPLY', n.math('SUBTRACT', th, 1.0), .35)), .18, .75)
    gold = (.27, .20, .030) if not sp.get('dead') else (.30, .17, .035)
    up, low = n.mix(y, up, n.vec('SCALE', gold, scale=grey.outputs[0])), n.mix(y, low,
        n.vec('SCALE', tuple(v * 1.05 for v in gold), scale=grey.outputs[0]))
    thr = n.mix(y, thr, n.vec('SCALE', (.30, .21, .012) if not sp.get('dead') else (.14, .055, .005), scale=th))
    # tar spots: some cells of a net, different on every leaf
    off = n.new('ShaderNodeCombineXYZ')
    n.put(off.inputs[2], n.math('MULTIPLY', tone, 91.7))
    vo = n.new('ShaderNodeTexVoronoi', voronoi_dimensions='3D', feature='F1')
    n.put(vo.inputs['Vector'], n.vec('ADD', uv, off.outputs[0]))
    n.put(vo.inputs['Scale'], 46.0)
    cell = n.new('ShaderNodeSeparateColor')
    n.put(cell.inputs[0], vo.outputs['Color'])
    rad = n.math('MULTIPLY', cell.outputs[1], .30)
    spot = n.math('MULTIPLY', n.math('LESS_THAN', cell.outputs[0], .055),
        n.math('SUBTRACT', 1.0, n.ramp(vo.outputs['Distance'], n.math('MULTIPLY', rad, .75), rad)))
    pale = n.math('MULTIPLY', spot,
        n.math('SUBTRACT', 1.0, n.ramp(vo.outputs['Distance'], 0.0, n.math('MULTIPLY', rad, .6))))
    brown = n.math('MAXIMUM', spot, n.math('MULTIPLY', rim, n.ramp(n.noise(uv, 420), .25, .6)))
    rust, pale_c = (.060, .030, .013), (.17, .125, .070)
    burnt = n.mix(pale, rust, pale_c)
    up, low = n.mix(brown, up, burnt), n.mix(brown, low, burnt)
    thr = n.mix(brown, thr, (.028, .010, .002))
    # stalk
    red = (.115, .070, .026) if not sp.get('dead') else (.13, .075, .04)
    up, low, thr = n.mix(wood, up, red), n.mix(wood, low, red), n.mix(wood, thr, (.012, .008, .002))
    f, tn = .5, tone
    R = n.vec('SCALE', n.mix(back, up, low), scale=n.math('MULTIPLY', tn, 1 / (1 - f)))
    Tt = n.vec('SCALE', thr, scale=n.math('MULTIPLY', tn, 1 / f))
    relief = n.math('MULTIPLY', n.math('SUBTRACT', th, 1.0), n.mixf(back, 1.0, -1.0))
    nor = n.bump(relief, .00026, .9)
    rough = n.math('ADD', n.mixf(back, *sp['rough']),
        n.math('MULTIPLY', n.math('SUBTRACT', n.noise(uv, 60, 3), .5), .22))
    # the shine is mixed in by hand with a ceiling: with the usual one leaves seen flat against a low sun turn into
    # white scraps of paper
    dif, glo, lay = n.new('ShaderNodeBsdfDiffuse'), n.new('ShaderNodeBsdfGlossy'), n.new('ShaderNodeLayerWeight')
    for q, v in ((dif.inputs['Color'], R), (dif.inputs['Normal'], nor), (glo.inputs['Color'], (1, 1, 1)),
        (glo.inputs['Roughness'], rough), (glo.inputs['Normal'], nor), (lay.inputs['Normal'], nor)):
        n.put(q, v)
    flat = n.math('POWER', lay.outputs['Facing'], 5.0)
    shine = n.math('MINIMUM',
        n.math('ADD', n.mixf(back, .026, .008), n.math('MULTIPLY', flat, n.mixf(back, .25, .03))),
        n.mixf(back, .10, .02))
    return n.out(n.mix_shader(f, n.mix_shader(shine, dif.outputs[0], glo.outputs[0]), n.translucent(Tt, nor)))


def mesh(name, card=0, level='near', seed=1, faults=1.0, stalk=None):
    """One leaf in metres, ready to use. Returns (mesh, numbers)."""
    sp = species(name)
    s = shape(sp, card, level, seed, faults, stalk)
    k = sp['length']
    S = gb.Soup().add(s['v'] * k, None, s['tris'], rim=s['rim'], wood=s['wood'], hold=s['hold'])
    me = S.mesh('LEAF_%s_%s_%d_%d' % (name, level, card, seed), [material(name)])
    gb.uv_map(me, s['uv'])
    return me, s


def one(name, at=(0, 0, 0), turn=(1, 0, 0, 0), level='near', card=0, seed=1, size=1.0, tone=1.0, age=0.0, coll=None,
    **k):
    """A single leaf as an object (through the same instancer as the others, so that tone and age work)."""
    me, _ = mesh(name, card, level, seed, **k)
    store = gb.collection('LEAF_store_one', hidden=True)
    gb.link(me.name, me, store)
    return gb.many('LEAF_one_%s' % name, store, [at], [0], np.array([turn]), np.array([size]), coll,
        tone=np.array([tone]), age=np.array([age]))


def store(name, level, count=18, seed=1, faults=1.0):
    """`count` different leaves of a species in a hidden collection -> (collection, numbers of each)."""
    c, info = gb.collection('LEAF_store_%s_%s' % (name, level), hidden=True), []
    for i in range(count):
        me, s = mesh(name, i, level, seed * 100 + i, faults)
        gb.link('LEAF_%s_%s_%03d' % (name, level, i), me, c)
        info.append(s)
    return c, info


# ------------------------------------------------------------------ a branch
class Branch:
    pass


def _frame(f, up):
    """Quaternion that lays +y along f and +z as near to `up` as possible."""
    f = f / np.linalg.norm(f)
    z = up - f * (up @ f)
    z = z / max(np.linalg.norm(z), 1e-9)
    x = np.cross(f, z)
    M = np.stack([x, f, z], 1)
    t = np.trace(M)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = ((M[2, 1] - M[1, 2]) / s, (M[0, 2] - M[2, 0]) / s, (M[1, 0] - M[0, 1]) / s)
        return np.array((s / 4, *q))
    i = int(np.argmax(np.diag(M)))
    j, k = (i + 1) % 3, (i + 2) % 3
    s = math.sqrt(max(1 + M[i, i] - M[j, j] - M[k, k], 1e-12)) * 2
    q = np.zeros(4)
    q[0], q[1 + i], q[1 + j], q[1 + k] = (M[k, j] - M[j, k]) / s, s / 4, (M[j, i] + M[i, j]) / s, (M[k, i] + M[i,
            k]) / s
    return q


def _shoot(g, start, way, length, r0, r1, rise=.25, wobble=.10, step=.012):
    """A twig: points and radii; it wanders a little and turns up towards its end."""
    n = max(int(length / step), 4)
    p, d = np.array(start, float), np.array(way, float)
    d /= np.linalg.norm(d)
    P = [p.copy()]
    kink = g.normal(0, wobble, (n, 3)) * .35
    for i in range(n):
        d = d + kink[i] + np.array((0, 0, rise)) * (i / n) ** 1.5 * step / length * 3
        d /= np.linalg.norm(d)
        p = p + d * step
        P.append(p.copy())
    s = np.linspace(0, 1, n + 1)
    return np.array(P), r0 + (r1 - r0) * s ** .8


def _tube(S, P, R, sides, flex, phase, nodes=()):
    """Bark tube with thicker nodes. flex 0 to 1 = how far the wind may move it; phase = number of the twig."""
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    ref = np.array((0, 0, 1.0)) if abs(T[0, 2]) < .9 else np.array((1.0, 0, 0))
    A = np.cross(T, ref)
    A /= np.linalg.norm(A, axis=1)[:, None]
    B = np.cross(T, A)
    r = R.copy()
    for i in nodes:
        r *= 1 + .42 * np.exp(-((np.arange(len(P)) - i) / .8) ** 2)
    t = np.arange(sides) / sides * 2 * np.pi
    V = P[:, None] + r[:, None,
        None] * (np.cos(t)[None, :, None] * A[:, None] + np.sin(t)[None, :, None] * B[:, None])
    i, j = np.meshgrid(np.arange(len(P) - 1), np.arange(sides), indexing='ij')
    Q = np.stack([i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j],
        -1).reshape(-1, 4)
    Q = Q[:, ::-1]
    n = len(P) * sides
    tip = P[-1] + T[-1] * r[-1] * 3.2  # bud at the end
    S.add(np.concatenate([V.reshape(-1, 3), [tip]]), Q, [(n - sides + j, n, n - sides + (j + 1) % sides)[::-1] for j in range(sides)],
          flex=np.concatenate([np.repeat(flex, sides), flex[-1:]]), phase=np.full(n + 1, float(phase)), along=np.concatenate([np.repeat(np.arange(len(P)) * .012, sides), [len(P) * .012]]))


def bark_material(name='TWIG_bark'):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    n = gb.Nodes(name)
    p = n.new('ShaderNodeNewGeometry').outputs['Position']
    a = n.noise(p, 90, 4, .65)
    dots = n.new('ShaderNodeTexVoronoi')
    n.put(dots.inputs['Vector'], p)
    n.put(dots.inputs['Scale'], 420.0)
    c = n.mix(n.ramp(a, .3, .7), (.075, .048, .030), (.165, .118, .078))
    c = n.mix(n.math('SUBTRACT', 1.0, n.ramp(dots.outputs['Distance'], .10, .22)), c, (.26, .20, .14))  # lenticels
    return n.out(n.bsdf(c, .62, n.bump(n.noise(p, 500, 3), .0006, .8), .3))


def branch(name='maple', start=(0, 0, 2), towards=(1, 0, 0), length=.9, sun=(0, 0, 1), camera=None, seed=1,
    level='near', density=1.0, sun_gap=.0, clear=.16, faults=1.0, coll=None, yellow=1):
    """A leafy branch end. Leaves turn to the light, push each other aside and do not cut through each other or the
    twigs.
    clear = no leaf nearer than this to the camera; sun_gap = metres kept free round the line from the leaf nearest to
    the middle of the picture to the sun, so that one is lit from behind."""
    clock = gb.Clock()
    sp = species(name)
    g = rng(seed, 'branch', name)
    top = gb.collection('BRANCH_%s_%d' % (name, seed), coll)
    sun = np.array(sun, float) / np.linalg.norm(sun)
    k = sp['length']
    S = gb.Soup()
    main, rad = _shoot(g, start, towards, length, .0052 * (length / .9) ** .5, .0019, .30)
    nodes, twigs = [], [(main, rad, 0, 0.0)]
    way = np.array(towards, float) / np.linalg.norm(towards)
    side = np.cross(way, (0, 0, 1.0))
    side /= np.linalg.norm(side)
    n = len(main)
    # side shoots: in pairs (maple) or one by one, shorter towards the end
    at, i = [], int(n * .16)
    while i < n * .80:
        at.append(i)
        i += int(g.uniform(.13, .20) * n / density)
    for q, i in enumerate(at):
        for sgn in ((1, -1) if sp['pairs'] else ((1, -1)[q % 2],)):
            if g.random() < .14:
                continue
            d = main[min(i + 1, n - 1)] - main[i - 1]
            d /= np.linalg.norm(d)
            tilt = g.normal(0, .35)
            w = d * math.cos(.85) + (side * sgn * math.cos(tilt)
                + np.array((0, 0, 1)) * math.sin(tilt)) * math.sin(.85)
            l = length * g.uniform(.20, .38) * (1.15 - .7 * i / n)
            P, R = _shoot(g, main[i], w, l, rad[i] * .62, .0013, .5)
            twigs.append((P, R, len(twigs), i / n))
    leaves_ = []
    for P, R, no, base in twigs:
        m = len(P)
        gap = max(int(g.uniform(.050, .072) / .012 * (k / .105) / density), 2)
        first = int(m * (.45 if no == 0 else .30))
        idx = list(range(m - 1, first, -gap))
        for q, i in enumerate(idx):
            d = P[min(i, m - 1)] - P[max(i - 2, 0)]
            d /= np.linalg.norm(d)
            a = np.cross(d, (0, 0, 1.0))
            a /= max(np.linalg.norm(a), 1e-6)
            b = np.cross(a, d)
            roll = (q % 2) * math.pi / 2 * .8 + g.normal(0, .15)
            for sgn in ((1, -1) if sp['pairs'] else ((1, -1)[q % 2],)):
                o = a * math.cos(roll) * sgn + b * math.sin(roll) * sgn
                f = d * math.cos(1.0) + o * math.sin(1.0)
                f = f + np.array((0, 0, .15 - .5 * max(f[2], 0)))  # upper ones swing to the side, all rise a little
                leaves_.append(dict(p=P[i] + o * R[i] * .7, f=f / np.linalg.norm(f),
                        size=g.uniform(.72, 1.12) * (.72 if q == 0 else 1), twig=no, i=i, no=len(leaves_)))
        nodes.append(idx)
    for (P, R, no, base), idx in zip(twigs, nodes):
        flex = (np.linspace(0, 1, len(P)) ** 1.5) if no == 0 else base ** 1.5 + (1.25 - base ** 1.5) * np.linspace(0,
            1, len(P)) ** 1.5 * .8
        _tube(S, P, R, 10 if level == 'near' else 6, flex, no, idx)
    c, info = store(name, level, 24 if level == 'near' else 12, seed, faults)
    pts = [(s['v'] * k, s['tris'], s['blade']) for s in info]
    n = len(leaves_)
    p, f, size = np.array([l['p'] for l in leaves_]), np.array([l['f'] for l in leaves_]), np.array([l['size']
            for l in leaves_])
    pick = g.integers(0, len(info), n)
    far = np.array([s['mid'][1] for s in info])[pick] * k * size  # foot of the stalk to the middle of the blade
    up = np.array((0, 0, 1.0)) * .75 + sun * .45 + g.normal(0, .22, (n, 3))
    # mosaic: the middles of the blades push each other apart
    for r in range(40):
        q = p + f * far[:, None]
        D = q[:, None] - q[None]
        d = np.linalg.norm(D, axis=2) + np.eye(n) * 9
        want = .92 * k * (size[:, None] + size[None]) / 2
        push = (np.maximum(1 - d / want, 0) / d)[..., None] * D
        f = f + push.sum(1) * 2.2 / k * .1
        f[:, 2] = np.clip(f[:, 2], -.55, .75)
        f /= np.linalg.norm(f, axis=1)[:, None]
    turn = np.array([_frame(f[i], up[i]) for i in range(n)])
    # nothing cuts through anything: tested with the real triangles
    TV, TT = S.verts, S.tris()
    wood = BVHTree.FromPolygons([Vector(v) for v in TV], TT.tolist())

    def body(i, blade_only):
        v, t, b = pts[pick[i]]
        w = gb.turn(np.broadcast_to(turn[i], (len(v), 4)), v * size[i]) + p[i]
        return BVHTree.FromPolygons([Vector(a) for a in w], (t[:b] if blade_only else t).tolist())
    keep = np.ones(n, bool)
    eye = None
    if camera is not None:
        bpy.context.view_layer.update()
        eye = np.array(camera.matrix_world.translation)
        keep &= np.linalg.norm(p + f * far[:, None] - eye, axis=1) > clear + .5 * k
    hero = None
    if sun_gap and camera is not None:
        M = np.array(camera.matrix_world.inverted())
        q = p + f * far[:, None]
        h = np.concatenate([q, np.ones((n, 1))], 1) @ M.T
        off = np.hypot(h[:, 0], h[:, 1]) / np.maximum(-h[:, 2], 1e-3) + (h[:, 2] > 0) * 9 + ~keep * 9
        hero = int(np.argmin(off))
        t = (q - q[hero]) @ sun
        dist = np.linalg.norm(q - q[hero] - t[:, None] * sun, axis=1)
        keep &= ~((t > .02) & (dist < sun_gap) & (np.arange(n) != hero))
    full, blade = {}, {}
    tries = moved = 0
    todo = sorted(np.nonzero(keep)[0], key=lambda i: (i != hero, i))
    done = []
    for i in todo:
        f0, u0 = f[i].copy(), up[i].copy()
        for a in range(26):
            blade[i], full[i] = body(i, True), body(i, False)
            near = [j for j in done
                if np.linalg.norm((p[j] + f[j] * far[j]) - (p[i] + f[i] * far[i])) < 1.35 * k * (size[i]
                    + size[j]) / 2 + max(far[i], far[j]) * .6]
            if not blade[i].overlap(wood) and not any(blade[i].overlap(full[j]) or full[i].overlap(blade[j])
                for j in near):
                done.append(i)
                moved += a > 0
                break
            tries += 1
            w = .10 + .055 * a
            f[i] = f0 + g.normal(0, w, 3)
            f[i] /= np.linalg.norm(f[i])
            turn[i] = _frame(f[i], u0 + g.normal(0, w, 3))
            if a > 14:
                size[i] *= .95
        else:
            keep[i] = False
    ids = np.array(sorted(done), int)
    # colours: neighbours yellow together, never single ones here and there
    q = p + f * far[:, None]
    age = np.clip(g.normal(.02, .05, n), 0, 1)
    if yellow and len(ids) > 6:
        for _ in range(yellow):
            s = q[ids[np.argmin(q[ids, 2] + g.uniform(0, .25, len(ids)))]]
            age = np.maximum(age, g.uniform(.22, .70, n) * (np.linalg.norm(q - s, axis=1) < 1.15 * k * 1.3))
        if hero is not None:
            age[hero] = 0
    tone = np.exp(.10 * g.standard_normal(n))
    lob = gb.many('BRANCH_%s_leaves' % name, c, p[ids], pick[ids], turn[ids], size[ids], top, tone=tone[ids], age=age[ids], twig=np.array([l['twig'] for l in leaves_], np.int32)[ids],
                  flex=np.array([twigs[l['twig']][3] for l in leaves_])[ids])
    wob = gb.link('BRANCH_%s_wood' % name, S.mesh('BRANCH_%s_wood' % name, [bark_material()]), top)
    B = Branch()
    B.objects, B.coll, B.leaves, B.wood, B.store = [lob, wob], top, lob, wob, c
    B.at, B.turn, B.size, B.pick, B.info, B.k, B.hero, B.ids = p[ids], turn[ids], size[ids], pick[
        ids], pts, k, None if hero is None else int(np.nonzero(ids == hero)[0][0]) if hero in ids else None, ids
    B.middle = q[ids]
    B.cost, B.seconds = gb.cost(B.objects), clock()
    B.report = 'BRANCH %s: %d leaves on %d twigs (%d were turned until nothing cut through them, %d left out); %s own triangles, %s drawn, %.0f MB of pictures, %.1f s' % (
        name, len(ids), len(twigs), moved, n - len(ids), format(B.cost['tris_unique'], ','), format(B.cost['tris_drawn'], ','), B.cost['images_mb'], B.seconds)
    print(B.report, flush=True)
    return B


def _frames(F, U):
    """_frame for many leaves at once (Shepperd's way)."""
    F = F / np.linalg.norm(F, axis=1)[:, None]
    Z = U - F * (U * F).sum(1)[:, None]
    Z /= np.maximum(np.linalg.norm(Z, axis=1), 1e-9)[:, None]
    X = np.cross(F, Z)
    m = np.stack([X, F, Z], -1)
    d = np.stack([m[:, 0, 0] + m[:, 1, 1] + m[:, 2, 2], m[:, 0, 0], m[:, 1, 1], m[:, 2, 2]], 1)
    q, k = np.zeros((len(F), 4)), d.argmax(1)
    a = k == 0
    q[a, 0] = 1 + d[a, 0]
    q[a, 1], q[a, 2], q[a, 3] = m[a, 2, 1] - m[a, 1, 2], m[a, 0, 2] - m[a, 2, 0], m[a, 1, 0] - m[a, 0, 1]
    for i in range(3):
        a, j, l = k == i + 1, (i + 1) % 3, (i + 2) % 3
        q[a, 0] = m[a, l, j] - m[a, j, l]
        q[a, 1 + i], q[a, 1 + j], q[a, 1 + l] = 1 + 2 * m[a, i, i] - d[a, 0], m[a, j, i] + m[a, i, j], m[a, l,
            i] + m[a, i, l]
    return q / np.linalg.norm(q, axis=1)[:, None]


def crown(name='maple', at=(0, 0, 0), height=7.0, radius=2.4, seed=1, shoots=620, level='far', leaves_each=(13, 27),
    coll=None):
    """A tree for behind the fence, from 6 m away: leaves hang in sprays, the hull is lumpy, holes of many sizes let
    the sky through. Not for close up."""
    clock = gb.Clock()
    g = rng(seed, 'crown', name)
    k = species(name)['length']
    at = np.array(at, float)
    mid = at + (0, 0, height - radius * 1.05)
    n = int(shoots * 1.9)
    z = g.uniform(-.75, 1, n)
    a = g.random(n) * 6.283
    D = np.stack([np.sqrt(1 - z * z) * np.cos(a), np.sqrt(1 - z * z) * np.sin(a), z], 1)
    lump = 1 + .55 * (noise3(D * 1.7 + seed) - .5) + .35 * (noise3(D * 4.1 + seed + 9) - .5)
    C = mid + D * (radius * lump * (.50 + .50 * g.random(n) ** .45))[:, None] * (1, 1, 1.12)
    # holes: whole sprays are missing, never single leaves
    C = C[noise3(C * .95 + 5) + .10 * g.standard_normal(n) > .44][:shoots]
    n = len(C)
    out = C - mid
    out /= np.linalg.norm(out, axis=1)[:, None]
    ax = out * (1, 1, .55) + g.normal(0, .28, (n, 3)) + (0, 0, -.10)
    ax /= np.linalg.norm(ax, axis=1)[:, None]
    per = g.integers(*leaves_each, n)
    i = np.repeat(np.arange(n), per)
    m = len(i)
    along = g.uniform(-.12, .30, m)
    side = np.cross(ax, (0, 0, 1.0))
    side /= np.linalg.norm(side, axis=1)[:, None]
    P = C[i] + ax[i] * along[:, None] + side[i] * (g.normal(0, .055, m))[:, None] + g.normal(0, .025, (m, 3))
    F = ax[i] * .7 + side[i] * (np.where(g.random(m) < .5, 1, -1) * g.uniform(.4, 1.3, m))[:, None] + g.normal(0, .25,
        (m, 3)) + (0, 0, -.25)
    U = np.array((0, 0, .8)) + out[i] * .45 + g.normal(0, .30, (m, 3))
    top = gb.collection('TREE_%s_%d' % (name, seed), coll)
    c, info = store(name, level, 12, seed, .4)
    S = gb.Soup()
    foot = np.array([at + (g.normal(0, .03), g.normal(0, .03), h) for h in np.linspace(-.1, height * .62, 14)])
    _tube(S, foot, np.linspace(height * .017, height * .009, 14) * (1 + .5 * np.exp(-np.linspace(0, 8, 14))), 14,
        np.zeros(14), 0)
    for q in range(11):
        b = foot[int(g.integers(5, 13))]
        e = C[int(g.integers(n))]
        t = np.linspace(0, 1, 9)[:, None]
        mid_ = (b + e) / 2 + g.normal(0, .15, 3) + (0, 0, -.12)
        _tube(S, (1 - t) ** 2 * b + 2 * t * (1 - t) * mid_ + t * t * e, np.linspace(height * .0052, .006, 9), 7,
            np.zeros(9), q + 1)
    for q in range(n):
        p0 = C[q] - ax[q] * .34 - (0, 0, .03)
        _tube(S, np.stack([p0, p0 + ax[q] * .3, C[q] + ax[q] * .24]), np.array((.0050, .0032, .0016)), 4, np.zeros(3),
            q + 12)
    lob = gb.many('TREE_%s_leaves' % name, c, P, g.integers(0, 12, m), _frames(F, U), g.uniform(.75, 1.2, m), top,
        tone=np.exp(.12 * g.standard_normal(m)) * np.exp(.10 * g.standard_normal(n))[i],
        age=np.clip(g.normal(.04, .07, m), 0, 1))
    wob = gb.link('TREE_%s_wood' % name, S.mesh('TREE_%s_wood' % name, [bark_material()]), top)
    B = Branch()
    B.objects, B.coll, B.leaves, B.wood, B.store = [lob, wob], top, lob, wob, c
    B.cost, B.seconds = gb.cost(B.objects), clock()
    B.report = 'TREE %s: %d leaves in %d sprays, %s own triangles, %s drawn, %.1f s' % (name, m, n,
        format(B.cost['tris_unique'], ','), format(B.cost['tris_drawn'], ','), B.seconds)
    print(B.report, flush=True)
    return B


def noise3(p):
    """Smooth chance in space, 0 to 1 (three slices of the flat one)."""
    return (gb.noise(p[:, 0] + .37 * p[:, 2], p[:, 1] - .21 * p[:, 2], 1.0, 3) + gb.noise(p[:, 1] + 7,
            p[:, 2] + .3 * p[:, 0], 1.0, 4) + gb.noise(p[:, 2] - 3, p[:, 0] + .4 * p[:, 1], 1.0, 5)) / 3


def crossings(B):
    """How many pairs of leaves of a branch cut through each other (blade against blade, blade against stalk), tested
    with all triangles."""
    trees = []
    for i in range(len(B.at)):
        v, t, b = B.info[B.pick[i]]
        w = [Vector(a) for a in gb.turn(np.broadcast_to(B.turn[i], (len(v), 4)), v * B.size[i]) + B.at[i]]
        trees.append((BVHTree.FromPolygons(w, t[:b].tolist()), BVHTree.FromPolygons(w, t.tolist())))
    n = 0
    for i in range(len(trees)):
        for j in range(i):
            if np.linalg.norm(B.middle[i] - B.middle[j]) < 3 * B.k:
                n += bool(trees[i][0].overlap(trees[j][1]) or trees[i][1].overlap(trees[j][0]))
    return n


# ------------------------------------------------------------------ on the ground
def lay(name, places, z, seed=1, level='mid', tilt=.18, size=1.0, coll=None, sink=0.0, label='LITTER'):
    """Leaves laid on a hard, level ground: each is lowered until its lowest corner touches. places (n, 2); z = height
    of the ground, a number or one for each."""
    g = rng(seed, 'lay', label)
    places = np.asarray(places, float).reshape(-1, 2)
    n = len(places)
    c, info = store(name, level, 14, seed + 50)
    k = species(name)['length']
    pick = g.integers(0, 14, n)
    s = size * g.uniform(.6, 1.15, n)
    # nearly half lie on their upper face
    q = gb.quat(g.random(n) * 6.28, g.normal(0, tilt, n),
        g.normal(0, tilt, n) + np.where(g.random(n) < .45, math.pi, 0))
    low = np.array([gb.turn(np.broadcast_to(q[i], (len(info[pick[i]]['v']), 4)), info[pick[i]]['v'] * k * s[i])[:,
                2].min() for i in range(n)]) if n else np.zeros(0)
    at = np.stack([places[:, 0], places[:, 1], np.broadcast_to(z, n) - low - np.broadcast_to(sink, n)], 1)
    return gb.many('%s_%s' % (label, name), c, at, pick, q, s, coll, tone=np.exp(.22 * g.standard_normal(n)),
        age=np.clip(g.normal(.2, .3, n), 0, 1))


def litter(L, name='fallen', per_m2=2.0, seed=1, near=None, reach=2.5, level='mid'):
    """Fallen leaves on a lawn: they lie on the tips, tilted, some sunk in between the shoots. near = (x, y) of the
    tree: fewer with the distance."""
    g = rng(seed, 'litter')
    O = L.outline
    x0, y0, x1, y1 = O[:, 0].min(), O[:, 1].min(), O[:, 0].max(), O[:, 1].max()
    n = g.poisson((x1 - x0) * (y1 - y0) * per_m2)
    x, y = g.uniform(x0, x1, n), g.uniform(y0, y1, n)
    ok = (gb.sdf(O, x, y) < 0) & (L.maps['hard'](x, y) > .07)
    if near is not None:
        ok &= g.random(n) < np.exp(-(np.hypot(x - near[0], y - near[1]) / reach) ** 2)
    x, y = x[ok], y[ok]
    h = L.at(x, y)
    return lay(name, np.stack([x, y], 1), h, seed, level, .24, 1.0, L.coll, sink=g.uniform(.25, .95, len(x)) * h * .8)
