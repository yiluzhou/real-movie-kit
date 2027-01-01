"""A real landscape in Blender with mountains from laser heights, rock, forest, houses, roads and horizon.

It builds what land_fetch brought. +y = north, metres, the middle of the piece = 0, 0; z = metres above its lowest
point.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, land
    g = land.ground(scene, "FOLDER", step=1, ridges=.35)       # step: every how many points (2 = a quarter of the
                                                               # triangles); ridges: sharpens gullies and edges that the
                                                               # flight has smoothed
    z = land.height("FOLDER", x, y)                            # to stand things and the camera on it
    land.rock_and_green(g)                                     # rock where it is steep, green where it is not
    land.photo(g, "FOLDER")                                    # or the photo from above, for views from the air
    land.trees(scene, "FOLDER", n=20000, tall=(12, 32))        # conifers where it is not too steep, for the distance
    land.houses(scene, "FOLDER"); land.roads(scene, "FOLDER")
    land.far(scene)                                            # ground to the horizon
    land.horizon(scene)                                        # after rl.daylight(): the visible sky stays bright down
                                                               # to the horizon (Blender's own gets dark there)

Then real_light.daylight(scene, elevation, azimuth) with the numbers of `land_fetch --sun`: true sun, true shadows.
Haze: develop --sight 15000 to 40000 (skill look); mountains without air look like models.

Take the piece larger than the view: its cut edge is a straight wall. 4 km for a valley, 10 km for a range behind it.
Good from about 200 m away; the ground at our feet comes from lawn or stains. Houses are plain blocks with flat roofs,
for the horizon only. On steep walls the photo smears: there rock_and_green. 1 km2 of Yosemite, 16,000 trees, 1280 x
720: about one minute on the processor.
"""

# kit: runs=module card=no test=test_land from=usgs-3dep,openstreetmap

import bpy, os, json, math
import numpy as np
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

_H = {}


def _load(d):
    if d not in _H:
        a = np.load(os.path.join(d, 'height.npy')).astype(float)
        J = json.load(open(os.path.join(d, 'place.json')))
        _H[d] = (a - a.min(), J)
    return _H[d]


def height(d, x, y):
    a, J = _load(d)
    s = J['point_m']
    h, w = a.shape
    u = np.clip(np.asarray(x, float) / s + w / 2 - .5, 0, w - 1.001)
    v = np.clip(h / 2 - .5 - np.asarray(y, float) / s, 0, h - 1.001)
    i, j = u.astype(int), v.astype(int)
    fu, fv = u - i, v - j
    return a[j, i] * (1 - fu) * (1 - fv) + a[j, i + 1] * fu * (1 - fv) + a[j + 1, i] * (1 - fu) * fv + a[j + 1,
        i + 1] * fu * fv


def _box(a, r):
    for ax in (0, 1):
        p = np.pad(a, [(r + 1, r) if q == ax else (0, 0) for q in (0, 1)], mode='edge').cumsum(ax)
        n = p.shape[ax]
        a = (np.take(p, range(2 * r + 1, n), ax) - np.take(p, range(0, n - 2 * r - 1), ax)) / (2 * r + 1)
    return a


