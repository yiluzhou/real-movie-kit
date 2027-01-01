"""Gives any animal mesh real hairs that lie like a real coat, follow the moving skin and give way under a hand.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, fur      # inside Blender
    S = fur.Skin(ob)                               # ob: mesh in its rest pose, one connected skin, metres
    flow = S.flow(dirs)                            # dirs: V x 3, roughly where the hair points at every vertex; is laid
                                                   # into the skin and combed smooth
    c = fur.coat("Coat", S, n=170000, length=L, flow=flow, lift=.3, colour=col, tip=.8)
                                                   # L, lift, colour, ...: one number, or one value for every vertex
    fur.coat("Undercoat", S, ..., lead=S.lead)     # a second layer that forms the same tufts
    fur.follow(c, ob)                              # the hairs move with the skin
    fur.give_way(c, ob, hand)                      # and make room for a hand (mesh object) that strokes it: they bend
                                                   # and lie under it; between the fingers they stand
    fur.thin(c, 3)                                 # every third hair, but thicker: an animal far away, a quick preview

What makes it a real coat and not a plush toy: three layers (coloured guard hairs, pale soft undercoat, short dense
fuzz); tufts that ALL layers share (lead=), hairs lean towards leaders about 6 mm apart; darker skin and roots;
length, direction and lift that change over the body. build_shiba.py shows the whole order for one animal.

All arrays are numpy. Colours are linear (scene) values. Nothing is random between two runs: every coat has a seed. A
hair follows the skin at its root AND at its tip (_tie): where the skin folds, a hair that only knows its root ends up
below the skin (seen: a bald patch on the neck of a sitting dog). Time for 945,000 hairs: .25 s a picture to follow, 1
to 3 s a picture to give way to a hand; no graphics card needed.
"""

# kit: runs=module card=no test=test_fur from=physika

import bpy, numpy as np
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def unit(a, eps=1e-9):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), eps)


class Skin:
    """what the hairs need to know about a mesh: points, triangles, normals, neighbours"""
    def __init__(s, ob):
        me = ob.data
        me.calc_loop_triangles()
        n = len(me.vertices)
        s.ob, s.n = ob, n
        s.P = np.empty(n * 3, np.float32)
        me.vertices.foreach_get('co', s.P)
        s.P = s.P.reshape(-1, 3).astype(float)
        s.T = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get('vertices', s.T)
        s.T = s.T.reshape(-1, 3)
        s.E = np.empty(len(me.edges) * 2, np.int32)
        me.edges.foreach_get('vertices', s.E)
        s.E = s.E.reshape(-1, 2)
        s.deg = np.maximum(np.bincount(s.E.ravel(), minlength=n), 1)
        s.normals()

    def normals(s):
        a, b, c = (s.P[s.T[:, i]] for i in range(3))
        f = np.cross(b - a, c - a)
        s.area = np.linalg.norm(f, axis=1) / 2
        N = np.zeros_like(s.P)
        for i in range(3):
            np.add.at(N, s.T[:, i], f)
        s.N = unit(N)

    def even(s, v, rounds=10, own=.5, keep=None):
        """smooth a value over the skin: every vertex takes on something of its neighbours; keep: vertices
        that stay as they are"""
        v = np.asarray(v, float).copy()
        first = v.copy()
        d = s.deg.reshape((-1,) + (1,) * (v.ndim - 1))
        for _ in range(rounds):
            q = np.zeros_like(v)
            np.add.at(q, s.E[:, 0], v[s.E[:, 1]])
            np.add.at(q, s.E[:, 1], v[s.E[:, 0]])
            v = own * v + (1 - own) * q / d
            if keep is not None:
                v[keep] = first[keep]
        return v

    def flat(s, d):
        return d - (d * s.N).sum(1, keepdims=True) * s.N

    def flow(s, dirs, rounds=25):
        d = unit(s.flat(unit(np.asarray(dirs, float))))
        for _ in range(rounds):
            d = unit(s.flat(s.even(d, 1)))
        return d

    def shrink(s, by):
        """draw the skin inwards (metres, one value per vertex), so that skin plus fur has the size the animal
        had without fur"""
        s.P = s.P - s.N * np.broadcast_to(by, (s.n,))[:, None]
        s.ob.data.vertices.foreach_set('co', s.P.astype(np.float32).ravel())
        s.ob.data.update()
        s.normals()

    def spread(s, n, weight, rng):
        """n places on the skin, more where weight (one value per vertex) is high: point, triangle, share of
        its three corners"""
        w = s.area * np.maximum(np.broadcast_to(weight, (s.n,))[s.T].mean(1), 0)
        t = rng.choice(len(s.T), n, p=w / w.sum())
        r = np.sqrt(rng.random(n))
        q = rng.random(n)
        b = np.stack([1 - r, r * (1 - q), r * q], 1)
        return (s.P[s.T[t]] * b[..., None]).sum(1), t, b

    def at(s, v, t, b):
        v = np.asarray(v, float)
        if v.ndim == 0:
            return np.full(len(t), float(v))
        return (v[s.T[t]] * (b if v.ndim == 1 else b[..., None])).sum(1)


