"""Dirt and wear for any material, as finger marks, scratches, dust with lint, grime at a handle, chipped paint.

Photographed marks change the shine, not the colour: that is the difference to clouds of noise painted into the colour,
which look like marble.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, dirt
    dirt.dress(material, fingers=.35, smear=.25, scratches=.3, dust=.4)      # one call, any Principled material: our
                                                                             # own, pbr(), scanned things
    dirt.grip(door, (.31, -.02, .62), look="y")                              # hands round the handle: first the place
    dirt.dress(paint, grip=.35)                                              # (in the door's own metres), then the
                                                                             # material
    dirt.edges(door); dirt.dress(paint, chips=.5, layers=((142, 150, 128), (214, 210, 198), (128, 98, 68)))
                                                                             # older coat, primer, bare wood
    dirt.dress_all(objects, dust=.25)                                        # every material of these things, once
    dirt.hang(cabinet_door, seed=3)                                          # a little off and not quite shut

    fingers, smear     change only the gloss: seen where light mirrors, not as stains
    scratches          hairlines, only relief
    dust               lies on what looks up, thicker at a flat angle, with grains, lint and hairs in real size. It lies
                       over the surface: also on metal and glass
    grip               0 to 1, how greasy round the handle. .30 to .40 looks right; .80 reads as scorched. polish < 0:
                       grease makes it shine (wood), > 0: duller (enamel)
    chips              0 to 1; needs edges(). Rings: top coat, older coat, primer, wood; most at the edges, `depth`
                       millimetres deep
    blotch             slow change of colour and gloss inside one surface
    size               1 for real size; .5 makes all marks half as large (a doll's house)

Call dress() once for each material, after its colour is ready. What is left at 0 costs nothing. Marks move from
object to object, so two chairs of one material do not carry the same finger. Good numbers: dust .1 used daily, .4 a
shelf, .7 a radiator; chips .25 to .4 for an old kitchen; fingers .3 to .55.

edges() measures to the outer box: right for doors, boards, drawers, wrong for round things. Finger marks have 0.07 mm
a pixel; chips and grease were looked at with 1 mm a pixel, not nearer. No triangles; up to five grey pictures of 4 MB
each for the whole film.
"""

# kit: runs=module needs=surfaces-rooms card=no test=test_rooms from=backyard-pov,ambientcg

import json, math, os, time
import bpy
import numpy as np
from mathutils import Vector
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import rooms_base as R

# surface of the object library, which map of it, metres it covers, levels (percentiles)
PHOTOS = {'fingers': ('acg_fingerprints009', 'disp', .15, 30, 99.2),
    'many': ('acg_fingerprints006', 'disp', .30, 45, 99.4), 'smear': ('acg_smear003', 'rough', .34, 25, 99.5),
    'scratches': ('acg_scratches003', 'color', .32, 60, 99.8),
    'lint': ('acg_surfaceimperfections013', 'color', .40, 60, 99.7)}


def picture(kind):
    """One of the photos as a grey map with full contrast."""
    n, which, _, lo, hi = PHOTOS[kind]
    return R.store('dirt_' + kind, PHOTOS[kind], lambda: R.level(R.photo(n, which, True), lo, hi))


# ------------------------------------------------------------------ places: written into the mesh
def _local(o):
    s = o.matrix_world.to_scale()
    return R.points(o) * np.array([abs(s.x), abs(s.y), abs(s.z)], np.float32)


def _loops(me):
    v = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', v)
    return v


def grip(objs, at, look='y'):
    """Tells every point how far it is from the handle: a second UV map 'grip' = way across and up from it, in metres
    (+ 100, so that a thing without this map counts as far away).
    at = place of the handle in the object's own coordinates (in metres, before rotation); look = axis the front looks
    along."""
    a, b = {'x': (1, 2), 'y': (0, 2), 'z': (0, 1)}[look]
    for o in objs if isinstance(objs, (list, tuple)) else [objs]:
        P = _local(o)
        u = o.data.uv_layers.get('grip') or o.data.uv_layers.new(name='grip', do_init=False)
        u.data.foreach_set('uv',
            (np.stack([P[:, a] - at[a], P[:, b] - at[b]], 1) + 100)[_loops(o.data)].astype(np.float32).ravel())


def edges(objs, together=False):
    """Tells every face how far each point is from its four outer edges (two UV maps, + 100): for boxes, doors,
    boards, drawers and everything box-like.
    together = the things are one piece of work with common coordinates (stiles, rails and panel of a door): only its
    outer edges count."""
    objs = objs if isinstance(objs, (list, tuple)) else [objs]
    every = np.concatenate([_local(o) for o in objs]) if together else None
    for o in objs:
        me, P = o.data, _local(o)
        Q = every if together else P
        lo, hi = Q.min(0), Q.max(0)
        v = _loops(me)
        n = np.empty(len(me.polygons) * 3, np.float32)
        me.polygons.foreach_get('normal', n)
        ax = np.abs(n.reshape(-1, 3)).argmax(1)
        tot = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get('loop_total', tot)
        k = np.repeat(ax, tot)
        Q = P[v]
        A, B = np.empty((len(v), 2), np.float32), np.empty((len(v), 2), np.float32)
        for d, (i, j) in enumerate(((1, 2), (0, 2), (0, 1))):
            m = k == d
            A[m] = np.stack([Q[m, i] - lo[i], Q[m, j] - lo[j]], 1)
            B[m] = np.stack([hi[i] - Q[m, i], hi[j] - Q[m, j]], 1)
        for name, X in (('edge_a', A), ('edge_b', B)):
            u = me.uv_layers.get(name) or me.uv_layers.new(name=name, do_init=False)
            u.data.foreach_set('uv', (X + 100).ravel())


