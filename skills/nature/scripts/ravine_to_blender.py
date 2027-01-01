"""The rainforest gorge in Blender, its plants, moss, rock, water and wind, thinned to what the camera sees.

For other weather, night, things and animals of your own in it. Its surfaces and its wind also serve plants of your own.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, ravine_to_blender as rv
    O = rv.load(scene, FOLDER, eyes=[(0, 0, 1.63)], width=3840)       # after the camera is set; eyes = its places in
                                                                      # the shot; width = pixels of the picture
    O.append(rv.moss(scene, FOLDER, eye, reach=4)); rv.water(scene)
    rv.fall(scene, FOLDER, time_s=0); rv.light(scene, clouds=.7)      # the waterfall; soft light behind mist
    rv.blow(O, seconds)                                               # wind, before every picture: one for all plants

FOLDER = what `ravine_build grow` has written. Axes: Blender (x, y, z) = Ravine (x, -z, y): the camera of Ravine
stands at (0, 0, 1.63) and looks along +Y to the waterfall at (-1.6, 23.6, 0).

fineness= in pixels (.6): corners that are nearer together are merged, and tips thinner than that disappear; outside=
how coarse in metres what is out of view stays (.035): it still throws shadows. 20 million triangles need 8 GB of main
memory. WITH TOO LITTLE MEMORY BLENDER DROPS THE PLANTS WITHOUT A WORD and shows only sky: look at the first picture.

Processor only, 6 threads: 960 x 540 with 48 samples 1 minute; 1920 x 1080 with 96 samples, 28 million triangles, 6.5
minutes and 10.4 GB. Wind for 12 million triangles: 5 s a picture. Not tried: on the graphics card in 4K.

Shapes: Ravine by Diffusion Studio Inc. (MIT): name it in the description of the film.
"""

# kit: runs=module card=no test=test_ravine_to_blender from=ravine

import math
import os
import time
import sys


import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

V = np.dtype([('p', '<f4', 3), ('n', 'i1', 3), ('w', 'i1'), ('c', 'u1', 3), ('k', 'u1'), ('uv', '<u2', 2)])
PARTS = ('ground', 'timber', 'crown', 'banks', 'water_plants', 'flush')
SUN = (-0.234, 0.384, 1.0)  # towards the sun, as in the original: from the front, 66 degrees high


def srgb(x):
    return np.where(x <= .0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)


def thin(p, idx, cam, eyes, width, fineness, outside):
    """Merges corners that are closer together than `fineness` pixels. What the camera does not see is kept coarse: it
    still throws shadows.
    Returns (number of the corner that stands for the group, triangles)."""
    e = np.asarray(eyes, np.float32)
    d = np.min([np.linalg.norm(p - q, axis=1) for q in e], 0)
    f, r, u, tw, th = cam
    seen = np.zeros(len(p), bool)
    for q in e:
        v = p - q
        z = v @ f
        seen |= (z > -.2) & (np.abs(v @ r) < np.maximum(z, 0) * tw * 1.12 + .35) & (np.abs(v @ u) < np.maximum(z,
                0) * th * 1.12 + .35)
    cell = np.where(seen, np.maximum(d, .15) * (2 * tw / width) * fineness, np.maximum(outside, d * .004))
    # half a millimetre, doubled again and again
    lv = np.clip(np.floor(np.log2(np.maximum(cell, 1e-9) / .0005)), -1, 9).astype(np.int64)
    s = .0005 * 2.0 ** np.maximum(lv, 0)
    g = np.floor(p / s[:, None]).astype(np.int64) + (1 << 18)
    key = np.where(lv < 0, np.arange(len(p)) | (1 << 62),
        (g[:, 0] << 38) ^ (g[:, 1] << 19) ^ g[:, 2] ^ ((lv + 1) << 57))
    _, first, inv = np.unique(key, return_index=True, return_inverse=True)
    t = inv.reshape(-1)[idx]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    return first, t


