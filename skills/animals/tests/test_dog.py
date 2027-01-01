"""Does the dog walk, lie, run and wag as it should, without sliding, sinking, tearing or bald places?

    python kit.py test test_dog                 about half a minute, processor only; must end with ALL RIGHT
    python kit.py run test_dog -- old           the hairs follow only their root, as in the first version: then the
                                                sitting dog must be found bald (the test can fail)

What was once found by eye is measured here: paws that slide or sink, hind paws that kick the front ones, bald places
where the neck folds, a leash that lags behind the hand or goes through the dog, bones without their offset (an eyelid
in the air), a breast that hangs above the floor, a nose that goes into it, jolts where two recordings meet.
"""

# kit: runs=blender needs=shiba,dog-motion

import bpy, sys, os, time, tempfile, numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import dog, fur
from mathutils.bvhtree import BVHTree
T0 = time.time()
bad = []


def check(what, ok, more=''):
    print('TEST %-4s %s  %s' % ('ok' if ok else 'BAD', what, more))
    sys.stdout.flush()
    ok or bad.append(what)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24
OLD = 'old' in sys.argv
d = dog.make('Rex', hairs=.5)
full = len(d.order)
check('the dog is there', full > 100 and len(d.coats) == 5 and 0.35 < max(v.co.z for v in d.skin.data.vertices) < .56,
    '%d bones, %d coats, %.2f m to the tips of the ears' % (full, len(d.coats),
        max(v.co.z for v in d.skin.data.vertices)))


def mesh(o):
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    m = e.to_mesh()
    v = np.empty(3 * len(m.vertices), np.float32)
    m.vertices.foreach_get('co', v)
    M = np.array(e.matrix_world)
    e.to_mesh_clear()
    return v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


hide = lambda v: [setattr(o, 'hide_viewport', v) for o in d.coats]
hide(True)
rest = np.array([v.co[:] for v in d.skin.data.vertices])
E = np.array([e.vertices[:] for e in d.skin.data.edges])
l0 = np.linalg.norm(rest[E[:, 0]] - rest[E[:, 1]], axis=1)


# edges that are pulled to more than six times their length: a vertex left behind
def torn(P):
    l = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
    return int((l > np.maximum(6 * l0, .035)).sum())


paw = {k: [v.index for v in d.skin.data.vertices
        if any(g.weight > .5 and d.skin.vertex_groups[g.group].name in names for g in v.groups)]
    for k, names in dict(LF=('L_hand', 'LF_toes', 'LF_mid', 'LF_ring', 'LF_index', 'LF_pinkie'),
        RF=('R_hand', 'RF_toes', 'RF_mid', 'RF_ring', 'RF_index', 'RF_pinkie'),
        LH=('L_foot', 'LB_toes', 'LB_mid', 'LB_ring', 'LB_index', 'LB_pinkie'),
        RH=('R_foot', 'RB_toes', 'RB_mid', 'RB_ring', 'RB_index', 'RB_pinkie')).items()}
for gait, path, speed, sec in (('walk', [(0, 0), (0, -6)], .85, 4), ('trot', [(0, 0), (0, -9)], 1.25, 4),
    ('trot', [(0, 0), (0, -2.5), (2.5, -4)], 1.2, 4), ('canter', [(0, 0), (0, -12)], 2.4, 3)):
    r = dog.go(d, gait, path, seconds=sec, speed=speed)
    name = gait + (' round a corner' if len(path) > 2 else '')
    F = d.frames[6:-4:9]
    low, up, tear = [], [], 0
    for f in F:
        sc.frame_set(int(f))
        P = mesh(d.skin)
        low.append(P[:, 2].min())
        up.append(min(P[paw[k], 2].min() for k in paw if d.paws[k]['down'][f - d.frames[0]])
            if any(d.paws[k]['down'][f - d.frames[0]] for k in paw) else 0)
        tear += torn(P)
    check(name + ': planted paws stay where they are', r['slides_mm'] < 9,
        'at most %.1f mm, legs too short by %.1f mm, %.2f m/s' % (r['slides_mm'], r['leg_too_short_mm'], r['speed']))
    check(name + ': speed as ordered', abs(r['speed'] / speed - 1) < .10, '%.2f' % r['speed'])
    check(name + ': paws on the ground, not in it', min(low) > -.012 and max(up) < .014,
        'lowest point %.0f to %.0f mm, carrying paws at most %.0f mm above it' % (1000 * min(low), 1000 * max(low),
            1000 * max(up)))
    check(name + ': no vertex left behind', tear == 0, tear)
    if gait != 'canter':
        near = 9
        for a, b in (('LF', 'LH'), ('RF', 'RH')):
            p, q = d.paws[a]['at'], d.paws[b]['at']
            k = (p[:, 2] < .045) & (q[:, 2] < .045)
            near = min(near, np.hypot(*(p - q)[:, :2].T)[k].min() if k.any() else 9)
        check(name + ': hind paws do not step on the front ones', near > .05, '%.1f cm between them' % (100 * near))
    if len(path) > 2:
        h = d.pose['head'][-1][:3, 3] - d.pose['pelvis'][-1][:3, 3]
        check('the dog looks where it goes', np.degrees(abs(np.arctan2(h[1], h[0]) - np.arctan2(-1.5, 2.5))) < 20,
            '%.0f degrees' % np.degrees(np.arctan2(h[1], h[0])))
