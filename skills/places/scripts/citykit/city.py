"""American city for any Blender scene, with streets, cars that drive, people who walk, houses, trees and steam.

One door to the city kit. For views from a roof, a window, a drone, and for the background: people and cars hold from
about 25 to 30 m on in 1080p (50 to 60 m in 4K), a wooden water tank from 12 m.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit; from citykit import city
    city.prop("tank_wood", at=(3, 8, 14), turn=30, seed=1)          # 76 things; the front looks to -Y at turn=0
    city.car("taxi", at=(2, 0, 0), turn=90)                         # 15 kinds; turn = where it drives: 0 = +X, 90 = +Y
    st = city.crossing(reach=(70, 60))                              # a whole corner: st.lanes, st.walks, st.posts
    city.traffic(st.lanes, n=9, seed=1, speed=9, frames=(1, 240), fps=24)       # keep their distance, stop at the line
    city.crowd(st.walks, n=25, seed=1, z=st.ground, avoid=st.posts, frames=(1, 240), fps=24)
    city.crowd((0, 0, 20, 12), 15, stand=6)                         # or a place that people cross
    city.building(16, 12, floors=4, at=(-20, 8, 0), wall="brick_red", fronts="SW", escape=True, tank=True)
    city.tree((5, 6, 0)); city.steam((0, 0, 9)); city.birds(path); city.run("pipe_run", points, r=.08)
    thing.data.materials.append(city.material("brick_tan")); city.person("tshirt", (1, 1, 0))
    city.names()                                                    # everything there is

Metres. Everything lands in the collection `citykit` (or coll=...), with plain keyframes; the same seed gives the same
result. Nothing of the scene is changed: no render setting, no world, no frame range, no handler. frames and fps are
read from the scene when they are not given. Material names start with ck_. Lanes are plain lists of points in driving
direction; let them begin and end outside the picture. Give a crowd what stands in its way, or people walk through it.

What holds from which distance, costs, limits: references/city.md.
"""

# Adapted from "Cinematic City Blender", whose modules it opens (MIT, Copyright (c) 2026 the Cinematic City Blender
# contributors):
# https://github.com/Prithvi-Web/cinematic-city-blender, commit e507bb4. The licence text lies beside this file.

# kit: runs=module needs=citykit card=no test=test_city from=cinematic-city

import difflib, math
from types import SimpleNamespace as NS
import bpy
import numpy as np
from mathutils import Matrix
from citykit.lib import core, materials
from citykit.lib.core import MB, R, S, T, rng
from citykit import city_drive as drive, city_walk as walk
from citykit.assets import building as BD, kit_roof as K, people as P, smoke as SM, street as ST, trees as TR, vehicles as V
from citykit.village import church as CH, forest as FO, houses as HO

PEOPLE = ('briefcase', 'overcoat', 'hoodie', 'tshirt', 'puffer', 'cap', 'long_coat', 'blazer', 'sun_dress',
    'leggings', 'shopper', 'old_man', 'child', 'stroller', 'dog_walker', 'suitcase')
# plain words, nobody's name
SHOPS = ('DELI', 'BAKERY', 'LAUNDROMAT', 'PIZZA', 'FLOWERS', 'HARDWARE', 'COFFEE', 'BOOKS', 'BARBER SHOP', 'PHARMACY',
    'SHOE REPAIR', 'DRY CLEANERS', 'GROCERY', 'DINER')
_probe = []


# ================================================================= housekeeping
def _alive():
    """After a new file was opened the stored meshes are gone: forget them."""
    try:
        [m.name for m in _probe[-1:]]
    except ReferenceError:
        K._CACHE.clear()
        V._CACHE.clear()
        V._TX.clear()
        _probe.clear()
        core.STUBS.clear()
        for f in (ST.prop, P.person, TR._clusters, TR._variant, HO.design, FO.spruce, FO.bare, CH.church):
            f.cache_clear()


def _coll(c):
    _alive()
    if isinstance(c, str) or c is None:
        c = core.collection(c or 'citykit')
    return c


def _fps(fps):
    r = bpy.context.scene.render
    return float(fps or r.fps / r.fps_base)


def _frames(f):
    s = bpy.context.scene
    return tuple(int(q) for q in f) if f else (s.frame_start, s.frame_end)


