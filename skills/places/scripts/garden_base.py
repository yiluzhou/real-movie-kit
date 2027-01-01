"""Shared small things of lawn, leaves, stains, breeze and sky_for_sun (seeded chance, meshes, copies, nodes).

Films import those, not this file. Seeded chance without Python's hash(), quick meshes from numpy, one instancing object
(geometry nodes, stored in the file, no script needed to render), a short way to write materials, pictures without a
library, distances to outlines, and what a thing costs.

Units everywhere: metres, linear colours, pictures as numpy arrays with row 0 at the TOP.
"""

# kit: runs=module card=no test=test_garden

import math
import os
import struct
import time
import zlib
import sys


import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

try:
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector
except ImportError:
    # stains.py also paints in plain Python
    bpy = None

# prepared leaf sheets, painted walls, turned skies; may be emptied at any time
CACHE = moviekit.made('garden')
Y = np.array([.2126, .7152, .0722])


# ------------------------------------------------------------------ chance
def rng(seed, *words):
    """The same numbers for the same seed and words in every run and on every computer."""
    return np.random.default_rng([int(seed) & 0xffffffff] + [zlib.crc32(str(w).encode()) for w in words])


def _corner(ix, iy, s):
    h = (ix * 374761393 + iy * 668265263 + s * 974711) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffffff).astype(np.float32) / 16777215