# recordings as they are: lies down, gets up, looks about
for clip, start, sec, low_ in (('D1_005', 5, 6, True), ('D1_025', 0, 8, True), ('D1_001', 0, 6, False)):
    r = dog.play(d, clip, start=start, seconds=sec)
    low = []
    tear = 0
    h = []
    for f in d.frames[2:-2:12]:
        sc.frame_set(int(f))
        P = mesh(d.skin)
        low.append(P[:, 2].min())
        tear += torn(P)
        h.append(d.pose['pelvis'][f - d.frames[0]][2, 3])
    check(clip + ': body and paws rest on the ground', min(low) > -.030 and max(low) < .012,
        'lowest point %.0f to %.0f mm, hips %.0f to %.0f cm high' % (1000 * min(low), 1000 * max(low), 100 * min(h),
            100 * max(h)))
    check(clip + ': no vertex left behind, paws stay', tear == 0 and r['slides_mm'] < 25 and (min(h) < .2) == low_,
        '%.0f mm' % r['slides_mm'])
# a dog that walks in, lies down, lays its head on its paws, breathes out and closes its eyes: body on the floor,
# nothing in it
r = dog.play(d, 'D1_061', start=40.4, seconds=9.2,
    life=dict(mouth=[(0, 0)], chin=[(0, 0), (4.3, 0), (5.5, 1)], eyes=[(0, 0), (7.0, 0), (7.4, 1)], breath=4,
        sigh=[6.0]))
top_ = np.array(
    [(lambda n: n in ('head', 'jaw',
                'nose') or 'lip' in n)(d.skin.vertex_groups[max(v.groups, key=lambda g: g.weight).group].name)
        if v.groups else False for v in d.skin.data.vertices])
mid_ = (np.abs(rest[:, 0]) < .03) & (rest[:, 1] > -.20) & (rest[:, 1] < -.08) & (rest[:, 2] < .27)
wide_ = (rest[:, 1] > -.06) & (rest[:, 1] < .04) & (rest[:, 2] > .22) & (rest[:, 2] < .32)
under, noses, tear, W_ = [], [], 0, {}
for f in d.frames[2:-4:6]:
    sc.frame_set(int(f))
    P = mesh(d.skin)
    noses.append(P[top_, 2].min())
    tear += torn(P)
    if f > 90:
        under.append(P[mid_, 2].min())
    if f > 140:
        q = P[wide_]
        ax = d.pose['pelvis'][int(f) - 1][:3, 0]
        W_[int(f)] = np.ptp(q @ (ax / np.linalg.norm(ax)))
joint = lambda n: d.pose[n][100:, 2, 3].min()
h_ = d.pose['head'][170:210, :3, 3]
lid = lambda i: (np.linalg.inv(d.pose['head'][i]) @ d.pose['L_upper_lid_base'][i])[:3, :3]
check('lying: breast and belly on the floor, not above and not in it', -.008 < min(under) and max(under) < .016,
    '%.0f to %.0f mm over it' % (1000 * min(under), 1000 * max(under)))
check('lying: elbows, hocks and wrists not in the floor',
    min(joint(n) for n in ('L_elbow', 'R_elbow')) > .012 and min(joint(n) for n in ('L_ankle', 'R_ankle')) > .004
    and min(joint(n) for n in ('L_wrist', 'R_wrist')) > .014,
    ', '.join('%s %.0f mm' % (n, 1000 * joint(n)) for n in ('L_elbow', 'R_elbow', 'L_ankle', 'R_ankle')))