def _at(p):
    return (*[float(q) for q in p], 0.)[:3] if len(p) < 3 else tuple(float(q) for q in p[:3])


def _note(objs):
    _probe[:] = [o.data for o in objs if o is not None and o.data][:1] or _probe
    return objs


def _unknown(name, have):
    return KeyError(
        f'citykit has no {name!r}. Close to it: {", ".join(difflib.get_close_matches(str(name), have, 4, .3)) or "nothing"}. All names: city.names()')


def names():
    """everything there is, by function"""
    materials.make('')
    return dict(prop=sorted(set(K.KINDS) | {k for k in ST.PROPS if not k.startswith('ped_')}), car=sorted(V.KINDS),
        color=sorted(drive.PAINT), person=list(PEOPLE), tree=['street', 'spruce', 'bare', 'hedge'],
        material=sorted(materials.REG), building=['building()', 'chalet() 0 to 14', 'church()'],
        runs=['duct_run', 'pipe_run', 'cable_run', 'railing', 'steel_grid', 'truss', 'trestle', 'ladder',
            'parapet_cap', 'debris'])


def tris(*objs):
    """triangles of the meshes behind these objects, each shape counted once"""
    return sum(len(m.loops) - 2 * len(m.polygons)
        for m in {o.data for o in objs if o is not None and o.type == 'MESH'})


def material(name):
    """a Blender material by name (brick_tan, asphalt, roof_silver, glass_window ...). Walls need UVs in metres and
    like a face attribute 'rnd' (0..1) per part; citykit.lib.core.MB makes both"""
    _alive()
    m = bpy.data.materials.get('ck_' + name) or materials.make(name)
    if m is None:
        raise _unknown(name, materials.REG)
    return m


# ================================================================= things that stand
def prop(name, at=(0, 0, 0), turn=0, seed=0, scale=1.0, coll=None, fps=None, **options):
    """A roof or street thing; its middle stands on `at`, its front looks to -Y at turn=0. Fans turn by themselves.
    Use 2 to 4 seeds per kind: each new one is a new mesh.
    options: see the top of assets/kit_roof.py (tank_wood: r, h, leg, roof='panel'|'shingle'|'metal' ...). -> list of
    objects, the body first"""
    c = _coll(coll)
    M = T(*_at(at)) @ R(turn) @ S(scale)
    if name in K.KINDS:
        K.FPS = _fps(fps)
        return _note(K.put(name, c, M, seed, **options))
    if name in ST.PROPS:
        o = [core.place(ST.prop(name), M @ R(180), c, name)]
        low = {'planter': ((0, 0, .57, .50),),
            'boxplanter': ((-.55, 0, .68, .34), (0, 0, .68, .38),
                (.55, 0, .68, .34))}.get(name) if options.get('plants', True) else None
        # bushes; plants=False leaves the bare bowl
        if low:
            n = len(c.objects)
            TR.hedge(core.free_name('ck_plants'),
                [(*(M @ [x, y, z, 1])[:3], w * scale, w * scale, w * scale * 1.15) for x, y, z, w in low], c, seed)
            o += list(c.objects)[n:]
        return _note(o)
    raise _unknown(name, list(K.KINDS) + list(ST.PROPS))


def run(name, *a, coll=None, **k):
    """things that go from place to place on a roof: city.run('pipe_run', [(0,0,9), (4,0,9)], r=.08), duct_run,
    cable_run, railing, ladder, parapet_cap, debris ..."""
    return _note([getattr(K, name)(_coll(coll), *a, **k)])[0]


def car(kind, at=(0, 0, 0), turn=0, seed=1, color=None, steer=0, lamps=False, coll=None):
    """A standing car. turn: 0 = its nose points to +X, 90 = to +Y. color: a name from names()['color'] or (r, g, b).
    -> dict(root, body, fl, fr, rear, box); move the root"""
    if kind not in V.KINDS:
        raise _unknown(kind, V.KINDS)
    c = _coll(coll)
    r = rng(('car', kind, seed))
    col, metal = drive.paint(kind, r, color)
    g = V.rig(kind, c, kind, col, seed, metal, float(r.uniform(.15, .8)), steer, 1. if lamps else 0.)
    p = _at(at)
    g['root'].location = p
    g['root'].rotation_euler = (0, 0, math.radians(turn))
    g['box'] = (p[0], p[1], math.radians(turn), *drive.DIM[kind][:2])
    _note([g['body']])
    return g


