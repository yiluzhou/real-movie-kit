"""Do people stick in furniture, and does anything jump from one picture to the next? For every scene with people in it.

    python kit.py run touch SCENE.blend -- 1,48,96 [--skip Hoker,ChairB]

Names every pair person and thing whose surfaces cut each other, with height and place: a seat under a person is
right, a table in a belly is not. Then JOLT: hands, elbows, heads and everything moved by keys that changes its way
suddenly by more than 2 cm from one picture to the next. 20 to 40 s for six pictures, processor only.

It found shoes in the foot of a table, hands 3 cm in the wood, a belly in the table top and a walker who brushed a
chair; none of it was seen in the small picture. --skip: things whose names contain one of these words. Floors never
count.
"""

# kit: runs=blender card=no test=test_touch

import bpy, sys, time, numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if not a:
    sys.exit(__doc__)
sc = bpy.context.scene
kept = bpy.data.collections.get('things')
SKIP = tuple(q for q in (a[a.index('--skip') + 1].split(',') if '--skip' in a else ()) if q)
F = [int(x) for x in a[0].split(',')]
R = {}
t0 = time.time()
rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
mine = {c.name for c in bpy.data.objects if c.parent in rigs or (c.parent and c.parent.parent in rigs)}
# a furnished room keeps its things in a collection; in any other scene everything counts that belongs to nobody
T = [o for o in (kept.objects if kept else sc.objects) if o.type == 'MESH' and o.name not in mine
    and not any(w in o.name for w in SKIP)]
box = lambda o: (lambda P: (P.min(0), P.max(0)))(np.array([o.matrix_world @ Vector(c) for c in o.bound_box]))


def tris(o, lo=None, hi=None):
    D = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(D)
    m = e.to_mesh()
    m.calc_loop_triangles()
    V = np.empty(3 * len(m.vertices))
    m.vertices.foreach_get('co', V)
    W = np.array(e.matrix_world)
    V = V.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
    I = np.empty(3 * len(m.loop_triangles), np.int32)
    m.loop_triangles.foreach_get('vertices', I)
    I = I.reshape(-1, 3)
    e.to_mesh_clear()
    if lo is not None:
        k = ((V[I].max(1) > lo) & (V[I].min(1) < hi)).all(1)
        I = I[k]
        u, inv = np.unique(I, return_inverse=True)
        V, I = V[u], inv.reshape(-1, 3)
    return V, I


for f in F:
    sc.frame_set(f)
    for r in rigs:
        P = [c for c in bpy.data.objects if c.type == 'MESH'
            and (c.parent == r or (c.parent and c.parent.parent == r))
            and not any(w in c.name.lower() for w in ('eye', 'hair', 'brow', 'lash', 'short', 'bob', 'pony', 'long0',
                    'afro'))]
        for c in P:
            V, I = tris(c)
            if not len(I):
                continue
            lo, hi = V.min(0) - .01, V.max(0) + .01
            tb = BVHTree.FromPolygons(V.tolist(), I.tolist())
            for o in T:
                if o.hide_render:
                    continue
                x, y = box(o)
                if (x > hi).any() or (y < lo).any() or 'loor' in o.name:
                    continue
                v, i = tris(o, lo, hi)
                if not len(i):
                    continue
                h = tb.overlap(BVHTree.FromPolygons(v.tolist(), i.tolist()))
                if h:
                    q = V[I[[p for p, _ in h]]].mean(1)
                    k = (r.name, c.name.split('.')[0], o.name)
                    R.setdefault(k,
                        []).append((f, len(h), round(float(q[:, 2].min()), 2), round(float(q[:, 2].max()), 2),
                            q.mean(0).round(2).tolist()))
for k, L in sorted(R.items()):
    print('TOUCH %s / %s / %s:' % k, '; '.join('picture %d: %d cuts, height %.2f to %.2f at %s' % x for x in L[:6]))
# does anything jump from one picture to the next? hands, elbows, heads and everything that is moved by keys: way of
# one picture minus way of the picture before
hide = [o for o in bpy.data.objects if o.type in ('MESH', 'CURVE', 'LIGHT') and not o.hide_viewport]
W = {}
keyed = [o for o in hide if o.animation_data and o.animation_data.action and not o.parent]
# hidden things are quicker, but Blender does not move them any more: what has keys has to stay
[setattr(o, 'hide_viewport', True) for o in hide if o not in keyed]
bone = lambda r, n: next((b for b in r.pose.bones if b.name.split(':')[-1] == n), None)
for f in range(sc.frame_start, sc.frame_end + 1):
    sc.frame_set(f)
    for r in rigs:
        for n in ('LeftHand', 'RightHand', 'LeftForeArm', 'RightForeArm', 'Head'):
            b = bone(r, n)
            W.setdefault(r.name + ' ' + n, []).append(tuple(r.matrix_world @ b.head)) if b else None
    for o in keyed:
        W.setdefault(o.name, []).append(tuple(o.matrix_world.translation))
for n, w in W.items():
    d = np.linalg.norm(np.diff(np.array(w), 2, axis=0), axis=1) * 100
    k = int(d.argmax())
    if d[k] > 2.0:
        print('JOLT %s: %.1f cm at picture %d' % (n, d[k], k + 2 + sc.frame_start - 1))
print('JOLT done: %d hands, heads and things' % len(W))
print('TOUCH done, %d pictures, %.0f s' % (len(F), time.time() - t0))