check('the nose never goes into the floor, not even when it bows', min(noses) > -.004,
    'lowest %.0f mm' % (1000 * min(noses)))
check('the chin lies on the paws and the head keeps still',
    .002 < noses[-1] < .035 and np.ptp(h_, axis=0).max() < .010,
    'chin %.0f mm over the floor, head moves %.1f mm in the last seconds' % (1000 * noses[-1],
        1000 * np.ptp(h_, axis=0).max()))
check('it closes its eyes', np.degrees(np.arccos(np.clip((np.trace(lid(150).T @ lid(200)) - 1) / 2, -1, 1))) > 25)
check('one sees it breathe, and sigh', .003 < np.ptp(list(W_.values())) < .04,
    'the flanks go %.0f mm apart' % (1000 * np.ptp(list(W_.values()))))
check('lying: no vertex left behind, paws stay', tear == 0 and r['slides_mm'] < 14, '%.0f mm' % r['slides_mm'])
# several recordings joined to one movement (chain): no jolt at the seams, paws stay, start and end where they were
# ordered; and what `life` adds
def pull(joins):
    A = np.stack([d.pose[b][:, :3, 3] for b in ('pelvis', 'chest', 'head', 'L_elbow', 'R_elbow', 'L_knee', 'R_knee')],
        1)
    a = np.linalg.norm(np.diff(A, 2, axis=0), axis=2).max(1) * 24 ** 2
    k = np.zeros(len(a), bool)
    [k.__setitem__(slice(max(0, int(j['second'] * 24) - 6), int(j['second'] * 24) + 6), True) for j in joins]
    return a[k].max(), a[~k].max()


RUN = [('D1_061', 20.2, 20.7), ('D1_061', 20.7, 22.7, dict(rate=1.18, slack=.15)),
    ('D1_061', 23.2, 25.6, dict(rate=1.18, blend=.25, slack=.15)),
    ('D1_ex03_KAN02_013', 9.9, 12.5, dict(blend=.9, slack=.5))]
plain = {}
for name, parts, at, to, turn, face in (('stands, runs, stops, looks up', RUN, (1, 2), (-.42, 1.88), -87, -90),
    ('stands, walks off, trots, stands',
        [('D1_009_KAN01_001', 1.2, 4.7), ('D1_009_KAN01_001', 5.5, 7.5),
            ('D1_ex03_KAN02_013', 7.0, 10.0, dict(blend=.4, slack=.5))], (0, 0), (1.6, -3.1), 0, 60)):
    r = dog.chain(d, parts, at=at, turn=turn, to=to, face=face, straight=1)
    low, tear = [], 0
    b = lambda i: (d.pose['pelvis'][i][:3, 3] + d.pose['chest'][i][:3, 3]) / 2
    h = d.pose['chest'][-1][:3, 3] - d.pose['pelvis'][-1][:3, 3]
    hard, else_ = pull(r['joins'])
    plain[name] = {k: v.copy() for k, v in d.pose.items()}
    for f in d.frames[2:-2:14]:
        sc.frame_set(int(f))
        P = mesh(d.skin)
        low.append(P[:, 2].min())
        tear += torn(P)
    check(name + ': no jolt where recordings meet', hard < 1.25 * else_ and hard < 60,
        '%.0f m/s2 at the seams, %.0f elsewhere; %s' % (hard, else_,
            ', '.join('%.1f s (%.0f cm apart)' % (j['second'], j['apart_cm']) for j in r['joins'])))
    check(name + ': starts and ends where it shall',
        np.linalg.norm(b(0)[:2] - at) < .012 and np.linalg.norm(b(-1)[:2] - to) < .012
        and abs((np.degrees(np.arctan2(h[0], -h[1])) - face + 180) % 360 - 180) < 25,
        'end %s, looks %.0f' % (b(-1)[:2].round(2), np.degrees(np.arctan2(h[0], -h[1]))))
    check(name + ': paws stay and stand on the ground',
        r['slides_mm'] < 9 and min(low) > -.012 and max(low) < .012 and tear == 0,
        '%.1f mm, lowest point %.0f to %.0f mm' % (r['slides_mm'], 1000 * min(low), 1000 * max(low)))
    check(name + ': the way was not stretched much', .8 < r['stretch'] < 1.25, r['stretch'])
