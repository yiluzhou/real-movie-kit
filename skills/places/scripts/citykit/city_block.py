"""Ready roads, crossings with traffic lights and brick buildings of an American town, used through city.py.

Walls, windows, shop fronts and cornices come from assets/building.py of the patched original.
"""

# Adapted from "Cinematic City Blender", whose parts it puts together (MIT, Copyright (c) 2026 the Cinematic City
# Blender contributors):
# https://github.com/Prithvi-Web/cinematic-city-blender, commit e507bb4. The licence text lies beside this file.

# kit: runs=module needs=citykit card=no test=test_city from=cinematic-city

import math, bpy, numpy as np
from mathutils import Matrix
from types import SimpleNamespace as NS
from citykit.lib import core
from citykit.lib.core import MB, R, S, T, rng
from citykit.assets import building as BD, kit_roof as K, street as ST, vehicles as V
WALK, PAINT_Z = .15, .004  # kerb height; road paint lies 4 mm above the asphalt so the two never flicker


def _asphalt(b, x0, x1, y0, y1, lane=None):
    """one sheet of road. lane = (y of a line between two lanes, lane width): gives wheel tracks and oil strips their
    place"""
    b.add([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], [0, 1, 2, 3], 'asphalt', None, .5)
    b.lanes.append(lane)


def _finish(b, name, c, M):
    """the mesh, with the second UV map 'lane' that the asphalt reads"""
    o = b.obj(name, c, M)
    me = o.data
    uv = me.uv_layers.new(name='lane').data
    q = np.zeros((len(me.loops), 2), np.float32)
    k = 0
    co = np.array([v.co[:] for v in me.vertices])
    sheets = [i for i, m in enumerate(me.materials) if m.name == 'ck_asphalt']
    for p in me.polygons:
        if p.material_index in sheets:
            l = b.lanes[k]
            k += 1
            if l:
                for j in p.loop_indices:
                    v = co[me.loops[j].vertex_index]
                    q[j] = (v[1 if l[2] == 'x' else 0] - l[0]) / l[1], 0
    uv.foreach_set('uv', q.ravel())
    me.uv_layers.active_index = 0
    return o


def _line(b, p, q, w, mat='paint_white_worn', dash=None):
    """road paint from p to q (metres); dash = (length, gap)"""
    p, q = np.array(p, float), np.array(q, float)
    L = np.linalg.norm(q - p)
    t = (q - p) / L
    n = np.array([-t[1], t[0]]) * w / 2
    s = 0.
    while s < L - .2:
        e = min(s + (dash[0] if dash else 3.5), L)
        a, c = p + t * s, p + t * e
        b.quad(*[(*k, PAINT_Z) for k in (a - n, c - n, c + n, a + n)], mat)
        s = e + (dash[1] if dash else 0)


def _side(b, x0, x1, y, sg, walk, seg=1.8):
    """kerb stones and pavement along x; sg = +1 when the pavement lies towards +y"""
    n = max(1, int((x1 - x0) / seg))
    xs = np.linspace(x0, x1, n + 1)
    for a, c in zip(xs[:-1], xs[1:]):
        b.box((a + .003, y, -.12), (c - .003, y + sg * .16, WALK + b.r.uniform(-.003, .003)), 'curb_stone', .018)
    b.box((x0, y + sg * .16, -.1), (x1, y + sg * walk, WALK - .002), 'concrete_sidewalk', 0, skip='z')


def _markings(b, x0, x1, nf, nb, w, park, edge=True):
    """lines along x: yellow between the directions, white dashes between lanes of one direction, a thin white line
    beside parked cars"""
    if nf and nb:
        [_line(b, (x0, y), (x1, y), .11, 'paint_yellow_worn') for y in (-.11, .11)]
    for k in range(1, nf):
        _line(b, (x0, -k * w), (x1, -k * w), .11, dash=(3.0, 9.0))
    for k in range(1, nb):
        _line(b, (x0, k * w), (x1, k * w), .11, dash=(3.0, 9.0))
    if park and edge:
        [_line(b, (x0, y), (x1, y), .10) for y in (-nf * w, nb * w)]


