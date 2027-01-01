"""Furnished rooms by professionals (lounge, restaurant) in Blender, with lamps, cameras, seats for people, credit.

Evermotion's Archinteriors, freed by EPFL for the renderer Mitsuba (CC BY 4.0), carried back to Cycles.

    python kit.py get room-lounge                 1.85 GB; or room-restaurant, 1.13 GB: fetches, cleans and builds
    python kit.py run room -- build AI57_010      only the last step, 20 s: ROOM/plain (room_unpack) -> ROOM/NAME.blend

In a film script, inside Blender:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, room
    r = room.enter("AI57_010")                    # the room is the scene now; r.cams = cameras of the makers
    room.find("Chair")                            # names of things; room.near((x, y, z), 1.0) = what stands there;
                                                  # room.group(name) = all parts of one thing
    s = room.seat(name)                           # where one sits: at, height, turn (for people.py), look
    room.edge(s)                                  # the table before it: gap to its edge (negative: the chair stands
                                                  # under the table), height, name
    room.clear(places)                            # takes plates and glasses away that are in the way of hands
    room.credit("AI57_010")                       # the line for the description of the film: it MUST stand there

Copies share one mesh (30.7 million triangles became 10.3): before you change the shape of one chair write
o.data = o.data.copy(). Metres, z up, 1 = one as everywhere in this kit.

Measured against the makers' own pictures (likeness 1 = the same): lounge .982, restaurant .977 and .985; ours are 0.15
stops darker. With simplify and pictures of at most 2048 pixels the lounge takes 6 GB of graphics memory at 1280 x 720.
For other rooms the build prints NOTE for every kind of surface it does not know.
"""

# kit: runs=blender card=no test=test_room from=evermotion-rooms

import bpy, sys, os, glob, json, math, re, types
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import room_list

# y up (Mitsuba) -> z up (Blender)
C3 = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
LOOK = {1.2: 'Very High Contrast', .99: 'High Contrast', .85: 'Medium High Contrast', .7: 'Medium Contrast',
    .6: 'Medium Low Contrast', .45: 'Low Contrast', .35: 'Very Low Contrast'}


# left out: covers of real magazines with real people; sockets, light switches and price tags that no American room
# has
GONE = dict(AI57_009=('Magazine', 'switch_five', 'socket_double'), AI57_010=('switch', 'socket_double', 'rack_tag'))


# ---------------------------------------------------------------- formulas -> nodes
class V:
    """a value while a surface is built: a constant (number or three numbers) or the output of a node; small = surely
    between 0 and 1"""
    def __init__(s, k=None, out=None, colour=False, small=False):
        s.k, s.out, s.colour, s.small = k, out, colour, small