def mesh(name, p, t, c, uv, kind, mat, bend=None):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(p))
    me.vertices.foreach_set('co', p.astype(np.float32).ravel())
    me.loops.add(len(t) * 3)
    me.loops.foreach_set('vertex_index', t.astype(np.int32).ravel())
    me.polygons.add(len(t))
    me.polygons.foreach_set('loop_start', np.arange(0, 3 * len(t), 3, dtype=np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(len(t), bool))
    a = me.attributes.new('tint', 'BYTE_COLOR', 'POINT')
    a.data.foreach_set('color_srgb',
        np.concatenate([srgb(c / 255.0), np.ones((len(c), 1))], 1).astype(np.float32).ravel())
    if uv is not None:
        a = me.attributes.new('st', 'FLOAT2', 'POINT')
        a.data.foreach_set('vector', (uv / 65535.0).astype(np.float32).ravel())
    a = me.attributes.new('kind', 'FLOAT', 'POINT')
    a.data.foreach_set('value', kind.astype(np.float32))
    if bend is not None:
        a = me.attributes.new('bend', 'FLOAT', 'POINT')
        a.data.foreach_set('value', bend.astype(np.float32))
    me.update()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def camera_frame(scene):
    from mathutils import Vector
    bpy.context.view_layer.update()
    M = scene.camera.matrix_world.to_quaternion()
    x = scene.camera.data.sensor_width / 2 / scene.camera.data.lens
    f, r, u = [np.array(M @ Vector(a), np.float32) for a in ((0, 0, -1), (1, 0, 0), (0, 1, 0))]
    return f, r, u, x, x * scene.render.resolution_y / scene.render.resolution_x


def load(scene, folder, eyes, width=3840, fineness=.6, outside=.035, parts=PARTS):
    cam, t0, out = camera_frame(scene), time.time(), []
    for n in parts:
        v, idx = np.fromfile(os.path.join(folder, n + '.verts'), V), np.fromfile(os.path.join(folder, n + '.idx'),
            '<u4').reshape(-1, 3)
        p = v['p'][:, [0, 2, 1]] * np.array([1, -1, 1], np.float32)
        first, t = thin(p, idx, cam, eyes, width, fineness, outside)
        used = np.unique(t)
        no = np.full(len(first), -1, np.int64)
        no[used] = np.arange(len(used))
        first, t = first[used], no[t]
        solid = n in ('ground', 'timber')
        ob = mesh('Ravine_' + n, p[first], t, v['c'][first], v['uv'][first], v['k'][first] & (255 if solid else 7),
            {'ground': rock, 'timber': bark, 'water_plants': lambda: leaf('RV_water_leaf', 1.1, .35, .45)}.get(n,
                leaf)(), np.zeros(len(first)) if solid else np.maximum(v['w'][first], 0) / 127.0)
        out.append(ob)
        print('RAVINE %4.0f s  %-13s %5.1f of %5.1f million triangles kept' % (time.time() - t0, n, len(t) / 1e6,
                len(idx) / 1e6), flush=True)
    return out


# ------------------------------------------------------------------ wind
WIND, SPEED = (0.35, 0.94), 2.4  # where it blows to (x, y), metres a second


def gust(p, t):
    """The air at places p (n, 3) at time t: (slow push that whole plants share, quick load that small leaves feel).
    One field for everything, as in Ravine:
    a wave of gusts travels through the gorge, eddies shear away from it, close to the waterfall the air whirls."""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    down, across = x * WIND[0] + y * WIND[1], x * WIND[1] - y * WIND[0]
    tr = down - SPEED * t - .182 * z
    wave = .5 + .5 * np.sin(.347 * tr + .41 * np.sin(.63 * across + .424 * t))
    surge, high = .618 + .593 * wave * wave, np.clip((z - 2.84) / 11.6, 0, 1)
    eddy = .71 * across + .83 * down + .383 * z - 2.19 * t
    bend = .16 + .72 * np.sin(.31 * tr + .52 * np.sin(.38 * across - .24 * t))
    sweep = .23 * np.cos(.34 * across + .16 * down - .91 * t)
    stroke = (.004 + .052 * high * high) * surge
    push = np.stack([stroke * (WIND[0] * bend + WIND[1] * sweep), stroke * (WIND[1] * bend - WIND[0] * sweep),
            stroke * .04 * bend], 1)
    d = np.hypot(x + 1.59, y - 23.6)
    whirl = np.sin(2.6 * across + 1.74 * down + .928 * z - 4.17 * t + .73 * np.sin(eddy))
    load = .146 + .804 * np.sin(.596 * tr + .336 * np.sin(.629 * across - .33 * t)) + .428 * np.sin(.846 * tr
        + .146 * z + .528 * np.sin(.76 * eddy)) + .28 * whirl + .223 * np.sin(eddy)
    return push, surge * load + .35 * np.clip((4.5 - d) / 4, 0, 1) * np.clip((5.6 - z) / 5.4, 0, 1) * whirl


def shift(p, w, t, strength=1.0):
    """How far every corner stands from its place at time t. w = how much it can bend: 0 at the root of a leaf, 1 at
    the tip of a long frond."""
    push, load = gust(p, t)
    k = w * w
    flutter = np.sin(p @ np.array([6.13, 5.81, 7.23]) - 6.415 * t + 1.273 * load)
    twist = np.sin(p @ np.array([7.44, 8.38, -4.78]) - 9.15 * t + .622 * flutter)
    fan = (.55 + .45 * np.abs(load)) * flutter
    flex = (.661 * k + .339 * w)[:, None]
    leafy = flex * (load[:, None] * (.067, .087, .015) + fan[:, None] * (.026, -.018, .031) + twist[:, None] * (-.002,
            .004, .012))
    return (push * (w > 0)[:, None] + leafy) * strength


def blow(objects, t, strength=1.0, dt=1 / 48):
    """Moves all plants to time t (seconds) and tells Cycles how fast every corner moves, so that leaves blur like in
    a real shutter. Call it for every picture
    before rendering: the place depends on t alone, so pictures can be made in any order."""
    for ob in objects:
        me = ob.data
        if 'bend' not in me.attributes:
            continue
        if 'rest' not in me.attributes:
            r = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get('co', r)
            me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', r)
            me.attributes.new('velocity', 'FLOAT_VECTOR', 'POINT')
        n = len(me.vertices)
        r, w = np.empty(n * 3, np.float32), np.empty(n, np.float32)
        me.attributes['rest'].data.foreach_get('vector', r)
        me.attributes['bend'].data.foreach_get('value', w)
        if not w.any():
            continue
        r = r.reshape(-1, 3)
        go = np.nonzero(w > .004)[0]
        a, b = shift(r[go], w[go], t, strength), shift(r[go], w[go], t + dt, strength)
        co, ve = r.copy(), np.zeros_like(r)
        co[go] += a
        ve[go] = (b - a) / dt
        me.vertices.foreach_set('co', co.astype(np.float32).ravel())
        me.attributes['velocity'].data.foreach_set('vector', ve.astype(np.float32).ravel())
        me.update()


# ------------------------------------------------------------------ surfaces
def _nodes(name):
    old = bpy.data.materials.get(name)
    if old:
        return old, None, None, None
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()

    def new(kind, **k):
        n = nt.nodes.new('ShaderNode' + kind)
        for a, b in k.items():
            setattr(n, a, b)
        return n

    def link(a, b):
        nt.links.new(a, b)
    return m, nt, new, link


def _attr(new, name):
    a = new('Attribute')
    a.attribute_name = name
    return a


def _math(new, link, op, a, b):
    m = new('Math', operation=op)
    for i, x in enumerate((a, b)):
        if isinstance(x, (int, float)):
            m.inputs[i].default_value = x
        elif x is not None:
            link(x, m.inputs[i])
    if op == 'COMPARE':
        m.inputs[2].default_value = .5
    return m.outputs[0]


def leaf(name='RV_leaf', shine=1.36, through=.45, tone=1.0):
    """Light that hits a leaf: a tenth shines off its wax, the rest colours it or goes through and comes out yellower
    and brighter green."""
    m, nt, new, link = _nodes(name)
    if nt is None:
        return m
    tint, st = _attr(new, 'tint'), _attr(new, 'st')
    sep = new('SeparateXYZ')
    link(st.outputs['Vector'], sep.inputs[0])
    rib = _math(new, link, 'ABSOLUTE', _math(new, link, 'SUBTRACT', sep.outputs[0], .5), None)  # 0 on the midrib
    vein = _math(new, link, 'SINE',
        _math(new, link, 'ADD', _math(new, link, 'MULTIPLY', sep.outputs[1], 75.0),
            _math(new, link, 'MULTIPLY', rib, 30.0)), None)
    ramp = new('MapRange')
    ramp.inputs['From Min'].default_value, ramp.inputs['From Max'].default_value = .0, .045
    ramp.inputs['To Min'].default_value, ramp.inputs['To Max'].default_value = 1.35, 1
    link(rib, ramp.inputs[0])
    rib_tone = _math(new, link, 'MULTIPLY', ramp.outputs[0],
        _math(new, link, 'ADD', _math(new, link, 'MULTIPLY', vein, .07), 1.0))
    col = new('VectorMath', operation='SCALE')
    link(tint.outputs['Color'], col.inputs[0])
    link(_math(new, link, 'MULTIPLY', rib_tone, tone), col.inputs['Scale'])
    bump = new('Bump')
    # flat veins: deep ones turn small leaves into white mirrors
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = .5, .00005
    link(vein, bump.inputs['Height'])
    diff, trans, gloss, mix, top, out = new('BsdfDiffuse'), new('BsdfTranslucent'), new('BsdfGlossy'), new(
        'MixShader'), new('MixShader'), new('OutputMaterial')
    warm = new('VectorMath', operation='MULTIPLY')
    link(col.outputs[0], warm.inputs[0])
    warm.inputs[1].default_value = (1.55, 1.75, .55)
    link(col.outputs[0], diff.inputs[0])
    link(warm.outputs[0], trans.inputs[0])
    gloss.inputs['Roughness'].default_value, gloss.inputs[0].default_value = .36, (.62, .66, .60, 1)
    mix.inputs[0].default_value = through
    fr = new('Fresnel')
    fr.inputs[0].default_value = shine
    for x in (diff, gloss, fr):
        link(bump.outputs[0], x.inputs['Normal'])
    link(diff.outputs[0], mix.inputs[1])
    link(trans.outputs[0], mix.inputs[2])
    link(fr.outputs[0], top.inputs[0])
    link(mix.outputs[0], top.inputs[1])
    link(gloss.outputs[0], top.inputs[2])
    link(top.outputs[0], out.inputs[0])
    return m


def _rough(m_name, moss_amount, scale, bump_mm):
    m, nt, new, link = _nodes(m_name)
    if nt is None:
        return m
    tint, geo, pos = _attr(new, 'tint'), new('NewGeometry'), new('TexCoord')
    n1, n2, n3 = [new('TexNoise') for _ in range(3)]
    for n, s, d in ((n1, .9 * scale, 6), (n2, 14 * scale, 8), (n3, 160 * scale, 5)):
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = s, d
        link(pos.outputs['Object'], n.inputs['Vector'])
    up = new('SeparateXYZ')
    link(geo.outputs['Normal'], up.inputs[0])
    m1 = _math(new, link, 'ADD', _math(new, link, 'MULTIPLY', up.outputs[2], .33),
        _math(new, link, 'ADD', _math(new, link, 'MULTIPLY', n1.outputs[0], .9),
            _math(new, link, 'MULTIPLY', n2.outputs[0], .55)))
    r = new('MapRange')
    r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = .80 - moss_amount, .92 - moss_amount
    link(m1, r.inputs[0])
    kind = _attr(new, 'kind')
    stone = _math(new, link, 'MULTIPLY', r.outputs[0],
        _math(new, link, 'LESS_THAN', kind.outputs['Fac'], .5)) if m_name == 'RV_rock' else r.outputs[0]
    # stone (kind 0) and sand (kind 1) carry data for the original's own shader instead of a colour: they get
    # limestone and river sand here
    lime, sand, own1, own2 = new('ValToRGB'), new('ValToRGB'), new('Mix', data_type='RGBA'), new('Mix',
        data_type='RGBA')
    for r_, a_, b_ in ((lime, (.045, .040, .032, 1), (.34, .30, .235, 1)),
        (sand, (.20, .135, .07, 1), (.47, .35, .21, 1))):
        r_.color_ramp.elements[0].color, r_.color_ramp.elements[1].color = a_, b_
        r_.color_ramp.elements[0].position, r_.color_ramp.elements[1].position = .32, .72
        link(n2.outputs[0], r_.inputs[0])
    solid = 1 if m_name == 'RV_rock' else 0
    link(_math(new, link, 'MULTIPLY', _math(new, link, 'LESS_THAN', kind.outputs['Fac'], .5), solid), own1.inputs[0])
    link(tint.outputs['Color'], own1.inputs[6])
    link(lime.outputs[0], own1.inputs[7])
    link(_math(new, link, 'MULTIPLY', _math(new, link, 'COMPARE', kind.outputs['Fac'], 1.0), solid), own2.inputs[0])
    link(own1.outputs[2], own2.inputs[6])
    link(sand.outputs[0], own2.inputs[7])
    stain = new('VectorMath', operation='SCALE')
    link(own2.outputs[2], stain.inputs[0])
    link(_math(new, link, 'ADD', _math(new, link, 'MULTIPLY', n2.outputs[0], 1.1), .45), stain.inputs['Scale'])
    moss_c, mix = new('ValToRGB'), new('Mix', data_type='RGBA')
    moss_c.color_ramp.elements[0].color, moss_c.color_ramp.elements[1].color = (.018, .034, .005, 1), (.155, .185,
        .018, 1)
    moss_c.color_ramp.elements[0].position, moss_c.color_ramp.elements[1].position = .33, .68
    link(n3.outputs[0], moss_c.inputs[0])
    link(stone, mix.inputs[0])
    link(stain.outputs[0], mix.inputs[6])
    link(moss_c.outputs[0], mix.inputs[7])
    b, out, bump = new('BsdfPrincipled'), new('OutputMaterial'), new('Bump')
    link(mix.outputs[2], b.inputs['Base Color'])
    wet = new('MapRange')  # wet and dark near the water
    wet.inputs['From Min'].default_value, wet.inputs['From Max'].default_value = .05, .5
    z = new('SeparateXYZ')
    link(geo.outputs['Position'], z.inputs[0])
    link(z.outputs[2], wet.inputs[0])
    wet.inputs['To Min'].default_value, wet.inputs['To Max'].default_value = .28, .82
    link(_math(new, link, 'ADD', wet.outputs[0], _math(new, link, 'MULTIPLY', n2.outputs[0], .12)),
        b.inputs['Roughness'])
    bump.inputs['Distance'].default_value = bump_mm / 1000
    tuft = new('TexVoronoi')  # far moss: small cushions instead of a smooth coat
    tuft.inputs['Scale'].default_value = 95
    link(pos.outputs['Object'], tuft.inputs['Vector'])
    cushions = _math(new, link, 'MULTIPLY', stone,
        _math(new, link, 'MULTIPLY', _math(new, link, 'SUBTRACT', .55, tuft.outputs['Distance']), 1.1))
    link(_math(new, link, 'ADD', cushions,
            _math(new, link, 'ADD', n2.outputs[0], _math(new, link, 'MULTIPLY', n3.outputs[0], .5))),
        bump.inputs['Height'])
    link(bump.outputs[0], b.inputs['Normal'])
    link(b.outputs[0], out.inputs[0])
    return m


def rock():
    return _rough('RV_rock', .10, 1.0, 14)


def bark():
    return _rough('RV_bark', -.12, 2.2, 6)


# ------------------------------------------------------------------ water
def light(scene, clouds=.7):
    """The sun where the original has it. clouds 0 = hard sun (leaves in it turn white, five to seven
    stops above the shade), 0.7 = the sun behind mist, a tenth as strong, sky brighter: the soft light of nature
    films."""
    import real_light as rl
    from mathutils import Vector
    s = Vector(SUN).normalized()
    rl.daylight(scene, math.degrees(math.asin(s.z)), math.degrees(math.atan2(s.x, s.y)), 4 + 4 * clouds)
    nt = scene.world.node_tree
    next(n for n in nt.nodes if n.type == 'TEX_SKY').sun_intensity = max(1 - clouds, 0) ** 2
    next(n for n in nt.nodes if n.type == 'BACKGROUND').inputs[1].default_value = 1 + 2 * clouds
    return s


def water(scene, x=(-7, 7), y=(-7, 26), step=.12, colour=(.75, .20, .36)):
    """The pool: mirrors at a flat angle, green with depth (`colour` = how much red, green, blue one metre of water
    swallows). No light is lost under it."""
    m, nt, new, link = _nodes('RV_water')
    nx, ny = int((x[1] - x[0]) / step), int((y[1] - y[0]) / step)
    X, Y_ = np.meshgrid(np.linspace(*x, nx), np.linspace(*y, ny))
    dg, dep = bpy.context.evaluated_depsgraph_get(), np.zeros(nx * ny)
    ground = bpy.data.objects['Ravine_ground']
    for i, (a, b) in enumerate(zip(X.ravel(), Y_.ravel())):
        ok, p, _, _ = ground.ray_cast((a, b, .02), (0, 0, -1), distance=6, depsgraph=dg)
        dep[i] = -p.z if ok else 2.5
    q = np.arange(nx * ny).reshape(ny, nx)
    t = np.concatenate([np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:]], -1).reshape(-1, 3),
            np.stack([q[:-1, :-1], q[1:, 1:], q[1:, :-1]], -1).reshape(-1, 3)])
    ob = mesh('Ravine_pool', np.stack([X.ravel(), Y_.ravel(), np.zeros(nx * ny)], 1), t, np.zeros((nx * ny, 3)), None,
        np.clip(dep, 0, 6), m)
    if nt is None:
        return ob
    k, sw = _attr(new, 'kind'), new('CombineXYZ')
    lw = new('LayerWeight')
    path = _math(new, link, 'MULTIPLY', k.outputs['Fac'], 1.7)  # down and up again, a little slanted
    for i, c in enumerate(colour):
        link(_math(new, link, 'POWER', math.exp(-c), path), sw.inputs[i])
    pos, bump = new('TexCoord'), new('Bump')
    hs = []
    for s, stretch in ((1.6, 1.0), (7.0, 1.0), (26.0, 1.0)):
        n = new('TexNoise')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = s, 2
        link(pos.outputs['Object'], n.inputs['Vector'])
        hs.append(_math(new, link, 'MULTIPLY', n.outputs[0], .030 / s ** .9))
    link(_math(new, link, 'ADD', hs[0], _math(new, link, 'ADD', hs[1], hs[2])), bump.inputs['Height'])
    bump.inputs['Distance'].default_value = 1
    tr, gl, fr, mix, out = new('BsdfTransparent'), new('BsdfGlossy'), new('Fresnel'), new('MixShader'), new(
        'OutputMaterial')
    fr.inputs[0].default_value = 1.33
    gl.inputs['Roughness'].default_value = .02
    link(bump.outputs[0], fr.inputs['Normal'])
    link(bump.outputs[0], gl.inputs['Normal'])
    link(sw.outputs[0], tr.inputs[0])
    link(fr.outputs[0], mix.inputs[0])
    link(tr.outputs[0], mix.inputs[1])
    link(gl.outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs[0])
    return ob