goal = np.array([-1.0, .9, .9])
r = dog.chain(d, RUN, at=(1, 2), turn=-87, to=(-.42, 1.88), face=-90, straight=1,
    life=dict(look=[(0, None), (4.2, tuple(goal))], wag=[(0, 0), (3, 0), (3.5, 1)], ears=[(0, 0), (3, 0), (3.6, 1)],
        mouth=[(0, 0)]))
q = plain['stands, runs, stops, looks up']
n = min(len(d.frames), len(q['head']))
i = n - 6
nose = lambda p, i: (p['nose'][i] @ np.linalg.inv(d.rest['nose']) @ np.r_[d.rest['nose'][:3, 3], 1])[:3]
side = lambda p, i: (lambda v,
    w: np.degrees(np.arctan2(v[0] * w[1] - v[1] * w[0], v[0] * w[0] + v[1] * w[1])))(nose(p, i) - p['head'][i][:3, 3],
    goal - p['head'][i][:3, 3])
check('it looks where it shall', abs(side(d.pose, i)) < 14 and abs(side(q, i)) > 25,
    'nose beside the goal by %.0f degrees, without it %.0f' % (side(d.pose, i), side(q, i)))
sway = lambda p, a, b: np.ptp((p['tail_5'][a:b, :3, 3] - p['pelvis'][a:b, :3, 3])[:, 1])
a, b = int(4.4 * 24), n
check('the tail wags when it shall',
    sway(d.pose, a, b) > .05 + sway(q, a, b) * .5 and np.abs(d.pose['tail_5'][:40] - q['tail_5'][:40]).max() < .03,
    '%.0f cm from side to side, before %.0f' % (100 * sway(d.pose, a, b), 100 * sway(q, a, b)))
tip = lambda p, i: np.linalg.inv(p['head'][i]) @ p['L_ear_tip'][i]
tilt = lambda i: np.degrees(np.arccos(np.clip((np.trace((tip(d.pose, i)[:3, :3]).T @ tip(q, i)[:3, :3]) - 1) / 2, -1,
            1)))
check('the ears lie back when it is happy', tilt(i) > 30 and tilt(20) < 4,
    '%.0f degrees, before %.0f' % (tilt(i), tilt(20)))
f = [int(x) for x in d.frames[::9]]
jaw = [
    np.degrees(
        np.arccos(
            np.clip(
                (np.trace((np.linalg.inv(d.pose['head'][k]) @ d.pose['jaw'][k])[:3,
                :3].T @ (np.linalg.inv(d.pose['head'][0]) @ d.pose['jaw'][0])[:3, :3]) - 1) / 2, -1, 1)))
    for k in range(0, n, 5)]
check('the mouth stays shut when it shall', max(jaw) < 1, '%.1f degrees' % max(jaw))
# collar and leash: really in the hand and at the collar, never longer than they are
r = dog.go(d, 'trot', [(0, 0), (0, -6)], seconds=3, speed=1.25)
dog.collar(d)
hand = lambda f: (-.3, d.pose['chest'][int(f) - 1][1, 3] + .5, .95)
file = os.path.join(tempfile.gettempdir(), 'test_leash_%d.pc2' % os.getpid()).replace('\\', '/')
o = dog.leash(d, hand, file)
seg = np.linalg.norm(np.diff(d.leash_way, axis=1), axis=2)
o.modifiers['Round'].show_viewport = False
off = []
for f in (5, 30, 60):
    sc.frame_set(f)
    V = mesh(o)
    off += [np.linalg.norm(V[:4].mean(0) - hand(f)), np.linalg.norm(V[43 * 4:44 * 4].mean(0) - d.ring(f - 1)),
        np.linalg.norm(mesh(d.collar[-1])[:28 * 8].mean(0) - d.ring(f - 1)) - .008]
near = 9
for f in range(4, 72, 6):
    sc.frame_set(f)
    P = mesh(d.skin)
    d.skin.data.calc_loop_triangles()
    b = BVHTree.FromPolygons(P.tolist(), [t.vertices[:] for t in d.skin.data.loop_triangles])
    for q in d.leash_way[f - 1][:-3]:
        h = b.find_nearest(q.tolist())
        e = q - np.array(h[0])
        near = min(near, np.linalg.norm(e) * (1 if e @ np.array(h[1]) > 0 else -1))