class Surface:
    def __init__(s, tree, R):
        s.t, s.N, s.L, s.R = tree, tree.nodes, tree.links, R
        s.cache = {}
        s.glass = False

    def node(s, kind, **k):
        n = s.N.new(kind)
        [setattr(n, a, b) for a, b in k.items()]
        return n

    def give(s, v, socket):
        """constant or output into an input"""
        if v is None:
            return
        if v.out is not None:
            s.L.new(v.out, socket)
            return
        k = v.k
        if socket.type == 'VALUE':
            socket.default_value = float(np.mean(k)) if np.ndim(k) else float(k)
        elif socket.type == 'RGBA':
            socket.default_value = (*(k if np.ndim(k) else (k,) * 3), 1)
        else:
            socket.default_value = tuple(k) if np.ndim(k) else (k,) * 3

    def math(s, op, *a, clamp=False):
        n = s.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        [s.give(v, n.inputs[i]) for i, v in enumerate(a)]
        return V(out=n.outputs[0], small=clamp)

    def vec(s, op, *a):
        n = s.node('ShaderNodeVectorMath', operation=op)
        [s.give(v, n.inputs[i]) for i, v in enumerate(a)]
        return V(out=n.outputs[0], colour=True)

    def two(s, op, a, b):
        f = {'ADD': np.add, 'SUBTRACT': np.subtract, 'MULTIPLY': np.multiply, 'DIVIDE': np.divide,
            'MAXIMUM': np.maximum, 'MINIMUM': np.minimum, 'POWER': np.power}[op]
        if a.k is not None and b.k is not None:
            r = f(np.asarray(a.k, float), np.asarray(b.k, float))
            return V(k=float(r) if np.ndim(r) == 0 else tuple(r), colour=np.ndim(r) > 0)
        for x, y in ((a, b), (b, a)):  # nothing to do
            if y.k is not None and not np.ndim(y.k) and ((op == 'MULTIPLY' and y.k == 1) or (op == 'ADD' and y.k == 0)
                or (op == 'MAXIMUM' and y.k <= 0 and x.small) or (op == 'MINIMUM' and y.k >= 1 and x.small)):
                return x
        if op in ('SUBTRACT',) and b.k is not None and not np.ndim(b.k) and b.k == 0:
            return a
        if op in ('DIVIDE', 'POWER') and b.k is not None and not np.ndim(b.k) and b.k == 1:
            return a
        if a.colour or b.colour or np.ndim(a.k) or np.ndim(b.k):
            if op == 'POWER':
                n = s.node('ShaderNodeGamma')
                s.give(a, n.inputs[0])
                s.give(b, n.inputs[1])
                return V(out=n.outputs[0], colour=True)
            return s.vec(op, a, b)
        return s.math(op, a, b)

    def lerp(s, a, b, t):
        if t.k is not None and not np.ndim(t.k) and t.k in (0, 1):
            return b if t.k else a
        if t.colour:
            return s.two('ADD', a, s.two('MULTIPLY', t, s.two('SUBTRACT', b, a)))
        if not (a.colour or b.colour or np.ndim(a.k) or np.ndim(b.k)):
            if a.k is not None and b.k is not None:
                n = s.node('ShaderNodeMapRange', clamp=False)
                s.give(t, n.inputs[0])
                n.inputs[3].default_value, n.inputs[4].default_value = a.k, b.k
                return V(out=n.outputs[0], small=t.small and 0 <= min(a.k, b.k) and max(a.k, b.k) <= 1)
            return s.two('ADD', a, s.two('MULTIPLY', t, s.two('SUBTRACT', b, a)))
        n = s.node('ShaderNodeMix', data_type='RGBA', clamp_factor=False)
        s.give(t, n.inputs[0])
        s.give(a, n.inputs[6])
        s.give(b, n.inputs[7])
        return V(out=n.outputs[2], colour=True, small=a.small and b.small)

    def part(s, v, i):
        if v.k is not None:
            return V(k=float(np.broadcast_to(v.k, 3)[i]))
        k = ('sep', v.out.node.name, v.out.identifier)
        if k not in s.cache:
            n = s.node('ShaderNodeSeparateColor')
            s.L.new(v.out, n.inputs[0])
            s.cache[k] = n
        return V(out=s.cache[k].outputs[i], small=v.small)

    def call(s, f, a):
        if f == 'lerp':
            return s.lerp(*a)
        if f in ('clip', 'clamp'):
            return s.two('MINIMUM', s.two('MAXIMUM', a[0], a[1]),
                a[2]) if not (a[0].small and a[1].k == 0 and a[2].k == 1) else a[0]
        if f == 'max':
            return s.two('MAXIMUM', *a)
        if f == 'min':
            return s.two('MINIMUM', *a)
        if f == 'pow':
            return s.two('POWER', *a)
        if f == 'sqrt':
            return s.two('POWER', a[0], V(k=.5))
        if f == 'rgb':
            if all(v.k is not None for v in a):
                return V(k=tuple(float(v.k) for v in a), colour=True)
            n = s.node('ShaderNodeCombineColor')
            [s.give(v, n.inputs[i]) for i, v in enumerate(a)]
            return V(out=n.outputs[0], colour=True)
        if f in ('rgb_to_hsv', 'hsv_to_rgb'):
            one, two = ('HSV', 'RGB') if f == 'rgb_to_hsv' else ('RGB', 'HSV')
            q = s.node('ShaderNodeSeparateColor', mode=one)
            s.give(a[0], q.inputs[0])
            n = s.node('ShaderNodeCombineColor', mode=two)
            [s.L.new(q.outputs[i], n.inputs[i]) for i in range(1, 3)]
            s.give(s.math('FRACT', V(out=q.outputs[0])) if f == 'hsv_to_rgb' else V(out=q.outputs[0]), n.inputs[0])
            return V(out=n.outputs[0], colour=True)
        raise ValueError('unknown function ' + f)

    def formula(s, text, IN):
        T = re.findall(r'\d+\.?\d*(?:[eE][-+]?\d+)?|[A-Za-z_]\w*|>=|<=|==|[-+*/()\[\].,;?:=<>]', text)
        P = [0]
        tmp = {}
        def peek():
            return T[P[0]] if P[0] < len(T) else None
        def take(w=None):
            x = peek()
            if w and x != w:
                raise ValueError('formula %r: %r instead of %r' % (text, x, w))
            P[0] += 1
            return x
        def expr():
            a = add()
            if peek() in ('>=', '>', '<', '<='):
                op = take()
                b = add()
                # only used as a guard against negative numbers, which a picture does not have
                if peek() == '?':
                    take()
                    x = expr()
                    take(':')
                    y = expr()
                    return x if op in ('>=', '>') and b.k == 0 else y
            return a
        def add():
            a = mul()
            while peek() in ('+', '-'):
                op = take()
                b = mul()
                a = s.two('ADD' if op == '+' else 'SUBTRACT', a, b)
            return a
        def mul():
            a = one()
            while peek() in ('*', '/'):
                op = take()
                b = one()
                a = s.two('MULTIPLY' if op == '*' else 'DIVIDE', a, b)
            return a
        def one():
            if peek() == '-':
                take()
                a = one()
                return s.two('MULTIPLY', a, V(k=-1.0))
            x = take()
            if x == '(':
                a = expr()
                take(')')
            elif re.match(r'\d', x):
                a = V(k=float(x))
            elif peek() == '[':
                take()
                i = int(float(take()))
                take(']')
                a = tmp[i] if x == 'tmp' else IN[i]
            elif peek() == '(':
                take()
                A = []
                while peek() != ')':
                    A.append(expr())
                    if peek() == ',':
                        take()
                take()
                a = s.call(x, A)
            else:
                raise ValueError('formula %r: %r' % (text, x))
            while peek() == '.':
                take()
                a = s.part(a, 'rgb'.index(take()) if peek() in 'rgb' else 'xyz'.index(take()))
            return a
        out = None
        while peek() is not None:
            if peek() == 'tmp' and T[P[0] + 1] == '[' and T[P[0] + 4] == '=':
                take()
                take()
                i = int(float(take()))
                take()
                take()
                tmp[i] = expr()
            else:
                out = expr()
            if peek() == ';':
                take()
        return out

    # ------------------------------------------------------------ pictures, surfaces
    def texture(s, d, scalar=False):
        v = d.get('v', {})
        kind = d['type']
        if kind == 'bitmap':
            q = s.R.pic(v.get('name') or v.get('filename'), v.get('raw', False))
            n = s.node('ShaderNodeTexImage')
            n.image = q
            m = np.array(v.get('to_uv', np.eye(4)), float)
            n.extension = 'EXTEND' if v.get('wrap_mode') == 'clamp' else 'REPEAT'
            F = np.eye(4)
            F[1, 1], F[1, 3] = -1, 1
            m3 = np.eye(4)
            m3[:2, :2] = m[:2, :2]
            m3[:2, 3] = m[:2, 3] if abs(m[:2, 3]).sum() > 0 or abs(m[:2, 2]).sum() == 0 else m[:2, 2]
            A = F @ m3
            if not np.allclose(A, np.eye(4), atol=1e-6):
                u = s.node('ShaderNodeUVMap')
                p = s.node('ShaderNodeMapping')
                sx, sy = np.hypot(A[0, 0], A[1, 0]), np.hypot(A[0, 1],
                    A[1, 1]) * (1 if np.linalg.det(A[:2, :2]) > 0 else -1)
                p.inputs['Scale'].default_value = (sx, sy, 1)
                p.inputs['Rotation'].default_value = (0, 0, math.atan2(A[1, 0], A[0, 0]))
                p.inputs['Location'].default_value = (A[0, 3], A[1, 3], 0)
                s.L.new(u.outputs[0], p.inputs[0])
                s.L.new(p.outputs[0], n.inputs[0])
            return V(out=n.outputs[0], colour=not scalar, small=True)
        if kind == 'math':
            IN = {}
            c = {q['name']: q for q in d.get('c', [])}
            for k, q in c.items():
                if k.startswith('in'):
                    IN[int(k[2:] or 0)] = s.texture(q, scalar)
            for k, x in v.items():
                if re.fullmatch(r'in\d+', k):
                    IN[int(k[2:])] = V(k=tuple(x) if isinstance(x, list) else x, colour=isinstance(x, list))
            return s.formula(v['expr'], IN)
        raise ValueError('unknown kind of picture: ' + kind)

    def par(s, d, name, scalar=False):
        v = d.get('v', {})
        if name in v:
            x = v[name]
            return V(k=tuple(x) if isinstance(x, list) else float(x), colour=isinstance(x, list), small=True)
        for q in d.get('c', []):
            if q.get('name') == name and q['tag'] == 'texture':
                return s.texture(q, scalar)

    def bsdf(s, d, N=None):
        """returns (output of a shader node, does it throw a shadow)"""
        k = d['type']
        kids = [q for q in d.get('c', []) if q['tag'] in ('bsdf', 'ref')]
        kid = lambda i=0: s.R.material(kids[i]['id']) if kids[i]['tag'] == 'ref' else kids[i]
        if k == 'twosided':
            return s.bsdf(kid(), N)
        if k == 'shadowless':
            return s.bsdf(kid(), N)[0], False
        if k == 'normalmap':
            t = next((q for q in d.get('c', []) if q.get('name') == 'normalmap'), None)
            # without a picture it is a flat direction: nothing to do
            if t is not None and (t['type'] == 'bitmap' or t.get('c')):
                if t['type'] == 'blender_bumpmap':
                    n = s.node('ShaderNodeBump')
                    h = s.texture(next(q for q in t['c'] if q['tag'] == 'texture'), True)
                    s.L.new(h.out, n.inputs['Height'])
                    n.inputs['Strength'].default_value = t['v'].get('strength', 1)
                    n.inputs['Distance'].default_value = abs(t['v'].get('scale', 1))
                    n.invert = t['v'].get('scale', 1) < 0
                    N = n.outputs[0]
                else:
                    n = s.node('ShaderNodeNormalMap')
                    m = re.match(r'tmp\[0\] = in\[0\] \* 2 - 1; tmp\[1\] = max\(\(([-\d.e]+)\), 0\)',
                        t.get('v', {}).get('expr', ''))
                    if m:
                        n.inputs[0].default_value = max(float(m.group(1)), 0)
                        c = s.texture(t['c'][0])
                    else:
                        c = s.texture(t)
                    s.L.new(c.out, n.inputs['Color'])
                    N = n.outputs[0]
            return s.bsdf(kid(), N)
        if k == 'mask':
            o = s.par(d, 'opacity', True)
            b, sh = s.bsdf(kid(), N)
            if o.k is not None and np.mean(o.k) > .999:
                return b, sh
            if b.node.type == 'BSDF_PRINCIPLED':
                s.give(o, b.node.inputs['Alpha'])
                return b, sh
            t = s.node('ShaderNodeBsdfTransparent')
            m = s.node('ShaderNodeMixShader')
            s.give(o, m.inputs[0])
            s.L.new(t.outputs[0], m.inputs[1])
            s.L.new(b, m.inputs[2])
            return m.outputs[0], sh
        if k == 'blendbsdf':
            a, b = (s.bsdf(next(q for q in kids if q.get('name') == n), N) for n in ('bsdf1', 'bsdf2'))
            m = s.node('ShaderNodeMixShader')
            s.give(s.par(d, 'weight', True), m.inputs[0])
            s.L.new(a[0], m.inputs[1])
            s.L.new(b[0], m.inputs[2])
            return m.outputs[0], a[1] and b[1]
        if k == 'principled':
            n = s.node('ShaderNodeBsdfPrincipled')
            I = n.inputs
            g = lambda a, b=False: s.par(d, a, b)
            s.give(g('base_color') or V(k=(.5, .5, .5)), I['Base Color'])
            for a, b in (('roughness', 'Roughness'), ('metallic', 'Metallic'), ('spec_trans', 'Transmission Weight'),
                ('sheen', 'Sheen Weight'), ('clearcoat', 'Coat Weight'), ('anisotropic', 'Anisotropic')):
                s.give(g(a, True), I[b])
            p = g('specular', True)
            e = g('eta', True)
            s.give(p if p is not None else V(k=.5), I['Specular IOR Level'])
            s.give(e if e is not None else V(k=1.5), I['IOR'])
            c = g('clearcoat_gloss', True)
            if c is not None and c.k is not None:
                I['Coat Roughness'].default_value = max(0, 1 - c.k)
            if N is not None:
                s.L.new(N, I['Normal'])
                s.L.new(N, I['Coat Normal'])
            return n.outputs[0], True
        if k == 'principledthin':
            c = s.par(d, 'base_color')
            w = s.par(d, 'diff_trans', True)
            a, b = s.node('ShaderNodeBsdfDiffuse'), s.node('ShaderNodeBsdfTranslucent')
            m = s.node('ShaderNodeMixShader')
            m.inputs[0].default_value = min(1, (w.k if w else 1) / 2)
            for q in (a, b):
                s.give(c, q.inputs[0])
                (s.L.new(N, q.inputs['Normal']) if N is not None else None)
            s.L.new(a.outputs[0], m.inputs[1])
            s.L.new(b.outputs[0], m.inputs[2])
            return m.outputs[0], True
        if k == 'dielectric':
            n = s.node('ShaderNodeBsdfGlass')
            n.inputs['Roughness'].default_value = 0
            n.inputs['IOR'].default_value = d['v'].get('int_ior', 1.5) / d['v'].get('ext_ior', 1.0)
            s.give(s.par(d, 'specular_transmittance') or V(k=(1, 1, 1)), n.inputs['Color'])
            if N is not None:
                s.L.new(N, n.inputs['Normal'])
            return n.outputs[0], True
        if k in ('conductor', 'roughconductor'):
            n = s.node('ShaderNodeBsdfPrincipled')
            I = n.inputs
            I['Metallic'].default_value = 1
            s.give(s.par(d, 'specular_reflectance') or V(k=(.9, .9, .9)), I['Base Color'])
            a = s.par(d, 'alpha', True)
            s.give(V(k=0.0) if k == 'conductor' else s.two('POWER', a, V(k=.5)) if a is not None else V(k=.3),
                I['Roughness'])
            if N is not None:
                s.L.new(N, I['Normal'])
            return n.outputs[0], True
        if k == 'null':
            return s.node('ShaderNodeBsdfTransparent').outputs[0], False
        raise ValueError('unknown surface: ' + k)


    def clear(s, o):
        """glass lets the light of lamps and walls through in its own colour (as every glass does; Cycles alone draws
        a black shadow behind it). The eye and mirrors still see real glass"""
        for n in [n for n in s.N if n.type in ('BSDF_PRINCIPLED', 'BSDF_GLASS')]:
            if n.type == 'BSDF_PRINCIPLED':
                w = n.inputs['Transmission Weight']
                if not w.is_linked and w.default_value < .01:
                    continue
                col, amount = n.inputs['Base Color'], w
            else:
                col, amount = n.inputs['Color'], None
            s.glass = True
            out = n.outputs[0]
            goal = [l.to_socket for l in out.links]
            back = out == o
            lp = s.node('ShaderNodeLightPath')
            a = s.math('MAXIMUM', V(out=lp.outputs['Is Shadow Ray']), V(out=lp.outputs['Is Diffuse Ray']))
            if amount is not None:
                a = s.math('MULTIPLY', a,
                    V(out=amount.links[0].from_socket) if amount.is_linked else V(k=amount.default_value))
            t = s.node('ShaderNodeBsdfTransparent')
            s.give(V(out=col.links[0].from_socket) if col.is_linked else V(k=tuple(col.default_value[:3])),
                t.inputs[0])
            m = s.node('ShaderNodeMixShader')
            s.give(a, m.inputs[0])
            s.L.new(out, m.inputs[1])
            s.L.new(t.outputs[0], m.inputs[2])
            for g in goal:
                s.L.new(m.outputs[0], g)
            if back:
                o = m.outputs[0]
        return o