def noise(x, y, size, seed=0, octaves=2, rough=.5):
    """Smooth chance over the plane, 0 to 1, middle .5; `size` = metres from hill to hill. For points; pictures use
    `field`."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    out, amp, total = np.zeros(np.broadcast(x, y).shape, np.float32), 1.0, 0.0
    for o in range(octaves):
        u, v = x / size * 2 ** o + 17.3 * o, y / size * 2 ** o - 9.1 * o
        iu, iv = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
        fu, fv = (u - iu).astype(np.float32), (v - iv).astype(np.float32)
        fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
        s = int(seed) * 131 + o
        a = _corner(iu, iv, s) * (1 - fu) + _corner(iu + 1, iv, s) * fu
        b = _corner(iu, iv + 1, s) * (1 - fu) + _corner(iu + 1, iv + 1, s) * fu
        out, total, amp = out + amp * (a * (1 - fv) + b * fv), total + amp, amp * rough
    return out / total


def field(h, w, cell, g, octaves=1, rough=.5):
    """The same for a whole picture (h, w) in pixels, fast; cell = pixels from hill to hill, a number or (vertical,
    horizontal). 0 to 1."""
    cy, cx = (cell, cell) if np.isscalar(cell) else cell
    out, amp, total = np.zeros((h, w), np.float32), 1.0, 0.0
    for o in range(octaves):
        a, b = max(cy / 2 ** o, 1.0), max(cx / 2 ** o, 1.0)
        G = g.random((int(h / a) + 3, int(w / b) + 3), np.float32)
        for ax, (n, c) in enumerate(((h, a), (w, b))):
            t = (np.arange(n, dtype=np.float32) + .5) / c + g.random() * .99
            i = t.astype(np.int32)
            f = t - i
            f = f * f * (3 - 2 * f)
            G = (G[i] * (1 - f)[:, None] + G[i + 1] * f[:, None]) if ax == 0 else (G[:, i] * (1 - f) + G[:,
                    i + 1] * f)
        out, total, amp = out + amp * G, total + amp, amp * rough
    return out / total


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blur(a, s):
    """Three box blurs, nearly a Gauss of s pixels; keeps the size, repeats the edge."""
    r = max(int(round(s * 1.0)), 1)
    a = np.asarray(a, np.float32)
    for ax in (0, 1):
        for _ in range(3):
            p = np.take(a, np.clip(np.arange(-r - 1, a.shape[ax] + r), 0, a.shape[ax] - 1),
                axis=ax).astype(np.float64)
            c = np.cumsum(p, axis=ax)
            n = 2 * r + 1
            a = ((np.take(c, np.arange(n, c.shape[ax]), axis=ax) - np.take(c, np.arange(0, c.shape[ax] - n),
                        axis=ax)) / n).astype(np.float32)
    return a


# ------------------------------------------------------------------ outlines
def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def disc(x, y, r, n=24):
    return [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def sdf(poly, x, y):
    """Distance to an outline in metres, negative inside."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    P = np.asarray(poly, float)
    d2, inside = np.full(np.broadcast(x, y).shape, 1e18), np.zeros(np.broadcast(x, y).shape, bool)
    for (ax, ay), (bx, by) in zip(P, np.roll(P, -1, 0)):
        ex, ey, wx, wy = bx - ax, by - ay, x - ax, y - ay
        t = np.clip((wx * ex + wy * ey) / max(ex * ex + ey * ey, 1e-18), 0, 1)
        d2 = np.minimum(d2, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
        if ay != by:
            inside ^= ((ay > y) != (by > y)) & (x < ex * (y - ay) / (by - ay) + ax)
    return np.where(inside, -1, 1) * np.sqrt(d2)


# ------------------------------------------------------------------ meshes
class Soup:
    """Collects pieces of mesh and makes one of them. Attributes sit on the points: x=1.0, tint=(n, 3 or 4), uv=(n,
    2)."""
    def __init__(self):
        self.parts, self.n = [], 0

    def add(self, v, quads=None, tris=None, mat=0, **attr):
        v = np.asarray(v, np.float32).reshape(-1, 3)
        q = np.asarray(quads if quads is not None else np.zeros((0, 4)), np.int64).reshape(-1, 4) + self.n
        t = np.asarray(tris if tris is not None else np.zeros((0, 3)), np.int64).reshape(-1, 3) + self.n
        A = {}
        for k, a in attr.items():
            a = np.asarray(a, np.float32)
            A[k] = np.full(len(v), a, np.float32) if a.ndim == 0 else np.broadcast_to(a,
                (len(v), a.shape[-1])).astype(np.float32) if a.ndim == 1 and len(a) != len(v) else a.reshape(len(v),
                -1) if a.ndim > 1 else a
        self.parts.append((v, q, t, np.broadcast_to(np.asarray(mat), (len(q),)) if np.ndim(mat) == 0 else np.asarray(mat)[:len(q)],
                           np.broadcast_to(np.asarray(mat), (len(t),)) if np.ndim(mat) == 0 else np.asarray(mat)[len(q):], A))
        self.n += len(v)
        return self

    @property
    def verts(self):
        return np.concatenate([p[0] for p in self.parts]) if self.parts else np.zeros((0, 3), np.float32)

    def tris(self):
        """All faces as triangles, for tests."""
        Q, T = np.concatenate([p[1] for p in self.parts]), np.concatenate([p[2] for p in self.parts])
        return np.concatenate([Q[:, :3], Q[:, [0, 2, 3]], T])

    def mesh(self, name, mats=(), smooth=True):
        me = bpy.data.meshes.new(name)
        V, Q, T = self.verts, np.concatenate([p[1] for p in self.parts]), np.concatenate([p[2] for p in self.parts])
        me.vertices.add(len(V))
        me.vertices.foreach_set('co', V.ravel())
        me.loops.add(Q.size + T.size)
        me.loops.foreach_set('vertex_index', np.concatenate([Q.ravel(), T.ravel()]).astype(np.int32))
        me.polygons.add(len(Q) + len(T))
        me.polygons.foreach_set('loop_start',
            np.concatenate([np.arange(len(Q)) * 4, Q.size + np.arange(len(T)) * 3]).astype(np.int32))
        me.polygons.foreach_set('material_index',
            np.concatenate([p[3] for p in self.parts] + [p[4] for p in self.parts]).astype(np.int32))
        me.polygons.foreach_set('use_smooth', np.full(len(Q) + len(T), smooth))
        names = {}
        for p in self.parts:
            for k, a in p[5].items():
                names[k] = 1 if a.ndim == 1 else a.shape[1]
        for k, d in names.items():
            put(me, k,
                np.concatenate([p[5].get(k,
                            np.zeros((len(p[0]),) if d == 1 else (len(p[0]), d), np.float32)) for p in self.parts]))
        for m in mats:
            me.materials.append(m)
        me.update(calc_edges=True)
        return me


def put(me, name, a, domain='POINT'):
    """One value per point as an attribute the material can read: numbers, pairs, vectors, colours (4) or whole
    numbers."""
    a = np.asarray(a)
    if a.dtype.kind in 'iu':
        me.attributes.new(name, 'INT', domain).data.foreach_set('value', a.astype(np.int32).ravel())
    elif a.ndim == 1:
        me.attributes.new(name, 'FLOAT', domain).data.foreach_set('value', a.astype(np.float32))
    else:
        kind, key = {2: ('FLOAT2', 'vector'), 3: ('FLOAT_VECTOR', 'vector'), 4: ('FLOAT_COLOR', 'color')}[a.shape[1]]
        me.attributes.new(name, kind, domain).data.foreach_set(key, a.astype(np.float32).ravel())


def uv_map(me, uv):
    """A real UV map from one pair per point."""
    i = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', i)
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.asarray(uv, np.float32)[i].ravel())


