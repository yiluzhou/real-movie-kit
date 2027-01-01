"""Does a door, a lid, a drawer, the arm of a machine hit something on its way? Tries the whole way, not only open and
shut.

    python kit.py run sweep SCENE.blend -- --mover "Door_*|Knob" --turn HINGE Z 0 92
                        turns round the origin of the object HINGE (its own axis X, Y or Z), degrees: 25 positions, both
                        exact ends, and 2 degrees beyond the end
    python kit.py run sweep SCENE.blend -- --mover "Drawer*" --frames 1-60
                        follows the keys that are there: 25 pictures between the two, both exact ends

    --not "Carpet|Air*"   things that do not count
    --gap 3               millimetres that should stay free
    --near 400            look at things within so many millimetres

In a script: import sweep; r = sweep.turn(scene, movers, hinge, "Z", 0, 92)
                                                      -> dict(gap in metres, at, thing, part, where, hits = list)

It says the smallest gap, where on the way, between which two things. What already touches at rest (hinge, stop, floor
seal) is named once and then left out, otherwise every door would "hit" its own frame. Found in a finished set: a door
that scraped through its own mat from 19 degrees on; in the shut and in the open picture one saw nothing.

Processor only, 1 to 10 s; nothing is saved. Idea: swing_clear of sculta (MIT); own code.
"""

# kit: runs=blender card=no test=test_sweep from=sculta

import fnmatch, math, sys, time
import bpy, numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def _mesh(o, dg):
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    if me is None or not len(me.polygons):
        return None
    v = np.empty(3 * len(me.vertices), np.float32)
    me.vertices.foreach_get('co', v)
    p = [tuple(q.vertices) for q in me.polygons]
    M = np.array(e.matrix_world)
    e.to_mesh_clear()
    return v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3], p


