"""Light patterns behind glass and water (caustics) for Blender's Cycles, which draws only a dull shadow there.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, caustics
    g = caustics.tumbler(at=(0, 0, .76), radius=.036, height=.095, water=.6)     # a glass of water: three clean surfaces
    caustics.throw(g, sun, z=.76, name="glass")          # sun = direction TO the sun (what real_light.daylight returns),
                                                         # z = height of the table. 5 to 20 s on the card

Own glasses, bottles, lenses, a pool: throw([(object, index inside, index outside, tint), ...], sun, z), one entry for
every SURFACE, normals from inside to outside; glass 1.5, water 1.333, air 1.0. Where water touches glass that is one
surface with inside 1.333 and outside 1.5. Fine colour fringes: give three numbers (red, green, blue), as in GLASS.
caustics.look(object, ior) gives the material.

How it works: Mitsuba 3 shoots the sun's rays through the parts (photons.py) and counts them on the table. An invisible
sheet 0.3 mm above the table then lets exactly so much sunlight through: only rays that go to the sun, the soft light of
the sky is left alone. Cycles' own caustics are switched off for the scene, otherwise the light counts twice.

Checked against LuxCore, an independent program (tests/caustics_truth_luxcore.py): the same streak, fan and loop at the
same places, correlation .93; LuxCore needed 280 s on ten threads, this 6 s on the card.

Limits: one flat thing per throw (table, floor, bottom of a pool); only the sun or one far lamp; light that metal or
water MIRRORS onto walls is not built. The pattern is a picture in caustics.OUT (folder made/caustics of the store); a film
sets caustics.OUT to a folder of its own before throw(). A moving glass or waves: throw(..., frame=f) for every picture.
"""

# kit: runs=module needs=env-optics card=yes test=test_photons from=mitsuba,luxcore

import os, sys, json, math, subprocess, time
import bpy, numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

GLASS = [1.514, 1.519, 1.527]
WATER = [1.331, 1.333, 1.337]
OUT = moviekit.made("caustics")


def lathe(name, prof, at=(0, 0, 0), n=128, close=False):
    """turns a line of (radius, height) round the upright axis; the normals look to the left of the way one walks along the line (upwards along the outside = outwards)"""
    V, F, ring = [], [], []
    for r, z in prof:
        if r < 1e-7:
            ring.append([len(V)])
            V.append((0, 0, z))
        else:
            ring.append(list(range(len(V), len(V) + n)))
            V += [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]
    for a, b in zip(ring, ring[1:]):
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1 and len(b) == 1:
                continue
            F.append((a[0], b[j], b[i]) if len(a) == 1 else (a[i], a[j], b[0]) if len(b) == 1 else (a[i], a[j], b[j],
                    b[i]))
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.update()
    me.shade_smooth()
    o = bpy.data.objects.new(name, me)
    o.location = at
    bpy.context.scene.collection.objects.link(o)
    return o


def rounded(P, r, n=6):
    """rounds the corners of a line (radius r)"""
    out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        b_, u, v = Vector(b), Vector(a) - Vector(b), Vector(c) - Vector(b)
        q = min(r, .45 * u.length, .45 * v.length)
        s, e = b_ + u.normalized() * q, b_ + v.normalized() * q
        out += [tuple(s.lerp(b_, t).lerp(b_.lerp(e, t), t)) for t in [i / n for i in range(n + 1)]]
    return out + [P[-1]]


def look(o, ior, tint=(1, 1, 1), shade=.92):
    """clear material; for shadow rays it is (nearly) not there: its light and its shadow come from throw()"""
    m = bpy.data.materials.new(o.name)
    m.use_nodes = True
    N, K = m.node_tree.nodes, m.node_tree.links
    N.clear()
    out, mix, lp, gl, tr = [N.new('ShaderNode' + k) for k in ('OutputMaterial', 'MixShader', 'LightPath', 'BsdfGlass',
            'BsdfTransparent')]
    gl.inputs['IOR'].default_value = ior
    gl.inputs['Roughness'].default_value = 0
    gl.inputs['Color'].default_value = (*tint, 1)
    tr.inputs[0].default_value = (shade, shade, shade, 1)
    K.new(lp.outputs['Is Shadow Ray'], mix.inputs[0])
    K.new(gl.outputs[0], mix.inputs[1])
    K.new(tr.outputs[0], mix.inputs[2])
    K.new(mix.outputs[0], out.inputs[0])
    o.data.materials.clear()
    o.data.materials.append(m)
    return m