def road(a, b, lanes=(1, 1), width=3.3, park=2.4, walk=3.6, seed=1, coll=None):
    """A straight American street from a to b with pavements. lanes = (towards b, towards a); you drive on the right.
    -> .lanes for traffic(), .walks for crowd(), .ground(x, y)"""
    from citykit import city
    c = city._coll(coll)
    a, b_ = np.array(a[:2], float), np.array(b[:2], float)
    L = float(np.linalg.norm(b_ - a))
    M = T(*a) @ R(math.degrees(math.atan2(*(b_ - a)[::-1])))
    nf, nb = lanes
    yr, yl = -(nf * width + park), nb * width + park
    m = MB(('road', seed))
    m.lanes = []
    _asphalt(m, 0, L, -nf * width, nb * width, (0, width, 'x'))
    if park:
        _asphalt(m, 0, L, yr, -nf * width), _asphalt(m, 0, L, nb * width, yl)
    _markings(m, 0, L, nf, nb, width, park)
    _side(m, 0, L, yr, -1, walk)
    _side(m, 0, L, yl, 1, walk)
    o = _finish(m, 'ck_road', c, M)
    w = lambda x, y: tuple((M @ [x, y, 0, 1])[:2])
    inv = np.linalg.inv(M)
    city._note([o])
    def ground(x, y):
        v = (inv @ [x, y, 0, 1])[1]
        d = max(v - yl, yr - v)
        return WALK * min(1, max(0, d / .3 + .5))
    return NS(lanes=[[w(0, -(k + .5) * width), w(L, -(k + .5) * width)] for k in range(nf)]
        + [[w(L, (k + .5) * width), w(0, (k + .5) * width)] for k in range(nb)],
        walks=[[w(0, y), w(L, y)] for y in (yr - walk * .55, yl + walk * .55)], ground=ground, object=o,
        half=(-yr, yl), M=M)


