"""Lets shirt and trousers fall over a moving person by themselves, and flags, curtains, tablecloths and laundry hang.

The wardrobe's clothes are painted onto the body; seen near by that gives a person away. Inside Blender, after the
movement is on the person:

    import cloth
    s = cloth.sew(p, 1, 192, "FILM/tom.npz", on=[chair])        # sitting; on: what the person sits on. 10 s, processor.
                                     # Two new objects, s.parts["shirt"], s.parts["trousers"]; the old suit is hidden
    s = cloth.sew(p, -29, 192, "FILM/max.npz")                  # walking: begin the walk a second before the film,
                                     # moves.walk(..., frame=-29); the clothes are right from picture -17 on
    cloth.solve(s, card=True)                                   # the long part, outside of Blender (cloth_solve.py)
    f = cloth.drape(flag, 1, 192, "FILM/flag.npz", wind=cloth.gusts(6))      # any other cloth: the vertex group "Held"
                                     # stays where the object is; touch=[table] is what it falls on; then solve(f)
    # save the .blend, render: the folds come out of FILM/tom_shirt.pc2 and FILM/tom_trousers.pc2 beside the .npz
    # (a Mesh Cache modifier); nothing else is needed any more

Time a picture, RTX 3090, 1 GB of the card: T-shirt and jeans, walking .27 to .45 s; sitting .4 to .6 s; a flag .09 s;
a tablecloth .18 s. On the processor 4 to 16 s for things that touch nothing, 10 to 60 s for clothes.

    fabric   "jersey" (T-shirt, the default) or "shirt" (shirt, blouse), "denim" (jeans, dark) or "chino" (all other
             trousers, chosen by their colour), also "cotton", "silk", "leather", "rubber"
    cut      1 = the shirt hangs straight down from the chest as a T-shirt does, .5 = a little waist, 0 = like a diving
             suit, as the wardrobe has it
    ease     how much wider than the body at the chest: .08 = 8 percent; T-shirts .06 to .12, shirts .10 to .16
    sleeve   how much wider the sleeves are;  loose  all of it larger (.02 = 2 percent)

What the solver needs, each point found by a failure: an even mesh without needles (_even; what one sees rides on it:
_bind); nothing that starts inside something else (_apart); room between belly and thighs and in the armpit
(_give_way, _creases); no open tubes (_lids); no hands, they pinch the trousers; springs instead of nails at collar
and waistband; a run-up for walkers; a chair that appears only when the person sits already; 2.5 mm of air (AIR in
cloth_solve.py). Refused in words: suits in one piece, shirts open in front, a jacket over a shirt (take
parts=("trousers",)). Skirts are not tested.
"""

# kit: runs=module needs=mpfb,makehuman-assets,nanolize,physika card=optional test=test_cloth from=physika

import json, os, subprocess, sys, time, types
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def islands(me):
    """pieces of a mesh that hang together: a number for every point"""
    n = len(me.vertices)
    e = np.empty(2 * len(me.edges), np.int64)
    me.edges.foreach_get('vertices', e)
    e = e.reshape(-1, 2)
    g = np.arange(n)
    while True:
        m = np.minimum(g[e[:, 0]], g[e[:, 1]])
        new = g.copy()
        np.minimum.at(new, e[:, 0], m)
        np.minimum.at(new, e[:, 1], m)
        new = new[new]
        if (new == g).all():
            return g
        g = new


def _co(me):
    w = np.empty(3 * len(me.vertices))
    me.vertices.foreach_get('co', w)
    return w.reshape(-1, 3)


def _bare(o):
    """points of the mesh with its shape keys but without modifiers"""
    keep = [(m, m.show_viewport) for m in o.modifiers]
    h = o.hide_viewport
    o.hide_viewport = False
    for m, _ in keep:
        m.show_viewport = False
    bpy.context.view_layer.update()
    x = _co(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
    for m, v in keep:
        m.show_viewport = v
    o.hide_viewport = h
    return x


def _weights(o, rig):
    """share of every bone in every point, as Blender's Armature modifier takes them"""
    at = {b.name: i for i, b in enumerate(rig.pose.bones)}
    to = {g.index: at[g.name] for g in o.vertex_groups if g.name in at}
    W = np.zeros((len(o.data.vertices), len(at)))
    for v in o.data.vertices:
        for g in v.groups:
            if g.group in to:
                W[v.index, to[g.group]] += g.weight
    s = W.sum(1)
    W[s > 0] /= s[s > 0][:, None]
    return W


def _group(o, name):
    g = o.vertex_groups.get(name)
    m = np.zeros(len(o.data.vertices), bool)
    if g:
        for v in o.data.vertices:
            m[v.index] = any(q.group == g.index and q.weight > .01 for q in v.groups)
    return m


def _tris(me, x):
    """faces as triangles, four-sided ones along the shorter diagonal"""
    T = []
    for f in me.polygons:
        v = f.vertices
        if len(v) == 3:
            T.append(tuple(v))
            continue
        if len(v) == 4:
            a, b, c, d = v
            p, q = np.sum((x[a] - x[c]) ** 2), np.sum((x[b] - x[d]) ** 2)
            ac = p < q * .998 or (p < q * 1.002 and f.index % 2)
            T += [(a, b, c), (a, c, d)] if ac else [(a, b, d), (b, c, d)]
            continue
        T += [(v[0], v[i], v[i + 1]) for i in range(1, len(v) - 1)]
    return np.array(T, np.int32)


def _normals(x, t):
    n = np.cross(x[t[:, 1]] - x[t[:, 0]], x[t[:, 2]] - x[t[:, 0]])
    N = np.zeros_like(x)
    [np.add.at(N, t[:, i], n) for i in range(3)]
    return N / np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]


def _piece(c, keep, name, fine):
    """one part of the suit as an object of its own, cut finer; its bone weights and the picture on it come along"""
    import bmesh
    o = c.copy()
    o.data = c.data.copy()
    o.name = name
    c.users_collection[0].objects.link(o)
    b = bmesh.new()
    b.from_mesh(o.data)
    b.verts.ensure_lookup_table()
    bmesh.ops.delete(b, geom=[v for v in b.verts if not keep[v.index]], context='VERTS')
    b.to_mesh(o.data)
    b.free()
    o.data.update()
    [o.modifiers.remove(m) for m in list(o.modifiers)]
    if fine:
        m = o.modifiers.new('fine', 'SUBSURF')
        m.levels = m.render_levels = fine
        h = o.hide_viewport
        o.hide_viewport = False
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
            bpy.ops.object.modifier_apply(modifier='fine')
        o.hide_viewport = h
    return o


def paint(o, much):
    """the wardrobe's suits have folds painted on (people._folds, a relief in the material); real folds need only
    a trace of them. The old suit keeps its own material"""
    for s in o.material_slots:
        if not s.material:
            continue
        s.material = s.material.copy()
        for n in s.material.node_tree.nodes:
            if n.type == 'BUMP' and .008 < n.inputs['Distance'].default_value < .014:
                n.inputs['Distance'].default_value *= much