# ---------------------------------------------------------------- the room
class Room:
    def __init__(s, name):
        s.dir = room_list.folder(name)
        s.d = json.load(open(s.dir + '/plain/room.json', encoding='utf8'))
        s.name = s.d['room']
        s.byid = {}
        s.done = {}
        s.seen = {}
        s.note = []
        s.prints = {}
        s.same = {}
        def walk(q):
            if q.get('id') and q['tag'] != 'ref':
                s.byid[q['id']] = q
            [walk(c) for c in q.get('c', [])]
        [walk(q) for q in s.d['scene']]

    def material(s, i):
        return s.byid[i]

    def pic(s, name, raw):
        p = s.d['pictures'].get(name)
        f = s.dir + '/plain/' + p['file'] if p else s.dir + '/' + name
        space = 'Non-Color' if raw or (p and not p['srgb']) else 'sRGB'
        k = (f, space)
        if k not in s.seen:
            q = bpy.data.images.load(f, check_existing=False)
            q.colorspace_settings.name = space
            if p and p.get('alpha'):
                q.alpha_mode = 'CHANNEL_PACKED'
            s.seen[k] = q
        return s.seen[k]

    def surface(s, i, light=None):
        """material by its name in the file; light = (r, g, b) of a glowing one, or its picture as text"""
        k = (i, light)
        if k in s.done:
            return s.done[k]
        d = s.byid[i] if isinstance(i, str) else i
        n = (i if isinstance(i, str) else 'plain').replace('mat-', '', 1)
        m = bpy.data.materials.new(n)
        m.use_nodes = True
        t = m.node_tree
        t.nodes.clear()
        S = Surface(t, s)
        shadow = True
        try:
            o, shadow = S.bsdf(d)
        except Exception as e:
            s.note.append('%s: %s' % (n, e))
            o = S.node('ShaderNodeBsdfPrincipled').outputs[0]
        if light is not None:
            e = S.node('ShaderNodeEmission')
            a = S.node('ShaderNodeAddShader')
            t.links.new(o, a.inputs[0])
            t.links.new(e.outputs[0], a.inputs[1])
            o = a.outputs[0]
            if isinstance(light, str):
                S.give(S.texture(json.loads(light)), e.inputs[0])
                e.inputs[1].default_value = 1
            else:
                g = max(light)
                e.inputs[0].default_value = (*[x / max(g, 1e-9) for x in light], 1)
                e.inputs[1].default_value = g
        o = S.clear(o)
        z = S.node('ShaderNodeOutputMaterial')
        t.links.new(o, z.inputs[0])
        m['shadow'] = shadow
        m['glass'] = S.glass
        _tidy(t)
        s.done[k] = m
        return m

    def shapes(s):
        for a in ('p', 'n', 'uv', 'f'):
            setattr(s, a, np.load('%s/plain/shape_%s.npy' % (s.dir, a), mmap_mode='r'))

    def print_of(s, i):
        """fingerprint of a shape: exact copies (nine bar stools, forty chairs) share one mesh, the card holds them
        once (T: 30.7 -> 10.3 million triangles)"""
        if i not in s.prints:
            import hashlib
            q = s.d['shapes'][i]
            h = hashlib.md5()
            [h.update(np.ascontiguousarray(a[q[k][0]:q[k][0] + q[k][1]])) for a, k in ((s.f, 'f'), (s.p, 'v'),
                    (s.uv, 'v'), (s.n, 'v'))]
            s.prints[i] = h.hexdigest()
        return s.prints[i]

    def mesh(s, idx, mats, push=None):
        """one Blender mesh out of one or several shapes of the file (parts of the same thing with different
        surfaces)"""
        S = [s.d['shapes'][i] for i in idx]
        nv = sum(q['v'][1] for q in S)
        nf = sum(q['f'][1] for q in S)
        me = bpy.data.meshes.new(S[0]['name'].split('-')[0] if len(S) > 1 else S[0]['name'])
        cut = lambda a, q, k: np.asarray(a[q[k][0]:q[k][0] + q[k][1]])
        P = np.concatenate([cut(s.p, q, 'v') for q in S])
        N = np.concatenate([cut(s.n, q, 'v') for q in S])
        U = np.concatenate([cut(s.uv, q, 'v') for q in S])
        off = np.cumsum([0] + [q['v'][1] for q in S[:-1]])
        F = np.concatenate([cut(s.f, q, 'f').astype(np.int64) + o for q, o in zip(S, off)]).astype(np.int32)
        # every corner goes out along its direction by the height that the picture shows there; new directions from
        # the new triangles
        if push:
            h = next(c for c in push['c'] if c.get('name') == 'height')
            q = s.pic(h['v']['name'], True)
            w, hh = q.size
            a = np.empty(w * hh * 4, np.float32)
            q.pixels.foreach_get(a)
            a = a.reshape(hh, w, 4)[..., :3].mean(-1)
            x, y = (U[:, 0] % 1) * w - .5, (U[:, 1] % 1) * hh - .5
            i, j = np.floor(x).astype(int), np.floor(y).astype(int)
            fx, fy = x - i, y - j
            A = lambda jj, ii: a[jj % hh, ii % w]
            H = (A(j, i) * (1 - fx) + A(j, i + 1) * fx) * (1 - fy) + (A(j + 1, i) * (1 - fx) + A(j + 1,
                    i + 1) * fx) * fy
            P = P + N * ((H - push['v'].get('midlevel', .5)) * push['v'].get('scale', 1.0))[:,
                None].astype(np.float32)
            T = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
            W = np.concatenate([cut(np.load('%s/plain/shape_weld.npy' % s.dir, mmap_mode='r'), q,
                        'v') for q in S]).astype(np.int64)
            S3 = np.zeros((W.max() + 1, 3))
            [np.add.at(S3[:, c], W[F[:, k]], T[:, c]) for k in range(3) for c in range(3)]
            N = S3[W]
            N = (N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-20)).astype(np.float32)
            P = P.astype(np.float32)
        me.vertices.add(nv)
        me.vertices.foreach_set('co', P.ravel())
        me.loops.add(3 * nf)
        me.loops.foreach_set('vertex_index', F.ravel())
        me.polygons.add(nf)
        me.polygons.foreach_set('loop_start', np.arange(0, 3 * nf, 3, dtype=np.int32))
        if len(S) > 1:
            me.polygons.foreach_set('material_index',
                np.repeat(np.arange(len(S), dtype=np.int32), [q['f'][1] for q in S]))
        [me.materials.append(m) for m in mats]
        u = me.uv_layers.new(name='UVMap')
        u.uv.foreach_set('vector', U[F.ravel()].ravel())
        flat = all(q['flat'] for q in S)
        me.polygons.foreach_set('use_smooth', np.full(nf, not flat))
        if not flat and np.abs(N).sum() > 0:
            a = me.attributes.new('custom_normal', 'FLOAT_VECTOR', 'POINT')
            a.data.foreach_set('vector', N.ravel())
        me.update()
        return me

    def build(s):
        s.shapes()
        sc = bpy.context.scene
        box = {}
        def coll(n):
            if n not in box:
                box[n] = bpy.data.collections.new(n)
                (box[s.name] if n != s.name
                    else sc.collection).children.link(box[n]) if n != s.name else sc.collection.children.link(box[n])
            return box[n]
        coll(s.name)
        things = coll('things')
        lamps = coll('lamps')
        eyes = coll('cameras')
        T = [q for q in s.d['scene'] if q['tag'] in ('shape', 'emitter', 'sensor', 'integrator')]
        groups = {}
        order = []
        for q in T:
            if q['tag'] != 'shape' or q['type'] != 'packed':
                continue
            v = q['v']
            i = v['index']
            e = next((c for c in q.get('c', []) if c['tag'] == 'emitter'), None)
            ref = next(c for c in q['c'] if c['tag'] in ('ref', 'bsdf'))
            base = s.d['shapes'][i]['name'].split('-')[0]
            g = tuple(e['v'].get('radiance')) if e and 'radiance' in e.get('v', {}) else None
            if e and g is None:
                g = json.dumps(next(c for c in e['c'] if c.get('name') == 'radiance'), sort_keys=True)
            if any(w in base for w in GONE.get(s.name, ())):
                continue
            k = (base, tuple(np.round(np.array(v['to_world']).ravel(), 6)), v.get('visibility', ''), bool(g),
                s.byid[ref['id']]['type'] == 'shadowless' if ref['tag'] == 'ref' else False)
            if k not in groups:
                groups[k] = []
                order.append(k)
            groups[k].append((i, ref.get('id') or ref, g, np.array(v['to_world'], float)))
        for k in order:
            P = groups[k]
            mats = [s.surface(r, g) for _, r, g, _ in P]
            key = tuple((s.print_of(i), m.name) for (i, *_), m in zip(P, mats))
            me = s.same.get(key) or s.mesh([i for i, *_ in P], mats)
            s.same[key] = me
            o = bpy.data.objects.new(k[0], me)
            o.matrix_world = Matrix((C3 @ P[0][3]).tolist())
            things.objects.link(o)
            _seen(o, k[2])
            # glass that only the eye sees has a front but no back for the bent ray: everything behind it is shifted
            # (T: revolving door)
            if k[2] == 'primary' and all(m.get('glass') for m in mats):
                o.visible_glossy = o.visible_transmission = True
            if k[4]:
                o.visible_shadow = False
        for q in T:
            if q['tag'] == 'shape' and q['type'] == 'instance':
                g = s.byid[next(c for c in q['c'] if c['tag'] == 'ref')['id']]
                for p in g['c']:
                    push = p if p['type'] == 'displace' else None
                    q0 = next(c for c in p['c'] if c['tag'] == 'shape') if push else p
                    i = q0['v']['index']
                    n = s.d['shapes'][i]['name']
                    r = next(c for c in p['c'] if c['tag'] == 'ref')['id']
                    me = bpy.data.meshes.get('copy ' + n) or s.mesh([i], [s.surface(r)], push)
                    me.name = 'copy ' + n
                    o = bpy.data.objects.new(n, me)
                    o.matrix_world = Matrix(
                        (C3 @ np.array(q['v']['to_world']) @ np.array(p['v'].get('to_world', np.eye(4)))).tolist())
                    things.objects.link(o)
            elif q['tag'] == 'shape' and q['type'] in ('rectangle', 'disk'):
                s.panel(q, lamps)
            elif q['tag'] == 'shape' and q['type'] == 'billboard_light':
                s.spot(q, lamps)
            elif q['tag'] == 'shape' and q['type'] not in ('packed', 'shapegroup'):
                s.note.append('shape of the kind %s (%s) left out' % (q['type'], q.get('name')))
            elif q['tag'] == 'emitter':
                s.emitter(q, lamps)
            elif q['tag'] == 'sensor':
                s.camera(q, eyes)
        if s.name == 'AI57_010':
            s.restrooms()
        for q in T:
            if q['tag'] == 'integrator':
                sc.cycles.sample_clamp_indirect = q['v'].get('clamp_indirect', 10)
        c = sc.cycles
        sc.render.engine = 'CYCLES'
        c.max_bounces = 12
        c.diffuse_bounces = 6
        c.glossy_bounces = 6
        c.transmission_bounces = 12
        c.transparent_max_bounces = 24
        c.caustics_reflective = c.caustics_refractive = False
        sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
        return s

    def restrooms(s):
        """the sign over the door says TOILETS; in America RESTROOMS"""
        import bmesh
        o = next((o for o in bpy.data.objects if 'Doors_element' in o.name), None)
        if o is None:
            return
        M = o.matrix_world
        b = bmesh.new()
        b.from_mesh(o.data)
        L = [v for v in b.verts if (M @ v.co).z > 2.1]
        W = [M @ v.co for v in L]
        lo, hi = (Vector([f(w[i] for w in W) for i in range(3)]) for f in (min, max))
        bmesh.ops.delete(b, geom=L, context='VERTS')
        b.to_mesh(o.data)
        b.free()
        o.data.update()
        c = bpy.data.curves.new('sign', 'FONT')
        c.body = 'RESTROOMS'
        c.font = bpy.data.fonts.load(moviekit.font())
        c.align_x = 'CENTER'
        c.size = (hi.z - lo.z) / .716
        c.space_character = 1.12
        c.extrude = max(.002, (hi.y - lo.y) / 2)
        q = bpy.data.objects.new('AI57_010_Sign_Restrooms', c)
        bpy.data.collections['things'].objects.link(q)
        q.matrix_world = Matrix.Translation(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2,
                lo.z)) @ Matrix.Rotation(math.radians(90), 4, 'X')
        c.materials.append(o.data.materials[0])
        D = bpy.context.evaluated_depsgraph_get()
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(q.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        w = q.matrix_world.copy()
        bpy.data.objects.remove(q)
        q = bpy.data.objects.new('AI57_010_Sign_Restrooms', me)
        bpy.data.collections['things'].objects.link(q)
        q.matrix_world = w
        print('SIGN', [round(v, 2) for v in (*lo, *hi)])

    # ------------------------------------------------------------ light
    def panel(s, q, to):
        e = next(c for c in q['c'] if c['tag'] == 'emitter')
        L = e['v']['radiance']
        M = C3 @ np.array(q['v']['to_world'], float)
        x, y, z = M[:3, 0], M[:3, 1], M[:3, 2]
        out = -z if q['v'].get('flip_normals') else z
        out = out / np.linalg.norm(out) if np.linalg.norm(out) > 1e-9 else np.cross(x,
            y) / np.linalg.norm(np.cross(x, y)) * (-1 if q['v'].get('flip_normals') else 1)
        a, b = np.linalg.norm(x), np.linalg.norm(y)
        l = bpy.data.lights.new(q.get('name', 'panel'), 'AREA')
        round_ = q['type'] == 'disk'
        l.shape = 'ELLIPSE' if round_ else 'RECTANGLE'
        l.size, l.size_y = 2 * a, 2 * b
        A = math.pi * a * b if round_ else 4 * a * b
        g = max(L)
        l.energy = g * math.pi * A
        l.color = [w / g for w in L]
        o = bpy.data.objects.new(l.name, l)
        o.matrix_world = _axes(x / a, -out, M[:3, 3])
        to.objects.link(o)
        _seen(o, q['v'].get('visibility', ''))

    def spot(s, q, to):
        # a disc that turns to whoever looks at it, as in Mitsuba; as a ball its measured beam is smeared up to the
        # ceiling (T)
        v = q['v']
        M = C3 @ np.array(v['to_world'], float)
        I = v['intensity']
        I = I if isinstance(I, list) else [I] * 3
        g = max(I)
        cut = v.get('cutoff_angle', 180)
        beam = v.get('beam_width', .75 * cut)
        l = bpy.data.lights.new(q.get('name', 'spot'), 'SPOT' if cut < 90 else 'POINT')
        l.energy = 4 * math.pi * g
        l.color = [w / g for w in I]
        l.shadow_soft_size = v['radius']
        l.use_soft_falloff = True
        if cut < 90:
            l.spot_size = math.radians(2 * cut)
            cc = math.cos(math.radians(cut))
            l.spot_blend = min(1, max(0, (math.cos(math.radians(beam)) - cc) / (1 - cc)))
        r = next((c for c in q.get('c', []) if c.get('name') == 'profile'), None)
        if r is not None:  # how strongly the lamp shines in which direction, measured by its maker (IES)
            d = s.byid[r['id']] if r['tag'] == 'ref' else r
            l.use_nodes = True
            t = l.node_tree
            t.nodes.clear()
            S = Surface(t, s)
            c = S.node('ShaderNodeTexCoord')
            p = S.node('ShaderNodeSeparateXYZ')
            t.links.new(c.outputs['Normal'], p.inputs[0])
            X, Y, Z = (V(out=p.outputs[i]) for i in range(3))
            u = S.math('FRACT',
                S.math('DIVIDE', S.math('ARCTAN2', S.math('MULTIPLY', Y, V(k=-1.0)), X), V(k=2 * math.pi)))
            w = S.math('SUBTRACT', V(k=1.0),
                S.math('DIVIDE', S.math('ARCCOSINE', S.math('MULTIPLY', Z, V(k=-1.0))), V(k=math.pi)))
            k = S.node('ShaderNodeCombineXYZ')
            S.give(u, k.inputs[0])
            S.give(w, k.inputs[1])
            n = S.node('ShaderNodeTexImage')
            n.image = s.pic(d['v']['name'], True)
            n.extension = 'EXTEND'
            t.links.new(k.outputs[0], n.inputs[0])
            e = S.node('ShaderNodeEmission')
            t.links.new(n.outputs[0], e.inputs['Strength'])
            z = S.node('ShaderNodeOutputLight')
            t.links.new(e.outputs[0], z.inputs[0])
            _tidy(t)
        o = bpy.data.objects.new(l.name, l)
        o.matrix_world = _axes(M[:3, 0], -M[:3, 2], M[:3, 3])
        to.objects.link(o)
        _seen(o, v.get('visibility', ''))

    def emitter(s, q, to):
        v = q['v']
        k = q['type']
        if k == 'directional':
            M = C3 @ np.array(v['to_world'], float)
            E = v['irradiance']
            E = E if isinstance(E, list) else [E] * 3
            g = max(E)
            l = bpy.data.lights.new('Sun', 'SUN')
            l.energy = g
            l.color = [w / g for w in E]
            l.angle = math.radians(v.get('angle', .53))
            d = M[:3, 2] / np.linalg.norm(M[:3, 2])
            x = M[:3, 0] / np.linalg.norm(M[:3, 0])
            o = bpy.data.objects.new('Sun', l)
            o.matrix_world = _axes(x, -d, -10 * d)
            to.objects.link(o)
        elif k == 'portal':
            M = C3 @ np.array(v['to_world'], float)
            x, y, z = M[:3, 0], M[:3, 1], M[:3, 2]
            a, b = np.linalg.norm(x), np.linalg.norm(y)
            l = bpy.data.lights.new('Portal', 'AREA')
            l.shape = 'RECTANGLE'
            l.size, l.size_y = 2 * a, 2 * b
            l.cycles.is_portal = True
            o = bpy.data.objects.new('Portal', l)
            n = np.cross(x, y)
            n /= np.linalg.norm(n)
            n = n if n @ z >= 0 else -n
            o.matrix_world = _axes(x / a, -n, M[:3, 3])
            to.objects.link(o)
        elif k == 'envmap':
            w = bpy.data.worlds.new(s.name + '_outside')
            bpy.context.scene.world = w
            w.use_nodes = True
            t = w.node_tree
            t.nodes.clear()
            S = Surface(t, s)
            T = np.array(v.get('to_world', np.eye(4)), float)[:3, :3]
            P = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)
            R = P @ np.linalg.inv(T) @ C3[:3, :3].T
            c = S.node('ShaderNodeTexCoord')
            m = S.node('ShaderNodeCombineXYZ')
            for i in range(3):
                n = S.node('ShaderNodeVectorMath', operation='DOT_PRODUCT')
                t.links.new(c.outputs['Generated'], n.inputs[0])
                n.inputs[1].default_value = R[i]
                t.links.new(n.outputs['Value'], m.inputs[i])
            n = S.node('ShaderNodeTexEnvironment')
            n.image = bpy.data.images.load(s.dir + '/' + v['filename'], check_existing=True)
            t.links.new(m.outputs[0], n.inputs[0])
            b = S.node('ShaderNodeBackground')
            t.links.new(n.outputs[0], b.inputs[0])
            b.inputs[1].default_value = v.get('scale', 1.0)
            z = S.node('ShaderNodeOutputWorld')
            t.links.new(b.outputs[0], z.inputs[0])
            _tidy(t)
        elif k != 'portal':
            s.note.append('light of the kind %s left out' % k)

    def camera(s, q, to):
        v = q['v']
        M = C3 @ np.array(v['to_world'], float)
        c = bpy.data.cameras.new('Cam%d' % (len(to.objects) + 1))
        c.sensor_width = 36
        c.sensor_fit = 'HORIZONTAL'
        c.lens = 18 / math.tan(math.radians(v['fov']) / 2)
        c.clip_start, c.clip_end = v.get('near_clip', .05), 1000
        film = next(x for x in q['c'] if x['tag'] == 'film')
        c.shift_x = -v.get('principal_point_offset_x', 0)
        c.shift_y = -v.get('principal_point_offset_y', 0) * 9 / 16
        if q['type'] == 'thinlens':
            c.dof.use_dof = True
            c.dof.focus_distance = v['focus_distance']
            c.dof.aperture_fstop = c.lens / 1000 / (2 * v['aperture_radius'])
        o = bpy.data.objects.new(c.name, c)
        d = M[:3, 2] / np.linalg.norm(M[:3, 2])
        x = -M[:3, 0] / np.linalg.norm(M[:3, 0])
        o.matrix_world = _axes(x, -d, M[:3, 3])
        to.objects.link(o)
        sc = bpy.context.scene
        if sc.camera is None:
            sc.camera = o
        p = next((x for x in film.get('c', []) if x['tag'] == 'postprocess'), None)
        if p:
            w = p['v']
            o['exposure'], o['contrast'] = w.get('exposure', 0), w.get('contrast', .7)
            _view(sc, w.get('exposure', 0), w.get('contrast', .7), w.get('view_transform', 'Filmic'),
                w.get('gamma', 1))