def crossing(at=(0, 0), turn=0, reach=(70, 60), lanes=((1, 1), (1, 1)), width=3.3, park=2.4, walk=3.6, green='A',
    signals=True, lamps=True, seed=1, coll=None):
    """Two American streets that cross. Street A runs along x (turned by `turn`), street B along y; reach = metres
    from the middle, both ways; lanes = ((A towards +x, A towards -x), (B towards +y, B towards -y)).
    Traffic lights: street `green` drives, the other one waits at its line (one phase; for a change give traffic()
    your own stop times: place = .stop[k], a point on lane k).
    -> .lanes (for traffic; the waiting street has its stop lines), .walks (for crowd: nobody crosses the green
    street), .ground(x, y), .corners (inner building corners: +x+y, -x+y, -x-y, +x-y), .posts (lamp and signal posts,
    for crowd(avoid=...)), .half"""
    from citykit import city
    c = city._coll(coll)
    M = T(*at[:2]) @ R(turn)
    (af, ab), (bf, bb) = lanes
    ha, hb = max(af, ab) * width + park, max(bf, bb) * width + park
    rc = min(walk - .4, 3.4)
    X, Y = reach
    w = lambda x, y: tuple((M @ [x, y, 0, 1])[:2])
    objs = []
    stop_a, stop_b = hb + walk + 1.0, ha + walk + 1.0
    m = MB(('crossing', seed))
    m.lanes = []
    _asphalt(m, -hb, hb, -ha, ha)
    for s0, s1 in ((-X, -hb), (hb, X)):
        _asphalt(m, s0, s1, -max(af, ab) * width, max(af, ab) * width, (0, width, 'x'))
        if park:
            _asphalt(m, s0, s1, -ha, -ha + park), _asphalt(m, s0, s1, ha - park, ha)
    for s0, s1 in ((-Y, -ha), (ha, Y)):
        _asphalt(m, -max(bf, bb) * width, max(bf, bb) * width, s0, s1, (0, width, 'y'))
        if park:
            _asphalt(m, -hb, -hb + park, s0, s1), _asphalt(m, hb - park, hb, s0, s1)
    arc = np.radians(np.linspace(180, 270, 9))
    r = rng(('corner', seed))
    for sx in (1, -1):  # four corners with rounded kerbs
        for sy in (1, -1):
            F = S(sx, sy, 1)
            _asphalt(m, *sorted((sx * hb, sx * (hb + rc))), *sorted((sy * ha, sy * (ha + rc))))
            q = np.stack([hb + rc + rc * np.cos(arc), ha + rc + rc * np.sin(arc)], 1)
            p = np.vstack([q,
                    [(hb + rc, ha + .08), (hb + walk, ha + .08), (hb + walk, ha + walk), (hb + .08, ha + walk),
                        (hb + .08, ha + rc)]]) * [sx, sy]
            m.prism(p, -.1, WALK - .002, 'concrete_sidewalk')
            for u, v in zip(q[:-1], q[1:]):
                m.beam((*(u * [sx, sy] + 0), WALK / 2 - .02), (*(v * [sx, sy]), WALK / 2 - .02), WALK + .045, .16,
                    'curb_stone', up=(*((u + v) / 2 - [hb + rc, ha + rc]) * [sx, sy], 0), bevel=.012)
            for e in (((hb + rc, ha), (hb + walk, ha)), ((hb, ha + rc), (hb, ha + walk))):
                u, v = np.array(e, float) * [sx, sy]
                if np.linalg.norm(u - v) > .05:
                    m.box((min(u[0], v[0]) - (0 if u[0] != v[0] else (0 if sx > 0 else .16)),
                            min(u[1], v[1]) - (0 if u[1] != v[1] else (0 if sy > 0 else .16)), -.12),
                        (max(u[0], v[0]) + (0 if u[0] != v[0] else (.16 if sx > 0 else 0)),
                            max(u[1], v[1]) + (0 if u[1] != v[1] else (.16 if sy > 0 else 0)), WALK), 'curb_stone',
                        .012)
            # bumpy plates where one steps down
            for u, v in (((hb + .64, ha + walk * .62 - .75), (hb + 1.24, ha + walk * .62 + .75)),
                ((hb + walk * .62 - .75, ha + .64), (hb + walk * .62 + .75, ha + 1.24))):
                u, v = np.array(u) * [sx, sy], np.array(v) * [sx, sy]
                m.box((*np.minimum(u, v), WALK - .01), (*np.maximum(u, v), WALK + .006), 'st_tactile')
    objs.append(_finish(m, 'ck_crossing', c, M))
    # each arm in its own frame: x away from the middle
    for along, half, other, nf, nb, far, stop in (('x', ha, hb, af, ab, X, stop_a), ('y', hb, ha, bf, bb, Y, stop_b)):
        for sg in (1, -1):
            A = M @ (R(0) if along == 'x' else R(90)) @ (R(0) if sg > 0 else R(180))
            f, k = (nf, nb) if sg > 0 else (nb, nf)
            m = MB(('arm', seed, along, sg))
            m.lanes = []
            s0 = other + walk
            _side(m, s0, far, -half, -1, walk)
            _side(m, s0, far, half, 1, walk)
            _markings(m, stop + .24, far, f, k, width, park)
            # stop line for those who drive towards the middle
            _line(m, (stop, .25), (stop, k * width + (park if k else 0)), .45)
            # crosswalk of wide bars
            for y in np.arange(-half + .5, half - .3, .95):
                _line(m, (other + .45, y), (other + walk - .35, y), .45)
            objs.append(m.obj('ck_arm', c, A))
    if signals:
        for d, g in (((hb + .9, -(ha + .7), 90), 'A'), ((-(hb + .9), ha + .7, 270), 'A'),
            ((hb + .7, ha + .9, 180), 'B'), ((-(hb + .7), -(ha + .9), 0), 'B')):
            objs.append(core.place(ST.prop('signal_green' if g == green else 'signal'),
                    M @ T(d[0], d[1], WALK) @ R(d[2]), c, 'ck_signal'))
    if lamps:
        for x in np.arange(hb + walk + 9, X - 4, 28):
            [objs.append(core.place(ST.prop('lamp'), M @ T(sx * x, sy * (ha + .7), WALK) @ R(-90 * sy), c, 'ck_lamp'))
                for sx, sy in ((1, 1), (-1, -1))]
        for y in np.arange(ha + walk + 9, Y - 4, 28):
            [objs.append(core.place(ST.prop('lamp'), M @ T(sx * (hb + .7), sy * y, WALK) @ R(180 if sx > 0 else 0), c,
                        'ck_lamp')) for sx, sy in ((1, -1), (-1, 1))]
    out, stops = [], []
    q = lambda k: (k + .5) * width
    for k in range(af):
        out.append(([(-X, -q(k)), (X, -q(k))], (-stop_a, -q(k)), 'A'))
    for k in range(ab):
        out.append(([(X, q(k)), (-X, q(k))], (stop_a, q(k)), 'A'))
    for k in range(bf):
        out.append(([(q(k), -Y), (q(k), Y)], (q(k), -stop_b), 'B'))
    for k in range(bb):
        out.append(([(-q(k), Y), (-q(k), -Y)], (-q(k), stop_b), 'B'))
    L = [dict(path=[w(*p) for p in path], street=g,
            **({} if g == green else dict(stop=[(w(*st), -1e9, 1e9)]))) for path, st, g in out]
    da, db = ha + walk * .55, hb + walk * .55
    A_, B_ = [[(-X, s * da), (X, s * da)] for s in (1, -1)], [[(s * db, -Y), (s * db, Y)] for s in (1, -1)]
    walks = (A_ if green == 'A' else B_) + [[(sx * db, sy * Y), (sx * db, sy * da), (sx * X, sy * da)] for sx in (1,
            -1) for sy in (1, -1)]
    inv = np.linalg.inv(M)
    def ground(x, y):
        u, v, *_ = inv @ [x, y, 0, 1]
        return WALK * min(1, max(0, min(abs(u) - hb, abs(v) - ha) / .3 + .5))
    posts = [(*o.location[:2], .30) for o in objs if o.name.startswith(('ck_signal', 'ck_lamp'))]
    city._note(objs[:1])
    return NS(posts=posts, lanes=L, walks=[[w(*p) for p in q_] for q_ in walks], stop=[w(*s) for _, s, _ in out],
        ground=ground,
        corners=[w(sx * (hb + walk), sy * (ha + walk)) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))],
        half=(ha, hb), objects=objs, M=M)