def fall(scene, folder, seed=3, time_s=0.0, wide=1.0):
    """The waterfall: three curtains one behind the other along the real path of the jet, torn into streaks that fall
    with the water (time_s in seconds),
    drops that have left it, and foam where it hits the pool. Everything depends on time_s alone."""
    J = np.array([[float(v) for v in l.split()[1:]] for l in open(os.path.join(folder, 'scene.txt'))
            if l.startswith('jet')])
    J = J[np.argsort(J[:, 6])]
    age, rng = J[:, 6], np.random.default_rng(seed)
    life = age[-1]
    at = lambda a: np.stack([np.interp(a, age, J[:, 0]), -np.interp(a, age, J[:, 2]), np.interp(a, age, J[:, 1])], -1)
    P, T, ST, K, k = [], [], [], [], 0
    na, nu = 90, 48
    for s in range(3):  # curtains
        a, u = np.meshgrid(np.linspace(0, life, na), np.linspace(-1, 1, nu), indexing='ij')
        c = at(a.ravel()).reshape(na, nu, 3)
        f = a / life
        ph = s * 2.1
        c[..., 0] += u * (.44 + .20 * f) * wide + .05 * f * np.sin(7 * u + ph + 5 * (a - time_s))
        c[...,
            1] -= (.05 * s - .05) + .10 * f * np.sin(5 * u + ph * 2) + .05 * f * np.sin(16 * u + 9 * (a - time_s)
            + ph)
        q = k + np.arange(na * nu).reshape(na, nu)
        P.append(c.reshape(-1, 3))
        ST.append(np.stack([u.ravel() * .5 + .5, (a.ravel() + 4 + .37 * s) / 8], 1))  # place across, age of the water
        K.append(np.full(na * nu, s, float))
        T += [np.stack([q[:-1, :-1], q[1:, :-1], q[1:, 1:]], -1).reshape(-1, 3),
            np.stack([q[:-1, :-1], q[1:, 1:], q[:-1, 1:]], -1).reshape(-1, 3)]
        k += na * nu
    nd = 9000  # drops: leave the curtain somewhere and fall on, a little to the side
    a0 = ((rng.random(nd) + time_s / life) % 1.0) * life
    c = at(a0)
    g = a0 / life
    c[:, 0] += rng.normal(0, .36, nd) * (.8 + .9 * g) * wide
    c[:, 1] -= rng.normal(0, .10, nd) * (.3 + 2.2 * g)
    size = rng.uniform(.0015, .006, nd)
    nf = 9000  # foam and splashes around the place of impact, thrown up and falling back
    t0 = (rng.random(nf) + time_s / .55) % 1.0 * .55
    v = np.stack([rng.normal(0, .75, nf), rng.normal(0, .55, nf), rng.uniform(.3, 2.6, nf)], 1)
    b = np.stack([rng.normal(-1.6, .34 * wide, nf), rng.normal(23.58, .16, nf), np.zeros(nf)], 1) + v * t0[:, None]
    b[:, 2] = np.maximum(b[:, 2] - 4.9 * t0 ** 2, .004)
    pts, size = np.concatenate([c, b]), np.concatenate([size, rng.uniform(.002, .011, nf)])
    n = len(pts)
    P.append(
        np.concatenate([pts + size[:,
                    None] * d for d in np.array([(1, 0, 0), (-.5, .87, 0), (-.5, -.87, 0), (0, 0, 1.5)])]))
    q = k + np.arange(n)
    T.append(
        np.concatenate([np.stack([q + n * i, q + n * j, q + n * l], 1) for i, j, l in ((0, 1, 3), (1, 2, 3),
                    (2, 0, 3), (0, 2, 1))]))
    ST.append(np.zeros((4 * n, 2)))
    K.append(np.full(4 * n, 9.0))
    m, nt, new, link = _nodes('RV_white_water')
    if nt is not None:
        st, kind, sep, co, n1, n2 = _attr(new, 'st'), _attr(new,
            'kind'), new('SeparateXYZ'), new('CombineXYZ'), new('TexNoise'), new('TexNoise')
        link(st.outputs['Vector'], sep.inputs[0])
        clock = new('Value')
        clock.name = 'RV_clock'  # the pattern is fixed to the falling water: age minus time
        fallen = _math(new, link, 'SUBTRACT', _math(new, link, 'MULTIPLY', sep.outputs[1], 8.0), clock.outputs[0])
        link(_math(new, link, 'MULTIPLY', sep.outputs[0], 34.0), co.inputs[0])
        link(_math(new, link, 'MULTIPLY', fallen, 6.5), co.inputs[1])
        link(_math(new, link, 'MULTIPLY', kind.outputs['Fac'], 11.3), co.inputs[2])
        for n_, s, d in ((n1, 1.0, 7), (n2, .28, 3)):
            n_.inputs['Scale'].default_value, n_.inputs['Detail'].default_value, n_.inputs[
                'Roughness'].default_value = s, d, .62
            link(co.outputs[0], n_.inputs['Vector'])
        edge = _math(new, link, 'MULTIPLY',
            _math(new, link, 'ABSOLUTE', _math(new, link, 'SUBTRACT', sep.outputs[0], .5), None), 2.0)
        full = new('MapRange')
        full.inputs['From Min'].default_value, full.inputs['From Max'].default_value = .40, .66
        link(_math(new, link, 'SUBTRACT',
                _math(new, link, 'ADD', _math(new, link, 'MULTIPLY', n1.outputs[0], .62),
                    _math(new, link, 'MULTIPLY', n2.outputs[0], .46)),
                _math(new, link, 'MULTIPLY', _math(new, link, 'POWER', edge, 5.0), .22)), full.inputs[0])
        cover = _math(new, link, 'MAXIMUM', _math(new, link, 'MULTIPLY', full.outputs[0], .92),
            _math(new, link, 'GREATER_THAN', kind.outputs['Fac'], 8.0))
        d, tr, mi, air, mix, out = new('BsdfDiffuse'), new('BsdfTranslucent'), new('MixShader'), new(
            'BsdfTransparent'), new('MixShader'), new('OutputMaterial')
        d.inputs[0].default_value = tr.inputs[0].default_value = (.86, .90, .92, 1)
        link(d.outputs[0], mi.inputs[1])
        link(tr.outputs[0], mi.inputs[2])
        link(cover, mix.inputs[0])
        link(air.outputs[0], mix.inputs[1])
        link(mi.outputs[0], mix.inputs[2])
        link(mix.outputs[0], out.inputs[0])
    m.node_tree.nodes['RV_clock'].outputs[0].default_value = time_s
    p = np.concatenate(P)
    return mesh('Ravine_fall', p, np.concatenate(T), np.full((len(p), 3), 220), np.concatenate(ST) * 65535,
        np.concatenate(K), m)