def link(name, data, coll=None, at=(0, 0, 0)):
    ob = bpy.data.objects.new(name, data)
    ob.location = at
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def collection(name, parent=None, hidden=False):
    """hidden: a store of prototypes that belongs to no scene; the instancer still finds it and it is saved with the
    file."""
    c = bpy.data.collections.new(name)
    if not hidden:
        (parent or bpy.context.scene.collection).children.link(c)
    return c


# ------------------------------------------------------------------ many copies
def quat(yaw, pitch=0, roll=0):
    """Quaternions (n, 4) w x y z: first roll about x, then pitch about y, then yaw about z."""
    yaw, pitch, roll = np.broadcast_arrays(*[np.asarray(a, float) / 2 for a in (yaw, pitch, roll)])
    cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    return np.stack([cr * cp * cy + sr * sp * sy, sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy], -1)


def turn(q, v):
    """Turns points v (n, 3) by quaternions q (n, 4)."""
    w, r = q[..., :1], q[..., 1:]
    t = 2 * np.cross(r, v)
    return v + w * t + np.cross(r, t)


def _tree():
    ng = bpy.data.node_groups.get('REALKIT_many')
    if ng:
        return ng
    ng = bpy.data.node_groups.new('REALKIT_many', 'GeometryNodeTree')
    I = ng.interface
    I.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    I.new_socket('Things', in_out='INPUT', socket_type='NodeSocketCollection')
    I.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, L = ng.nodes.new, ng.links.new
    gi, go, ci, ip = N('NodeGroupInput'), N('NodeGroupOutput'), N('GeometryNodeCollectionInfo'), N(
        'GeometryNodeInstanceOnPoints')
    ci.transform_space = 'ORIGINAL'
    ci.inputs['Separate Children'].default_value, ci.inputs['Reset Children'].default_value = True, True
    L(gi.outputs['Things'], ci.inputs['Collection'])
    L(gi.outputs['Geometry'], ip.inputs['Points'])
    L(ci.outputs[0], ip.inputs['Instance'])
    ip.inputs['Pick Instance'].default_value = True
    for name, kind, sock in (('pick', 'INT', 'Instance Index'), ('turn', 'QUATERNION', 'Rotation'),
        ('size', 'FLOAT_VECTOR', 'Scale')):
        a = N('GeometryNodeInputNamedAttribute')
        a.data_type, a.inputs['Name'].default_value = kind, name
        L(next(o for o in a.outputs if o.enabled and o.name == 'Attribute'), ip.inputs[sock])
    L(ip.outputs[0], go.inputs[0])
    return ng


def many(name, protos, at, pick, turn=None, size=None, coll=None, **attr):
    """One object that shows `protos` (a hidden collection) at many places. Extra attributes (dry=..., tone=...) reach
    the material as INSTANCER attributes."""
    at = np.asarray(at, np.float32).reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(at))
    me.vertices.foreach_set('co', at.ravel())
    # Blender deals a collection out by name, not in the order of building
    order = {o.name: i for i, o in enumerate(sorted(protos.objects, key=lambda o: o.name))}
    want = np.array([order[o.name] for o in protos.objects], np.int32)
    put(me, 'pick', want[np.asarray(pick, int)] if len(at) else np.zeros(0, np.int32))
    q = me.attributes.new('turn', 'QUATERNION', 'POINT')
    q.data.foreach_set('value',
        np.asarray(turn if turn is not None else np.tile((1, 0, 0, 0), (len(at), 1)), np.float32).ravel())
    s = np.ones(len(at)) if size is None else np.asarray(size, float)
    put(me, 'size', np.repeat(s[:, None], 3, 1) if s.ndim == 1 else s)
    for k, a in attr.items():
        put(me, k, a)
    ob = link(name, me, coll)
    m = ob.modifiers.new('many', 'NODES')
    m.node_group = _tree()
    m[next(i.identifier for i in m.node_group.interface.items_tree if i.name == 'Things')] = protos
    return ob