def ground(scene, d, step=1, ridges=.35, cut=None):
    """cut = x0, x1, y0, y1 in metres: only this piece"""
    a, J = _load(d)
    s = J['point_m']
    # what differs from its surroundings within 25 m comes out stronger: gullies deeper, edges sharper
    if ridges:
        r = max(2, round(12 / s))
        f = a - _box(_box(a, r), r)
        lim = 1.5 * f.std() + 1e-6
        a = a + ridges * lim * np.tanh(f / lim)
        _H[d] = (a, J)
    h, w = a.shape
    ys, xs = np.arange(0, h, step), np.arange(0, w, step)
    X, Y = (xs + .5 - w / 2) * s, (h / 2 - ys - .5) * s
    if cut:
        k, q = (X >= cut[0]) & (X <= cut[1]), (Y >= cut[2]) & (Y <= cut[3])
        xs, X, ys, Y = xs[k], X[k], ys[q], Y[q]
    n, m = len(xs), len(ys)
    G = np.empty((m, n, 3), np.float32)
    G[..., 0], G[..., 1], G[..., 2] = X[None], Y[:, None], a[np.ix_(ys, xs)]
    i = np.arange((m - 1) * (n - 1)) + np.repeat(np.arange(m - 1), n - 1)
    F = np.stack([i, i + n, i + n + 1, i + 1], 1).astype(np.int32)
    me = bpy.data.meshes.new('Land')
    me.vertices.add(n * m)
    me.vertices.foreach_set('co', G.ravel())
    me.loops.add(F.size)
    me.loops.foreach_set('vertex_index', F.ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set('loop_start', np.arange(0, F.size, 4, dtype=np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(F), 4, np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
    u = me.uv_layers.new(name='above')
    W, H = w * s, h * s
    P = G.reshape(-1, 3)[F.ravel()]
    u.data.foreach_set('uv', np.stack([P[:, 0] / W + .5, P[:, 1] / H + .5], 1).ravel().astype(np.float32))
    me.update(calc_edges=True)
    o = bpy.data.objects.new('Land', me)
    scene.collection.objects.link(o)
    print('LAND %d x %d points, %.1f million triangles, %.0f m from the lowest to the highest point' % (n, m,
            2 * len(F) / 1e6, np.ptp(G[..., 2])))
    return o


class _N:
    def __init__(s, m):
        m.use_nodes = True
        s.t = m.node_tree
        s.b = s.t.nodes['Principled BSDF']
        s.g = s.t.nodes.new('ShaderNodeNewGeometry')
        s.sep = s.t.nodes.new('ShaderNodeSeparateXYZ')
        s.t.links.new(s.g.outputs['Normal'], s.sep.inputs[0])
    def __call__(s, k, *a, **p):
        n = s.t.nodes.new(k)
        for q, v in p.items():
            setattr(n, q, v)
        for i, v in enumerate(a):
            if v is None:
                continue
            s.t.links.new(v, n.inputs[i]) if hasattr(v, 'node') else setattr(n.inputs[i], 'default_value', v)
        return n
    def math(s, op, *a):
        return s('ShaderNodeMath', *a, operation=op).outputs[0]
    def noise(s, size, detail=8):
        n = s('ShaderNodeTexNoise')
        s.t.links.new(s.g.outputs['Position'], n.inputs['Vector'])
        n.inputs['Scale'].default_value = 1 / size
        n.inputs['Detail'].default_value = detail
        return n.outputs['Fac']
    def ramp(s, f, *stops):
        r = s('ShaderNodeValToRGB', f)
        e = r.color_ramp.elements
        while len(e) < len(stops):
            e.new(.5)
        for q, (p, c) in zip(e, stops):
            q.position = p
            q.color = (*c, 1) if len(c) == 3 else c
        return r.outputs[0]
    def mix(s, f, a, b):
        m = s('ShaderNodeMix', data_type='RGBA')
        s.t.links.new(f, m.inputs[0])
        [s.t.links.new(v, m.inputs[i]) if hasattr(v, 'node') else setattr(m.inputs[i], 'default_value',
                (*v, 1)) for i, v in ((6, a), (7, b))]
        return m.outputs[2]


def rock_and_green(o, green=((.034, .038, .018), (.115, .100, .052)), rock=((.13, .125, .115), (.40, .385, .355)),
    steep=.72, streaks=.5):
    """steep: cosine of the slope where rock begins (.72 = 44 degrees). Colours are shares of light thrown back:
    granite .15 to .4, forest .03 to .06, dry grass .2"""
    # moss, scree and bushes break the border at every size, no clean line; g.interpolation_type = 'SMOOTHSTEP'
    m = bpy.data.materials.new('Land')
    N = _N(m)
    big, mid, small = N.noise(140), N.noise(22), N.noise(2.2, 10)
    z = N.sep.outputs[2]
    edge = N.math('ADD', N.math('ADD', z, N.math('MULTIPLY', N.math('SUBTRACT', mid, .5), .50)),
        N.math('MULTIPLY', N.math('SUBTRACT', small, .5), .55))
    g = N('ShaderNodeMapRange', edge, steep - .10, steep + .10, 0.0, 1.0)
    # water runs down the wall: dark streaks
    st = N('ShaderNodeTexNoise')
    sc = N('ShaderNodeMapping')
    N.t.links.new(N.g.outputs['Position'], sc.inputs['Vector'])
    sc.inputs['Scale'].default_value = (1 / 7, 1 / 7, 1 / 160)
    N.t.links.new(sc.outputs[0], st.inputs['Vector'])
    st.inputs['Scale'].default_value = 1
    st.inputs['Detail'].default_value = 9
    t = N.math('ADD', N.math('MULTIPLY', big, .35),
        N.math('ADD', N.math('MULTIPLY', small, .3), N.math('MULTIPLY', st.outputs['Fac'], .35 + streaks * .3)))
    r = N.ramp(t, (.38, rock[0]), (.50, tuple((a + b) / 2 for a, b in zip(*rock))), (.66, rock[1]))
    v = N.ramp(N.math('ADD', N.math('MULTIPLY', mid, .6), N.math('MULTIPLY', small, .4)), (.35, green[0]),
        (.7, green[1]))
    N.t.links.new(N.mix(g.outputs[0], r, v), N.b.inputs['Base Color'])
    N.b.inputs['Roughness'].default_value = .9
    N.b.inputs['Specular IOR Level'].default_value = .25
    b = N('ShaderNodeBump')
    b.inputs['Strength'].default_value = .8
    b.inputs['Distance'].default_value = 1.2
    N.t.links.new(N.math('ADD', small, N.math('MULTIPLY', st.outputs['Fac'], .8)), b.inputs['Height'])
    N.t.links.new(b.outputs[0], N.b.inputs['Normal'])
    o.data.materials.clear()
    o.data.materials.append(m)
    return m


def photo(o, d, value=1.0):
    m = bpy.data.materials.new('Land_photo')
    N = _N(m)
    i = N('ShaderNodeTexImage')
    i.image = bpy.data.images.load(os.path.join(d, 'photo.jpg'))
    i.interpolation = 'Cubic'
    u = N('ShaderNodeUVMap', uv_map='above')
    N.t.links.new(u.outputs[0], i.inputs[0])
    h = N('ShaderNodeHueSaturation')
    N.t.links.new(i.outputs[0], h.inputs['Color'])
    h.inputs['Value'].default_value = .55 * value
    N.t.links.new(h.outputs[0], N.b.inputs['Base Color'])
    N.b.inputs['Roughness'].default_value = .95
    o.data.materials.clear()
    o.data.materials.append(m)
    return m


def _conifer(seed):
    """trunk and 26 to 32 rows of hanging branches; about 1,500 triangles, no pictures"""
    g = np.random.default_rng(seed)
    V, F, K = [], [], []
    rows = int(g.integers(26, 33))
    bare = g.uniform(.06, .22)
    wide = g.uniform(.13, .19)
    for i in range(6):
        a = i * math.pi / 3
        V += [(.011 * math.cos(a), .011 * math.sin(a), -.03), (.002 * math.cos(a), .002 * math.sin(a), .97)]
        F.append((2 * i, 2 * ((i + 1) % 6), 2 * ((i + 1) % 6) + 1, 2 * i + 1))
        K.append(1)
    for r in range(rows):
        u = r / (rows - 1)
        z = bare + (1 - bare) * u
        R = wide * (1 - u) ** .85 * min(1, .55 + 3 * u) + .008
        n = int(g.integers(7, 11))
        t = g.uniform(0, 6.28)
        for j in range(n):
            a = t + (j + g.uniform(-.3, .3)) * 2 * math.pi / n
            l = R * g.uniform(.6, 1.18)
            c, q = math.cos(a), math.sin(a)
            w = l * g.uniform(.22, .34)
            drop = l * g.uniform(.25, .55)
            k = len(V)
            lift = l * .12
            V += [(0, 0, z), (c * l * .55 - q * w, q * l * .55 + c * w, z + lift - drop * .55),
                (c * l, q * l, z - drop), (c * l * .55 + q * w, q * l * .55 - c * w, z + lift - drop * .5),
                (c * l * .5, q * l * .5, z + lift * 1.6 - drop * .3)]
            F += [(k, k + 1, k + 4), (k + 1, k + 2, k + 4), (k + 2, k + 3, k + 4), (k + 3, k, k + 4)]
            K += [0] * 4
    me = bpy.data.meshes.new('Conifer%d' % seed)
    me.from_pydata(V, [], F)
    me.polygons.foreach_set('material_index', K)
    return me


def trees(scene, d, n=20000, tall=(12, 32), steep=38, cut=None, seed=1, clear=()):
    """steep: no tree on slopes above so many degrees; clear: [(x, y, radius), ...] stays free (meadow, camera)"""
    a, J = _load(d)
    s = J['point_m']
    g = np.random.default_rng(seed)
    W, H = J['size_m']
    b = cut or (-W / 2 + 2, W / 2 - 2, -H / 2 + 2, H / 2 - 2)
    x, y = g.uniform(b[0], b[1], n * 4), g.uniform(b[2], b[3], n * 4)
    e = max(4.0, 3 * s)
    sl = np.degrees(np.arctan(np.hypot(height(d, x + e, y) - height(d, x - e, y),
                height(d, x, y + e) - height(d, x, y - e)) / (2 * e)))
    q = np.random.default_rng(seed + 1).normal(size=(48, 48))
    q = _box(_box(np.tile(q, (3, 3)), 2), 2)[48:96, 48:96]
    q = (q - q.min()) / np.ptp(q)
    lump = q[((y - b[2]) / (b[3] - b[2]) * 47).astype(int), ((x - b[0]) / (b[1] - b[0]) * 47).astype(int)]
    ok = g.random(n * 4) < np.clip((steep - sl) / 10, 0, 1) * np.clip(lump * 2 - .35, .04, 1)
    for cx, cy, r in clear:
        ok &= np.hypot(x - cx, y - cy) > r
    x, y = x[ok][:n], y[ok][:n]
    h = np.exp(g.uniform(math.log(tall[0]), math.log(tall[1]), len(x)))
    z = height(d, x, y) - .2
    pm = bpy.data.materials.new('Needles')
    pm.use_nodes = True
    N = _N(pm)
    i = N('ShaderNodeObjectInfo')
    N.t.links.new(N.ramp(i.outputs['Random'], (0, (.012, .022, .009)), (.6, (.022, .036, .014)),
            (1, (.045, .050, .020))), N.b.inputs['Base Color'])
    N.b.inputs['Roughness'].default_value = .7
    N.b.inputs['Specular IOR Level'].default_value = .2
    bark = bpy.data.materials.new('Bark')
    bark.use_nodes = True
    bark.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.09, .06, .04, 1)
    kinds = []
    lib = bpy.data.collections.new('Conifers')
    for k in range(6):
        me = _conifer(seed * 10 + k)
        me.materials.append(pm)
        me.materials.append(bark)
        o = bpy.data.objects.new('Conifer_%d' % k, me)
        lib.objects.link(o)
        kinds.append(o)
    me = bpy.data.meshes.new('Tree_places')
    me.vertices.add(len(x))
    me.vertices.foreach_set('co', np.stack([x, y, z], 1).astype(np.float32).ravel())
    me.attributes.new('tall', 'FLOAT', 'POINT').data.foreach_set('value', h.astype(np.float32))
    me.attributes.new('turn', 'FLOAT', 'POINT').data.foreach_set('value',
        g.uniform(0, 6.28, len(x)).astype(np.float32))
    me.attributes.new('kind', 'INT', 'POINT').data.foreach_set('value', g.integers(0, 6, len(x)).astype(np.int32))
    o = bpy.data.objects.new('Trees', me)
    scene.collection.objects.link(o)
    t = bpy.data.node_groups.new('Trees', 'GeometryNodeTree')
    t.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    A = t.nodes.new
    L = t.links.new
    gi, go = A('NodeGroupInput'), A('NodeGroupOutput')
    c = A('GeometryNodeCollectionInfo')
    c.inputs['Collection'].default_value = lib
    c.inputs['Separate Children'].default_value = True
    c.inputs['Reset Children'].default_value = True
    I = A('GeometryNodeInstanceOnPoints')
    I.inputs['Pick Instance'].default_value = True
    def attr(nm, ty):
        q = A('GeometryNodeInputNamedAttribute')
        q.data_type = ty
        q.inputs['Name'].default_value = nm
        return next(v for v in q.outputs if v.enabled and v.name == 'Attribute')
    m = A('GeometryNodeMeshToPoints')
    L(gi.outputs[0], m.inputs['Mesh'])
    L(m.outputs[0], I.inputs['Points'])
    L(c.outputs[0], I.inputs['Instance'])
    L(attr('kind', 'INT'), I.inputs['Instance Index'])
    v = A('ShaderNodeCombineXYZ')
    L(attr('turn', 'FLOAT'), v.inputs['Z'])
    L(v.outputs[0], I.inputs['Rotation'])
    L(attr('tall', 'FLOAT'), I.inputs['Scale'])
    L(I.outputs[0], go.inputs[0])
    o.modifiers.new('Trees', 'NODES').node_group = t
    print('LAND %d trees' % len(x))
    return o


def far(scene, z=-2.0, size=60000, colour=(.045, .055, .035)):
    me = bpy.data.meshes.new('Far_ground')
    s = size / 2
    me.from_pydata([(-s, -s, z), (s, -s, z), (s, s, z), (-s, s, z)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new('Far_ground')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*colour, 1)
    b.inputs['Roughness'].default_value = 1
    me.materials.append(m)
    o = bpy.data.objects.new('Far_ground', me)
    scene.collection.objects.link(o)
    return o


def horizon(scene, haze=.6):
    """the light stays as real_light.daylight() made it; only what the camera sees directly comes from the same sky
    with clearer air, which does not get dark at the horizon, and it goes on below it"""
    t = scene.world.node_tree
    N, L = t.nodes, t.links
    k = next(n for n in N if n.type == 'TEX_SKY')
    bg = next(n for n in N if n.type == 'BACKGROUND')
    q = N.new('ShaderNodeTexSky')
    for a in ('sky_type', 'sun_elevation', 'sun_rotation', 'sun_size', 'sun_intensity', 'altitude', 'air_density',
        'ozone_density', 'sun_disc'):
        setattr(q, a, getattr(k, a))
    q.dust_density = haze
    c = N.new('ShaderNodeTexCoord')
    x = N.new('ShaderNodeSeparateXYZ')
    m = N.new('ShaderNodeMath')
    m.operation = 'MAXIMUM'
    m.inputs[1].default_value = .012
    v = N.new('ShaderNodeCombineXYZ')
    L.new(c.outputs['Generated'], x.inputs[0])
    L.new(x.outputs[2], m.inputs[0])
    L.new(x.outputs[0], v.inputs[0])
    L.new(x.outputs[1], v.inputs[1])
    L.new(m.outputs[0], v.inputs[2])
    L.new(v.outputs[0], q.inputs[0])
    p = N.new('ShaderNodeLightPath')
    f = N.new('ShaderNodeMix')
    f.data_type = 'RGBA'
    L.new(p.outputs['Is Camera Ray'], f.inputs[0])
    old = bg.inputs[0].links[0].from_socket
    L.new(old, f.inputs[6])
    L.new(q.outputs[0], f.inputs[7])
    L.new(f.outputs[2], bg.inputs[0])
    return q


def _streets(d):
    p = os.path.join(d, 'streets.json')
    return json.load(open(p)) if os.path.exists(p) else []


def houses(scene, d, storey=3.2):
    """outlines pulled up to the height that the map gives (or storeys, or 1 to 2 by size); flat roofs, for the
    distance only"""
    import bmesh
    from mathutils.geometry import tessellate_polygon
    from mathutils import Vector
    V, F = [], []
    for q in _streets(d):
        if q['kind'] != 'building' or len(q['line']) < 4:
            continue
        p = np.array(q['line'][:-1] if q['line'][0] == q['line'][-1] else q['line'])
        t = q['tags']
        num = lambda s: float(''.join(c for c in str(s).split(';')[0] if c in '0123456789.') or 0)
        h = num(t.get('height', 0)) or num(t.get('building:levels', 0)) * storey
        A = abs(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])) / 2
        h = h or (storey if A < 60 else 2 * storey if A < 600 else 2.5 * storey)
        g = float(np.min(height(d, p[:, 0], p[:, 1]))) - .5
        n, k = len(p), len(V)
        V += [(x, y, g) for x, y in p] + [(x, y, g + h + .5) for x, y in p]
        F += [(k + i, k + (i + 1) % n, k + n + (i + 1) % n,
                k + n + i) for i in range(n)] + [tuple(k + n + i for i in t)
            for t in tessellate_polygon([[Vector((x, y, 0)) for x, y in p]])]
    if not V:
        print('LAND no buildings in the map piece')
        return None
    me = bpy.data.meshes.new('Houses')
    me.from_pydata(V, [], F)
    b = bmesh.new()
    b.from_mesh(me)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(me)
    o = bpy.data.objects.new('Houses', me)
    m = bpy.data.materials.new('Houses')
    N = _N(m)
    i = N('ShaderNodeObjectInfo')
    n = N.noise(35, 1)
    N.t.links.new(N.ramp(n, (.3, (.30, .27, .23)), (.5, (.55, .53, .49)), (.7, (.38, .30, .25))),
        N.b.inputs['Base Color'])
    N.b.inputs['Roughness'].default_value = .8
    me.materials.append(m)
    scene.collection.objects.link(o)
    return o


def roads(scene, d):
    wide = dict(motorway=15, trunk=12, primary=10, secondary=9, tertiary=8, residential=7.5, service=4, track=3,
        path=1.4, footway=1.6)
    V, F = [], []
    for q in _streets(d):
        if q['kind'] != 'highway':
            continue
        p = np.array(q['line'], float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        if L[-1] < 2:
            continue
        s = np.linspace(0, L[-1], max(2, int(L[-1] / 4)))
        x, y = np.interp(s, L, p[:, 0]), np.interp(s, L, p[:, 1])
        t = np.stack([np.gradient(x), np.gradient(y)], 1)
        t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        w = wide.get(q['tags'].get('highway', '').replace('_link', ''), 5) / 2
        k = len(V)
        for c in (-1, 1):
            X, Y = x - c * t[:, 1] * w, y + c * t[:, 0] * w
            V += list(zip(X, Y, height(d, X, Y) + .12))
        n = len(s)
        F += [(k + i, k + n + i, k + n + i + 1, k + i + 1) for i in range(n - 1)]
    if not V:
        print('LAND no roads in the map piece')
        return None
    me = bpy.data.meshes.new('Roads')
    me.from_pydata(V, [], F)
    o = bpy.data.objects.new('Roads', me)
    m = bpy.data.materials.new('Road')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (.075, .074, .072, 1)
    b.inputs['Roughness'].default_value = .85
    me.materials.append(m)
    scene.collection.objects.link(o)
    return o