def _poses(rig, first, last, pre, settle, still=4, run=0):
    """matrices that carry points of the suit's pose into the scene, for every picture: [still] in the pose of the
    suit, [pre] on the way into the first pose, [settle] in it, [run] pictures of the movement at growing speed
    (from standstill to full speed, takes twice as long), then the film.
    Returns F x bones x 3 x 4 for points in the space of the skeleton, and the number of the first picture of the
    film (= first + run)"""
    import moves
    sc = bpy.context.scene
    now = sc.frame_current
    B = list(rig.pose.bones)
    at = {b.name: i for i, b in enumerate(B)}
    up = [at[b.parent.name] if b.parent else -1 for b in B]
    R = np.array([np.array(b.bone.matrix_local) for b in B])
    Ri = np.linalg.inv(R)
    P, M = [], []
    when = [first + run * ((i + 1) / (2 * run)) ** 2 for i in range(2 * run)] + list(range(first + run + 1,
            last + 1)) if run else list(range(first, last + 1))
    with moves.bones_only():
        for f in [first] * bool(run) + when:
            sc.frame_set(int(np.floor(f + 1e-6)), subframe=max(0.0, f - np.floor(f + 1e-6)))
            P.append([np.array(b.matrix) for b in B])
            M.append(np.array(rig.matrix_world))
        sc.frame_set(now)
    P, M = np.array(P), np.array(M)
    order = sorted(range(len(B)), key=lambda i: len(B[i].parent_recursive))
    q = lambda m: Matrix(m.tolist())
    A, M0 = P[0], M[0]
    hip = next(i for i in order if up[i] < 0)
    if run:
        P, M = P[1:], M[1:]
    rel = {}  # what every bone does itself, whatever made it do so
    for i in order:
        off = Ri[up[i]] @ R[i] if up[i] >= 0 else None
        m = np.linalg.inv(A[up[i]] @ off) @ A[i] if up[i] >= 0 else None
        l, r, s = q(m).decompose() if m is not None else q(A[i]).decompose()
        rel[i] = (off, l, r, s)
    l0, r0, _ = q(R[hip]).decompose()
    l1, r1, s1 = q(A[hip]).decompose()
    d = r1 @ r0.inverted()
    z = Quaternion((d.w, 0, 0, d.z))
    z = z.normalized() if z.magnitude > 1e-6 else Quaternion()
    r0 = z @ r0
    l0 = Vector((l1.x, l1.y, l0.z))
    out = []
    ease = [0.0] * still + [(lambda t: t * t * (3 - 2 * t))((i + 1) / pre) for i in range(pre)] + [1.0] * settle
    N = len(ease)
    for t in ease:
        G = np.empty_like(A)
        for i in order:
            off, l, r, s = rel[i]
            if i == hip:
                G[i] = np.array(Matrix.LocRotScale(l0.lerp(l1, t), r0.slerp(r1, t), s1))
                continue
            G[i] = (G[up[i]] @ off if up[i] >= 0
                else np.eye(4)) @ np.array(Matrix.LocRotScale(l * t if up[i] >= 0 else l,
                    Quaternion().slerp(r if r.w >= 0 else -r, t) if up[i] >= 0 else r, s))
        out.append(M0 @ G @ Ri)
    return np.concatenate([np.array(out), M[:, None] @ P @ Ri[None]])[:, :, :3], N + max(0, 2 * run - 1)


def _move(T, W, x):
    """points x (space of the skeleton) carried by the bones; T: bones x 3 x 4"""
    m = (W @ T.reshape(len(T), 12)).reshape(-1, 3, 4)
    return np.einsum('nij,nj->ni', m[:, :, :3], x) + m[:, :, 3]


def _rims(x, t):
    """all open edges: a list of point numbers for each, the highest first (collar, waistband)"""
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1)
    u, c = np.unique(e, axis=0, return_counts=True)
    e = u[c == 1]
    pts = np.unique(e)
    g = {i: i for i in pts}
    def top(i):
        while g[i] != i:
            g[i] = g[g[i]]
            i = g[i]
        return i
    for a, b in e:
        g[top(a)] = top(b)
    r = np.array([top(i) for i in pts])
    return sorted((pts[r == i] for i in np.unique(r)),
        key=lambda q: -(x[q, 2].mean() - .5 * abs(x[q, 0].mean()) - (9 if len(q) < 8 else 0)))


def _even(x, t, size, rounds=6, border=None):
    """the same surface with even triangles whose sides are about `size` long; open edges stay where they are. The
    wardrobe's meshes have needles in the armpits (measured: sides of .09 mm), on which no solver gets anywhere"""
    import bmesh
    tree = BVHTree.FromPolygons([Vector(v) for v in x], [tuple(map(int, q)) for q in t])
    b = bmesh.new()
    V = [b.verts.new(v) for v in x]
    for f in t:
        try:
            b.faces.new([V[i] for i in f])
        except ValueError:
            pass
    [b.verts.remove(v) for v in list(b.verts) if not v.link_faces]
    bmesh.ops.dissolve_degenerate(b, dist=size * 1e-4, edges=list(b.edges))
    bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 3])
    P = []
    for e in b.edges:
        if len(e.link_faces) == 1:
            p, q = (v.co for v in e.verts)
            n = max(1, int((q - p).length / size * 14))
            P += [p.lerp(q, i / n) for i in range(n + 1)]
    rim = KDTree(max(1, len(P)))
    [rim.insert(p, 0) for p in P]
    rim.balance()
    for r in range(rounds):
        L = [e for e in b.edges if e.calc_length() > 1.36 * size]  # 1 cut what is too long
        if L:
            bmesh.ops.bisect_edges(b, edges=L, cuts=1)
            bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 3], quad_method='BEAUTY',
                ngon_method='BEAUTY')
        for _ in range(12):  # 2 merge what is too short, never two neighbours at once
            used, M = set(), {}
            for e in sorted((e for e in b.edges if e.calc_length() < .70 * size), key=lambda e: e.calc_length()):
                v, w = e.verts
                if v in used or w in used:
                    continue
                bv, bw = v.is_boundary, w.is_boundary
                N1 = {q.other_vert(v) for q in v.link_edges}
                N2 = {q.other_vert(w) for q in w.link_edges}
                if (bv and bw and not e.is_boundary) or len(N1 & N2) != len(e.link_faces):
                    continue
                if bv and not bw:
                    M[w] = v
                else:
                    if bv == bw:
                        w.co = (v.co + w.co) / 2
                    M[v] = w
                used |= N1 | N2 | {v, w}
            if not M:
                break
            bmesh.ops.weld_verts(b, targetmap=M)
        for _ in range(3):  # 3 turn edges until no triangle is a needle
            n = 0
            for e in list(b.edges):
                if not e.is_valid or len(e.link_faces) != 2:
                    continue
                f, g = e.link_faces
                p = next(v for v in f.verts if v not in e.verts)
                q = next(v for v in g.verts if v not in e.verts)
                a, c = e.verts
                if p == q or any(q in k.verts for k in p.link_edges):
                    continue
                s = (a.co - p.co).angle(c.co - p.co, 0) + (a.co - q.co).angle(c.co - q.co, 0)
                if s > 3.1416 + .05 and f.normal.dot(g.normal) > .2:
                    try:
                        n += bmesh.utils.edge_rotate(e, False) is not None
                    except ValueError:
                        pass
            b.normal_update()
            if not n:
                break
        N = []  # 4 move points to the middle of their neighbours, along the surface
        for v in b.verts:
            if v.is_boundary:
                k = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                N.append(rim.find(v.co.lerp(sum(k, Vector()) / len(k), .5))[0].copy() if len(k) == 2
                    and (k[0] - v.co).angle(k[1] - v.co, 0) > 2.3 else v.co.copy())
                continue
            k = [e.other_vert(v).co for e in v.link_edges]
            d = sum(k, Vector()) / len(k) - v.co
            d -= v.normal * d.dot(v.normal)
            p, n, _, _ = tree.find_nearest(v.co + d * .7)
            N.append(p if p is not None and n.dot(v.normal) > .2 else v.co.copy())
        for v, c in zip(b.verts, N):
            v.co = c
        b.normal_update()
    bmesh.ops.dissolve_degenerate(b, dist=size * .02, edges=list(b.edges))
    bmesh.ops.triangulate(b, faces=[f for f in b.faces if len(f.verts) > 3])
    [b.verts.remove(v) for v in list(b.verts) if not v.link_faces]
    b.verts.index_update()
    X = np.array([v.co[:] for v in b.verts])
    T = np.array([[v.index for v in f.verts] for f in b.faces], np.int32)
    b.free()
    return X, T


def _bind(x, X, T):
    """every point x rides on the surface X, T: number of the triangle, place in it, height above the smooth surface"""
    from cloth_solve import ride
    tree = BVHTree.FromPolygons([Vector(v) for v in X], [tuple(map(int, q)) for q in T])
    I = np.empty(len(x), np.int32)
    B = np.empty((len(x), 3))
    for n, v in enumerate(x):
        p, _, i, _ = tree.find_nearest(Vector(v))
        a, b, c = X[T[i]]
        u, w, q = b - a, c - a, np.array(p) - a
        uu, uw, ww, qu, qw = u @ u, u @ w, w @ w, q @ u, q @ w
        D = max(uu * ww - uw * uw, 1e-20)
        f, g = (ww * qu - uw * qw) / D, (uu * qw - uw * qu) / D
        I[n] = i
        B[n] = np.clip((1 - f - g, f, g), 0, 1)
    B /= B.sum(1)[:, None]
    y, n = ride(X, T, I, B, np.zeros(len(x)))
    return I, B, np.einsum('ij,ij->i', x - y, n)