def _view(sc, exposure, contrast, how='Filmic', gamma=1):
    V_ = sc.view_settings
    V_.view_transform = how
    V_.exposure = exposure
    V_.gamma = gamma
    if how == 'Filmic':
        V_.look = LOOK[min(LOOK, key=lambda k: abs(k - contrast))]


def _axes(x, z, at):
    """matrix with the given direction of x and z (z wins)"""
    z = np.asarray(z, float) / np.linalg.norm(z)
    x = np.asarray(x, float) - z * (np.asarray(x, float) @ z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, z, at
    return Matrix(M.tolist())


def _seen(o, how):
    if how == 'primary':
        o.visible_diffuse = o.visible_glossy = o.visible_transmission = o.visible_volume_scatter = o.visible_shadow = False
    elif how == 'secondary':
        o.visible_camera = False


def _tidy(t):
    """nodes in columns from right to left, so that a person can read them"""
    out = [n for n in t.nodes if n.type.startswith('OUTPUT')]
    depth = {}
    def go(n, k):
        if depth.get(n, -1) >= k or k > 40:
            return
        depth[n] = k
        for i in n.inputs:
            for l in i.links:
                go(l.from_node, k + 1)
    [go(n, 0) for n in out]
    col = {}
    for n, k in depth.items():
        n.location = (-280 * k, -300 * col.get(k, 0))
        col[k] = col.get(k, 0) + 1


# ---------------------------------------------------------------- for films
def enter(name):
    d = room_list.folder(name)
    f = d + '/' + os.path.basename(d) + '.blend'
    if not os.path.exists(f):
        f = next(iter(sorted(glob.glob(glob.escape(d) + '/*.blend'))), None)
    if not f:
        raise moviekit.Missing('%s is here but not built yet: python kit.py run room -- build %s' % (d, name))
    name = os.path.splitext(os.path.basename(f))[0]
    bpy.ops.wm.open_mainfile(filepath=f, load_ui=False)
    return types.SimpleNamespace(name=name, scene=bpy.context.scene,
        cams=[o for o in bpy.data.objects if o.type == 'CAMERA'], things=bpy.data.collections['things'].objects,
        lamps=bpy.data.collections['lamps'].objects)


def find(word):
    return sorted(o.name for o in bpy.data.collections['things'].objects if word.lower() in o.name.lower())


def box(o):
    """corners of the box around a thing in the scene (low, high)"""
    P = np.array([o.matrix_world @ Vector(c) for c in o.bound_box])
    return P.min(0), P.max(0)


def near(at, r=1.0, big=6.0):
    """things whose box is nearer than r to a point, nearest first (without walls and floors: larger than `big`
    metres)"""
    at = np.array(at, float)
    L = []
    for o in bpy.data.collections['things'].objects:
        a, b = box(o)
        if (b - a).max() < big:
            d = np.linalg.norm(np.maximum(np.maximum(a - at, at - b), 0))
            L.append((round(float(d), 3), o.name)) if d < r else None
    return sorted(L)


def group(name):
    b = re.sub(r'\.\d+$', '', name)
    return [o for o in bpy.data.collections['things'].objects if o.name.split('.')[0] == b]


def seat(name, low=.30, high=1.0):
    """where somebody sits on a chair, stool or sofa: dict(at = middle of the seat, height, turn = for people and
    moves (0 looks along -Y), look = direction, wide). Rays from above; the back is what stands higher"""
    L = [bpy.data.objects[name]]
    lo, hi = box(L[0])
    H = []
    for o in L:
        I = o.matrix_world.inverted()
        d = (I.to_3x3() @ Vector((0, 0, -1))).normalized()
        for x in np.linspace(lo[0], hi[0], 41):
            for y in np.linspace(lo[1], hi[1], 41):
                ok, l, n, i = o.ray_cast(I @ Vector((x, y, hi[2] + .1)), d)
                if ok:
                    H.append(tuple(o.matrix_world @ l))
    H = np.array(H)
    z = H[(H[:, 2] > low) & (H[:, 2] < high), 2]
    h, e = np.histogram(z, np.arange(low, high + .02, .02))
    w = np.convolve(h, [1, 1, 1], 'same')
    k = int(w.argmax())
    s = H[abs(H[:, 2] - (e[k] + .01)) < .035]
    back = H[H[:, 2] > np.median(s[:, 2]) + .14]
    c = s.mean(0)
    f = c[:2] - back.mean(0)[:2] if len(back) else np.array([0.0, -1.0])
    f /= max(np.linalg.norm(f), 1e-9)
    return dict(at=(float(c[0]), float(c[1])), height=float(np.percentile(s[:, 2], 60)),
        turn=math.degrees(math.atan2(f[0], -f[1])), look=(float(f[0]), float(f[1])),
        wide=float(np.ptp(s @ np.r_[-f[1], f[0], 0])))


def edge(s, low=.60, high=.82, reach=1.2):
    """table before a seat (s = seat(...)): dict(gap = metres from the middle of the seat to its edge, negative when
    the chair stands under the table; z = height of its top; name)"""
    sc = bpy.context.scene
    D = bpy.context.evaluated_depsgraph_get()
    f = Vector((*s['look'], 0))
    hit = {}
    own = {o.name for o in bpy.data.collections['things'].objects if o.type == 'MESH' and max(o.dimensions) < .62}
    for k in range(-60, int(reach * 100)):
        q = Vector((*s['at'], high)) + f * k / 100
        for _ in range(8):
            ok, l, n, i, o, m = sc.ray_cast(D, q, Vector((0, 0, -1)), distance=high - low)
            if not ok:
                break
            if o.name not in own and n.z > .7:
                hit.setdefault(o.name, []).append((k / 100, l.z))
                break
            q = l - Vector((0, 0, .001))
    if not hit:
        return None
    n = min(hit, key=lambda q: -len(hit[q]))
    return dict(gap=min(x for x, _ in hit[n]), z=float(np.median([z for _, z in hit[n]])), name=n)


def clear(points, near=.04, big=.62, keep=()):
    """small things (plates, glasses) that are nearer than `near` to one of these places (hands, arms) leave the
    picture; returns their names"""
    P = np.array(points, float)
    out = []
    for o in bpy.data.collections['things'].objects:
        if o.hide_render or o.type != 'MESH' or max(o.dimensions) > big or o.name in keep:
            continue
        a, b = box(o)
        if (np.linalg.norm(np.maximum(np.maximum(a - P, P - b), 0), axis=1) < near).any():
            o.hide_render = True
            out.append(o.name)
    return out


def credit(name):
    vol, n = re.match(r'AI(\d+)_(\d+)', name).groups()
    return 'Room: based on Archinteriors Vol. %s by Evermotion (https://evermotion.org), used under license. Converted to Mitsuba 3 by Arthur Herbette and Wenzel Jakob (Realistic Graphics Lab, EPFL), CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Changed for this film.' % vol


def main():
    import time
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if len(a) < 2 or a[0] != 'build':
        sys.exit(__doc__)
    t = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = Room(a[1])
    s.build()
    print('BUILT %s in %.0f s: %.1f million triangles, %d things, %d lamps, %d surfaces, %d pictures' % (s.name,
            time.time() - t, sum(len(m.polygons) for m in bpy.data.meshes) / 1e6,
            len(bpy.data.collections['things'].objects), len(bpy.data.collections['lamps'].objects),
            len(bpy.data.materials), len(bpy.data.images)))
    for n in sorted(set(s.note)):
        print('NOTE', n)
    f = '%s/%s.blend' % (s.dir, s.name)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=f, compress=False, relative_remap=True)
    print('SAVED', f, '%.0f MB, %.0f s' % (os.path.getsize(f) / 1e6, time.time() - t))


if __name__ == '__main__':
    main()