# ------------------------------------------------------------------ materials
class Nodes:
    """Writes a material in lines instead of screens: n = Nodes(name); n.out(n.mix_shader(.4, a, b))."""
    def __init__(self, name, tree=None):
        if tree is None:
            self.mat = bpy.data.materials.new(name)
            self.mat.use_nodes = True
            tree = self.mat.node_tree
            tree.nodes.clear()
        self.t = tree

    def new(self, kind, **p):
        n = self.t.nodes.new(kind)
        for k, v in p.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif hasattr(sock.default_value, '__len__'):
            v = (v,) * 3 if np.isscalar(v) else tuple(float(x) for x in v)
            n = len(sock.default_value)
            sock.default_value = v if len(v) == n else (*v, 1.0) if n == 4 else v[:n]
        else:
            sock.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for s, v in zip(n.inputs, (a, b, c)):
            self.put(s, v)
        return n.outputs[0]

    def vec(self, op, a, b=None, scale=None):
        n = self.new('ShaderNodeVectorMath', operation=op)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs['Scale'], scale)
        return n.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else n.outputs[0]

    def mix(self, f, a, b, blend='MIX'):
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_factor=True)
        for s, v in ((n.inputs[0], f), (n.inputs[6], a), (n.inputs[7], b)):
            self.put(s, v)
        return n.outputs[2]

    def mixf(self, f, a, b):
        n = self.new('ShaderNodeMix', data_type='FLOAT', clamp_factor=True)
        for s, v in ((n.inputs[0], f), (n.inputs[2], a), (n.inputs[3], b)):
            self.put(s, v)
        return n.outputs[0]

    def ramp(self, x, a, b, c=0.0, d=1.0, kind='SMOOTHSTEP'):
        n = self.new('ShaderNodeMapRange', interpolation_type=kind)
        for s, v in zip(n.inputs, (x, a, b, c, d)):
            self.put(s, v)
        return n.outputs[0]

    def attr(self, name, where='GEOMETRY', out='Fac'):
        return self.new('ShaderNodeAttribute', attribute_type=where, attribute_name=name).outputs[out]

    def noise(self, vec, scale, detail=2, rough=.5, out='Fac', kind='FBM'):
        n = self.new('ShaderNodeTexNoise')
        self.put(n.inputs['Vector'], vec)
        self.put(n.inputs['Scale'], scale)
        self.put(n.inputs['Detail'], detail)
        self.put(n.inputs['Roughness'], rough)
        return n.outputs[0 if out == 'Fac' else 1]

    def image(self, img, vec=None, box=False, out='Color', ext='REPEAT'):
        n = self.new('ShaderNodeTexImage', image=img, extension=ext)
        if box:
            n.projection, n.projection_blend = 'BOX', .2
        self.put(n.inputs['Vector'], vec)
        return n.outputs[out]

    def bsdf(self, colour, rough=.5, normal=None, spec=.5, ior=1.45, **more):
        n = self.new('ShaderNodeBsdfPrincipled')
        for k, v in dict({'Base Color': colour, 'Roughness': rough, 'Specular IOR Level': spec, 'IOR': ior,
                'Normal': normal}, **more).items():
            if not (k == 'Normal' and v is None):
                self.put(n.inputs[k], v)
        return n.outputs[0]

    def translucent(self, colour, normal=None):
        n = self.new('ShaderNodeBsdfTranslucent')
        self.put(n.inputs[0], colour)
        if normal is not None:
            self.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    def mix_shader(self, f, a, b):
        n = self.new('ShaderNodeMixShader')
        for s, v in zip(n.inputs, (f, a, b)):
            self.put(s, v)
        return n.outputs[0]

    def bump(self, height, metres, strength=1.0, normal=None):
        n = self.new('ShaderNodeBump')
        self.put(n.inputs['Height'], height)
        n.inputs['Distance'].default_value, n.inputs['Strength'].default_value = metres, strength
        if normal is not None:
            self.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    def out(self, shader, displace=None):
        n = self.new('ShaderNodeOutputMaterial')
        self.put(n.inputs[0], shader)
        self.put(n.inputs[2], displace)
        return self.mat


