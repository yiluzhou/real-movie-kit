"""Do clothes start and fall as they should? For cloth.py and cloth_solve.py, without the graphics card.

    python kit.py test test_cloth                                     2 to 5 minutes; must end with ALL RIGHT
    python kit.py run test_cloth -- male_casualsuit04                 one suit only; keeps the scene as a file

Checks the body against Blender's own Armature modifier; every suit of two pieces starts with nothing inside anything
and without needles; a stool slides under somebody who sits and cuts through the body at no moment; what cannot be
computed is refused in words; cloth falls 1.226 m in half a second; a cloth lies on a ball and hangs down at its sides.
"""

# kit: runs=blender needs=mpfb,makehuman-assets,nanolize,physika slow=290s

import os, sys, time, json, math

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, numpy as np, people, moves, cloth, cloth_solve as S
from mathutils import Vector
OUT = moviekit.temp("test_cloth") + "/"
bad = []
sc = bpy.context.scene
T0 = time.time()
one = sys.argv[-1] if '--' in sys.argv and sys.argv[-1] != '--' else None


def check(ok, words):
    print(('  right  ' if ok else '  WRONG  ') + words)
    bad.append(words) if not ok else None


def empty():
    [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]


lib = S.library()


def crossings(f):
    z = np.load(f)
    n = len(z['rest'])
    of, t = z['fabric_of'], z['tri']
    x = np.ascontiguousarray(np.concatenate([z['start'], z['body'][0]]).astype(float))
    b = z['body_tri'] + n
    e = np.linalg.norm(x[t] - x[np.roll(t, 1, 1)], axis=2).max()
    return lib.crossed(x, t[of == 0], t[of == 1]), lib.crossed(x, t, b), e
# 1 my numbers against Blender's own Armature modifier, and the way from the suit's pose into the first one
if not one:
    empty()
    p = people.make('Tom', years=45, sex='m', height=1.75, clothes='male_casualsuit04', shoes='shoes04')
    moves.made(p, 'talk_at_table', at=(1, 2, 0), turn=205)
    Q, skip = cloth._poses(p.rig, 10, 30, 12, 6)
    b = p.body
    L = np.array(p.rig.matrix_world.inverted() @ b.matrix_world)
    x0 = cloth._bare(b) @ L[:3, :3].T + L[:3, 3]
    W = cloth._weights(b, p.rig)
    keep = [(m, m.show_viewport) for m in b.modifiers]
    worst = 0
    for m in b.modifiers:
        m.show_viewport = m.type == 'ARMATURE'
    for f in (10, 21, 30):
        sc.frame_set(f)
        w = np.array(b.matrix_world)
        worst = max(worst,
            float(np.abs(cloth._co(b.evaluated_get(bpy.context.evaluated_depsgraph_get()).data) @ w[:3, :3].T + w[:3,
                        3] - cloth._move(Q[skip + f - 10], W, x0)).max()))
    check(worst < 1e-5, 'body moved by numbers as Blender moves it: worst difference %.4f mm' % (1000 * worst))
    B = np.array([cloth._move(q, W, x0) for q in Q])
    step = np.linalg.norm(np.diff(B, axis=0), axis=2).max(1)
    check(step[skip - 1] < .001,
        'no jump between waiting and film: %.2f mm' % (1000 * step[skip - 1]) if len(Q) else '')
    check(step[:skip].max() < .16,
        'the way into the first pose is calm: at most %.0f mm a picture' % (1000 * step[:skip].max()))
    Q, skip = cloth._poses(p.rig, 10, 30, 12, 6, run=8)
    sc.frame_set(18)
    w = np.array(b.matrix_world)
    e = float(np.abs(cloth._co(b.evaluated_get(bpy.context.evaluated_depsgraph_get()).data) @ w[:3, :3].T + w[:3,
                3] - cloth._move(Q[skip], W, x0)).max())
    check(e < 1e-5 and len(Q) - skip == 13,
        'after a run-up of 8 pictures the body is where the film has it (picture 18): %.4f mm' % (1000 * e))
    for m, v in keep:
        m.show_viewport = v
    # an open tube gets a lid on both ends
    a = np.linspace(0, 2 * np.pi, 20, endpoint=False)
    x = np.concatenate([np.stack([np.cos(a), np.sin(a), a * 0 + z], 1) for z in (0, 1)])
    t = np.array([q for i in range(20) for q in ((i, (i + 1) % 20, 20 + i),
                ((i + 1) % 20, 20 + (i + 1) % 20, 20 + i))], np.int32)
    X, Y, T, old = cloth._lids(x, np.ones((40, 1)), t)
    v = np.einsum('ij,ij->i', X[T[:, 0]], np.cross(X[T[:, 1]], X[T[:, 2]])).sum() / 6
    ed = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    check(len(X) == 42 and (np.unique(ed, axis=0, return_counts=True)[1] == 2).all()
        and abs(v - 10 * np.sin(np.pi / 10)) < .01,
        'an open arm gets lids and becomes a closed body: volume %.2f of 3.09' % v)