check('the leash goes over the dog, not through it', near > .002, 'nearest %.0f mm to the skin' % (1000 * near))
check('the leash ends in the hand and at the ring, in the same picture', max(off) < .012,
    '%.0f mm' % (1000 * max(off)))
check('the leash does not stretch', seg.max() < 1.05 * d.leash_length / 43,
    '%.1f of %.1f mm' % (1000 * seg.max(), 1000 * d.leash_length / 43))
# the model's own movements: nothing torn, no bald place (with `-- old` the hairs follow only their root, as in the
# first version: then the sitting dog must be found bald)
if OLD:
    bpy.data.node_groups['FurFollow'].nodes['Math'].operation = 'MULTIPLY'
    bpy.data.node_groups['FurFollow'].nodes['Math'].inputs[1].default_value = 0
d.rig.animation_data.action = None
dog.act(d, 'standing', at=(1, 2, .1), turn=90, last=3)
w = np.array(d.rig.matrix_world)
v = w[:3, :3] @ (d.pose['chest'][0][:3, 3] - d.pose['pelvis'][0][:3, 3])
check('turn and place are obeyed', v[0] > .1 and abs(v[1]) < .06 and np.allclose(w[:3, 3], (1, 2, .1)),
    'looks to %s' % v.round(2))
for n in ('sitting', 'standing', 'shake'):
    dog.act(d, n)
    hide(False)
    sc.frame_set(61)
    P = mesh(d.skin)
    check(n + ': no vertex left behind', torn(P) == 0, torn(P))
    T = np.array([t.vertices[:] for t in d.skin.data.loop_triangles]) if len(d.skin.data.loop_triangles) else (
        d.skin.data.calc_loop_triangles(), np.array([t.vertices[:] for t in d.skin.data.loop_triangles]))[1]
    tree = BVHTree.FromPolygons([tuple(v) for v in P], [tuple(int(i) for i in t) for t in T])
    C = P[T].mean(1)
    fn = fur.unit(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]))
    area = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) / 2
    dg = bpy.context.evaluated_depsgraph_get()
    over = np.zeros(len(T))
    for c in d.coats:
        if 'whisker' in c.name or 'ear' in c.name:
            continue
        e = c.evaluated_get(dg).data
        k = len(e.points) // len(e.curves)
        X = np.empty(3 * len(e.points), np.float32)
        e.attributes['position'].data.foreach_get('vector', X)
        X = X.reshape(-1, k, 3)
        w = 2 * k // 3
        M = np.array(c.matrix_world)
        q = X[::2, w] @ M[:3, :3].T + M[:3, 3]
        for v in q:
            h = tree.find_nearest(tuple(v), .03)
            if h[2] is not None and (v - np.array(h[0])) @ fn[h[2]] > .0003:
                over[h[2]] += 1
    bare = np.array([a.value for a in d.skin.data.attributes['bare'].data])[T].max(1)
    body = (bare < .05) & (area > 2e-5) & (C[:, 2] > np.percentile(C[:, 2], 30))
    share = over[body] / area[body]
    none = area[body][share < 1].sum() / area[body].sum()
    g_ = [g.name for g in d.skin.vertex_groups]
    top = np.array([g_[max(v.groups, key=lambda g: g.weight).group] for v in d.skin.data.vertices])
    part = {}
    for q, names in dict(neck=('neck_base', 'neck_mid', 'chest'), head=('head',),
        trunk=('spine_1', 'spine_2', 'COG', 'pelvis', 'breathe'),
        legs=('L_shoulder', 'R_shoulder', 'L_elbow', 'R_elbow', 'L_hip', 'R_hip', 'L_knee', 'R_knee', 'L_ankle',
            'R_ankle')).items():
        k = body & np.isin(top[T[:, 0]], names)
        part[q] = 100 * area[k][over[k] == 0].sum() / max(area[k].sum(), 1e-9)
    check(n + ': fur everywhere', max(part.values()) < 1.5 and part['neck'] < (.3 if n == 'sitting' else 1.0),
        ', '.join('%s %.1f %%' % x for x in part.items()) + ' of the skin without a hair above it')
    hide(True)
os.path.exists(file) and [m.__setattr__('filepath', '') for m in o.modifiers if m.type == 'MESH_CACHE']
os.remove(file)
print('TEST %.0f s' % (time.time() - T0))
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.stdout.flush()
os._exit(0 if not bad else 1)
