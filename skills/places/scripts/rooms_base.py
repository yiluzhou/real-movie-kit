"""Shared small things of floor, pane, dirt and tufts (pictures out of numbers, nodes in short words, stored maps).

Nothing here is for direct use in a film. numpy only, inside Blender's own Python.

Maps are drawn once and kept in moviekit.made("rooms"), under a name made of all numbers they were drawn from: the same
numbers give the same file, a second film finds it there. The folder can be emptied at any time. A file is written under
another name and then swapped, so that a render never reads half a picture.
"""

# kit: runs=module card=no test=test_rooms

import hashlib, json, math, os, sys, time
import bpy
import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

MAPS = moviekit.made('rooms')
STORE = moviekit.objects()
# raise it when the drawing changes: old maps are then left alone
VERSION = 9


# ------------------------------------------------------------------ numbers that are the same every time
def rng(*what):
    """A number machine that depends only on what is given (never on Python's hash(), which differs from process to
    process)."""
    return np.random.default_rng(
        int.from_bytes(hashlib.blake2b(json.dumps(what, sort_keys=True, default=str).encode(),
                digest_size=8).digest(), 'little'))


def key(*what):
    return hashlib.blake2b(json.dumps((VERSION,) + what, sort_keys=True, default=str).encode(),
        digest_size=7).hexdigest()


# ------------------------------------------------------------------ pictures as arrays: row 0 = top row of the file
def read(path, grey=False):
    b = oiio.ImageBuf(path)
    a = b.get_pixels(oiio.FLOAT)
    if a is None or not a.size:
        raise FileNotFoundError(path)
    a = a.reshape(b.spec().height, b.spec().width, -1).astype(np.float32)
    return (a[..., :3] @ np.array([.2126, .7152, .0722], np.float32) if a.shape[2] >= 3 else a[...,
            0]) if grey else a[..., :3] if a.shape[2] >= 3 else np.repeat(a[..., :1], 3, 2)


def photo(name, which='color', grey=False):
    """A picture of a surface of the object library (skill things); says how to fetch it when it is not there."""
    d = os.path.join(STORE, 'pbr', name)
    for e in ('.jpg', '.png'):
        if os.path.exists(os.path.join(d, which + e)):
            return read(os.path.join(d, which + e), grey)
    raise FileNotFoundError(
        '%s (%s) is not in the object library. Fetch it, after the yes of your user:\n'
        '  python kit.py get surfaces-rooms --yes                  all ten that floor, pane and dirt use\n'
        '  python kit.py run library get %s' % (name, which, '"acg:NAME"' if name.startswith('acg_') else '"ph:%s res=4k"' % name))


def photo_size(name, default=1.0):
    for it in json.load(open(os.path.join(STORE, 'index.json'), encoding='utf-8'))['items']:
        if it['id'] == name:
            return float(it.get('size_m') or default)
    return default


def store(tag, what, draw, bits=8):
    """Path of the map `tag` for the numbers `what`; calls draw() only when it is not there. draw() returns an array 0
    to 1, one or three channels."""
    p = os.path.join(MAPS, '%s_%s.png' % (tag, key(tag, what)))
    if not os.path.exists(p):
        a = np.clip(draw(), 0, 1)
        a = a[..., None] if a.ndim == 2 else a
        os.makedirs(MAPS, exist_ok=True)
        q = p[:-4] + '.%d.part.png' % os.getpid()
        top = 65535 if bits == 16 else 255
        s = oiio.ImageSpec(a.shape[1], a.shape[0], a.shape[2], oiio.UINT16 if bits == 16 else oiio.UINT8)
        s.attribute('png:compressionLevel', 3)
        s.attribute('oiio:UnassociatedAlpha', 1)
        o = oiio.ImageOutput.create(q)
        o.open(q, s)
        ok = o.write_image(np.ascontiguousarray((a * top + .5).astype(np.uint16 if bits == 16 else np.uint8)))
        o.close()
        if not ok:
            raise RuntimeError('cannot write ' + q)
        os.replace(q, p)
    return p


def image(path, data=True):
    i = bpy.data.images.load(path, check_existing=True)
    i.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    i.alpha_mode = 'CHANNEL_PACKED'
    return i