# 2 every suit of two pieces starts without anything inside anything
for name, sex, shoe in (('male_casualsuit02', 'm', 'shoes01'), ('male_casualsuit04', 'm', 'shoes04'),
    ('male_casualsuit06', 'm', 'shoes02'), ('female_casualsuit01', 'f', 'shoes03'),
    ('female_sportsuit01', 'f', 'shoes01')):
    if one and one != name:
        continue
    empty()
    p = people.make('P_' + name, years=30, sex=sex, clothes=name, shoes=shoe, seed=4)
    moves.walk(p, [(0, 3), (0, 0)], frame=1, seconds=1)
    try:
        s = cloth.sew(p, 1, 3, OUT + name + '.npz', say=False, pre=6, settle=2)
        a, b, e = crossings(s.file)
        z = np.load(s.file)
        q = z['rest'][z['tri']]
        thin = (np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]),
                axis=1) / np.linalg.norm(q - np.roll(q, 1, 1), axis=2).max(1)).min()
        check(a == 0 and b == 0 and e < .07,
            '%s: shirt through trousers %d, cloth through body %d, longest side of a triangle %.0f mm' % (name, a, b,
                1000 * e))
        check(thin > .0015 and (z['hold'] >= 0).all(),
            '   no needles (thinnest triangle %.1f mm), nothing nailed, %d points on springs' % (1000 * thin,
                (z['hold'] > 0).sum()))
        o = s.parts['shirt']
        x = cloth._co(o.data)
        X, T = cloth._even(x, cloth._tris(o.data, x), .012)
        I, B, up = cloth._bind(x, X, T)
        err = np.linalg.norm(S.ride(X, T, I, B, up)[0] - x, axis=1)
        check(np.percentile(err, 99) < .002,
            '   what one sees rides on what is computed: 99 of 100 points within %.1f mm' % (1000 * np.percentile(err,
                    99)))
    except Exception as q:
        check(False, '%s: %s' % (name, q))
    if one:
        bpy.ops.wm.save_as_mainfile(filepath=OUT + name + '.blend')