def person(kind='hoodie', at=(0, 0, 0), turn=-90, pose='idle', phase=1, seed=1, coll=None):
    """One figure that does not walk (scale figure, somebody waiting). turn: where the face looks, 0 = +X, -90 = to
    -Y. pose: idle, alt, walk (phase 0 to 19), sit"""
    v = PEOPLE.index(kind) if kind in PEOPLE else None
    if v is None:
        raise _unknown(kind, PEOPLE)
    c = _coll(coll)
    m = P.person(v, pose, min(phase, 1) if pose == 'sit' else min(phase, 2) if pose in ('idle', 'alt') else phase)
    q = np.zeros((1, 2, 3))
    q[..., 2] = turn - 90
    return _note([P.table_cloud('ck_' + kind, [m], np.tile(_at(at), (1, 2, 1)), q, np.zeros((1, 2), int), c, None,
                P.wardrobe([v], ('person', kind, seed)))])[0]


def tree(at, kind='street', height=6.5, turn=None, seed=1, snow=0.0, coll=None):
    """at: one place or a list of places. kinds: street (plane tree, 5 to 9 m, leaves move in the wind), spruce (13 to
    23 m, snow 0..1), bare (6 to 11 m, snow on its limbs), hedge (mounds, height = their height)"""
    c = _coll(coll)
    at = [_at(p) for p in (at if np.ndim(at) > 1 else [at])]
    r = rng(('tree', kind, seed))
    yaw = [r.uniform(0, 360) if turn is None else turn for _ in at]
    if kind == 'street':
        H = np.array([5.42, 6.49, 8.35, 8.84])
        v = [int(np.abs(H - height * r.uniform(.93, 1.07)).argmin()) for _ in at]
        spots = [(*p, i, height * r.uniform(.94, 1.06) / H[i], y) for p, i, y in zip(at, v, yaw)]
        n = len(c.objects)
        TR.plant(core.free_name('ck_tree'), spots, c, seed)
        return _note(list(c.objects)[n:])
    if kind == 'hedge':
        n = len(c.objects)
        TR.hedge(core.free_name('ck_hedge'),
            [(*p, height * r.uniform(.45, .7), height * r.uniform(.45, .7), height) for p in at], c, seed)
        return _note(list(c.objects)[n:])
    if kind == 'spruce':
        H = (16.9, 13.7, 19.0, 16.3, 15.9, 23.4)
        f = lambda i: FO.spruce(i, True, snow)
    elif kind == 'bare':
        H = (6.6, 9.3, 11.3)
        f = FO.bare
    else:
        raise _unknown(kind, ('street', 'spruce', 'bare', 'hedge'))
    out = []
    for p, y in zip(at, yaw):
        i = int(r.integers(0, len(H)))
        out.append(core.place(f(i), T(*p) @ R(y) @ S(height * r.uniform(.92, 1.08) / H[i]), c, 'ck_' + kind))
    return _note(out)


def chalet(design=0, at=(0, 0, 0), turn=0, coll=None):
    """a timber house of the Alps under deep snow (0 to 9 houses, 10 and 14 hotels, 11 to 13 barns). It does not look
    American. Its foundation reaches 4 m into the ground"""
    return _note([core.place(HO.design(design)[0], T(*_at(at)) @ R(turn), _coll(coll), f'chalet{design}')])[0]


def church(at=(0, 0, 0), turn=0, coll=None):
    return _note([core.place(CH.church(), T(*_at(at)) @ R(turn), _coll(coll), 'church')])[0]