def blur(a, s, wrap=False):
    """Soft blur of s pixels (three running means each way); wrap = the picture is a tile."""
    a = np.asarray(a, np.float32)
    if np.max(s) < .35:
        return a
    s = (s, s) if np.isscalar(s) else s
    for ax in (0, 1):
        r = int(round((math.sqrt(12 * s[ax] ** 2 / 3 + 1) - 1) / 2))
        if r < 1:
            continue
        for _ in range(3):
            n = a.shape[ax]
            idx = np.arange(-r - 1, n + r)
            idx = idx % n if wrap else np.clip(idx, 0, n - 1)
            c = np.cumsum(np.take(a, idx, ax), ax, dtype=np.float64)
            a = ((np.take(c, np.arange(2 * r + 1, n + 2 * r + 1), ax) - np.take(c, np.arange(0, n),
                        ax)) / (2 * r + 1)).astype(np.float32)
    return a


def noise(shape, cell, g, octaves=1, rough=.5, wrap=False):
    """Soft noise 0 to 1 with bumps of `cell` pixels (a pair = high, wide)."""
    H, W = shape
    cy, cx = (cell, cell) if np.isscalar(cell) else cell
    out, amp, tot = np.zeros(shape, np.float32), 1.0, 0.0

    def places(n, c):  # neighbours and share of the second one, for every pixel of one side
        k = max(2, int(round(n / c))) if wrap else max(2, int(math.ceil(n / c)) + 1)
        x = (np.arange(n) + .5) / n * k if wrap else (np.arange(n) + .5) / c
        i = np.floor(x).astype(int)
        f = (x - i).astype(np.float32)
        f = f * f * (3 - 2 * f)
        m = k if wrap else k + 1
        return m, (i % m if wrap else np.minimum(i, m - 1)), ((i + 1) % m if wrap else np.minimum(i + 1, m - 1)), f
    for o in range(octaves):
        if min(cy, cx) < 1.2 and o:
            break
        (mh, i, i2, f), (mw, j, j2, e) = places(H, max(cy, 1.0)), places(W, max(cx, 1.0))
        G = g.random((mh, mw), np.float32)
        G = G[i] * (1 - f)[:, None] + G[i2] * f[:, None]
        out += amp * (np.take(G, j, 1) * (1 - e) + np.take(G, j2, 1) * e)
        tot += amp
        amp *= rough
        cy /= 2
        cx /= 2
    return out / tot


def level(a, lo=2, hi=98):
    """Stretches an array so that its lo-th percentile becomes 0 and its hi-th 1."""
    p, q = np.percentile(a[::4, ::4], (lo, hi))
    return np.clip((a - p) / max(q - p, 1e-6), 0, 1)