def tumbler(name='Tumbler', at=(0, 0, 0), radius=.036, height=.095, wall=.0022, foot=.011, water=.6, flare=1.08,
    tint=(.985, .995, .99)):
    """a straight drinking glass with a thick foot; water = how full (0 = empty). Returns the parts for throw()"""
    R = lambda z: radius * (1 + (flare - 1) * z / height)
    zi = foot
    top = height
    w = zi + water * (top - .012 - zi) if water else zi
    outer = rounded([(0, .0008), (radius * .80, .0), (R(.002), .0012), (R(top), top - .0012),
            (R(top) - wall / 2, top), (R(top) - wall, top - .0012)], .0035)
    inner_low = rounded([(R(w) - wall, w), (R(zi) - wall, zi + .0005), (0, zi)], .006)
    P = []
    if water:
        a = lathe(name + '_glass', outer + [(R(w) - wall, w)], at)
        b = lathe(name + '_wet', inner_low[::-1], at)
        men = [(R(w) - wall, w)] + [(R(w) - wall - q * .0045, w - .0016 * (1 - (1 - q) ** 2)) for q in (.25, .5, .75,
                1)]
        c = lathe(name + '_water', men + [(0, w - .0016)], at)
        look(a, 1.52, tint)
        look(b, 1.333 / 1.52)
        look(c, 1.333)
        P = [(a, GLASS, 1.0, tint), (b, WATER, GLASS, (1, 1, 1)), (c, WATER, 1.0, (1, 1, 1))]
    else:
        a = lathe(name + '_glass', outer + inner_low, at)
        look(a, 1.52, tint)
        P = [(a, GLASS, 1.0, tint)]
    return P


def _ply(o, f):
    D = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(D)
    me = e.to_mesh()
    me.calc_loop_triangles()
    V = np.empty(3 * len(me.vertices), np.float32)
    me.vertices.foreach_get('co', V)
    M = np.array(o.matrix_world)
    V = V.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    T = np.empty(3 * len(me.loop_triangles), np.int32)
    me.loop_triangles.foreach_get('vertices', T)
    T = T.reshape(-1, 3)
    N = np.empty(3 * len(me.vertices), np.float32)
    me.vertices.foreach_get('normal', N)
    N = N.reshape(-1, 3) @ np.linalg.inv(M[:3, :3])
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    e.to_mesh_clear()
    with open(f, 'wb') as h:
        h.write(
            (
                'ply\nformat binary_little_endian 1.0\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nelement face %d\nproperty list uchar int vertex_indices\nend_header\n' % (
                    len(V), len(T))).encode())
        h.write(np.hstack([V, N]).astype('<f4').tobytes())
        a = np.empty(len(T), dtype=[('n', 'u1'), ('v', '<i4', 3)])
        a['n'] = 3
        a['v'] = T
        h.write(a.tobytes())
    return V


