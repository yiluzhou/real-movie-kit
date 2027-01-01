"""Are the people as they were ordered, and do feet, hands, chairs and cups stay where they belong?

    python kit.py test test_people              about a minute, processor only; must end with ALL RIGHT

Measures on finished persons: height, soles on the floor, colour of dark skin, pictures that are missing, the sign on
the shirt, relaxed fingers, breathing; the walk (pace, planted feet, a corner), sitting down, the gate, the bar stool,
hands on a table, a cup that is taken and put back, kneeling, a hand in front of a swinging door.
"""

# kit: runs=blender needs=mpfb,makehuman-assets,nanolize slow=100s

import sys, os, math, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, numpy as np, people, moves
from mathutils import Vector
bad = 0
t0 = time.time()
# the folder of the user's own Blender must stay as it was
OWN_BLENDER = os.path.join(bpy.utils.resource_path('USER'), 'mpfb')
had = os.path.exists(OWN_BLENDER)
[bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
sc = bpy.context.scene
sc.render.fps = 24


def check(n, ok, v=''):
    global bad
    bad += not ok
    print('%-62s %s %s' % (n, 'ok' if ok else 'WRONG', v), flush=True)


def tall(p):
    D = bpy.context.evaluated_depsgraph_get()
    z = []
    for o in (p.body, p.parts['shoes'], p.parts['hair']):
        e = o.evaluated_get(D)
        m = e.to_mesh()
        v = np.empty(3 * len(m.vertices))
        m.vertices.foreach_get('co', v)
        M = np.array(e.matrix_world)
        q = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        z.append((q[:, 2].min(), q[:, 2].max()))
        e.to_mesh_clear()
    return z


A = people.make('Max', years=24, sex='m', height=1.80, look='african', clothes='male_casualsuit06', shirt='olive',
    trousers='khaki')
B = people.make('Lily', years=6, sex='f', at=(1, 0, 0))
C = people.make('Ruth', years=71, sex='f', look='african', at=(2, 0, 0), clothes='female_casualsuit01', shirt='wine',
    trousers='dark')
for p, lo, hi in ((A, 1.80, 1.80), (B, 1.08, 1.22), (C, 1.52, 1.68)):
    z = tall(p)
    check('%s has the wanted height, standing on the floor' % p.name,
        lo - .005 <= p.height <= hi + .005 and abs(z[1][0]) < .004 and .97 < z[2][1] / p.height < 1.08,
        (round(p.height, 2), 'shoes at %.1f mm, hair up to %.2f m' % (1000 * z[1][0], z[2][1])))
check('skin of dark people is not brick red',
    all(
        (lambda m: 1.4 < m[0] / m[1] < 2.3)((lambda v: np.median(v[(v.sum(1) > .01)],
                0))((lambda a: np.where(a <= .04045, a / 12.92,
                ((a + .055) / 1.055) ** 2.4))(np.array(i.pixels[:]).reshape(-1, 4)[::97,
                :3] if i.colorspace_settings.name != 'sRGB' else np.array(i.pixels[:]).reshape(-1, 4)[::97, :3])))
        for i in bpy.data.images if '/dyed/skin_' in i.filepath.replace(os.sep, '/')),
    len([i for i in bpy.data.images if '/dyed/skin_' in i.filepath.replace(os.sep, '/')]))
miss = [i.filepath for i in bpy.data.images if i.source == 'FILE'
    and not os.path.exists(bpy.path.abspath(i.filepath))]
check('no picture is missing', not miss, miss[:2])
f = people._file('clothes', 'male_casualsuit04', '_diffuse.png')
i = bpy.data.images.load(f)
a = np.array(i.pixels[:]).reshape(i.size[1], i.size[0], 4)[::-1]
h, w = a.shape[:2]
q = a[int(.07 * h):int(.25 * h), int(.47 * w):int(.64 * w), :3]
check('the maker\'s sign is gone from the blue shirt',
    not ((q[..., 0] > .75) & (q[..., 1] > .35) & (q[..., 1] < .65) & (q[..., 2] < .3)).any())
try:
    people.make('X', shoes='shoes05')
    check('shoes with a real maker\'s sign are refused', False)
except ValueError:
    check('shoes with a real maker\'s sign are refused', True)
for o in [o for o in bpy.data.objects if o.name.startswith('X')]:
    bpy.data.objects.remove(o)
people.stand(A, frames=48)
bpy.context.view_layer.update()
H = lambda n: A.rig.matrix_world @ people.bone(A, n).head
tip, base, wrist = A.rig.matrix_world @ people.bone(A, 'LeftHandMiddle3').tail, H('LeftHandMiddle1'), H('LeftHand')
thumb = H('LeftHandThumb2')
al = (base - wrist).normalized()
d = tip - base
side = d - al * d.dot(al)
body = H('Hips') - wrist
check('relaxed fingers bend towards the palm (to the thigh)', side.dot(body) > 0 and side.length > .015,
    round(side.dot(body.normalized()), 3))
check('arms hang', H('LeftHand').z < .56 * A.height and abs(H('LeftHand').x) < .36,
    [round(v, 2) for v in H('LeftHand')])
s = []
for k in (1, 25, 48):
    sc.frame_set(k)
    s.append(tuple(round(v, 4) for v in people.bone(A, 'Head').matrix.to_euler()))
check('who stands is alive (the head moves a little)',
    len(set(s)) == 3 and max(abs(x - y) for x, y in zip(s[0], s[2])) < .5, '')
r = moves.walk(A, [(0, 4), (0, -2)], seconds=4)
z = moves.sole(A, range(3, 96, 6))
mid = float(np.median(z))
check('walk: pace of a grown man', 1.15 < r['speed'] < 1.5, round(r['speed'], 2))
check('walk: planted feet stay (from picture to picture)', r['slide'] < 10, '%.1f mm' % r['slide'])
check('walk: soles on the floor, never far in it or above', -32 < min(z) and max(z) < 12,
    [round(v) for v in (min(z), mid, max(z))])
sc.frame_set(49)
h = H('Hips')
check('walk: on its way at the right second', abs(h.y - (4 - 2 * r['speed'])) < .12 and abs(h.x) < .08,
    (round(h.x, 2), round(h.y, 2)))
r = moves.walk(C, [(0, 0), (0, -2), (2.5, -2)], seconds=3.8, flip=True, phase=.4)
sc.frame_set(1 + round(24 * 3.8))
h = C.rig.matrix_world @ people.bone(C, 'Hips').head
f = C.rig.matrix_world.to_3x3() @ (people.bone(C,
        'Hips').matrix.to_3x3() @ C.rig.data.bones['mixamorig:Hips'].matrix_local.to_3x3().inverted() @ Vector((0, -1,
            0)))
check('walk round a corner: arrives where it says, looks where it goes',
    (Vector(r['end']) - h.xy).length < .15 and f.normalized().x > .9,
    (round(h.x, 2), round(h.y, 2), 'looks', [round(v, 2) for v in f.normalized()[:2]]))
check('walk round a corner: feet', r['slide'] < 30, '%.1f mm' % r['slide'])
r = moves.act(C, 'sit', at=(0, 0, 0))
low = min((sc.frame_set(k), (C.rig.matrix_world @ people.bone(C, 'Hips').head).z)[1] for k in range(1, 190, 12))
check('sits down on a chair of about 45 cm', .38 < low - .04 < .60, round(low, 2))
import movements as mv, math as ma
m = moves.made(A, 'open_gate', at=(0, 0, 0), turn=180)
W = []
for t, an, _, _ in ((2.0, 4, 0, 0), (2.6, 34, 0, 0), (3.1, 58, 0, 0)):
    sc.frame_set(1 + round(24 * t))
    W.append((H('RightHand') - m['where'](*mv.handle(an))).length)
check('made by Kimodo: the wrist is where it was told (gate at 4, 34, 58 degrees)', max(W) < .05,
    [round(100 * v, 1) for v in W] + ['cm'])
P0 = {f: m['where'](*(mv.handle(np.interp((f - 1) / 24, (2.0, 2.3, 2.6, 2.9, 3.1), (4, 18, 34, 50, 58)))))
    for f in range(40, 90)}
e = moves.grip(A, 'Right', lambda f: P0[min(max(f, 49), 75)], range(49, 76))
check('grip: the palm lies exactly on the handle', e < .002, '%.1f mm' % (1000 * e))
sc.frame_set(1)
before = H('RightHand').copy()
check('grip leaves the rest of the movement alone', before.z < 1.3 and (H('Hips') - m['where'](0, 1, 0)).length < .25)
m = moves.made(C, 'sit_down', at=(0, 0, 0), turn=0)
sc.frame_set(120)
q = C.rig.matrix_world @ people.bone(C, 'LeftUpLeg').head
check('made by Kimodo: sits on its chair of 45 cm', abs(q.z / m['k'] - .54 - C.sole) < .05, round(q.z, 2))
m = moves.made(C, 'drink_at_bar', at=(0, 0, 0), turn=0)
sc.frame_set(60)
q = C.rig.matrix_world @ people.bone(C, 'LeftUpLeg').head
w = min((C.rig.matrix_world @ people.bone(C, s + 'Foot').head).z for s in ('Left', 'Right'))
check('sits on a bar stool, feet on the ring and not on the floor',
    abs(q.z / m['k'] - .86 / .938 - .09 - C.sole) < .06 and w > .30, (round(q.z, 2), 'ankle at %.2f' % w))
for q, clip, size in ((A, 'talk_at_table', 1.004), (A, 'talk_at_table_2', 1.004), (C, 'listen_at_table', .935),
    (C, 'listen_at_table_2', .935)):
    m = moves.made(q, clip, at=(0, 0, 0), turn=0)
    z = moves.sole(q, (1, 50, 100, 150, 200))
    sc.frame_set(60)
    h = (q.rig.matrix_world @ people.bone(q, 'LeftUpLeg').head).z
    check('%s: soles on the floor, hips over the seat' % clip,
        max(abs(v) for v in z) < 6 and abs(h / m['k'] - .46 / size - .09) < .04,
        '%s mm, hip joint %.2f m' % ([round(v) for v in z], h))
m = moves.made(A, 'talk_at_table', at=(0, 0, 0), turn=0)
u = moves.above(A, .77, 90)
w = []
for k in range(1, 91, 5):
    sc.frame_set(k)
    w += [moves._low_hand(A, s) for s in ('Left', 'Right')]
check('hands lie on the table and not in it', min(w) > .770 and max(u.values()) > .01,
    'lowest %.3f m, arms lifted by up to %.1f cm' % (min(w), 100 * max(u.values())))
m = moves.made(C, 'listen_at_table', at=(0, 0, 0), turn=0)
moves.above(C, .72, 180)
bpy.ops.mesh.primitive_cylinder_add(radius=.04, depth=.09, location=(.6, .3, .765))
cup = bpy.context.object
sc.frame_end = 180
moves.hold(C, cup, 68, 150)
w = []
for k in range(1, 181):
    sc.frame_set(k)
    c = cup.matrix_world.translation.copy()
    w.append((c.z, (c - moves.palm(C, 'Right')).length, cup.matrix_world.to_3x3().col[2].z))
w = np.array(w)
check('takes a cup, drinks, puts it back',
    abs(w[:68, 0] - .765).max() < 1e-4 and abs(w[150:, 0] - .765).max() < 1e-4 and w[68:150,
        0].max() > 1.0 and w[67:150, 1].max() < .062 and w[:,
        2].min() > .999 and abs(np.diff(w[:, 0])).max() < .045 and abs(np.diff(w[:, 0], 2)).max() < .02,
    'up to %.2f m, never more than %.1f cm from the palm, hardest step %.1f cm, hardest jolt %.1f cm' % (w[:,
            0].max(), 100 * w[67:150, 1].max(), 100 * abs(np.diff(w[:, 0])).max(),
        100 * abs(np.diff(w[:, 0], 2)).max()))
check('nothing written into the folder of your own Blender',
    os.path.exists(OWN_BLENDER) == had and os.path.isdir(people.OWN + '/blender'))
# comes home and kneels; a free hand stays in front of a door leaf
m = moves.made(A, 'come_home', at=(0, 0, 0), turn=0)
z = moves.sole(A, (100, 140, 180, 220))
J = lambda n: A.rig.matrix_world @ people.bone(A, n).head
sc.frame_set(140)
check('kneels: one knee on the floor, the other up, shoes on the floor',
    J('RightLeg').z < .13 and .35 < J('LeftLeg').z < .62 and -45 < min(z) and max(z) < 15,
    (round(J('RightLeg').z, 2), round(J('LeftLeg').z, 2), [round(v) for v in z]))
N = ['LeftHand' + q for q in ('', 'Index3', 'Middle1', 'Middle3', 'Pinky3', 'Thumb3')]
near = lambda f, y: (sc.frame_set(f),
    min((A.rig.matrix_world @ e).y - y for n in N for b in (people.bone(A, n),) for e in (b.head, b.tail)))[1]
y0 = near(12, 0) + .06
before = min(near(f, y0) for f in range(8, 26, 3))
x0 = J('LeftHand').x
moves.keep_off(A, lambda f: ((x0 - .6, y0, 0), (0, 1, 0), (1, 0, 0)), 5, 30, wide=1.2)
after = min(near(f, y0) for f in range(8, 26, 3))
check('keep_off: the hand stays 3 cm in front of the door leaf', before < -.05 and after > .02,
    'before %.1f cm, after %.1f cm' % (100 * before, 100 * after))
print('%.0f s' % (time.time() - t0))
print('ALL RIGHT' if not bad else '%d WRONG' % bad)
sys.stdout.flush()
os._exit(bad)