# somebody sits: the stool may cut through the body at no moment of its way
if not one:
    empty()
    sc.frame_start, sc.frame_end = 1, 12
    p = people.make('Sit', years=45, sex='m', height=1.75, clothes='male_casualsuit04', trousers='khaki',
        shoes='shoes04')
    moves.made(p, 'talk_at_table', at=(0, 0, 0), turn=205)
    sc.frame_set(1)
    q = lambda n: p.rig.matrix_world @ people.bone(p, n).head
    hip, knee = (q('LeftUpLeg') + q('RightUpLeg')) / 2, (q('LeftLeg') + q('RightLeg')) / 2
    f = knee - hip
    f.z = 0
    f.normalize()
    r = f.cross(Vector((0, 0, 1)))
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.data.transform(cloth.Matrix.Diagonal((.42, .40, .045, 1)))
    o.matrix_world = cloth.Matrix.Translation(Vector((hip.x, hip.y, .388)) + f * .1) @ cloth.Matrix(((r.x, f.x, 0, 0),
            (r.y, f.y, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    bpy.context.view_layer.update()
    s = cloth.sew(p, 1, 12, OUT + 'sit.npz', on=[o], say=False)
    z = np.load(s.file)
    B, t, k = z['body'].astype(float), z['body_tri'], s.info['skip']
    chair = np.linalg.norm(B[k] - B[k - 36], axis=1) > 1.0
    C, D = t[chair[t].all(1)], t[~chair[t].any(1)]
    n = [lib.crossed(np.ascontiguousarray(B[j]), D, C) for j in range(k - 36, k + 12)]
    check(len(C) > 100 and max(n) == 0,
        'a stool slides under somebody who sits: %d triangles, cuts through the body %d times' % (len(C), max(n)))
    check((z['hold'][z['rest'][:, 2] < .7] > 0).sum() > 20,
        'trousers squeezed between body and seat go with the body: %d points' % (z['hold'][z['rest'][:,
                    2] < .7] > 0).sum())
# what cannot be computed is refused in words
for name in ('male_casualsuit01', 'male_casualsuit03', 'male_casualsuit05'):
    if one:
        break
    empty()
    p = people.make('P_' + name, years=30, sex='m', clothes=name, shoes='shoes03')
    moves.walk(p, [(0, 3), (0, 0)], frame=1, seconds=1)
    try:
        cloth.sew(p, 1, 3, OUT + name + '.npz', say=False, pre=6, settle=2)
        check(False, name + ' should have been refused')
    except ValueError as q:
        check(True, 'refused in words: %s' % q)
# 3 falling, in a second as long as a second, and a cloth on a ball
if not one:
    empty()
    sc.render.fps = 24
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=14, y_subdivisions=14, size=.4, location=(0, 0, 2))
    o = bpy.context.object
    s = cloth.drape(o, 1, 13, OUT + 'fall.npz', fabric='jersey', before=0, more={'drag': 0.0}, say=False)
    r = cloth.solve(s, threads=6, minutes=2)
    X, f = S.read_pc2(OUT + 'fall_%s.pc2' % o.name)
    fell = 2 - X[-1][:, 2].mean()
    check(r is not None and abs(fell - .5 * 9.81 * .25) < .02,
        'falls %.3f m in half a second, a real thing 1.226' % fell)
    check(len(X) == 13 and f == 1, '13 pictures written: %d' % len(X))
    for fr, want in ((5, X[4]), (5.5, (X[4] + X[5]) / 2)):
        sc.frame_set(int(fr), subframe=fr % 1)
        e = cloth._co(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data) if o.modifiers.get(
            'round').levels == 0 else None
        check(np.abs(e - want).max() < 1e-5, 'Blender shows picture %.1f as computed' % fr)
    empty()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=.15)
    ball = bpy.context.object
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=16, y_subdivisions=16, size=.45, location=(0, 0, .16))
    o = bpy.context.object
    s = cloth.drape(o, 1, 7, OUT + 'ball.npz', fabric='cotton', before=0, touch=[ball], say=False)
    r = cloth.solve(s, threads=6, minutes=2)
    X, _ = S.read_pc2(OUT + 'ball_%s.pc2' % o.name)
    d = np.linalg.norm(X[-1], axis=1).min()
    check(r and not r['unsolved'] and r['through'] == 0 and d > .146,
        'lies on a ball: nearest point %.4f m from its middle (ball .15, its flat faces .149), %s' % (d,
            r and r['device']))
    check(X[-1][:, 2].min() < .13, 'and hangs down at the sides: lowest point %.2f m' % X[-1][:, 2].min())
print(('ALL RIGHT' if not bad else '%d WRONG: ' % len(bad) + '; '.join(bad)) + ', %.0f s' % (time.time() - T0))
sys.stdout.flush()
os._exit(1 if bad else 0)