def smooth(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def splat(shape, x, y, v, wrap=False):
    """Adds points (pixels, between pixels too) to an empty picture: thin lines are rows of such points."""
    H, W = shape
    x, y, v = (np.asarray(q, np.float64).ravel() for q in (x, y, v))
    i, j = np.floor(x - .5).astype(np.int64), np.floor(y - .5).astype(np.int64)
    fx, fy = x - .5 - i, y - .5 - j
    A, B = [], []
    for di, dj, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        a, b = i + di, j + dj
        ok = v != 0
        if wrap:
            a, b = a % W, b % H
        else:
            ok = ok & (a >= 0) & (a < W) & (b >= 0) & (b < H)
        A.append((b * W + a)[ok])
        B.append((w * v)[ok])
    out = np.bincount(np.concatenate(A), np.concatenate(B), H * W)
    return out.reshape(shape).astype(np.float32)


def arcs(g, n, shape, length, bend=1.0, step=.6, wander=0.0, turn=None):
    """n long thin marks, slightly bent: x, y (n rows of points) and a fade 0-1-0 along each. length = (from, to) in
    pixels; turn = main direction (radians, spread)."""
    H, W = shape
    L = np.exp(g.uniform(math.log(length[0]), math.log(length[1]), n))
    m = int(length[1] / step) + 2
    t = np.arange(m) * step
    a = g.uniform(0, 2 * np.pi, n) if turn is None else g.normal(turn[0], turn[1], n)
    k = g.normal(0, bend, n) / np.maximum(L, 1)
    th = a[:, None] + k[:, None] * t[None]
    if wander:
        th = th + np.cumsum(g.normal(0, wander, (n, m)), 1)
    x = g.uniform(0, W, n)[:, None] + np.cumsum(np.cos(th), 1) * step
    y = g.uniform(0, H, n)[:, None] + np.cumsum(np.sin(th), 1) * step
    u = t[None] / L[:, None]
    return x, y, np.where(u < 1, np.sin(np.pi * np.clip(u, 0, 1)) ** .5, 0) * step


def to_lin(c):
    c = np.asarray(c, np.float64) / 255
    return np.where(c < .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(np.asarray(c, np.float64), 0, None)
    return np.where(c < .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def rgba(c):
    return (*[float(v) for v in to_lin(c)], 1.0)


# ------------------------------------------------------------------ nodes in short words
class Net:
    """Writes nodes into a tree; every method adds one node and returns its output. Numbers and outputs may be mixed
    everywhere."""
    def __init__(s, tree):
        s.t = tree
        s.x = 0

    def new(s, kind, **k):
        n = s.t.nodes.new(kind)
        s.x += 1
        n.location = (-2400 + s.x % 12 * 190, -300 * (s.x // 12) - 500)
        for a, b in k.items():
            setattr(n, a, b)
        return n

    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            s.t.links.new(v, sock)
        elif v is not None:
            sock.default_value = (*v, 1.0)[:4] if hasattr(sock.default_value,
                '__len__') and len(sock.default_value) == 4 else v
        return sock

    def m(s, op, a, b=None, c=None, clamp=False):
        n = s.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        [s.put(n.inputs[i], v) for i, v in enumerate((a, b, c)) if v is not None]
        return n.outputs[0]

    def add(s, *a):
        r = a[0]
        for b in a[1:]:
            r = s.m('ADD', r, b)
        return r

    def mul(s, *a):
        r = a[0]
        for b in a[1:]:
            r = s.m('MULTIPLY', r, b)
        return r

    def sub(s, a, b):
        return s.m('SUBTRACT', a, b)

    def v(s, op, a, b=None, scale=None):
        n = s.new('ShaderNodeVectorMath', operation=op)
        s.put(n.inputs[0], a)
        if b is not None:
            s.put(n.inputs[1], b)
        if scale is not None:
            s.put(n.inputs['Scale'], scale)
        return n.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else n.outputs[0]

    def step(s, v, lo, hi, a=0.0, b=1.0, kind='SMOOTHSTEP'):
        n = s.new('ShaderNodeMapRange', interpolation_type=kind)
        [s.put(n.inputs[i], q) for i, q in enumerate((v, lo, hi, a, b))]
        return n.outputs[0]

    def mix(s, f, a, b, blend='MIX'):
        n = s.new('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        s.put(n.inputs[0], f)
        s.put(n.inputs[6], a)
        s.put(n.inputs[7], b)
        return n.outputs[2]

    def noise(s, vec, scale, detail=2.0, rough=.5, colour=False):
        n = s.new('ShaderNodeTexNoise')
        [s.put(n.inputs[k], v) for k, v in (('Vector', vec), ('Scale', scale), ('Detail', detail),
                ('Roughness', rough))]
        return n.outputs['Color' if colour else 'Fac']

    def img(s, path, vec, data=True, box=None, extend='REPEAT', cubic=False):
        n = s.new('ShaderNodeTexImage', extension=extend)
        n.image = image(path, data)
        s.put(n.inputs[0], vec)
        if box is not None:
            n.projection, n.projection_blend = 'BOX', box
        if cubic:
            n.interpolation = 'Cubic'
        return n.outputs[0]

    def rgb(s, c):
        n = s.new('ShaderNodeSeparateColor')
        s.put(n.inputs[0], c)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def xyz(s, v):
        n = s.new('ShaderNodeSeparateXYZ')
        s.put(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def vec(s, x=0.0, y=0.0, z=0.0):
        n = s.new('ShaderNodeCombineXYZ')
        [s.put(n.inputs[i], v) for i, v in enumerate((x, y, z))]
        return n.outputs[0]

    def place(s, v, scale=(1, 1, 1), turn=0.0, move=(0, 0, 0)):
        n = s.new('ShaderNodeMapping')
        s.put(n.inputs['Vector'], v)
        n.inputs['Scale'].default_value = scale
        n.inputs['Rotation'].default_value = (0, 0, math.radians(turn))
        n.inputs['Location'].default_value = move
        return n.outputs[0]

    def attr(s, name, out='Fac'):
        n = s.new('ShaderNodeAttribute', attribute_name=name)
        return n.outputs[out]

    def uv(s, name):
        return s.new('ShaderNodeUVMap', uv_map=name).outputs[0]

    def bump(s, mm, normal=None, strength=1.0):
        """Relief from a height in millimetres."""
        n = s.new('ShaderNodeBump')
        n.inputs['Strength'].default_value, n.inputs['Distance'].default_value = strength, .001
        s.put(n.inputs['Height'], mm)
        if normal is not None:
            s.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    def metric(s):
        """Coordinates in metres that stick to the thing, whatever its scale."""
        x = s.xyz(s.new('ShaderNodeTexCoord').outputs['Object'])
        out = []
        for i, a in enumerate(((1, 0, 0), (0, 1, 0), (0, 0, 1))):
            n = s.new('ShaderNodeVectorTransform', vector_type='VECTOR', convert_from='OBJECT', convert_to='WORLD')
            n.inputs[0].default_value = a
            out.append(s.mul(x[i], s.v('LENGTH', n.outputs[0])))
        return s.vec(*out)


def material(name):
    """A new Principled material: (material, Net, the Principled node)."""
    a = bpy.data.materials.new(name)
    a.use_nodes = True
    return a, Net(a.node_tree), next(n for n in a.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def mesh(name, V, F, mat=None, normals=None, smooth=True):
    """V = points (n, 3); F = list of arrays of faces with the same number of corners."""
    me = bpy.data.meshes.new(name)
    V = np.asarray(V, np.float32)
    F = [np.asarray(f, np.int32) for f in F if len(f)]
    me.vertices.add(len(V))
    me.vertices.foreach_set('co', V.ravel())
    n = sum(f.size for f in F)
    me.loops.add(n)
    me.loops.foreach_set('vertex_index', np.concatenate([f.ravel() for f in F]))
    size = np.concatenate([np.full(len(f), f.shape[1], np.int32) for f in F])
    me.polygons.add(len(size))
    me.polygons.foreach_set('loop_start', np.concatenate([[0], np.cumsum(size)[:-1]]).astype(np.int32))
    me.polygons.foreach_set('use_smooth', np.full(len(size), smooth))
    me.update(calc_edges=True)
    me.validate()
    if normals is not None:
        me.normals_split_custom_set_from_vertices(np.asarray(normals, np.float32))
    if mat:
        me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def uv_map(o, name, P):
    """Writes one (u, v) per point of the mesh into a UV map."""
    me = o.data
    u = me.uv_layers.get(name) or me.uv_layers.new(name=name)
    i = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', i)
    u.data.foreach_set('uv', np.asarray(P, np.float32)[i].ravel())
    return u


def points(o):
    a = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get('co', a)
    return a.reshape(-1, 3)


# ------------------------------------------------------------------ what it costs
def cost(title, objs, t0, note=''):
    """Prints and returns triangles (or curve pieces), memory of the pictures on the card, seconds."""
    tri = cur = 0
    seen, mem = set(), 0
    for o in objs:
        if o.type == 'MESH':
            tri += int(sum(len(p.vertices) - 2 for p in o.data.polygons)) if len(o.data.polygons) < 20000 else int(
                np.sum(_sizes(o.data) - 2))
        elif o.type == 'CURVES':
            cur += len(o.data.points) - len(o.data.curves)
        for m in o.data.materials:
            if m and m.node_tree:
                seen |= _pictures(m.node_tree)
    for i in seen:
        # as Cycles keeps them: grey one byte, colour four
        w, h = i.size
        mem += w * h * (1 if i.depth <= 8 else 2 if i.depth <= 16 else 4 if i.depth <= 32 else 8)
    r = dict(triangles=tri, curve_pieces=cur, pictures=len(seen), picture_mb=round(mem / 1e6, 1),
        seconds=round(time.time() - t0, 1))
    print('COST %-10s %s%s%d pictures %.0f MB, built in %.1f s%s' % (title, '%s triangles, ' % format(tri, ','),
            '%s curve pieces, ' % format(cur, ',') if cur else '', len(seen), mem / 1e6, r['seconds'],
            '; ' + note if note else ''), flush=True)
    return r


def _sizes(me):
    a = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_total', a)
    return a


def _pictures(t):
    out = set()
    for n in t.nodes:
        if n.type == 'TEX_IMAGE' and n.image:
            out.add(n.image)
        elif n.type == 'GROUP' and n.node_tree:
            out |= _pictures(n.node_tree)
    return out