def _way(scene, movers, places, skip=(), near=.4, touch=.0015):
    """places: list of (name, function that gives the corners of every mover there: dict name -> corners)"""
    dg = bpy.context.evaluated_depsgraph_get()
    own = {o.name for o in movers}
    F = {o.name: _mesh(o, dg) for o in movers}
    F = {k: v for k, v in F.items() if v}
    way = [(n, {k: g(k) for k in F}) for n, g in places]
    lo = np.min([V.min(0) for _, W in way for V in W.values()], 0) - near
    hi = np.max([V.max(0) for _, W in way for V in W.values()], 0) + near
    T = {}
    for o in scene.objects:
        if o.name in own or o.type not in ('MESH', 'CURVE',
            'FONT') or o.hide_render or any(fnmatch.fnmatch(o.name, s) for s in skip):
            continue
        c = np.array([o.matrix_world @ Vector(b) for b in o.bound_box])
        if (c.min(0) > hi).any() or (c.max(0) < lo).any():
            continue
        m = _mesh(o, dg)
        if m and len(m[1]) < 400000:
            T[o.name] = (BVHTree.FromPolygons(m[0].tolist(), m[1]), m[0], m[0].min(0), m[0].max(0))
    best, hits, rest = dict(gap=near, at='', thing='', part='', where=None), {}, set()
    for i, (n, W) in enumerate(way):
        for k, V in W.items():
            tree = None
            a, b = V.min(0), V.max(0)
            for q, (t, P, c, d) in T.items():
                if (k, q) in rest:
                    continue
                reach = max(min(best['gap'], near), touch) if i else touch
                if (c > b + reach).any() or (d < a - reach).any():
                    continue
                tree = tree or BVHTree.FromPolygons(V.tolist(), F[k][1])
                hit = bool(tree.overlap(t))
                g, w = 1e9, None
                if not hit:
                    for X, other in ((V, t), (P[((P > a - reach) & (P < b + reach)).all(1)], tree)):
                        for x in X[::max(1, len(X) // 4000)]:
                            r = other.find_nearest(Vector(x), reach)
                            if r[0] is not None and r[3] < g:
                                g, w = r[3], r[0]
                if i == 0:
                    # touches already at rest
                    if hit or g < touch:
                        rest.add((k, q))
                    continue
                if hit:
                    hits.setdefault((k, q), []).append(n)
                    g, w = 0.0, Vector((np.maximum(a, c) + np.minimum(b, d)) / 2)
                if g < best['gap']:
                    best = dict(gap=g, at=n, thing=q, part=k, where=tuple(round(v, 3) for v in w))
    best['hits'] = [dict(part=k, thing=q, first=v[0], last=v[-1]) for (k, q), v in hits.items()]
    best['rest'] = sorted({q for _, q in rest})
    return best


def turn(scene, movers, hinge, axis='Z', a=0, b=90, n=25, beyond=2, **k):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    M = hinge.matrix_world.copy()
    I = M.inverted()
    now = math.degrees(getattr(hinge.rotation_euler, axis.lower()))
    base = {o.name: _mesh(o, dg)[0] for o in movers if _mesh(o, dg)}
    s = 1 if b > a else -1

    def at(d):
        R = np.array(M @ Matrix.Rotation(math.radians(d - now), 4, axis) @ I)
        return lambda q: base[q] @ R[:3, :3].T + R[:3, 3]
    A = [a] + list(np.linspace(a, b, n)[1:])
    P = [('%.0f degrees' % d,
            at(d)) for d in A] + ([('%.0f degrees (beyond the end)' % (b + s * beyond), at(b + s * beyond))] if beyond
        else [])
    return _way(scene, movers, P, **k)


def frames(scene, movers, a, b, n=25, **k):
    keep, F = scene.frame_current, sorted({int(round(f)) for f in np.linspace(a, b, n)})
    C = {}
    for f in F:
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        C[f] = {o.name: m[0] for o in movers for m in [_mesh(o, dg)] if m}
    scene.frame_set(F[0])
    r = _way(scene, movers, [('picture %d' % f, C[f].get) for f in F], **k)
    scene.frame_set(keep)
    return r


def say(r, want=.003):
    if r['rest']:
        print('SWEEP touches already at rest, left out: ' + ', '.join(r['rest'][:12]))
    for h in r['hits']:
        print('SWEEP A HITS: %s goes into %s from %s to %s' % (h['part'], h['thing'], h['first'], h['last']))
    if not r['hits']:
        print('SWEEP %s smallest gap %s' % ('free,' if r['gap'] >= want else 'B TIGHT:',
                '%.1f mm between %s and %s at %s, place %s' % (1000 * r['gap'], r['part'], r['thing'], r['at'],
                    r['where']) if r['thing'] else 'larger than the search distance'))
    return not r['hits'] and r['gap'] >= want


if __name__ == '__main__' and '--' in sys.argv:
    v = sys.argv[sys.argv.index('--') + 1:]
    opt = lambda n, d=None: v[v.index(n) + 1] if n in v else d
    t = time.time()
    sc = bpy.context.scene
    if not opt('--mover'):
        sys.exit(__doc__)
    mv = [o for o in sc.objects if o.type in ('MESH',
            'CURVE') and any(fnmatch.fnmatch(o.name, p) for p in opt('--mover').split('|'))]
    if not mv:
        sys.exit('SWEEP nothing is called ' + opt('--mover'))
    k = dict(skip=tuple(q for q in opt('--not', '').split('|') if q), near=float(opt('--near', 400)) / 1000)
    if '--turn' in v:
        i = v.index('--turn')
        r = turn(sc, mv, sc.objects[v[i + 1]], v[i + 2].upper(), float(v[i + 3]), float(v[i + 4]), **k)
    else:
        a, b = opt('--frames', '%d-%d' % (sc.frame_start, sc.frame_end)).split('-')
        r = frames(sc, mv, int(a), int(b), **k)
    say(r, float(opt('--gap', 3)) / 1000)
    print('SWEEP %d moving parts, %.1f s' % (len(mv), time.time() - t))