def _solid(o, dg, most=12000):
    """points in the scene and triangles of a thing that stands still; furniture of professionals has up to a
    million faces, `most` are enough to hold cloth"""
    e = o.evaluated_get(dg)
    n = len(e.data.polygons) if e.type == 'MESH' else 0
    m = None
    if n > 2 * most:
        m = o.modifiers.new('fewer', 'DECIMATE')
        m.ratio = most / n
        bpy.context.view_layer.update()
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = e.to_mesh()
    w = np.array(o.matrix_world)
    y = _co(me) @ w[:3, :3].T + w[:3, 3]
    t = _tris(me, y)
    e.to_mesh_clear()
    if m:
        o.modifiers.remove(m)
    return y, t


def _finer(y, t, lo, hi, size=.035):
    """triangles inside the box lo..hi, halved across their longest side until no side is longer than size; all
    others left out"""
    for _ in range(40):
        a = y[t]
        t = t[((a.max(1) > lo) & (a.min(1) < hi)).all(1)]
        a = y[t]
        l = np.linalg.norm(a - np.roll(a, -1, 1), axis=2)
        big = l.max(1) > size
        if not big.any():
            break
        k = l[big].argmax(1)
        r = np.arange(len(k))
        b = np.stack([t[big][r, (k + j) % 3] for j in range(3)], 1)
        m = len(y) + r
        y = np.concatenate([y, (y[b[:, 0]] + y[b[:, 1]]) / 2])
        t = np.concatenate([t[~big], np.stack([b[:, 0], m, b[:, 2]], 1), np.stack([m, b[:, 1], b[:, 2]], 1)])
    _, i, j = np.unique(np.round(y, 5), axis=0, return_index=True, return_inverse=True)
    t = j.reshape(-1)[t]
    return y[i], t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]


def _middles(y, t):
    """for every point the middle of the piece it belongs to"""
    g = np.arange(len(y))
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]]])
    while True:
        m = np.minimum(g[e[:, 0]], g[e[:, 1]])
        new = g.copy()
        np.minimum.at(new, e[:, 0], m)
        np.minimum.at(new, e[:, 1], m)
        new = new[new]
        if (new == g).all():
            break
        g = new
    c = np.zeros_like(y)
    for i in np.unique(g[t[:, 0]]):
        q = g == i
        c[q] = (y[q].min(0) + y[q].max(0)) / 2
    return c


def _give_way(x, t, W, poses, k, hand, room=.005, most=.04):
    """where belly and thigh, calf and thigh, arm and chest of a bent body sink into each other, real flesh gives
    way; here the hidden skin steps back half of the way, so that cloth between them has room. x: skin in the pose
    of the suit (space of the skeleton);
    hand: points of the hands, whose fingers may cross as they like. Returns the skin and the deepest place in metres"""
    N = _normals(x, t)
    used = np.unique(t[~hand[t].any(1)])
    deep = np.zeros(len(x))
    mid = x[t].mean(1)
    F = [tuple(map(int, q)) for q in t]
    for T in poses:
        y = _move(T, W, x)
        f = np.cross(y[t[:, 1]] - y[t[:, 0]], y[t[:, 2]] - y[t[:, 0]])
        f /= np.maximum(np.linalg.norm(f, axis=1), 1e-12)[:, None]
        tree = BVHTree.FromPolygons([Vector(v) for v in y], F)
        n = _normals(y, t)
        far = np.linalg.norm
        C = [i for i, j in tree.overlap(tree) if i < j and not hand[t[i]].any() and not hand[t[j]].any()
            and far(mid[i] - mid[j]) * k > .06]
        if not C:
            continue
        m = KDTree(len(C))
        [m.insert(Vector(y[t[i]].mean(0)), 0) for i in C]
        m.balance()
        for i in used:
            # only round the places where skin crosses skin
            if m.find(Vector(y[i]))[2] > .075:
                continue
            # a line outwards: out of a free place it meets the skin an even number of times, from inside an odd
            # number
            d = Vector(n[i])
            v = Vector(y[i])
            o, odd = v + d * .002, 0
            for _ in range(8):
                h = tree.ray_cast(o, d, .8)
                if h[0] is None:
                    break
                odd ^= 1
                o = h[0] + d * .0005
            if not odd:
                continue
            for p, _, j, q in sorted(tree.find_nearest_range(v, .10), key=lambda q: q[3]):
                # the nearest skin that is far away on the standing body and looks at this point: is the point behind
                # it?
                if np.linalg.norm(x[i] - mid[j]) * k > max(.09, 2.2 * q) and n[i] @ f[j] < -.1:
                    if (v - p).dot(Vector(f[j])) < .002:
                        deep[i] = max(deep[i], q + room)
                    break
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    q = deep.copy()
    # and its surroundings a little
    for _ in range(6):
        m = np.zeros(len(x))
        c = np.zeros(len(x))
        np.add.at(m, e[:, 0], q[e[:, 1]])
        np.add.at(c, e[:, 0], 1)
        q = np.maximum(deep, .4 * q + .6 * m / np.maximum(c, 1))
    return x - N * (np.minimum(q / 2, most) / k)[:, None], float(deep.max())


def _creases(x, t, W, poses, rings=1):
    """triangles in the bottom of a crease (armpit, groin, inside of the elbow): skin that goes through skin in
    one of the poses, and its neighbours. Cloth would be jammed there"""
    bad = np.zeros(len(t), bool)
    F = [tuple(map(int, q)) for q in t]
    for T in poses:
        y = _move(T, W, x)
        tree = BVHTree.FromPolygons([Vector(v) for v in y], F)
        P = np.array(tree.overlap(tree)).reshape(-1, 2)
        P = P[P[:, 0] < P[:, 1]]
        if len(P):
            P = P[~(t[P[:, 0]][:, :, None] == t[P[:, 1]][:, None, :]).any((1, 2))]
            bad[P.ravel()] = True
    for _ in range(rings):
        v = np.zeros(len(x), bool)
        v[t[bad]] = True
        bad |= v[t].any(1)
    return bad


def _lids(x, W, t, gone=None, dip=.012):
    """every opening of the skin gets a lid (wrists, neck, the top of a shoe): cloth that slips into an open arm
    is thrown out again some pictures later (seen: a shirt hopped up over the belly). gone: triangles that were
    taken out of a crease; there the lid dips inwards (by `dip`), so that it does not cut through the cloth.
    Returns points, their bone weights, triangles, and for every new point one old one"""
    e = {}
    inner = np.setdiff1d(np.unique(gone), np.unique(t)) if gone is not None and len(gone) else np.zeros(0, int)
    N = _normals(x, gone) if len(inner) else None
    for a, b, c in t.tolist():
        for u, v in ((a, b), (b, c), (c, a)):
            if (v, u) in e:
                del e[v, u]
            else:
                e[u, v] = 1
    go = {}
    for u, v in e:
        go.setdefault(u, []).append(v)
    X, Y, T, old = [], [], [], []
    while go:
        u = next(iter(go))
        loop = [u]
        while go.get(u):
            v = go[u].pop()
            if not go[u]:
                del go[u]
            if v == loop[0]:
                break
            loop.append(v)
            u = v
        else:
            go.pop(u, None)
        if len(loop) < 3:
            continue
        n = len(x) + len(X)
        c = x[loop].mean(0)
        w = W[loop].mean(0)
        if len(inner):
            j = inner[np.linalg.norm(x[inner] - c, axis=1) < 1.1 * np.linalg.norm(x[loop] - c, axis=1).max()]
            if len(j) > 2:
                m = N[j].mean(0)
                c = x[j].mean(0) - m / max(np.linalg.norm(m), 1e-9) * dip
                w = W[j].mean(0)
        X.append(c)
        Y.append(w)
        old.append(loop[0])
        T += [(loop[(i + 1) % len(loop)], loop[i], n) for i in range(len(loop))]
    if not X:
        return x, W, t, np.zeros(0, int)
    return np.concatenate([x, X]), np.concatenate([W, Y]), np.concatenate([t, np.array(T, t.dtype)]), np.array(old)


