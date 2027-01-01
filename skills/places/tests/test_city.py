"""Builds everything of the city kit once and checks sizes, traffic, crowds and that the scene itself is left alone.

    python kit.py test test_city        50 to 70 s, processor only; must end with ALL RIGHT or a list of what is wrong

Every thing, car and person has its real size and stands on the ground; 200 pictures of traffic without an overlap,
nobody over the stop line, wheels roll as far as the car drives; a car without a driver that runs into another one IS
found; feet do not slide, nobody walks through a lamp post; the same seed gives the same town; no setting of the scene
has changed.
"""

# kit: runs=blender needs=citykit slow=70s

import math, os, sys, time, traceback

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, numpy as np
from mathutils import Vector
t0 = time.time()
BAD = []
N = [0]


def ok(cond, what):
    N[0] += 1
    if not cond:
        BAD.append(what)
        print('TEST BAD', what)


def step(name):
    print(f'[{time.time()-t0:5.1f} s] {name}', flush=True)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
s = bpy.context.scene
s.render.fps, s.frame_start, s.frame_end = 30, 11, 77
s.render.resolution_x = 1234
s.cycles.samples = 17
own = bpy.data.materials.new('asphalt')
own.diffuse_color = (1, 0, 1, 1)


def state():
    r, v, w = s.render, s.view_settings, s.world
    return dict(engine=r.engine, fps=r.fps, base=r.fps_base, x=r.resolution_x, y=r.resolution_y,
        blur=r.use_motion_blur, samples=s.cycles.samples, bounces=s.cycles.max_bounces, device=s.cycles.device,
        look=v.look, view=v.view_transform, exposure=v.exposure, world=w and w.name,
        nodes=w and w.node_tree and len(w.node_tree.nodes), frames=(s.frame_start, s.frame_end, s.frame_current),
        camera=s.camera, render_init=len(bpy.app.handlers.render_init), pre=len(bpy.app.handlers.frame_change_pre),
        post=len(bpy.app.handlers.frame_change_post), threads=r.threads)


before = state()
path0 = list(sys.path)
from citykit import city
from citykit import city_drive as drive
from citykit.lib import core


def bbox(objs):
    bpy.context.view_layer.update()
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for o in objs:
        if o is not None and o.type == 'MESH' and len(o.data.vertices):
            q = np.array([(o.matrix_world @ Vector(v))[:] for v in o.bound_box])
            lo, hi = np.minimum(lo, q.min(0)), np.maximum(hi, q.max(0))
    return lo, hi


def attempt(what, fn):
    try:
        return fn()
    except Exception as e:
        BAD.append(f'{what}: {type(e).__name__}: {e}')
        traceback.print_exc()

step('every prop, car and person')
n = city.names()
HIGH = dict(hydrant=(.6, 1.0), mailbox=(1.1, 1.5), cone=(.6, .85), bench=(.8, 1.1), lamp=(8, 11), signal=(5.5, 7.5),
    tank_wood=(7, 10), bollard=(.8, 1.2), shelter=(2.4, 3.0), pallet=(.1, .4), hatch=(.3, 1.6), sat_dish=(1, 2.6))
for i, k in enumerate(n['prop']):
    q = attempt(f'prop {k}', lambda: city.prop(k, (i * 30, 0, 0), seed=1))
    if q:
        lo, hi = bbox(q)
        h = hi[2] - max(lo[2], 0)
        ok(city.tris(*q) > 30, f'prop {k} is nearly empty')
        ok(hi[2] < 26 and max(hi[:2] - lo[:2]) < 13, f'prop {k} is {np.round(hi - lo, 1)} m')
        ok(lo[2] > -.6, f'prop {k} reaches {lo[2]:.2f} m into the ground')
        if k in HIGH:
            ok(HIGH[k][0] <= h <= HIGH[k][1], f'prop {k} is {h:.2f} m high, expected {HIGH[k]}')
LONG = dict(taxi=(4.7, 5.2), sedan=(4.7, 5.2), taxi_suv=(4.5, 5.1), suv=(4.5, 5.1), hatch=(3.9, 4.5),
    minivan=(4.9, 5.4), police=(4.7, 5.3), pickup=(5.5, 6.3), van=(5.4, 6.3), box=(7, 9), cargo=(10, 12),
    bus=(12, 13.5), school=(10, 12), moto=(1.9, 2.3), cycle=(1.6, 1.9))