# ------------------------------------------------------------------ the surface
def _taken(nt, sock):
    """What feeds a socket now (an output or a value), taken off."""
    if sock.is_linked:
        l = sock.links[0]
        f = l.from_socket
        nt.links.remove(l)
        return f
    v = sock.default_value
    return tuple(v) if hasattr(v, '__len__') else v


def dress(mat, fingers=0.0, smear=0.0, scratches=0.0, dust=0.0, lint=.7, blotch=.35, grip=0.0, reach=.10, polish=-.08,
    grease=(104, 88, 66), chips=0.0, layers=((150, 152, 132), (214, 210, 198), (128, 98, 68)), depth=.26,
    dust_colour=(168, 160, 148), size=1.0, seed=0):
    """Puts the dirt on a material (see the head of this file). Returns it."""
    nt = mat.node_tree
    P = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED']
    if not P:
        raise ValueError('%s has no Principled surface' % mat.name)
    if mat.get('dirt'):
        raise ValueError('%s is dressed already: call dress() once, with all numbers' % mat.name)
    s = R.Net(nt)
    base = s.metric()
    g = R.rng('dress', seed)
    who = s.new('ShaderNodeObjectInfo').outputs['Random']
    way = s.v('SCALE', (37.0, 17.0, 29.0), scale=who)
    k0 = 1.0 / size
    co = s.v('ADD', base, way)
    own = lambda kind, turn=0.0, k=1.0: s.img(picture(kind),
        s.place(co, (k0 * k / PHOTOS[kind][2],) * 3, turn, tuple(g.random(3))), box=.15)
    slow = s.noise(co, 5.5 * k0, 3, .55)
    mid = s.noise(co, 24 * k0, 3, .6)
    rough_add, mm, paint = [], [], None
    if fingers:
        a = s.mul(own('fingers'), s.step(slow, .40, .66))
        b = s.mul(own('many', 40), s.step(mid, .42, .62))
        rough_add.append(s.mul(s.m('MAXIMUM', a, s.mul(b, .8)), .30 * fingers))
    if smear:
        rough_add.append(s.mul(own('smear', 25), s.step(slow, .62, .36), .30 * smear))
    if scratches:
        q = s.m('MAXIMUM', own('scratches', 15), s.mul(own('scratches', 80, .63), .7))
        q = s.mul(q, s.step(mid, .30, .62, .25, 1.0))
        mm.append(s.mul(q, -.012 * scratches))
        rough_add.append(s.mul(q, .10 * scratches))
    if blotch:
        rough_add.append(s.mul(s.sub(s.add(s.mul(slow, .6), s.mul(mid, .4)), .5), .30 * blotch))
    hand = None
    if grip:
        x, y, _ = s.xyz(s.v('SUBTRACT', s.uv('grip'), (100.0, 100.0, 0.0)))
        wx, wy, _ = s.xyz(s.v('SUBTRACT', s.noise(base, 16 * k0, 3, .6, True), (.5, .5, .5)))
        x, y = s.add(x, s.mul(wx, .09 * size)), s.add(s.mul(y, .72), s.mul(wy, .11 * size))
        d = s.m('SQRT', s.add(s.mul(x, x), s.mul(y, y)))
        r = s.mul(reach * size, s.add(.75, s.mul(who, .5)))
        hand = s.mul(s.step(s.m('DIVIDE', d, r), .12, 1.0, 1.0, 0.0), s.step(mid, .30, .66, .35, 1.0),
            s.add(.42, s.mul(own('many', 12), .75)), grip)
    chip = None
    if chips:
        ax, ay, _ = s.xyz(s.v('SUBTRACT', s.uv('edge_a'), (100.0, 100.0, 0.0)))
        bx, by, _ = s.xyz(s.v('SUBTRACT', s.uv('edge_b'), (100.0, 100.0, 0.0)))
        near = s.m('MINIMUM', s.m('MINIMUM', ax, bx), s.m('MINIMUM', ay, by))
        real = s.step(near, -50, -49, 0, 1, 'LINEAR')
        low = s.m('EXPONENT', s.mul(s.m('MAXIMUM', ay, 0.0), -1 / (.022 * size)))
        rim = s.mul(s.m('EXPONENT', s.mul(s.m('MAXIMUM', near, 0.0), -1 / (.0050 * size))), real)
        isle = s.add(s.mul(s.noise(co, 34 * k0, 5, .62), .62), s.mul(s.noise(co, 120 * k0, 3, .6), .38))
        where = s.step(slow, .47, .64)
        # how high an island must be for the paint to be off: rarely reached in the middle, often at the edge
        isle = s.step(isle, .32, .68, kind='LINEAR')
        gone = s.sub(s.add(1.05 - .18 * chips, s.mul(s.sub(1.0, where), .10)),
            s.add(s.mul(rim, s.add(.30, s.mul(where, .35)), .5 + chips), s.mul(low, real, .14)))
        # above 0 the top coat is gone; the deeper, the older the layer: so every chip has rings
        chip = s.sub(isle, gone)
    for p in P:
        col, rough, normal = _taken(nt, p.inputs['Base Color']), _taken(nt,
            p.inputs['Roughness']), p.inputs['Normal'].links[0].from_socket if p.inputs['Normal'].is_linked else None
        r = rough
        h = list(mm)
        if blotch:
            col = s.mix(s.mul(s.step(mid, .35, .75), .10 * blotch), col, R.rgba((120, 104, 84)), 'MULTIPLY')
        if hand is not None:
            col = s.mix(s.m('MULTIPLY', hand, 1.0, clamp=True), col, R.rgba(grease))
            r = s.add(r, s.mul(hand, polish / max(grip, .05)))
        if chip is not None:
            for i, c in enumerate(layers):
                at = (0.0, .10, .21)[i]
                f = s.step(chip, at, at + .012)
                col = s.mix(f, col, R.rgba(c))
                r = s.add(r, s.mul(f, .12)) if i == 0 else r
            h.append(s.mul(s.m('MINIMUM', s.m('MAXIMUM', chip, 0.0), .24), -depth / .24))
        if rough_add:
            r = s.add(r, *rough_add)
        s.put(p.inputs['Base Color'], col)
        s.put(p.inputs['Roughness'],
            s.m('MINIMUM', s.m('MAXIMUM', r, .02), 1.0) if isinstance(r, bpy.types.NodeSocket) else r)
        if h:
            s.put(p.inputs['Normal'], s.bump(s.add(*h) if len(h) > 1 else h[0], normal))
    if dust:
        out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output),
            None) or next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        was = out.inputs['Surface'].links[0].from_socket
        geo = s.new('ShaderNodeNewGeometry')
        up = s.step(s.xyz(geo.outputs['Normal'])[2], .35, .95)
        lw = s.new('ShaderNodeLayerWeight')
        lw.inputs['Blend'].default_value = .5
        flat = s.add(.55, s.mul(s.m('POWER', lw.outputs['Facing'], 2.2), 1.6))
        film = s.step(s.add(s.mul(slow, .65), s.mul(s.noise(co, 60 * k0, 4, .65), .35)), .30, .72, .25, 1.0)
        bits = s.m('MAXIMUM', own('lint', 0), s.mul(own('lint', 73, .71), .8))
        fine = s.step(s.noise(co, 1900 * k0, 1, .5), .60, .80)
        cover = s.mul(up,
            s.m('MINIMUM',
                s.add(s.mul(film, flat, .42 * dust), s.mul(bits, .75 * lint * min(1.0, .25 + dust)),
                    s.mul(fine, film, .45 * dust)), .93))
        d = s.new('ShaderNodeBsdfDiffuse')
        s.put(d.inputs['Color'], s.mix(bits, R.rgba(dust_colour), R.rgba([min(238, c * 1.22) for c in dust_colour])))
        d.inputs['Roughness'].default_value = 1.0
        m = s.new('ShaderNodeMixShader')
        s.put(m.inputs[0], cover)
        nt.links.new(was, m.inputs[1])
        nt.links.new(d.outputs[0], m.inputs[2])
        nt.links.new(m.outputs[0], out.inputs['Surface'])
    mat['dirt'] = json.dumps(dict(fingers=fingers, smear=smear, scratches=scratches, dust=dust, grip=grip,
            chips=chips, seed=seed))
    return mat


def dress_all(objs, **numbers):
    """dress() for every material of these things, each once (scans often bring several)."""
    done = []
    for o in objs:
        for q in o.material_slots:
            if q.material and not q.material.get('dirt') and q.material.node_tree and any(n.type == 'BSDF_PRINCIPLED'
                for n in q.material.node_tree.nodes):
                dress(q.material, **numbers)
                done.append(q.material.name)
    return done


def hang(obj, seed=0, across=.0008, up=.0016, crooked=.16, ajar=.35, hinge='left', look=-1):
    """A cabinet door as a carpenter leaves it after ten years: a little off to the side and in height, a hair
    crooked, not quite shut. obj: origin at its lower left corner, front along y."""
    g = R.rng('hang', seed)
    obj.location.x += float(g.normal(0, across))
    obj.location.z += float(g.normal(0, up))
    obj.rotation_euler.y += math.radians(float(g.normal(0, crooked)))
    obj.rotation_euler.z += math.radians(abs(float(g.normal(0, ajar))) * (-1 if hinge == 'left' else 1) * (-look))
    return obj