def _hull(x, ids):
    """closed simple shape around the points ids, as triangles of the same points"""
    import bmesh
    b = bmesh.new()
    L = b.verts.layers.int.new('n')
    V = []
    for i in ids:
        v = b.verts.new(x[i])
        v[L] = int(i)
        V.append(v)
    r = bmesh.ops.convex_hull(b, input=V, use_existing_faces=False)
    bmesh.ops.triangulate(b, faces=list(b.faces))
    b.normal_update()
    m = sum((v.co for v in V), Vector()) / len(V)
    T = []
    for f in b.faces:
        q = [v[L] for v in f.verts]
        T.append(q if (f.calc_center_median() - m).dot(f.normal) > 0 else q[::-1])
    b.free()
    return np.array(T, np.int32)


def _apart(x, t, over, gap, reach=.03, most=.035):
    """cloth points x that lie inside the surface `over` (points, triangles that look outwards) or nearer than gap
    are set outside of it, by at most `most`. Returns the points, how many were moved, how many triangles still go
    through"""
    y, f = over
    tree = BVHTree.FromPolygons([Vector(v) for v in y], [tuple(map(int, q)) for q in f])
    N = _normals(y, f)
    o = x
    x = x.copy()
    moved = np.zeros(len(x), bool)
    n = np.cross(y[f[:, 1]] - y[f[:, 0]], y[f[:, 2]] - y[f[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    F = [tuple(map(int, q)) for q in t]
    left = 0
    def near_enough():
        d = x - o
        l = np.linalg.norm(d, axis=1)
        x[:] = o + d * np.minimum(1, most / np.maximum(l, 1e-9))[:, None]
    for _ in range(3):
        for i, v in enumerate(x):
            p, _n, k, d = tree.find_nearest(Vector(v), reach)
            if p is None:
                continue
            m = Vector(N[f[k]].mean(0)).normalized()
            s = (Vector(v) - p).dot(m)
            # straight out, so that no two points fall together
            if s < gap:
                x[i] = np.array(Vector(v) + m * (gap - s))
                moved[i] = True
        near_enough()
    # points are outside now, but a corner of the body may still poke through the middle of a face
    for r in range(40):
        hit = np.array(BVHTree.FromPolygons([Vector(v) for v in x], F).overlap(tree)).reshape(-1, 2)
        left = len(np.unique(hit[:, 0]))
        if not left:
            break
        D = np.zeros_like(x)
        [np.add.at(D, t[hit[:, 0], c], n[hit[:, 1]]) for c in range(3)]
        l = np.linalg.norm(D, axis=1)
        i = np.where(l > 1e-6)[0]
        x[i] += D[i] / l[i][:, None] * gap * .7
        moved[i] = True
        near_enough()
    return x, int(moved.sum()), left


def _calm(x, t, low):
    """needles that came from pushing or cutting are relaxed: the points round every triangle thinner than `low`
    move towards their neighbours, those of a free edge along the edge. Returns points and how many triangles were
    too thin"""
    a = x[t]
    h = np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]),
        axis=1) / np.maximum(np.linalg.norm(a - np.roll(a, 1, 1), axis=2).max(1), 1e-9)
    bad = h < low
    if not bad.any():
        return x, 0
    # a point of the edge listens only to its neighbours on the edge
    u = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1)
    u, c = np.unique(u, axis=0, return_counts=True)
    rim = np.zeros(len(x), bool)
    rim[u[c == 1]] = True
    e = np.concatenate([u, u[:, ::-1]])
    k = np.r_[c, c] == 1
    e = e[~rim[e[:, 0]] | k]
    go = np.zeros(len(x), bool)
    go[t[bad]] = True
    for _ in range(2):
        m = np.zeros(len(x), bool)
        m[e[go[e[:, 1]]][:, 0]] = True
        go |= m
    x = x.copy()
    c = np.bincount(e[:, 0], minlength=len(x))
    for _ in range(6):
        M = np.zeros_like(x)
        np.add.at(M, e[:, 0], x[e[:, 1]])
        x[go] += .5 * (M[go] / np.maximum(c[go], 1)[:, None] - x[go])
    return x, int(bad.sum())