WIDE = dict(school=3.2, bus=3.2, cargo=2.8, box=2.9)
for i, k in enumerate(n['car']):
    for v in range(city.V.KINDS[k][1].variants):
        g = attempt(f'car {k} {v}', lambda: city.car(k, (i * 30, 60 + v * 20, 0), turn=0, seed=v))
        if g:
            lo, hi = bbox([g[q] for q in ('body', 'fl', 'fr', 'rear')])
            d = hi - lo
            ok(LONG[k][0] <= d[0] <= LONG[k][1], f'car {k} is {d[0]:.2f} m long, expected {LONG[k]}')
            ok(d[1] < WIDE.get(k, 2.75), f'car {k} is {d[1]:.2f} m wide')
            ok(abs(lo[2]) < .04, f'car {k} does not stand on the ground: {lo[2]:.3f}')
for i, k in enumerate(n['person']):
    for ps in ('walk', 'idle', 'alt'):
        m = attempt(f'person {k} {ps}', lambda: city.P.person(i, ps, 1))
        if m:
            z = np.array([v.co.z for v in m.vertices])
            h = z.max() - max(z.min(), 0)
            ok((1.15 if k == 'child' else 1.5) <= h <= (1.35 if k == 'child' else 1.95),
                f'person {k} is {h:.2f} m high')
attempt('person()', lambda: city.person('tshirt', (0, -20, 0)))
step('trees, building, crossing, steam, birds, run')
q = attempt('trees',
    lambda: [city.tree((k * 20, -60, 0), kind, h) for k, (kind,
            h) in enumerate((('street', 6.5), ('spruce', 16), ('bare', 9), ('hedge', 1.2)))])
if q:
    h = bbox(q[1])[1][2]
    ok(14 < h < 19, f'spruce of 16 m is {h:.1f} m high')
b = attempt('building', lambda: city.building(14, 12, 4, (100, -60, 0), escape=True, tank=True))
ok(b and 5e3 < city.tris(*b) < 4e5, 'building has a strange number of triangles')
attempt('steam', lambda: city.steam((0, -90, 0)))
attempt('birds', lambda: city.birds([(0, 0, 20), (20, 5, 22), (40, 0, 24), (60, 5, 20)]))
attempt('run', lambda: city.run('pipe_run', [(0, -100, 1), (6, -100, 1), (6, -96, 1)], r=.08, floor=0))
st = attempt('crossing', lambda: city.crossing((300, 0), reach=(70, 60)))
ok(not core.STUBS, f'grey stand-ins instead of materials: {sorted(set(core.STUBS))}')
ok(bpy.data.materials.get('asphalt') is own and tuple(own.diffuse_color) == (1, 0, 1, 1),
    "the scene's own material 'asphalt' was touched")
ok(all(i.has_data or i.size[0] for i in bpy.data.images if i.name.startswith('ck_')), 'a surface picture is missing')

step('traffic: 200 pictures without an overlap')
TR = dict(n=12, seed=4, frames=(1, 200), fps=24,
    kinds=dict(sedan=5, suv=5, pickup=2, taxi=2, bus=.6, box=.6, school=.5))
parked = [city.car('van', (300 + 20, -4.5, 0), 0, 3)]
tr = attempt('traffic', lambda: city.traffic(st.lanes, parked=parked, coll='t1', **TR))
if tr:
    ok(not tr.bad, f'cars overlap: {tr.bad[:4]}')
    ok(len(tr.cars) >= 9, f'only {len(tr.cars)} cars')
    ok(tr.left_out <= 2, f'{tr.left_out} cars had to be left out')
    a = np.abs(np.diff(tr.speed, axis=1)).max() * 24
    ok(a < 5.5, f'a car brakes with {a:.1f} m/s2')
    y = np.unwrap(tr.x[..., 2], axis=1)
    ok(np.abs(np.diff(y, axis=1)).max() < .1, 'a car turns on the spot')
    for q in tr.sim:
        ok(q.p.len > 0
            and (q.lane['street'] == 'A'
                or (tr.s[q.i][q.shown(tr.s[q.i])] < q.lane['stops'][0][0] + .3 - q.L / 2).all()
                or tr.s[q.i][0] > q.lane['stops'][0][0]), f'car {q.i} ({q.kind}) ran over the stop line')
    right = [np.sin(tr.x[q.i, :, 2]).mean() * 0
        + (tr.x[q.i, 5, 1] < 0 if np.cos(tr.x[q.i, 5, 2]) > .7 else tr.x[q.i, 5, 1] > 0) for q in tr.sim
        if abs(np.cos(tr.x[q.i, 5, 2])) > .7]
    ok(all(right), 'somebody drives on the left')
    g = tr.cars[0]
    i = g['index']
    s.frame_set(100)
    k = 100 - tr.first
    ok(np.linalg.norm(np.array(g['root'].location[:2]) - tr.x[i, k, :2]) < 1e-3, 'keyframes and table differ')
    m = [g['fl'].rotation_euler[1], tr.s[i, k] - tr.s[i, 0]]
    ok(abs(m[0] * g['d'].r - m[1]) < .02, f'wheels slip: {m[0]*g["d"].r:.2f} m rolled, {m[1]:.2f} m driven')
    s.frame_set(before['frames'][2])