def _near(P, centres):
    k = KDTree(len(centres))
    [k.insert(c, i) for i, c in enumerate(centres)]
    k.balance()
    return np.fromiter((k.find(p)[1] for p in P), np.int32, len(P))


def strands(S, n, length, flow, lift=.3, weight=1.0, points=6, seed=1, tuft=22, gather=.45, wild=.16, wave=.05,
    stray=.03, sag=0.0, uneven=.28, lead=None):
    """the hairs themselves: n x points x 3, and where they grow. lift: 0 lies flat, 1 stands up. tuft: hairs that
    gather at the tip, gather: how much. stray: share of hairs that do not obey"""
    g = np.random.default_rng(seed)
    p, t, b = S.spread(n, weight, g)
    N = unit(S.at(S.N, t, b))
    L = S.at(length, t, b) * (1 + uneven * (2 * g.random(n) - 1))
    f = S.at(flow, t, b)
    f = unit(f - (f * N).sum(1, keepdims=True) * N)
    lf = np.clip(S.at(lift, t, b), .02, .98)
    f = unit(f + wild * g.normal(size=(n, 3)))
    lf = np.clip(lf * (1 + .35 * g.normal(size=n)), .03, 1.0)
    bad = g.random(n) < stray
    lf[bad] = np.clip(lf[bad] + .35 * g.random(bad.sum()), 0, 1)
    f[bad] = unit(f[bad] + .5 * g.normal(size=(bad.sum(), 3)))
    f = unit(f - (f * N).sum(1, keepdims=True) * N)
    side = np.cross(N, f)
    s = np.linspace(0, 1, points)[None, :, None]
    up = lf[:, None, None]
    on = np.sqrt(1 - lf ** 2)[:, None, None]
    ph = 6.283 * g.random(n)[:, None, None]
    way = N[:, None] * up * (s - .42 * s ** 2) + f[:, None] * on * (.8 * s + .2 * s ** 2) + wave * side[:,
        None] * np.sin(4.2 * s + ph) * s
    Q = p[:, None] + L[:, None, None] * way
    Q[..., 2] -= (sag * L)[:, None] * s[..., 0] ** 2
    S.lead, near = None, None
    # tufts: every hair leans towards the leader nearest to it; layers that get the same leaders (lead=S.lead of the
    # first one) form the same tufts
    if tuft > 1 and np.any(gather):
        if lead is None:
            ci = g.choice(n, max(2, n // tuft), replace=False)
            lead = (p[ci], Q[ci], L[ci])
        lp, lq, ll = lead
        near = _near(p, lp)
        u = np.linspace(0, lq.shape[1] - 1, points)
        j = np.minimum(u.astype(int), lq.shape[1] - 2)
        v = (u - j)[None, :, None]
        lq = lq[:, j] * (1 - v) + lq[:, j + 1] * v
        w = np.broadcast_to(gather, (S.n,)) if np.ndim(gather) == 0 else np.asarray(gather, float)
        w = np.clip(S.at(w, t, b)[:, None, None] * s ** 1.1 * (.6 + .7 * g.random(n))[:, None, None], 0, .95)
        r = (L / np.maximum(ll[near], 1e-6))[:, None, None]
        goal = lp[near][:, None] + (lq[near] - lp[near][:, None]) * np.clip(r, .4, 1.4)
        Q = Q * (1 - w) + goal * w
        S.lead = lead
    S.near = near
    return Q, t, b, L


def _tie(cu, S, t, Q):
    """notes for every hair the triangle it grows on (i, r) and the one under its tip (j, q): where the skin
    folds, a hair that only knows its root ends up below the skin"""
    j = t.copy()
    if Q is not None:
        a, b, c = (S.P[S.T[:, i]] for i in range(3))
        fn = unit(np.cross(b - a, c - a))
        tree = BVHTree.FromPolygons([tuple(v) for v in S.P], [tuple(int(i) for i in f) for f in S.T])
        far = np.linalg.norm(Q[:, -1] - Q[:, 0], axis=1)
        for k, (p, d) in enumerate(zip(Q[:, -1], far)):
            h = tree.find_nearest(p, float(d) + .01)
            if h[2] is not None and fn[h[2]] @ fn[t[k]] > .35:
                j[k] = h[2]
    for tri, x, y in ((t, 'i', 'r'), (j, 'j', 'q')):
        for i in range(3):
            a = cu.attributes.new('%s%d' % (x, i), 'INT', 'CURVE')
            a.data.foreach_set('value', S.T[tri][:, i].astype(np.int32))
            a = cu.attributes.new('%s%d' % (y, i), 'FLOAT_VECTOR', 'CURVE')
            a.data.foreach_set('vector', S.P[S.T[tri][:, i]].astype(np.float32).ravel())


def coat(name, S, n, length, flow, lift=.3, colour=(.4, .2, .08), root=None, tip=.8, thick=.065e-3, material=None,
    vary=.16, end=.22, tufts=.10, **k):
    """hairs -> a hair object that can follow the skin. colour: linear r, g, b for every vertex; root: colour near
    the skin (default: paler); tip: how much darker the end is"""
    Q, t, b, L = strands(S, n, length, flow, **k)
    g = np.random.default_rng(k.get('seed', 1) + 500)
    K = Q.shape[1]
    col = np.broadcast_to(np.asarray(colour, float), (S.n, 3))
    c = S.at(col, t, b)
    d = S.at(
        np.broadcast_to(np.asarray(root if root is not None else .5 * col + .5 * np.maximum(col, (.42, .34, .24)),
                float), (S.n, 3)), t, b)
    h = np.exp(vary * g.normal(size=(n, 1))
        + (tufts * np.random.default_rng(77).normal(size=(len(S.lead[0]), 1))[S.near] if S.near is not None else 0))
    c = np.clip(c * h, .002, .95)
    d = np.clip(d * h, .002, .95)
    r = S.at(np.broadcast_to(np.asarray(thick, float), (S.n,)), t, b) * (.75 + .5 * g.random(n))
    R = r[:, None] * (1 - (1 - end) * np.linspace(0, 1, K)[None] ** 1.6)
    cu = bpy.data.hair_curves.new(name)
    cu.add_curves([K] * n)
    cu.attributes['position'].data.foreach_set('vector', Q.astype(np.float32).ravel())
    a = cu.attributes.get('radius') or cu.attributes.new('radius', 'FLOAT', 'POINT')
    a.data.foreach_set('value', R.astype(np.float32).ravel())
    for nm, v in (('coat', c), ('undercoat', d)):
        a = cu.attributes.new(nm, 'FLOAT_COLOR', 'CURVE')
        a.data.foreach_set('color', np.c_[v, np.ones(n)].astype(np.float32).ravel())
    a = cu.attributes.new('tip', 'FLOAT', 'CURVE')
    a.data.foreach_set('value', S.at(np.broadcast_to(np.asarray(tip, float), (S.n,)), t, b).astype(np.float32))
    _tie(cu, S, t, Q)
    cu.materials.append(material or hair_material())
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    return o


def lines(name, S, Q, radius, material, end=.15):
    """single long hairs (whiskers) given point by point: n x points x 3, the first point on or near the skin"""
    Q = np.asarray(Q, float)
    n, K, _ = Q.shape
    k = KDTree(len(S.T))
    C = S.P[S.T].mean(1)
    [k.insert(c, i) for i, c in enumerate(C)]
    k.balance()
    t = np.array([k.find(q[0])[1] for q in Q])
    cu = bpy.data.hair_curves.new(name)
    cu.add_curves([K] * n)
    cu.attributes['position'].data.foreach_set('vector', Q.astype(np.float32).ravel())
    a = cu.attributes.get('radius') or cu.attributes.new('radius', 'FLOAT', 'POINT')
    a.data.foreach_set('value',
        (np.broadcast_to(radius, (n,))[:,
                None] * (1 - (1 - end) * np.linspace(0, 1, K)[None])).astype(np.float32).ravel())
    _tie(cu, S, t, None)
    cu.materials.append(material)
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    return o


def hair_material(name='Fur', rough=.52, radial=.62, plain=None, shine=1.38):
    """colour out of the hairs themselves: undercoat colour at the skin, coat colour from the middle on, a darker
    tip. plain: one colour (whiskers)"""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    T = m.node_tree
    N, L = T.nodes, T.links
    N.clear()
    out = N.new('ShaderNodeOutputMaterial')
    h = N.new('ShaderNodeBsdfHairPrincipled')
    h.model = 'CHIANG'
    h.parametrization = 'COLOR'
    L.new(h.outputs[0], out.inputs[0])
    h.inputs['Roughness'].default_value = rough
    h.inputs['Radial Roughness'].default_value = radial
    h.inputs['Random Roughness'].default_value = .25
    h.inputs['Coat'].default_value = .0
    # animal hair is duller than a woman's: with 1.55 the back turned white in the sun (measured against photos)
    h.inputs['IOR'].default_value = shine
    if plain is not None:
        h.inputs['Color'].default_value = (*plain, 1)
        return m
    I = N.new('ShaderNodeHairInfo')
    at = {}
    for q in ('coat', 'undercoat', 'tip'):
        a = N.new('ShaderNodeAttribute')
        a.attribute_name = q
        at[q] = a
    def ramp(a, b):
        r = N.new('ShaderNodeMapRange')
        r.interpolation_type = 'SMOOTHSTEP'
        r.inputs['From Min'].default_value = a
        r.inputs['From Max'].default_value = b
        L.new(I.outputs['Intercept'], r.inputs['Value'])
        return r.outputs[0]
    def mix(f, a, b, how='MIX'):
        x = N.new('ShaderNodeMix')
        x.data_type = 'RGBA'
        x.blend_type = how
        x.clamp_factor = True
        L.new(f, x.inputs[0])
        L.new(a, x.inputs[6])
        (L.new(b, x.inputs[7]) if hasattr(b, 'links') else setattr(x.inputs[7], 'default_value', b))
        return x.outputs[2]
    c = mix(ramp(.10, .55), at['undercoat'].outputs['Color'], at['coat'].outputs['Color'])
    d = N.new('ShaderNodeVectorMath')
    d.operation = 'SCALE'
    L.new(at['coat'].outputs['Color'], d.inputs[0])
    L.new(at['tip'].outputs['Fac'], d.inputs['Scale'])
    c = mix(ramp(.62, 1.0), c, d.outputs[0])
    L.new(c, h.inputs['Color'])
    return m


def _group():
    """moves every hair with the triangle it grows on (place and turn), no uv map needed"""
    g = bpy.data.node_groups.get('FurFollow')
    if g:
        return g
    g = bpy.data.node_groups.new('FurFollow', 'GeometryNodeTree')
    f = g.interface
    f.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    f.new_socket('Skin', in_out='INPUT', socket_type='NodeSocketObject')
    f.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = g.nodes, g.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    oi = N.new('GeometryNodeObjectInfo')
    oi.transform_space = 'RELATIVE'
    L.new(gi.outputs['Skin'], oi.inputs['Object'])
    pos = N.new('GeometryNodeInputPosition')
    def named(nm, t):
        a = N.new('GeometryNodeInputNamedAttribute')
        a.data_type = t
        a.inputs['Name'].default_value = nm
        return a.outputs['Attribute']
    def vm(op, a, b=None):
        m = N.new('ShaderNodeVectorMath')
        m.operation = op
        L.new(a, m.inputs[0])
        if b is not None:
            L.new(b, m.inputs[1])
        return m.outputs[0]
    def frame(p0, p1, p2):
        e = vm('NORMALIZE', vm('SUBTRACT', p1, p0))
        n = vm('NORMALIZE', vm('CROSS_PRODUCT', e, vm('SUBTRACT', p2, p0)))
        r = N.new('FunctionNodeAxesToRotation')
        r.primary_axis = 'Z'
        r.secondary_axis = 'X'
        L.new(n, r.inputs[0])
        L.new(e, r.inputs[1])
        return r.outputs[0]
    def keep(v, t):  # worked out once for every hair, not for each of its points: six times less work
        e = N.new('GeometryNodeFieldOnDomain')
        e.data_type = t
        e.domain = 'CURVE'
        L.new(v, e.inputs[0])
        return e.outputs[0]
    def carried(x, y):  # where the points of a hair would be if it were glued to one triangle
        P = []
        for i in range(3):
            s = N.new('GeometryNodeSampleIndex')
            s.data_type = 'FLOAT_VECTOR'
            s.domain = 'POINT'
            L.new(oi.outputs['Geometry'], s.inputs['Geometry'])
            L.new(pos.outputs[0], s.inputs['Value'])
            L.new(named('%s%d' % (x, i), 'INT'), s.inputs['Index'])
            P.append(s.outputs[0])
        R = [named('%s%d' % (y, i), 'FLOAT_VECTOR') for i in range(3)]
        inv = N.new('FunctionNodeInvertRotation')
        L.new(frame(*R), inv.inputs[0])
        q = N.new('FunctionNodeRotateRotation')
        q.rotation_space = 'GLOBAL'
        L.new(inv.outputs[0], q.inputs[0])
        L.new(frame(*P), q.inputs[1])
        turn = keep(q.outputs[0], 'QUATERNION')
        r0 = keep(R[0], 'FLOAT_VECTOR')
        p0 = keep(P[0], 'FLOAT_VECTOR')
        a = N.new('FunctionNodeRotateVector')
        L.new(vm('SUBTRACT', pos.outputs[0], r0), a.inputs[0])
        L.new(turn, a.inputs[1])
        return vm('ADD', a.outputs[0], p0)
    f = N.new('GeometryNodeSplineParameter')
    e = N.new('ShaderNodeMath')
    e.operation = 'POWER'
    L.new(f.outputs['Factor'], e.inputs[0])
    e.inputs[1].default_value = 1.4
    m = N.new('ShaderNodeMix')
    m.data_type = 'VECTOR'
    L.new(e.outputs[0], m.inputs[0])
    L.new(carried('i', 'r'), m.inputs[4])
    L.new(carried('j', 'q'), m.inputs[5])
    sp = N.new('GeometryNodeSetPosition')
    L.new(gi.outputs['Geometry'], sp.inputs['Geometry'])
    L.new(m.outputs[1], sp.inputs['Position'])
    L.new(sp.outputs[0], go.inputs[0])
    return g


def follow(o, skin):
    m = o.modifiers.new('Follow', 'NODES')
    m.node_group = _group()
    for it in m.node_group.interface.items_tree:
        if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == 'Skin':
            m[it.identifier] = skin
    return o


def _press_group():
    """a hand (or a head, a blanket, a leash) presses the fur down: every hair that would go into it bends to the
    side it is combed to and lies under it, as long as it was. Between the fingers it stands up"""
    g = bpy.data.node_groups.get('FurPress')
    if g:
        return g
    g = bpy.data.node_groups.new('FurPress', 'GeometryNodeTree')
    f = g.interface
    f.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    f.new_socket('Skin', in_out='INPUT', socket_type='NodeSocketObject')
    f.new_socket('Hand', in_out='INPUT', socket_type='NodeSocketObject')
    q = f.new_socket('Gap', in_out='INPUT', socket_type='NodeSocketFloat')
    q.default_value = .0008
    q = f.new_socket('Flat', in_out='INPUT', socket_type='NodeSocketFloat')
    q.default_value = .0015
    f.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = g.nodes, g.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    pos = N.new('GeometryNodeInputPosition').outputs[0]
    BELOW, REACH = .025, .10
    def put(v, s):
        L.new(v, s) if hasattr(v, 'links') else setattr(s, 'default_value', v)
    def m(op, *a):
        n = N.new('ShaderNodeMath')
        n.operation = op
        [put(v, n.inputs[i]) for i, v in enumerate(a)]
        return n.outputs[0]
    def v(op, a, b=None, k=None):
        n = N.new('ShaderNodeVectorMath')
        n.operation = op
        put(a, n.inputs[0])
        if b is not None:
            put(b, n.inputs[1])
        if k is not None:
            put(k, n.inputs['Scale'])
        return n.outputs[1] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else n.outputs[0]
    def once(x, t):
        e = N.new('GeometryNodeFieldOnDomain')
        e.data_type = t
        e.domain = 'CURVE'
        L.new(x, e.inputs[0])
        return e.outputs[0]
    def thing(nm):
        o = N.new('GeometryNodeObjectInfo')
        o.transform_space = 'RELATIVE'
        L.new(gi.outputs[nm], o.inputs['Object'])
        return o.outputs['Geometry']
    def corner(i):
        a = N.new('GeometryNodeInputNamedAttribute')
        a.data_type = 'INT'
        a.inputs['Name'].default_value = 'i%d' % i
        s = N.new('GeometryNodeSampleIndex')
        s.data_type = 'FLOAT_VECTOR'
        s.domain = 'POINT'
        L.new(skin, s.inputs['Geometry'])
        L.new(pos, s.inputs['Value'])
        L.new(a.outputs['Attribute'], s.inputs['Index'])
        return s.outputs[0]
    skin, hand = thing('Skin'), thing('Hand')
    P = [corner(i) for i in range(3)]
    up = once(v('NORMALIZE', v('CROSS_PRODUCT', v('SUBTRACT', P[1], P[0]), v('SUBTRACT', P[2], P[0]))),
        'FLOAT_VECTOR')
    c = N.new('GeometryNodePointsOfCurve')
    first = N.new('GeometryNodeSampleIndex')
    first.data_type = 'FLOAT_VECTOR'
    first.domain = 'POINT'
    L.new(gi.outputs['Geometry'], first.inputs['Geometry'])
    L.new(pos, first.inputs['Value'])
    L.new(c.outputs['Point Index'], first.inputs['Index'])
    root = once(first.outputs[0], 'FLOAT_VECTOR')
    e = N.new('GeometryNodePointsOfCurve')
    last = N.new('GeometryNodeSampleIndex')
    last.data_type = 'FLOAT_VECTOR'
    last.domain = 'POINT'
    L.new(gi.outputs['Geometry'], last.inputs['Geometry'])
    L.new(pos, last.inputs['Value'])
    e.inputs['Sort Index'].default_value = -1
    L.new(e.outputs['Point Index'], last.inputs['Index'])
    tip = once(last.outputs[0], 'FLOAT_VECTOR')
    way = v('SUBTRACT', tip, root)
    long_ = v('LENGTH', way)
    # how high the hair stands over the skin
    high = m('MAXIMUM', v('DOT_PRODUCT', way, up), .0005)
    def look(d, deep):  # how far it is to the hand from below the skin along d
        r = N.new('GeometryNodeRaycast')
        r.mapping = 'NEAREST'
        put(hand, r.inputs['Target Geometry'])
        L.new(v('SUBTRACT', root, v('SCALE', d, k=deep)), r.inputs['Source Position'])
        L.new(d, r.inputs['Ray Direction'])
        r.inputs['Ray Length'].default_value = REACH
        return r.outputs['Is Hit'], m('SUBTRACT', r.outputs['Hit Distance'], deep)
    h1, d1 = look(up, BELOW)
    lean = v('NORMALIZE', way)
    h2, d2 = look(lean, .002)
    s = N.new('GeometryNodeSwitch')
    s.input_type = 'FLOAT'
    L.new(h1, s.inputs[0])
    s.inputs[1].default_value = 9
    L.new(d1, s.inputs[2])
    room = s.outputs[0]
    # above the root, or in the way of a hair that leans over
    s = N.new('GeometryNodeSwitch')
    s.input_type = 'FLOAT'
    hit = N.new('FunctionNodeBooleanMath')
    hit.operation = 'AND'
    L.new(h2, hit.inputs[0])
    c2 = N.new('FunctionNodeCompare')
    c2.data_type = 'FLOAT'
    c2.operation = 'LESS_THAN'
    L.new(d2, c2.inputs[0])
    L.new(long_, c2.inputs[1])
    L.new(c2.outputs[0], hit.inputs[1])
    L.new(hit.outputs[0], s.inputs[0])
    s.inputs[1].default_value = 9
    L.new(m('MULTIPLY', d2, v('DOT_PRODUCT', lean, up)), s.inputs[2])
    room = m('MINIMUM', room, s.outputs[0])
    room = m('MAXIMUM', m('SUBTRACT', room, gi.outputs['Gap']), gi.outputs['Flat'])
    k = once(m('MINIMUM', m('DIVIDE', room, high), 1.0), 'FLOAT')
    d = v('SUBTRACT', pos, root)
    dn = v('DOT_PRODUCT', d, up)
    flat = v('SUBTRACT', d, v('SCALE', up, k=dn))
    dn2 = m('MULTIPLY', dn, k)
    lf = v('LENGTH', flat)
    side = once(v('NORMALIZE', v('CROSS_PRODUCT', up, (.3, .8, .52))), 'FLOAT_VECTOR')
    want = m('SQRT', m('MAXIMUM', m('SUBTRACT', m('POWER', v('LENGTH', d), 2.0), m('POWER', dn2, 2.0)), 0.0))
    ahead = v('NORMALIZE', v('ADD', flat, v('SCALE', side, k=1e-5)))
    new = v('ADD', root, v('ADD', v('SCALE', ahead, k=want), v('SCALE', up, k=dn2)))
    less = N.new('FunctionNodeCompare')
    less.data_type = 'FLOAT'
    less.operation = 'LESS_THAN'
    L.new(k, less.inputs[0])
    less.inputs[1].default_value = .999
    def told_early():
        n = N.new('GeometryNodeInputNamedAttribute')
        n.data_type = 'BOOLEAN'
        n.inputs['Name'].default_value = 'pressed'
        return n.outputs['Attribute']
    sp = N.new('GeometryNodeSetPosition')
    L.new(gi.outputs['Geometry'], sp.inputs['Geometry'])
    both = N.new('FunctionNodeBooleanMath')
    both.operation = 'AND'
    L.new(less.outputs[0], both.inputs[1])
    L.new(told_early(), both.inputs[0])
    L.new(both.outputs[0], sp.inputs['Selection'])
    L.new(new, sp.inputs['Position'])
    def noted(geo, x, nm, t):
        n = N.new('GeometryNodeStoreNamedAttribute')
        n.data_type = t
        n.domain = 'POINT'
        L.new(geo, n.inputs['Geometry'])
        n.inputs['Name'].default_value = nm
        put(x, n.inputs['Value'])
        return n.outputs[0]
    def told(nm, t):
        n = N.new('GeometryNodeInputNamedAttribute')
        n.data_type = t
        n.inputs['Name'].default_value = nm
        return n.outputs['Attribute']
    # only hairs that could reach the hand at all
    prox = N.new('GeometryNodeProximity')
    prox.target_element = 'FACES'
    L.new(hand, prox.inputs[0])
    L.new(root, next(i for i in prox.inputs if i.name in ('Sample Position', 'Source Position')))
    near = N.new('FunctionNodeCompare')
    near.data_type = 'FLOAT'
    near.operation = 'LESS_THAN'
    L.new(prox.outputs['Distance'], near.inputs[0])
    L.new(m('ADD', long_, .004), near.inputs[1])
    touched = once(near.outputs[0], 'BOOLEAN')
    geo = gi.outputs['Geometry']
    inp = noted(noted(noted(geo, touched, 'pressed', 'BOOLEAN'), up, 'press_up', 'FLOAT_VECTOR'), root, 'press_root',
        'FLOAT_VECTOR')
    L.new(inp, sp.inputs['Geometry'])
    last_geo = sp.outputs[0]
    # a hair that lies flat runs on to places where the hand is lower still: every point looks up once more for
    # itself, and once more after that
    for turn in range(2):
        u, r = told('press_up', 'FLOAT_VECTOR'), told('press_root', 'FLOAT_VECTOR')
        h = v('DOT_PRODUCT', v('SUBTRACT', pos, r), u)
        base = v('SUBTRACT', pos, v('SCALE', u, k=h))
        q = N.new('GeometryNodeRaycast')
        q.mapping = 'NEAREST'
        L.new(hand, q.inputs['Target Geometry'])
        L.new(v('SUBTRACT', base, v('SCALE', u, k=BELOW)), q.inputs['Source Position'])
        L.new(u, q.inputs['Ray Direction'])
        q.inputs['Ray Length'].default_value = REACH
        free = m('MAXIMUM', m('SUBTRACT', m('SUBTRACT', q.outputs['Hit Distance'], BELOW), gi.outputs['Gap']),
            m('MULTIPLY', gi.outputs['Flat'], .3))
        s = N.new('GeometryNodeSwitch')
        s.input_type = 'FLOAT'
        L.new(q.outputs['Is Hit'], s.inputs[0])
        s.inputs[1].default_value = 9
        L.new(free, s.inputs[2])
        w = N.new('GeometryNodeSetPosition')
        L.new(last_geo, w.inputs['Geometry'])
        L.new(told('pressed', 'BOOLEAN'), w.inputs['Selection'])
        L.new(v('ADD', base, v('SCALE', u, k=m('MINIMUM', h, s.outputs[0]))), w.inputs['Position'])
        last_geo = w.outputs[0]
    L.new(last_geo, go.inputs[0])
    return g


def give_way(o, skin, hand, gap=.0008, flat=.0015):
    """the fur o makes room for `hand` (a mesh object: a hand, a whole person, a blanket). After follow(). gap:
    air between hair and hand, flat: how thin the pressed coat can get (metres)"""
    m = o.modifiers.new('Press ' + hand.name[:40], 'NODES')
    m.node_group = _press_group()
    for it in m.node_group.interface.items_tree:
        if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name in ('Skin', 'Hand', 'Gap', 'Flat'):
            m[it.identifier] = dict(Skin=skin, Hand=hand, Gap=gap, Flat=flat)[it.name]
    return m


def thin(o, k):
    """only every k-th hair, but thicker: for an animal far away or a quick preview. Cannot be undone in this program"""
    c = o.data
    n = len(c.curves)
    k = int(k)
    if k < 2 or n < 400:
        return
    c.remove_curves(indices=[i for i in range(n) if i % k])
    r = c.attributes['radius'].data
    a = np.empty(len(r), np.float32)
    r.foreach_get('value', a)
    r.foreach_set('value', a * k ** .5)