def moss(scene, folder, eye, reach=4.0, size=1.0):
    """Every single moss shoot within `reach` metres as a small rosette of nine leaves, standing where it grows."""
    s = np.fromfile(os.path.join(folder, 'banks.shoots'), V)
    p = s['p'][:, [0, 2, 1]] * np.array([1, -1, 1], np.float32)
    near = np.linalg.norm(p - np.array(eye, np.float32), axis=1) < reach
    s, p = s[near], p[near]
    n = s['n'][:, [0, 2, 1]].astype(np.float32) * np.array([1, -1, 1], np.float32)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    seed, h = s['uv'][:, 0] / 65535.0, (.0032 + .0084 * s['uv'][:, 1] / 65535.0) * 1.3 * size
    a = np.where(np.abs(n[:, 2:]) > .9, np.array([[1.0, 0, 0]]), np.array([[0, 0, 1.0]]))
    r = np.cross(n, a)
    r /= np.linalg.norm(r, axis=1, keepdims=True)
    u = np.cross(n, r)
    P, T, c = [], [], (srgb(s['c'] / 255.0) * 255)
    m = len(p)
    for j in range(9):
        ag = (8 - j) / 8
        phi = 6.283 * seed + 2.39996 * j
        rad = r * np.cos(phi)[:, None] + u * np.sin(phi)[:, None]
        ac = np.cross(n, rad)
        hh = h[:, None]
        for q, (x, y,
            w) in enumerate(((.02, 0, 0), (.45 + .3 * ag, .62 - .35 * ag, .17), (.45 + .3 * ag, .62 - .35 * ag, -.17),
                (.62 + .75 * ag, 1.15 - .85 * ag, 0))):
            P.append(p + hh * (rad * x + n * y + ac * w))
        k = np.arange(m) + 4 * j * m
        T += [np.stack([k, k + m, k + 2 * m], 1), np.stack([k + m, k + 3 * m, k + 2 * m], 1)]
    col = np.tile(s['c'], (36, 1))
    st = np.tile(np.array([[.5, .1]]) * 65535, (36 * m, 1))
    print('RAVINE moss: %d shoots, %.1f million triangles' % (m, 18 * m / 1e6))
    return mesh('Ravine_moss', np.concatenate(P), np.concatenate(T), col, st, np.full(36 * m, 3),
        leaf('RV_moss', 1.12, .35), np.tile(np.repeat([0, .05, .05, .09], m), 9))