step('and it complains about a car without a driver')
L = drive.make_lanes([[(-60, 0), (60, 0)]], 9, 9.0)
two = [drive.Car(0, L[0], 'taxi', 20., 9., 1), drive.Car(1, L[0], 'suv', -10., 18., 1, driver=False)]
Q, V_, X = drive.simulate(two, 200, 24, 1)
bad = drive.overlaps(two, Q, X)
ok(len(bad) == 1 and bad[0][:2] == (0, 1), 'a car that drives twice as fast into the one in front was not found')
print('      found:', bad)
two[1].driver = True
Q, V_, X = drive.simulate(two, 200, 24, 1)
ok(not drive.overlaps(two, Q, X), 'the same car with a driver still hits the one in front')

step('people')
cr = attempt('crowd',
    lambda: city.crowd(st.walks, n=24, stand=6, seed=2, frames=(1, 120), fps=24, z=st.ground, avoid=st.posts,
        coll='t2'))
if cr:
    ok(cr.slide < cr.step,
        f'a planted foot slips {cr.slide*100:.1f} cm, one step of the pose is {cr.step*100:.1f} cm')
    D = cr.table
    print(f'      worst slip of a planted foot {cr.slide*100:.1f} cm, one pose step {cr.step*100:.1f} cm')
    ok(18 <= D['seen'][:, 0].sum() <= 30, f"{D['seen'][:, 0].sum()} walkers in the first picture instead of 24")
    v = np.linalg.norm(np.diff(D['pos'][:D['walkers'], :, :2], axis=1), axis=2) * 24
    ok(v.max() < 3.2, f'somebody runs: {v.max():.1f} m/s')
    near = 9.
    for t in range(0, D['pos'].shape[1], 10):
        p = D['pos'][:, t, :2]
        vis = np.r_[D['seen'][:, t], np.ones(len(p) - D['walkers'], bool)]
        d = np.linalg.norm(p[vis, None] - p[None, vis], axis=2) + np.eye(vis.sum()) * 9
        near = min(near, d.min())
    ok(near > .28, f'two people stand {near:.2f} m from each other')
    W_ = D['walkers']
    q = min(np.linalg.norm(D['pos'][:W_, :, :2] - np.array(p[:2]), axis=2)[D['seen']].min() for p in st.posts)
    ok(q > .34, f'somebody walks through a lamp post ({q:.2f} m)')
    fine = attempt('crowd 60 poses',
        lambda: city.crowd([[(0, 0), (12, 0)]], n=3, poses=60, seed=3, frames=(1, 60), fps=24, coll='t2'))
    ok(fine and fine.slide < fine.step, 'feet slide with 60 poses')
pl = attempt('crowd on a place',
    lambda: city.crowd((0, 0, 20, 14), n=9, stand=7, seed=5, frames=(1, 90), fps=30, coll='t2'))
ok(pl and len(pl.table['pos']) - pl.table['walkers'] == 7, 'standing people are missing')

step('the same seed twice')
if tr and pl:
    t2 = city.traffic(st.lanes, parked=parked, coll='t3', **TR)
    ok(np.array_equal(t2.x,
            tr.x) and [tuple(q['body'].color)[:3] for q in t2.cars] == [tuple(q['body'].color)[:3] for q in tr.cars],
        'traffic differs with the same seed')
    t3 = city.traffic(st.lanes, coll='t3', **{**TR, 'seed': 5})
    ok(t3.x.shape != tr.x.shape or not np.array_equal(t3.x, tr.x), 'another seed gives the same traffic')
    c2 = city.crowd((0, 0, 20, 14), n=9, stand=7, seed=5, frames=(1, 90), fps=30, coll='t3')
    ok(all(np.array_equal(c2.table[k], pl.table[k]) for k in ('pos', 'yaw', 'idx', 'scl')),
        'crowd differs with the same seed')
co = lambda q: np.array([v.co[:] for o in q if o.type == 'MESH' for v in o.data.vertices])
a, b_ = (co(city.building(9, 9, 3, (0, 400, 0), seed=8)) for _ in range(2))
ok(a.shape == b_.shape and np.array_equal(a, b_), 'a building differs with the same seed')
step('nothing of the scene has changed')
now = state()
ok(now == before, f'changed: {[(k, before[k], now[k]) for k in before if before[k] != now[k]]}')
ok(sys.path[:len(path0)] == path0, 'the order of sys.path has changed')
dt = time.time() - t0
ok(dt < 400, f'the test took {dt:.0f} s')
print(f'TEST {"ok " if not BAD else "BAD"} {N[0]} checks, {dt:.0f} s')
print('ALL RIGHT' if not BAD else 'WRONG: ' + '; '.join(BAD))
sys.stdout.flush()
os._exit(1 if BAD else 0)