def building(w=14.0, d=12.0, floors=4, at=(0, 0, 0), turn=0, wall='brick_red', trim='limestone', shop=True,
    fronts='S', roof='roof_tar', escape=False, tank=False, clutter=6, signs=True, seed=1, coll=None):
    """An American brick building of 1880 to 1930: shops below, sash windows, cornice, flat roof with things on it.
    `at` = middle of the front at street level, the front (S) looks to -Y at turn=0,
    the house reaches d metres back. fronts: sides that stand on a street, of 'SWE' (a corner house: 'SW'); the others
    are blank party walls, the back has windows. floors counts the shop.
    wall: brick_red, brick_brown, brick_tan, brick_grey, stucco_cream, limestone ... -> list of objects"""
    from citykit import city
    c = city._coll(coll)
    at = city._at(at)
    M = T(*at) @ R(turn)
    r = rng(('building', seed))
    kit = BD.Kit()
    b = MB(('building', seed))
    n0 = len(c.objects)
    BD.BASE = M
    try:
        up = floors - 1 if shop else floors
        z0, fl = 5.0 if shop else .9, 3.5
        top = z0 + up * fl + 1.5
        x0, x1 = -w / 2, w / 2
        sash = str(r.choice(['metal_dark', 'plastic_white', 'metal_green', 'metal_dark']))
        ww = float(r.choice([1.0, 1.1, 1.2]))
        pitch = float(r.choice([2.2, 2.5, 2.8]))
        lintel = 'arch' if r.random() < .2 else True
        crown = 'metal_green' if r.random() < .25 else trim
        br = 2.8 if r.random() < .6 else 0
        kit.define(f'w{seed}',
            BD.window_unit(ww, 1.85, wall, trim, sash, 'dh', .20, 1, f'w{seed}', ac=.16, lintel=lintel))
        sign = str(r.choice(['bd_sign_black', 'bd_sign_teal', 'bd_sign_cream', 'bd_sign_red', 'bd_sign_green',
                    'bd_sign_blue']))
        for f in 'SWEN':
            F, W = dict(S=BD.SOUTH(x0, x1, 0), W=BD.WEST(0, d, x0), E=BD.EAST(0, d, x1), N=BD.NORTH(x0, x1, d))[f]
            if f not in fronts and f != 'N':
                BD.wall(b, F, W, 0, top - 1.03, [],
                    wall if r.random() < .5 or wall.startswith('st') else 'brick_brown')
                continue
            xs = BD.steps(W, pitch, 1.5)
            rows = [(z0 + .95 + k * fl, 1.85, ww, xs, f'w{seed}') for k in range(up)]
            if f in fronts and shop:
                n = max(1, int(W / 4.6))
                sw = min(3.9, W / n - .7)
                sx = (np.arange(n) + .5) * W / n
                kit.define(f's{seed}{f}',
                    BD.shop_unit(sw, 3.2, sash if sash != 'plastic_white' else 'metal_dark', f's{seed}{f}'))
                rows.append((.1, 3.2, sw, sx, f's{seed}{f}'))
            elif shop:
                rows.append((1.2, 1.85, ww, xs[::2], f'w{seed}'))
            # the parapet goes on from there; two walls in one plane would turn black
            BD.facade(b, kit, F, W, 0, top - 1.03, wall, rows, r)
            if f in fronts:
                # a hair lower and flatter on the second front: where two cornices meet (corner, next house) no two
                # faces may lie in one plane, or they turn black
                j = fronts.index(f) + 1.6 * (seed % 4)
                BD.cornice(b, F, W, top - .007 * j, crown, .65 - .009 * j, 1.1, .5, brackets=br)
                if shop:
                    BD.band(b, F, W, 4.85 - .006 * j, .32, .24 - .007 * j, trim, joint=1.6)
                    for x in sx:
                        col = str(r.choice(['bd_sign_black', 'bd_sign_teal', 'bd_sign_cream', 'bd_sign_red',
                                    'bd_sign_green', 'bd_sign_blue']))
                        b.box((x - sw / 2 - .1, -.13, 3.62), (x + sw / 2 + .1, 0, 4.55), col, .02, F)
                        if signs:
                            t = str(r.choice(city.SHOPS))
                            V.text(b, t, F @ T(x, -.142, 4.09) @ R(90, 'x'), min(.34, sw * .80 / (len(t) * .82)),
                                'bd_sign_black' if col == 'bd_sign_cream' else 'bd_sign_cream', 1.0, .02)
                        if r.random() < .55:
                            BD.awning(b, F, x - sw / 2, x + sw / 2, 3.45, 1.25,
                                str(r.choice(['bd_awning_navy', 'bd_awning_green', 'bd_awning_red',
                                            'bd_awning_black'])), .8)
                if escape and f == fronts[0] and up > 1:
                    BD.fire_escape(b, F, float(xs[len(xs) // 2] - .8 - ww / 2),
                        [z0 + .35 + k * fl for k in range(up)], pitch + ww + 1.2 if len(xs) > 2 else 3.0)
        BD.parapet_roof(b, x0, x1, 0, d, top + .02, wall, trim, roof, 1.05)
        BD.clutter(c, b, x0 + 1, x1 - 1, 1, d - 1, top - 1.03, f'cl{seed}', clutter,
            avoid=[(-2.6, d * .62 - 2.6, 2.6, d * .62 + 2.6)] if tank else ())
        if tank:
            K.put('tank_wood', c, M @ T(0, d * .62, top - 1.03), seed % 3 + 1, r=1.9, h=3.6, leg=2.8)
        b.obj('ck_building', c, M)
        kit.flush(c)
    finally:
        BD.BASE = np.eye(4)
    return city._note(list(c.objects)[n0:])