# ------------------------------------------------------------------ pictures
def linear(a):
    a = np.asarray(a, np.float32)
    return np.where(a <= .04045, a / 12.92, ((np.maximum(a, 0) + .055) / 1.055) ** 2.4)


def srgb(a):
    a = np.clip(np.asarray(a, np.float32), 0, 1)
    return np.where(a <= .0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - .055)


def png(path, a, bits=8):
    """Writes a PNG without any library. a = 0 to 1, (h, w) or (h, w, 3), row 0 on top; colours already sRGB."""
    a = np.clip(a, 0, 1)
    q = (a * 255 + .5).astype(np.uint8) if bits == 8 else (a * 65535 + .5).astype('>u2')
    h, w = q.shape[:2]
    raw = np.ascontiguousarray(q).reshape(h, -1).view(np.uint8)
    rows = np.zeros((h, raw.shape[1] + 1), np.uint8)
    rows[:, 1:] = raw
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.part', 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR',
                struct.pack('>IIBBBBB', w, h, bits, 2 if q.ndim == 3 else 0, 0, 0, 0)) + chunk(b'IDAT',
                zlib.compress(rows.tobytes(), 1)) + chunk(b'IEND', b''))
    os.replace(path + '.part', path)
    return path


def read(path, channels=3):
    """A picture file as numbers 0 to 1 as they stand in the file (sRGB stays sRGB), row 0 on top."""
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.empty(w * h * im.channels, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(h, w, im.channels)[::-1]
    bpy.data.images.remove(im)
    return a[:, :, 0] if channels == 1 else a[:, :, :channels] if a.shape[2] >= channels else np.repeat(a[:, :, :1],
        channels, 2)


def picture(path, data=False):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    return im


# ------------------------------------------------------------------ what it costs
def tri_count(me):
    if not len(me.polygons):
        return 0
    n = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_total', n)
    return int((n - 2).sum())


def cost(objects=None):
    """dict: tris_unique, tris_drawn, instances, images_mb of these objects (default: everything in the scene)."""
    dg = bpy.context.evaluated_depsgraph_get()
    want = None if objects is None else {o.name for o in objects}
    seen, drawn, n, mats = {}, 0, 0, set()
    for i in dg.object_instances:
        top = i.parent if i.is_instance and i.parent else i.object
        if want is not None and top.original.name not in want:
            continue
        ob = i.object
        if ob.type != 'MESH' or (not i.is_instance and ob.hide_render):
            continue
        key = ob.data.name if not i.is_instance else ob.original.data.name if ob.original.data else ob.data.name
        if key not in seen:
            seen[key] = tri_count(ob.data)
            mats |= {m.original for m in ob.data.materials if m}
        drawn += seen[key]
        n += i.is_instance
    pics = set()
    def walk(t):
        for nd in t.nodes:
            if nd.type == 'TEX_IMAGE' and nd.image:
                pics.add(nd.image)
            elif nd.type == 'GROUP' and nd.node_tree:
                walk(nd.node_tree)
    for m in mats:
        if m.use_nodes:
            walk(m.node_tree)
    mb = sum(im.size[0] * im.size[1] * (1 if im.depth in (8,
                16) else 4) * (4 if im.is_float else 2 if im.depth in (16, 48, 64) else 1) for im in pics) / 2 ** 20
    return dict(tris_unique=sum(seen.values()), tris_drawn=drawn, instances=n, images_mb=round(mb, 1))


def say(what, c, seconds=None):
    print('%-12s %s own triangles, %s drawn, %s copies, %.0f MB of pictures%s' % (what, format(c['tris_unique'], ','), format(c['tris_drawn'], ','), format(c['instances'], ','), c['images_mb'],
                                                                              '' if seconds is None else ', built in %.1f s' % seconds), flush=True)


class Clock:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return time.time() - self.t