def _around(p):
    """length of a tight string around points of a plane"""
    p = p[np.lexsort((p[:, 1], p[:, 0]))]
    H = []
    for q in (p, p[::-1]):
        h = []
        for v in q:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (v[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (
                v[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(v)
        H += h[:-1]
    H = np.array(H)
    return float(np.linalg.norm(H - np.roll(H, -1, 0), axis=1).sum())


def _tailor(x, W, rig, k, cut, sleeve, ease):
    """the wardrobe's shirts are cut like a diving suit (measured: 100 cm at the chest, 92 at the waist, a woman's
    70). A real one hangs straight down from the chest and has wide sleeves. x in metres, pose of the suit;
    returns the cut and what was found"""
    names = [b.name for b in rig.pose.bones]
    J = lambda n: k * np.array(next(b for b in rig.data.bones if b.name.endswith(n)).head_local)
    arm = W[:, [i for i, n in enumerate(names) if 'Arm' in n or 'Hand' in n]].sum(1)
    y = x.copy()
    torso = arm < .35
    pit = J('LeftArm')[2] - .135
    Z = np.arange(x[torso, 2].min() + .01, pit + .02, .015)
    C, M = [], []
    for h in Z:
        q = x[torso & (np.abs(x[:, 2] - h) < .014)]
        C.append(_around(q[:, :2]) if len(q) > 12 else np.nan)
        M.append((q[:, :2].max(0) + q[:, :2].min(0)) / 2 if len(q) > 12 else (np.nan, np.nan))
    C, M = np.array(C), np.array(M)
    ok = np.isfinite(C)
    C = np.interp(Z, Z[ok], C[ok])
    M = np.stack([np.interp(Z, Z[ok], M[ok, i]) for i in (0, 1)], 1)
    chest = C[-2:].mean()
    f = 1 + cut * (np.maximum(chest / C, 1) - 1)
    # wider than the body, less and less towards the shoulders
    f = np.convolve(np.pad(f, 2, 'edge'), np.ones(5) / 5, 'valid') * (1 + ease)
    Z = np.r_[Z, Z[-1] + .13]
    f = np.r_[f, 1.0]
    M = np.concatenate([M, M[-1:]])
    C = np.r_[C, C[-1]]
    soft = np.clip((.5 - arm) / .3, 0, 1)
    i = np.where((soft > 0) & (x[:, 2] < Z[-1]))[0]
    e = np.interp(x[i, 2], Z, f)
    # a soft border to the sleeve, a hard one makes needles in the armpit
    c = np.stack([np.interp(x[i, 2], Z, M[:, j]) for j in (0, 1)], 1)
    y[i, :2] = x[i, :2] + (x[i, :2] - c) * ((e - 1) * soft[i])[:, None]
    for s in ('Left', 'Right'):
        a, b = J(s + 'Arm'), J(s + 'ForeArm')
        u = (b - a) / np.linalg.norm(b - a)
        q = W[:, [j for j, n in enumerate(names) if s in n and ('Arm' in n or 'Hand' in n)]].sum(1)
        i = np.where(q > .4)[0]
        t = (x[i] - a) @ u
        r = x[i] - a - t[:, None] * u
        y[i] += r * (sleeve * np.clip((t - .02) / .08, 0, 1) * np.clip((q[i] - .4) / .3, 0, 1))[:, None]
    return y, 'chest %.0f cm made %.0f, waist %.0f cm made %.0f' % (100 * chest, 100 * chest * (1 + ease),
        100 * C.min(), 100 * (C * f)[C.argmin()])


def _hem(x, W, rig, k, y, hull, gap, wide=1.06, high=.16):
    """makes room for the shoe in the trouser leg as real trousers do: a little wider all around (at most `wide`),
    and what is still in the way rides up on the instep. x, y in the space of the skeleton.
    Returns the cut (wider, full length), the same points lifted over the shoe, and words"""
    names = [b.name for b in rig.pose.bones]
    J = lambda n: np.array(next(b for b in rig.data.bones if b.name.endswith(n)).head_local)
    x = x.copy()
    up = x.copy()
    tree = BVHTree.FromPolygons([Vector(v) for v in y], [tuple(map(int, q)) for q in hull])
    most, top = 1.0, 0.0
    Zv = Vector((0, 0, 1))
    far = .30 / k
    for s in ('Left', 'Right'):
        a, b = J(s + 'Leg'), J(s + 'Foot')
        i = np.where((W[:,
                    [j for j, n in enumerate(names) if s in n and ('Leg' in n or 'Foot' in n or 'Toe' in n)]].sum(
                    1) > .5) & (x[:, 2] < a[2]))[0]
        if not len(i):
            continue
        c = b + (a - b) * ((x[i, 2] - b[2]) / (a[2] - b[2]))[:, None]
        r = x[i] - c
        l = np.linalg.norm(r, axis=1)
        need = np.ones(len(i))
        for j in range(len(i)):
            # from outside inwards, so that it does not matter whether the middle of the leg lies in the shaft
            h = tree.ray_cast(Vector(c[j] + r[j] / l[j] * far), Vector(-r[j] / l[j]), far)
            if h[0] is not None:
                need[j] = max(1, (far - h[3] + gap) / l[j])
        z = x[i, 2] * k
        Z = np.arange(z.min() - .01, z.max() + .01, .01)
        f = np.array([need[np.abs(z - q) < .02].max(initial=1.0) for q in Z])
        f = np.minimum(f, wide)
        K = np.hanning(9)[1:-1]
        f = np.maximum(f, np.convolve(np.pad(f, 3, 'edge'), K / K.sum(), 'valid'))
        x[i] = c + r * np.interp(z, Z, f)[:, None]
        most = max(most, float(f.max()))
        th = np.arctan2(r[:, 1], r[:, 0])
        z0 = x[i, 2].min()
        # u: 1 at the hem, 0 where the lifting ends
        u = np.clip(1 - (x[i, 2] - z0) * k / high, 0, 1)
        need = np.zeros(len(i))
        for j in np.where(u > .02)[0]:
            # is there shoe above this point?
            v = Vector(x[i[j]])
            h = tree.ray_cast(v + Zv * far, -Zv, far)
            if h[0] is not None:
                need[j] = (far - h[3] + gap) / max(u[j], .25)
        G = np.linspace(-np.pi, np.pi, 73)[:-1]
        L = np.array([need[np.abs((th - g + np.pi) % (2 * np.pi) - np.pi) < .22].max(initial=0.0) for g in G])
        L = np.minimum(L, .075 / k)
        K = np.hanning(11)[1:-1]
        L = np.maximum(L, np.convolve(np.pad(L, 4, 'wrap'), K / K.sum(), 'valid'))
        up[i] = x[i]
        up[i, 2] += np.interp(th, np.r_[G, G[0] + 2 * np.pi], np.r_[L, L[0]]) * u
        top = max(top, float(L.max()) * k)
    return x, up, 'trouser legs at the shoes %.0f %% wider, hem lifted by %.0f mm over the instep' % (
        100 * most - 100, 1000 * top)


TROUSERS = dict(jeans='denim', dark='denim', black='chino', khaki='chino', grey='chino', brown='chino')


def _colour(c):
    """which trousers people.make has given this suit"""
    return c.get('trousers', 'jeans')


def sew(p, first, last, file, parts=('shirt', 'trousers'), cell=.012, fine=1, cut=.9, ease=.08, sleeve=.10,
    loose=(.02, .02), fabric=('jersey', None), pre=36, settle=14, inside=.003, crease=True, hands=False, grip=.35,
    on=(), beside=(), painted=.8, more=(None, None), say=True):
    """collects cloth, body and movement in `file` (.npz) and puts the new clothes on the person. cell: side of
    the triangles it is computed with, in metres. on: what the person sits on or leans against (chair, sofa):
    cloth that is squeezed in between goes with the body, the rest lies on it.
    beside: other things the clothes may touch. Both stand still. hands=True: the hands push the cloth, too (hands
    that swing past the hips pinch the trousers; so only where a hand really holds cloth)"""
    t0 = time.time()
    sc = bpy.context.scene
    rig, c, k = p.rig, p.parts['clothes'], p.scale
    os.makedirs(os.path.dirname(os.path.abspath(file)), exist_ok=True)
    base = os.path.splitext(os.path.abspath(file))[0]
    g = islands(c.data)
    H = _co(c.data)[:, 2]
    neck = next(b for b in rig.data.bones if b.name.endswith('LeftArm')).head_local.z
    big = [i for i in np.unique(g) if (g == i).sum() > .1 * len(g)]
    kind = {i: 'shirt' if H[g == i].max() > .93 * neck else 'trousers' for i in big}
    note = []
    if len(big) == 1 and kind[big[0]] == 'shirt' and H[g == big[0]].min() < .45 * neck:
        raise ValueError('%s: shirt and trousers are one piece, take another suit' % c.name)
    if sum(v == 'shirt' for v in kind.values()) > 1 and 'shirt' in parts:
        raise ValueError("%s: a jacket over a shirt cannot be computed yet, take parts=('trousers',)" % c.name)
    O, X, W, T, S = {}, {}, {}, {}, {}
    tex = (Vector(c.data.texspace_location), Vector(c.data.texspace_size))
    L = np.array(rig.matrix_world.inverted() @ c.matrix_world)
    V = _co(c.data)
    where = {n: np.isin(g, [i for i in big if kind[i] == n]) for n in parts}
    trees = {}
    for n in parts:
        if not where[n].any():
            raise ValueError('%s has no %s of its own: %s' % (c.name, n, kind))
        trees[n] = KDTree(int(where[n].sum()))
        [trees[n].insert(Vector(v), 0) for v in V[where[n]]]
        trees[n].balance()
    ride_along = {n: where[n].copy() for n in parts}
    for i in np.unique(g):  # buttons, a belt: go with the garment they lie on
        if i in big:
            continue
        m = Vector(V[g == i].mean(0))
        n = min(parts, key=lambda n: trees[n].find(m)[2])
        ride_along[n] |= g == i
        note.append('a piece of %d points goes with the %s' % ((g == i).sum(), n))
    if 'shirt' in parts:
        t = _tris(c.data, V)
        q = _rims(V * k, t[where['shirt'][t[:, 0]]])[0]
        if np.ptp(V[q, 2]) * k > .25:
            raise ValueError(
                "%s: this shirt is open in front down to the hem, it would fly open; take a T-shirt, or parts=('trousers',)" % c.name)
    for n in parts:
        o = O[n] = _piece(c, ride_along[n], '%s_%s' % (p.name, n),
            fine if np.isscalar(fine) else fine[parts.index(n)])
        xv = _co(o.data) @ L[:3, :3].T + L[:3, 3]
        wv = _weights(o, rig)
        h = islands(o.data)
        u, m = np.unique(h, return_counts=True)
        tv = _tris(o.data, xv)
        tb = tv[np.isin(h[tv[:, 0]], u[m > .3 * m.max()])]
        X[n], T[n] = _even(xv, tb, (cell if np.isscalar(cell) else cell[parts.index(n)]) / k)
        I, B, _ = _bind(X[n], xv, tb)
        W[n] = (wv[tb[I]] * B[:, :, None]).sum(1)
        W[n] /= np.maximum(W[n].sum(1), 1e-9)[:, None]
        # S: what one sees and how it rides on what is computed
        S[n] = (xv, *_bind(xv, X[n], T[n]))
    # ---- a sleeve or a trouser leg that moves shows what is inside: arms and legs are there again some way up, the
    # wardrobe cuts them off right at the hem
    b = p.body
    Lb = np.array(rig.matrix_world.inverted() @ b.matrix_world)
    xb = _bare(b) @ Lb[:3, :3].T + Lb[:3, 3]
    m = next((m for m in b.modifiers if m.type == 'MASK' and m.name == 'Delete.' + c.name.split('.', 1)[-1]), None)
    if m:
        E = [(X[n][q],
                r / k) for n in parts for i, q in enumerate(_rims(X[n], T[n])) if len(q) > 7
            for r in [.045 if n == 'shirt' and not i else .16 if n == 'trousers' and i else .085 if n == 'shirt'
                and abs(X[n][q, 0].mean()) > .08 / k else 0] if r]
        old = _group(b, m.vertex_group)
        keep = np.zeros(len(xb), bool)
        for q, r in E:
            kd = KDTree(len(q))
            [kd.insert(Vector(v), 0) for v in q]
            kd.balance()
            keep[old] |= np.array([kd.find(Vector(v))[2] < r for v in xb[old]])
        g1 = b.vertex_groups.new(name='Under_cloth')
        g1.add([int(i) for i in np.where(old & ~keep)[0]], 1, 'REPLACE')
        m.vertex_group = g1.name
    # ---- the body it falls on: the whole skin (the visible one is cut away under the clothes) a little thinner where
    # nobody sees it, and the shoes
    skin = _group(b, 'body')
    tb = _tris(b.data, xb)
    tb = tb[skin[tb].all(1)]
    hidden = np.zeros(len(xb), bool)
    names = [q.name for q in rig.pose.bones]
    share = lambda w, *q: w[:, [i for i, n in enumerate(names) if any(a in n for a in q)]].sum(1)
    for m in b.modifiers:
        if m.type == 'MASK' and m.name.startswith('Delete'):
            hidden |= _group(b, m.vertex_group)
    xb = xb - _normals(xb, tb) * np.where(hidden, inside, -.0005)[:, None] / k
    Wb = _weights(b, rig)
    s = p.parts.get('shoes')
    skin_t, hull = tb, tb[:0]
    lift = 0
    gone = tb[:0]
    rub = np.where(share(Wb, 'Leg', 'Foot', 'Toe') > .5, .6 * grip, grip)
    # around the hem the shoe becomes a closed simple shape; higher up its shaft is thin and hidden and does not count
    if s is not None and 'trousers' in parts:
        foot = np.zeros(len(xb), bool)
        for m in b.modifiers:
            if m.type == 'MASK' and m.name.startswith('Delete.' + s.name.split('.', 1)[-1]):
                foot |= _group(b, m.vertex_group)
        tb = tb[~foot[tb].all(1)]
        Ls = np.array(rig.matrix_world.inverted() @ s.matrix_world)
        xs = _bare(s) @ Ls[:3, :3].T + Ls[:3, 3]
        ts = _tris(s.data, xs)
        zh = X['trousers'][:, 2].min()
        high = (xs[:, 2] > zh - .015 / k) & (xs[:, 2] < zh + .06 / k)
        hull = np.concatenate([np.empty((0, 3), np.int32)]
            + [_hull(xs, np.where(high & (xs[:, 0] * j > 0))[0]) for j in (1,
                    -1) if (high & (xs[:, 0] * j > 0)).sum() > 8])
        if len(hull):
            full, X['trousers'], words = _hem(X['trousers'], W['trousers'], rig, k, xs, hull, .004 / k)
            note.append(words)
            # how far the hem was lifted: the cloth itself keeps its length
            lift = X['trousers'] - full
        # the wardrobe hides the shaft from the hem upwards; a hem that moves would show the hole. So the shoe stays
        # as far up as it fits into the trouser leg
        tuck = _group(s, 'inside_trousers')
        if tuck.any():
            x, t = X['trousers'], T['trousers']
            leg = BVHTree.FromPolygons([Vector(v) for v in x], [tuple(map(int, q)) for q in t])
            NX = _normals(x, t)
            edge = np.zeros(len(x), bool)
            [edge.__setitem__(q, True) for q in _rims(x, t)]
            top = xs[:, 2].max() + 1
            for v in sorted(xs[tuck], key=lambda v: v[2]):
                q, _, i, _ = leg.find_nearest(Vector(v), .06 / k)
                if q is not None and not edge[t[i]].any() and (q - Vector(v)).dot(
                    Vector(NX[t[i]].mean(0))) * k < .003:
                    top = v[2]
                    break
            tuck &= xs[:, 2] > top - .004 / k
            q = s.vertex_groups.new(name='too_wide')
            q.add([int(i) for i in np.where(tuck)[0]], 1, 'REPLACE')
            m = next((m for m in s.modifiers if m.name == 'Tuck'), None)
            note.append('shoes shown up to %.0f cm' % (100 * k * min(top, xs[:, 2].max())))
            if m:
                m.vertex_group = q.name
        ts = ts[~tuck[ts].any(1)]
        skin_t = tb
        hull = hull + len(xb)
        tb = np.concatenate([tb, ts + len(xb), hull])
        xb = np.concatenate([xb, xs])
        Wb = np.concatenate([Wb, _weights(s, rig)])
        rub = np.r_[rub, np.full(len(xs), .15 * grip)]
    if not hands:
        tb = tb[~(share(Wb, 'Hand') > .5)[tb].any(1)]
    # ---- how the body moves; who walks already in the first picture gets a run-up
    settle = max(settle, 26) if on or beside else settle
    Q, skip = _poses(rig, first, last, pre, settle)
    run = 0
    i = np.unique(tb)[::7]
    fast = np.linalg.norm(_move(Q[skip + 1], Wb[i], xb[i]) - _move(Q[skip], Wb[i], xb[i]),
        axis=1).max() if len(Q) > skip + 1 else 0
    if fast > .012:
        run = min(12, sc.frame_start - first)
        if run < 4:
            run = 0
            note.append(
                'CAREFUL: in the first picture the body moves already with %.1f m/s; let the movement begin a second before the film' % (
                    fast * sc.render.fps))
        else:
            Q, skip = _poses(rig, first, last, pre, settle, run=run)
            first += run
            note.append('%d pictures of run-up, clothes are right from picture %d on' % (run, first))
    calm = skip - max(0, 2 * run - 1) - settle
    if crease:
        q, n = Q, skip
        q = [q[int(j)] for j in np.unique(np.linspace(n, len(q) - 1, 12).round())]
        deep = 0
        hand = share(Wb, 'Hand') > .3
        for _ in range(3):
            xb, m = _give_way(xb, skin_t, Wb, q, k, hand)
            deep = max(deep, m)
        m = (tb < len(b.data.vertices)).all(1)
        m[m] = _creases(xb, tb[m], Wb, q)
        note.append('%d triangles in deep creases bridged' % m.sum())
        gone = tb[m]
        tb = tb[~m]
        if deep > .005:
            note.append('the bent body sank %.0f mm into itself, now it gives way' % (1000 * deep))
    # ---- nothing may start inside something else; the shirt lies over the trousers (or in them, if the wardrobe has
    # it so)
    if len(parts) == 2:
        tree = BVHTree.FromPolygons([Vector(v) for v in X['trousers']], [tuple(map(int, q)) for q in T['trousers']])
        N = _normals(X['trousers'], T['trousers'])
        D = []
        for v in X['shirt'][X['shirt'][:, 2] < X['trousers'][:, 2].max()]:
            q, _, f, d = tree.find_nearest(Vector(v), .06)
            if q is not None:
                D.append((Vector(v) - q).dot(Vector(N[T['trousers'][f]].mean(0))))
        over = not D or np.median(D) > 0
        chain = ['trousers', 'shirt'] if over else ['shirt', 'trousers']
        note.append('shirt %s the trousers' % ('over' if over else 'tucked into'))
    else:
        chain = list(parts)
    # one after the other: inside a shoe the skin is nearer than the shoe
    below = [(xb, skin_t)] + ([(xb, hull)] if len(hull) else [])
    for i, n in enumerate(chain):
        R = [None] * len(below)
        for r in range(6):
            for q, l in enumerate(below):
                X[n], *R[q] = _apart(X[n], T[n], l, .0032 / k, reach=(.03, .05)[q] / k, most=.035 / k)
            y, m = _calm(X[n], T[n], .0028 / k)
            if r == 5 or not (m or sum(q[1] for q in R)):
                break
            X[n] = y
        note.append('%s: %d points set outside the body%s' % (n, max(q[0] for q in R),
                '' if not sum(q[1] for q in R) else ', %d faces still go through it' % sum(q[1] for q in R)))
        if i:
            X[n], *m = _apart(X[n], T[n], (X[chain[0]], T[chain[0]]), .003 / k, reach=.04, most=.035 / k)
            note.append('%d outside the %s%s' % (m[0], chain[0],
                    '' if not m[1] else ', %d faces still go through them' % m[1]))
    # ---- the cut, and what is held: collar and waistband by springs (400 N/m at the edge, nothing 5 cm below). Never
    # nailed (hold = -1): when the neck bends, skin and nails want the same place, and nothing can be solved any more
    # (76 unsolved pictures became 1)
    P = []
    cloth = []
    rest = []
    tri = []
    of = []
    hold = []
    shrink = []
    w = []
    ride = []
    n0 = v0 = t1 = 0
    for i, n in enumerate(parts):
        x, t = X[n] * k, T[n]
        r = _rims(x, t)[0]
        kd = KDTree(len(r))
        [kd.insert(Vector(x[j]), int(j)) for j in r]
        kd.balance()
        d = np.array([kd.find(Vector(v))[2] for v in x])
        u = np.clip(1 - d / .05, 0, 1)
        h = 400 * u ** 2
        w1 = ('shirt', 'trousers').index(n)
        ll = loose if np.isscalar(loose) else loose[w1]
        if n == 'shirt' and (cut or sleeve or ease):
            made, words = _tailor(x, W[n], rig, k, cut, sleeve, ease)
            note.append(words)
        else:
            made = x - lift * k
        for _ in range(6):
            made, m = _calm(made, t, .0028)
            if not m:
                break
        nv = len(S[n][0])
        stuff = fabric if isinstance(fabric, str) else fabric[w1] or TROUSERS.get(_colour(c), 'chino')
        P.append({'name': n, 'from': n0, 'to': n0 + len(x), 'see_from': v0, 'see_to': v0 + nv,
                'file': os.path.basename(base) + '_%s.pc2' % n, 'fabric': stuff, 'more': more[w1]})
        ride.append((S[n][1] + t1, S[n][2], S[n][3] * k))
        cloth.append(made)
        rest.append(x)
        tri.append(t + n0)
        of.append(np.full(len(t), i))
        hold.append(h)
        shrink.append(1 + ll * (1 - u[t].mean(1)))
        w.append(W[n])
        n0 += len(x)
        v0 += nv
        t1 += len(t)
    # cloth: the cut, rest: the same points on the body in the pose of the suit
    cloth, rest, tri, of, hold, shrink, w = map(np.concatenate, (cloth, rest, tri, of, hold, shrink, w))
    ride = [np.concatenate(q) for q in zip(*ride)]
    # ---- where all of it is in every picture
    start = _move(Q[0], w, rest / k)
    solid = []
    dg = bpy.context.evaluated_depsgraph_get()
    if on or beside:
        now = [_move(Q[j], w, rest / k) for j in (skip, (skip + len(Q)) // 2, len(Q) - 1)]
        fx = _move(Q[skip], Wb, xb)
        flesh = BVHTree.FromPolygons([Vector(v) for v in fx], [tuple(map(int, q)) for q in tb])
        fn = np.cross(fx[tb[:, 1]] - fx[tb[:, 0]], fx[tb[:, 2]] - fx[tb[:, 0]])
        fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-12)[:, None]
        cloud = KDTree(len(rest))
        [cloud.insert(Vector(v), 0) for v in now[0]]
        cloud.balance()
        squeezed = np.zeros(len(rest), bool)
        for q in (*on, *beside):
            y, t = _finer(*_solid(q, dg), now[0].min(0) - .12, now[0].max(0) + .12)
            near = np.array([cloud.find(Vector(v))[2] < .12 for v in y[t].mean(1)], bool)
            t = t[near]
            if not len(t):
                continue
            if q in on:
                tree = BVHTree.FromPolygons([Vector(v) for v in y], [tuple(map(int, g)) for g in t])
                N = _normals(y, t)
                for X1 in now:
                    for i, v in enumerate(X1):
                        p1, _, f1, d1 = tree.find_nearest(Vector(v), .06)
                        if p1 is not None and (Vector(v) - p1).dot(Vector(N[t[f1]].mean(0)).normalized()) < .012:
                            squeezed[i] = True
                t = t[np.array([(flesh.find_nearest(Vector(v), .035)[0] is None) for v in y[t].mean(1)], bool)]
            solid.append((y, t, q in on))
        hold[squeezed] = np.maximum(hold[squeezed], 60)
        note.append('%d points squeezed between body and seat' % squeezed.sum())
    held = np.where(hold != 0)[0]
    target = np.array([_move(q, w[held], rest[held] / k) for q in Q])
    near = np.zeros(len(xb), bool)
    # only the part of the body that a garment can reach
    for j in sorted({0, skip // 2, *range(skip, len(Q), max(1, (len(Q) - skip) // 8))}):
        kd = KDTree(len(rest[::3]))
        [kd.insert(Vector(v), 0) for v in _move(Q[j], w[::3], rest[::3] / k)]
        kd.balance()
        y = _move(Q[j], Wb, xb)
        near |= np.array([kd.find(Vector(v))[2] < .09 for v in y])
    use = near[tb].any(1)
    tb = tb[use]
    xb, Wb, tb, new = _lids(xb, Wb, tb, gone, .012 / k)
    rub = np.r_[rub, rub[new]]
    ids = np.unique(tb)
    new = np.full(len(xb), -1)
    new[ids] = np.arange(len(ids))
    tb = new[tb]
    body = np.array([_move(q, Wb[ids], xb[ids]) for q in Q], np.float32)
    rub = rub[ids]
    # while the person still stands the legs would stand in the seat. So the chair waits behind (a table in front)
    # until the person sits. Two ways in, each found by failures:
    # GROW: tiny, and larger and larger from the middle of each piece, pushes loose trousers outwards. For seats and
    # backs whose middle lies outside of the body.
    # CLOSE IN: full size, 5 cm further away on all sides, slides in and closes in from outside. For a bucket seat or
    # a sofa that surrounds the hips (its middle lies inside the body; growing there it would push from within). With
    # loose trousers it catches cloth in the hollow of the knee.
    # (Two computations, one without and one with the chair, mix up the tight folds when the cloth is handed over.)
    soft = lambda q: q * q * (3 - 2 * q)
    hip = next(i for i, n in enumerate(names) if n.endswith('Hips'))
    look = Q[skip][hip][:, :3] @ np.array([0, -1.0, 0])
    look = np.r_[look[:2], 0] / max(np.linalg.norm(look[:2]), 1e-6)
    rests = None
    own = [tuple(map(int, q)) for q in tb]
    when = sorted({*range(max(0, calm - 8), skip + 1),
            *np.linspace(skip, len(Q) - 1, 8).round().astype(int).tolist()}) if solid else []
    skins = {j: BVHTree.FromPolygons([Vector(v) for v in body[j]], own) for j in when}
    # away from where the body rests (thighs, back), not from the nearest skin: near the shins a seat would move up
    # and turn inside out
    if solid and squeezed.any():
        m = KDTree(int(squeezed.sum()))
        [m.insert(Vector(v), 0) for v in now[0][squeezed]]
        m.balance()
        v = _move(Q[skip], Wb, xb)
        near = np.array([m.find(Vector(q))[2] < .04 for q in v])
        t = skin_t[near[skin_t].any(1)]
        if len(t):
            rests = BVHTree.FromPolygons([Vector(q) for q in v], [tuple(map(int, q)) for q in t])
    for y, t, seat in solid:
        cm = _middles(y, t)
        mids, many = np.unique(np.round(cm[t[:, 0]], 4), axis=0, return_counts=True)
        inside = 0
        side = -look if seat else look
        for v, k_ in zip(mids, many):  # is the middle of this piece inside the body?
            q, _, f, d = flesh.find_nearest(Vector(v))
            if q is not None and (Vector(v) - q).dot(Vector(fn[f])) < .02:
                inside += k_
        if inside < .3 * many.sum() or not seat:
            way = lambda j: cm + (y - cm) * soft(min(1,
                    max(.1, (j - calm + 1) / (.6 * settle)))) + side * 3.0 * max(0, min(1, (calm - 1 - j) / 5))
            note.append('the seat grows into place')
        else:
            D = np.zeros_like(y)
            ok = np.zeros(len(y), bool)
            note.append('the seat surrounds the hips and closes in from outside')
            for n in np.unique(t):
                v = Vector(y[n])
                q, _, _, d = (rests or flesh).find_nearest(v, .28)
                if q is not None and d > 1e-5:
                    ok[n] = True
                    D[n] = np.array(v - q) / d * .05 * (1 - d / .28)
            # legs and foot rings of a chair stay out: they would pass through the feet on their way
            t = t[ok[t].all(1)]
            way = lambda j: y + D * (1 - soft(min(1, max(0, (j - calm + 1) / (.6 * settle))))) + side * 1.5 * min(1,
                max(0, (calm - j) / 8))
        if not len(t):
            continue
        F = [tuple(map(int, q)) for q in t]
        bad = np.zeros(len(t), bool)
        for j in when:  # what touches the skin at any moment of the way or of the film is no obstacle
            hit = BVHTree.FromPolygons([Vector(v) for v in way(j)], F).overlap(skins[j])
            bad[[q[0] for q in hit]] = True
        t = t[~bad]
        if not len(t):
            continue
        i = np.unique(t)
        new = np.full(len(y), -1)
        new[i] = np.arange(len(i))
        tb = np.concatenate([tb, new[t] + body.shape[1]])
        body = np.concatenate([body, np.array([way(j)[i] for j in range(len(Q))], np.float32)], 1)
        rub = np.r_[rub, np.full(len(i), grip)]
    fps = sc.render.fps / sc.render.fps_base
    I = dict(name=p.name, first=first, last=last, fps=fps, skip=skip, parts=P, seconds=[1 / fps] * len(Q))
    np.savez(file, info=json.dumps(I), rest=cloth, start=start, tri=tri.astype(np.int32),
        fabric_of=of.astype(np.int32), shrink=shrink, hold=hold, held=held, target=target, body=body,
        body_tri=tb.astype(np.int32), body_friction=rub, ride_tri=ride[0], ride_at=ride[1], ride_up=ride[2])
    # ---- the new clothes in the scene
    N = {}
    for q in P:
        o = N[q['name']] = O[q['name']]
        o.parent = None
        o.matrix_world = Matrix()
        o.data.vertices.foreach_set('co', (S[q['name']][0] * k).ravel())
        o.data.use_auto_texspace = False
        o.data.texspace_location = tex[0] * k
        o.data.texspace_size = tex[1] * k
        o.data.update()
        _folds(o, os.path.join(os.path.dirname(base), q['file']), first)
        paint(o, painted)
        p.parts[q['name']] = o
        p.new.append(o)
    if set(parts) >= set(kind.values()):
        c.hide_render = c.hide_viewport = True
    if say:
        print('SEWN %s: %s; body %d points, %d pictures before the film, %d in it; %.1f s. %s' % (p.name,
                ', '.join('%s %d points (%s)' % (q['name'], q['to'] - q['from'], q['fabric']) for q in P),
                body.shape[1], skip, last - first + 1, time.time() - t0, '; '.join(note)))
    return types.SimpleNamespace(file=os.path.abspath(file), parts=N, info=I, person=p)


def _folds(o, pc2, first):
    """the object takes its shape from the computed file: an ordinary Mesh Cache, no add-on"""
    m = o.modifiers.new('Folds', 'MESH_CACHE')
    m.cache_format = 'PC2'
    m.filepath = pc2
    m.interpolation = 'LINEAR'
    m.time_mode = 'FRAME'
    m.play_mode = 'SCENE'
    m.frame_start = first
    m = o.modifiers.new('round', 'SUBSURF')
    m.levels = 0
    m.render_levels = 1
    [setattr(f, 'use_smooth', True) for f in o.data.polygons]


def gusts(speed, direction=(1, 0, 0), rough=.45, seed=1, fps=24):
    """a natural wind: picture -> metres a second, stronger and weaker, turning a little"""
    import random
    r = random.Random(seed)
    d = Vector(direction).normalized()
    side = d.cross(Vector((0, 0, 1)))
    W = [(r.uniform(.12, .9), r.uniform(0, 6.3), r.uniform(.5, 1)) for _ in range(6)]
    n = sum(w[2] for w in W) ** .5
    def f(k):
        t = k / fps
        a = sum(m * np.sin(6.2832 * q * t + p) for q, p, m in W) / n
        b = sum(m * np.sin(6.2832 * q * .7 * t + p * 2.1) for q, p, m in W) / n
        return tuple(d * speed * max(.1, 1 + rough * a) + side * speed * rough * .5 * b)
    return f


def drape(o, first, last, file, held='Held', touch=(), wind=None, fabric='cotton', before=36, grip=.4, more=None,
    say=True):
    """any other thing made of cloth: tablecloth, curtain, flag, laundry, blanket. o: a mesh as it is cut, faces
    of 1 to 2 cm; the vertex group `held` (weight 1) stays where the object is, also when it moves; touch: things
    it falls on, still or moving;
    wind: metres a second as (x, y, z) or a function of the picture, see gusts(). `before`: pictures before the
    first one, in which it falls into place. Then solve() as with clothes"""
    t0 = time.time()
    sc = bpy.context.scene
    base = os.path.splitext(os.path.abspath(file))[0]
    os.makedirs(os.path.dirname(base), exist_ok=True)
    now = sc.frame_current
    [o.modifiers.remove(m) for m in list(o.modifiers) if m.name in ('Folds', 'round')]
    F = range(first - before, last + 1)
    X, B, dg = [], [], None
    def at(q):
        q = q.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = q.to_mesh()
        m = np.array(q.matrix_world)
        x = _co(me) @ m[:3, :3].T + m[:3, 3]
        t = _tris(me, x)
        q.to_mesh_clear()
        return x, t
    sc.frame_set(first)
    x0, t = at(o)
    solids = [at(q) for q in touch]
    g = o.vertex_groups.get(held)
    h = np.array([any(q.group == g.index and q.weight > .5 for q in v.groups)
            for v in o.data.vertices]) if g else np.zeros(len(x0), bool)
    if len(h) != len(x0):
        raise ValueError('%s: a modifier changes the number of points, apply it first' % o.name)
    moving = [q for q in (o,
            *touch) if q.animation_data or q.parent or q.constraints
        or any(m.type in ('ARMATURE', 'HOOK') for m in q.modifiers)]
    for f in F:
        if moving:
            sc.frame_set(max(f, first))
        X.append(at(o)[0] if o in moving else x0)
        B.append(np.concatenate([at(q)[0] if q in moving else s[0] for q, s in zip(touch, solids)]) if touch
            else np.zeros((0, 3)))
    sc.frame_set(now)
    n0 = np.cumsum([0] + [len(s[0]) for s in solids])
    bt = np.concatenate([s[1] + n for s, n in zip(solids, n0)]) if solids else np.zeros((0, 3), np.int32)
    hold = np.where(h, -1.0, 0)
    hi = np.where(h)[0]
    fps = sc.render.fps / sc.render.fps_base
    name = o.name
    I = dict(name=name, first=first, last=last, fps=fps, skip=before,
        parts=[{'name': name, 'from': 0, 'to': len(x0), 'file': os.path.basename(base) + '_%s.pc2' % name,
                'fabric': fabric, 'more': more}], jolt=.4, seconds=[1 / fps] * len(F),
        wind=[list(map(float, wind(f) if callable(wind) else wind)) for f in F] if wind else None)
    np.savez(file, info=json.dumps(I), rest=x0, start=X[0], tri=t.astype(np.int32),
        fabric_of=np.zeros(len(t), np.int32), shrink=np.ones(len(t)), hold=hold, held=hi,
        target=np.array([x[hi] for x in X]), body=np.array(B, np.float32), body_tri=bt.astype(np.int32),
        body_friction=np.full(len(B[0]), grip))
    o.parent = None
    o.animation_data_clear()
    o.matrix_world = Matrix()
    o.data.vertices.foreach_set('co', x0.ravel())
    o.data.update()
    _folds(o, base + '_%s.pc2' % name, first)
    if say:
        print('CLOTH %s: %d points (%s), %d held, touches %d things with %d points, %s; %.1f s' % (name, len(x0),
                fabric, h.sum(), len(touch), len(B[0]), 'wind' if wind else 'no wind', time.time() - t0))
    return types.SimpleNamespace(file=os.path.abspath(file), parts={name: o}, info=I)


def solve(s, card=False, minutes=10, threads=6, only=0):
    """computes what sew or drape has prepared. s: what they returned, or the name of the .npz. card=True: on the
    NVIDIA card, only one such run at a time and not beside a long render; it stops by itself after `minutes` or
    when the card gets full. only: the first pictures only. Returns the numbers of the run, None if it failed"""
    f = s if isinstance(s, str) else s.file
    moviekit.store('physika')  # says what to fetch if it is not there
    cmd = [moviekit.python(), '-u', moviekit.skill('people', 'scripts', 'cloth_solve.py'), f, '--device',
        'cuda' if card else 'cpu', '--threads', str(threads), '--max', str(minutes * 60 - 20)]
    cmd += ['--only', str(only)] if only else []
    env = moviekit.child_env()
    if card:
        env.pop('CUDA_VISIBLE_DEVICES', None)
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    print(r.stdout[-2500:] + r.stderr[-1500:])
    return json.load(open(os.path.splitext(f)[0] + '.json')) if r.returncode == 0 else None