def steam(at, height=7.0, turn=0, hole=.35, density=1.0, lift=6.0, rise=2.0, seed=1, frames=None, fps=None,
    coll=None):
    """Drawn steam that moves (no simulation): hole = radius of the vent, lift = metres before the wind takes it, rise
    = metres a second, turn = where the wind blows (0 = +X). Needs volume bounces 8 or more in Cycles, or it looks
    grey below"""
    c = _coll(coll)
    X, Y = (-2.0 - hole, 3 + height * .75), height * .28 + 1.4
    me = bpy.data.meshes.new('ck_steam')
    me.from_pydata([(x, y, z) for x in X for y in (-Y, Y) for z in (-.15, height)], [],
        [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me.update()
    o = bpy.data.objects.new('ck_steam', me)
    c.objects.link(o)
    o.location = _at(at)
    o.rotation_euler = (0, 0, math.radians(turn))
    me.materials.append(SM.smoke('ck_steam', seed * 13.7, height, lift, density, 1., hole, rise=rise,
            frames=_frames(frames), fps=_fps(fps)))
    return _note([o])[0]


# ================================================================= things that move
def traffic(lanes, n=12, seed=1, speed=9.0, frames=None, fps=None, kinds=None, parked=(), z=0.0, drivers=True,
    coll=None):
    """Cars on lanes. A lane is a list of points in driving direction, or dict(path=[...], speed=, stop=[(place,
    first, last frame)], cars=['bus', ...]). Let lanes begin and end outside
    the picture: cars appear and disappear there. n = cars to be seen in the first picture; 9 m/s = 20 mph; kinds =
    dict(taxi=3, suv=5) or a list of names; parked = what city.car() gave you.
    -> .cars (dicts with root, body ...), .x (car, frame, (x, y, heading)), .speed, .bad (overlaps, empty = clean),
    .first"""
    c = _coll(coll)
    f0, f1 = _frames(frames)
    fps = _fps(fps)
    N = f1 - f0 + 3
    hold = int(drive.WARM * fps)
    L = drive.make_lanes(lanes, N / fps, speed)
    cars = drive.make_cars(L, n, seed, kinds)
    P_ = [q['box'] if isinstance(q, dict) else q for q in parked]
    out = 0
    for k in range(40):
        Q, Sp, X = drive.simulate(cars, N, fps, f0 - 1, P_, hold)
        bad = drive.overlaps(cars, Q[:, hold:], X[:, hold:], P_)
        if not bad or not drivers:
            break
        # two streams met without a stop line: the later car stays away
        gone = {max(a, b if isinstance(b, int) else a) for a, b, *_ in bad[:3]}
        cars = [q for q in cars if q.i not in gone]
        out += len(gone)
        for i, q in enumerate(cars):
            q.i = i
    g = drive.rigs(cars, Q, Sp, X, hold, f0 - 1, fps, c, seed, z)
    _note([q['body'] for q in g if q])
    print(f'[citykit] traffic: {sum(q is not None for q in g)} cars, overlaps {len(bad)}'
        + (f', {out} left out' if out else ''))
    return NS(cars=[q for q in g if q], x=X[:, hold:], s=Q[:, hold:], speed=Sp[:, hold:], sim=cars, bad=bad,
        first=f0 - 1, left_out=out)


def crowd(where, n=20, seed=1, width=2.6, stand=0, frames=None, fps=None, z=0.0, poses=20, season=None, only=None,
    avoid=(), coll=None):
    """where: a list of paths [[(x, y), (x, y) ...], ...] people walk along both ways, keeping right (`width` metres
    wide, or give (path, width)); or a place, (x0, y0, x1, y1) or a polygon, which they
    cross. n = walkers to be seen in the first picture, stand = people standing and talking there. season: 'summer',
    'winter' or None. only = names from names()['person']. avoid = circles (x, y, r).
    poses: 20 is enough from 30 m on, 60 for a camera at 10 to 30 m. z: number or function (x, y). -> .object (one
    point cloud), .table (pos, yaw, idx ...), .slide (worst slip of a foot, m)"""
    c = _coll(coll)
    f0, f1 = _frames(frames)
    fps = _fps(fps)
    N = f1 - f0 + 3
    r = rng(('crowd', seed))
    only = None if only is None else [PEOPLE.index(q) if isinstance(q, str) else q for q in only]
    still = []
    w = walk.weights(walk.STAND, season, only)
    if isinstance(where[0], (int, float)):
        x0, y0, x1, y1 = where
        where = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if np.ndim(where[0][0]) == 0:
        poly = np.array([q[:2] for q in where], float)
        still = walk.standing(r, poly, stand, w, avoid=avoid)
        e = np.roll(poly, -1, 0) - poly
        l = np.linalg.norm(e, axis=1)
        ways = []
        for _ in range(max(2, round(n / 3)) * 20):
            if len(ways) >= max(2, round(n / 3)) or not n:
                break
            a, b = r.choice(len(l), 2, p=l / l.sum())
            p, q = poly[a] + e[a] * r.uniform(.12, .88), poly[b] + e[b] * r.uniform(.12, .88)
            if a != b and np.linalg.norm(q - p) > .45 * l.max():
                ways.append(([p, q], width))
    else:
        ways = [q if isinstance(q, tuple) and len(q) == 2 and np.ndim(q[1]) == 0 else (q, width) for q in where]
        for p, wd in ways:
            a, b = np.array(p[0][:2], float), np.array(p[-1][:2], float)
            t = (b - a) / np.linalg.norm(b - a)
            u = np.array([-t[1], t[0]]) * wd * .5
            k = round(stand / len(ways))
            still += walk.standing(r, np.array([a - u, b - u, b + u, a + u]), k, w, avoid=avoid)
    D = walk.simulate(ways if n else [], n, N, fps, seed, still, avoid, poses, season, only, ground=z)
    PER = poses + 2 * P.NI
    empty = len(P.CAST) * PER
    used = np.unique(D['idx'])
    meshes = []
    for i in used:
        v, k = divmod(int(i), PER)
        meshes.append(bpy.data.meshes.new('ck_nobody') if i == empty else P.person(v, 'walk', k,
                poses) if k < poses else P.person(v, 'idle', k - poses) if k < poses + P.NI else P.person(v, 'alt',
                k - poses - P.NI))
    if not len(D['pos']):
        raise ValueError('citykit.crowd: nobody fits there; widen the paths or ask for more people')
    rot = np.zeros((*D['yaw'].shape, 3))
    rot[..., 2] = D['yaw']
    o = P.table_cloud('ck_crowd', meshes, D['pos'], rot, np.searchsorted(used, D['idx']), c, D['scl'],
        P.wardrobe(D['var'], ('wardrobe', seed)), f0 - 1)
    _note([o])
    sl = walk.slide(D)
    print(
        f"[citykit] crowd: {len(D['pos'])} people, {D['walkers']} of them walking, {int(D['seen'][:, 0].sum()) if D['walkers'] else 0} walkers in the first picture")
    return NS(object=o, table=D, slide=sl[0], step=sl[2], first=f0 - 1)


def birds(path, n=14, speed=9.0, seed=1, kind='gull', frames=None, fps=None, coll=None):
    """a flock along a curve of at least four points (x, y, z); kind 'gull' or 'pigeon'"""
    # a short curve goes straight on
    c = _coll(coll)
    f0, f1 = _frames(frames)
    fps = _fps(fps)
    N = f1 - f0 + 3
    spread = np.array([3.4, 5.5, 2.0] if kind == 'gull' else [2.8, 4.6, 1.7])
    m = int(math.ceil(N * 24 / fps)) + 2
    q = np.array(path, float)
    far = speed * m / 24 + 60 - np.linalg.norm(np.diff(q, axis=0), axis=1)[1:-1].sum()
    e = q[-1] - q[-2]
    path = np.vstack([q,
            *[q[-1] + e / np.linalg.norm(e) * g for g in np.linspace(0, max(far, 0) + 20, 4)[1:]]]) if far > 0 else q
    a = P.flock(path, n, speed, spread, ('birds', seed), 1.0 if kind == 'gull' else 2.0, FR=m)
    t = np.arange(N) * 24 / fps
    i = np.minimum(t.astype(int), m - 2)
    u = (t - i)[None, :, None]
    return _note([P.table_cloud('ck_birds', [P.bird_mesh(kind, q) for q in range(9)],
                a[0][:, i] * (1 - u) + a[0][:, i + 1] * u, a[1][:, i] * (1 - u) + a[1][:, i + 1] * u,
                a[2][:, np.round(t).astype(int).clip(0, m - 1)], c,
                np.repeat(rng(('bs', seed)).uniform(.9, 1.1, (n, 1)), 3, 1), None, f0 - 1)])[0]


# ================================================================= streets and buildings
# they use the functions above
from citykit.city_block import building, crossing, road