# cpu=True only when LLVM is installed one day
def throw(parts, sun, z=0.0, name='glass', box=None, cell=.00035, rays=240, size=.545, frame=None, cpu=False,
    soft=.6):
    d = OUT
    os.makedirs(d, exist_ok=True)
    bpy.context.view_layer.update()
    S = Vector(sun).normalized()
    tag = name + ('' if frame is None else '_%04d' % frame)
    J = dict(parts=[], sun=list(S), size=size, z=z, cell=cell, rays=rays, out='%s/%s.npy' % (d, tag))
    P = []
    for i, (o, a, b, t) in enumerate(parts):
        f = '%s/%s_%d.ply' % (d, tag, i)
        P.append(_ply(o, f))
        J['parts'].append(dict(file=f, inside=a, outside=b, tint=list(t)))
    P = np.vstack(P)
    k = Vector((-S.x, -S.y)) / max(S.z, .05)
    h = P[:, 2] - z
    X, Y = np.r_[P[:, 0], P[:, 0] + k.x * h], np.r_[P[:, 1], P[:, 1] + k.y * h]
    m = .035
    if box is None:
        box = (float(X.min() - m), float(Y.min() - m), float(X.max() + m), float(Y.max() + m))
    J['box'] = list(box)
    f = '%s/%s.json' % (d, tag)
    json.dump(J, open(f, 'w'))
    t = time.time()
    e = moviekit.child_env()
    if not cpu:
        e.pop('CUDA_VISIBLE_DEVICES', None)
    c = [moviekit.python("optics"), moviekit.skill("light", "scripts", "photons.py"), f] + (['--cpu'] if cpu else [])
    q = subprocess.run(c, capture_output=True, text=True, env=e, encoding='utf-8', errors='replace')
    print(next((l for l in q.stdout.splitlines() if 'PHOTONS' in l),
            'PHOTONS FAILED: ' + (q.stdout + q.stderr)[-900:]), flush=True)
    M = np.load(J['out'])
    H, W = M.shape[:2]
    edge = np.ones((H, W))
    r = max(2, int(.012 / cell))
    ramp = lambda n: np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / r, 0, 1)
    edge = ramp(H)[:, None] * ramp(W)[None]
    M = 1 + (M - 1) * edge[..., None]
    if soft:  # the last grain of the counting, not the pattern
        g = max(1, int(round(3 * soft)))
        x = np.arange(-g, g + 1)
        w = np.exp(-x ** 2 / (2 * soft ** 2))
        w /= w.sum()
        M = np.apply_along_axis(lambda v: np.convolve(v, w, 'same'), 0, np.pad(M, ((g, g), (g, g), (0, 0)), 'edge'))
        M = np.apply_along_axis(lambda v: np.convolve(v, w, 'same'), 1, M)[g:-g, g:-g]
    im = bpy.data.images.new('Light_' + tag, W, H, float_buffer=True, alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.dstack([M, np.ones((H, W))]).astype(np.float32).ravel())
    im.filepath_raw = '%s/%s.exr' % (d, tag)
    im.file_format = 'OPEN_EXR'
    im.save()
    sheet(box, z, S, im, 'Light_' + tag, size)
    bpy.context.scene.cycles.caustics_refractive = bpy.context.scene.cycles.caustics_reflective = False
    print('THROWN %s: %.1f s, light on %.0f x %.0f cm of the table' % (tag, time.time() - t, 100 * (box[2] - box[0]),
            100 * (box[3] - box[1])))
    return M, box


def sheet(box, z, S, im, name, size=.545, lift=.0003):
    x0, y0, x1, y1 = box
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, z + lift), (x1, y0, z + lift), (x1, y1, z + lift), (x0, y1, z + lift)], [],
        [(0, 1, 2, 3)])
    u = me.uv_layers.new()
    [setattr(u.data[i], 'uv', q) for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)))]
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, K = m.node_tree.nodes, m.node_tree.links
    N.clear()
    me.materials.append(m)
    out, tr, tx, ge, dt, gt, lp, mu, mi = [N.new(k) for k in ('ShaderNodeOutputMaterial', 'ShaderNodeBsdfTransparent',
            'ShaderNodeTexImage', 'ShaderNodeNewGeometry', 'ShaderNodeVectorMath', 'ShaderNodeMath',
            'ShaderNodeLightPath', 'ShaderNodeMath', 'ShaderNodeMix')]
    tx.image = im
    tx.interpolation = 'Cubic'
    tx.extension = 'EXTEND'
    dt.operation = 'DOT_PRODUCT'
    K.new(ge.outputs['Incoming'], dt.inputs[0])
    dt.inputs[1].default_value = -S
    gt.operation = 'GREATER_THAN'
    K.new(dt.outputs['Value'], gt.inputs[0])
    gt.inputs[1].default_value = math.cos(math.radians(max(size, .545) * 1.5))
    mu.operation = 'MULTIPLY'
    K.new(gt.outputs[0], mu.inputs[0])
    K.new(lp.outputs['Is Shadow Ray'], mu.inputs[1])
    mi.data_type = 'RGBA'
    K.new(mu.outputs[0], mi.inputs[0])
    mi.inputs[6].default_value = (1, 1, 1, 1)
    K.new(tx.outputs[0], mi.inputs[7])
    K.new(mi.outputs[2], tr.inputs[0])
    K.new(tr.outputs[0], out.inputs[0])
    m.surface_render_method = 'BLENDED' if hasattr(m, 'surface_render_method') else m.surface_render_method
    return o
