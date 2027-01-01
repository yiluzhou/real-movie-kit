"""Names what gives a picture away as computer-made, by looking at a Blender scene through its camera.

Run it on every scene before the long render, and first of all when a render "looks fake" and nobody can say why.

    python kit.py run tells SCENE.blend -- [--frames 1,60,120] [--at x,y,z] [--all] [--not "TREE_*|LITTER*"]
        [--json OUT.json]
    python kit.py run tells -P build.py -- ...           a scene that is built by a script and does not quit Blender

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, tells                     # in a Blender script
    for level, kind, text, share in tells.look(scene, frames=[1], skip="TREE_*"): print(level, kind, text)

    --at       place of the subject, where the light is measured; left out: what stands in the middle of the picture
    --not      things that are left out. Trees whose leaves are single copies stall it for many minutes (480,000 leaves
               in one garden); without them the same house took about a minute

A = nearly always a fault, B = look at it, C = taste, shown with --all.

    floats     nothing touches it, a small gap under it; or a third of it is stuck in something
    razor      edges without any rounding, so near that 2 mm of rounding would be seen
    corner     a round thing whose outline is made of straight pieces one can see in 4K (a cup with 24 sides); smooth
               shading does not help there
    plastic    a large surface with one colour, one gloss and no relief
    colour     values no real material has: black below coal, white above snow, half a metal, a dark clean metal
    photo      the same surface photo many times in view, or enlarged so much that it is blurred in 4K
    double     two surfaces at exactly the same place (black or flickering patches, strange squares in reflections); a
               sheet that dips into what it hangs on
    twins      copies that stand exactly alike, or in a row with equal gaps
    shell      glass or liquid whose skin has a hole, looks inward, or a hollow that is filled with glass: light is bent
               the wrong way
    size       a door, chair, mug, car ... that is not as large as a real one (by the last word of the object's name)
    camera     runs, jerks, flies at a height without a reason
    light      flat or black shade on the subject, impossible lamps, too few bounces, a missing wall

Processor only, nothing is saved; two small measuring pictures are rendered. 12,000 things: 40 s. Tested with 28 faults
built in (all found) and with a correct room (no false alarm). Known harmless: 5 to 7 stops of contrast where the sun
comes through a window. It judges numbers and knows nothing of beauty: a clean list does not mean that the picture is
good. Look at it, beside a real photo (ruler, skill look).
"""

# kit: runs=blender card=no test=test_tells from=zero-crew-studio,blender-skills,film-realism-workflow,filament

import fnmatch
import json
import math
import os
import re
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import real_light as rl  # noqa: E402

W, H, PIC = 160, 90, 3840
# last word of the name: (what is measured, from, to, what a real one has). Metres. American where it differs.
REAL = {}
for words, dim, lo, hi, text in [
        ('door', 'high', 1.95, 2.45, 'American door 2.03 m high'), ('table desk tabletop', 'top', .66, .80, 'table 0.73 to 0.76 m high'),
        ('counter worktop countertop', 'top', .85, .97, 'kitchen counter 0.91 m high'), ('chair', 'high', .72, 1.2, 'chair 0.8 to 1.0 m, its seat 0.45 m'),
        ('stool', 'high', .40, .80, 'stool 0.45, bar stool 0.75 m'), ('sofa couch', 'long', 1.4, 2.7, 'sofa 1.5 to 2.4 m long'), ('bed', 'long', 1.85, 2.25, 'bed 1.9 to 2.1 m long'),
        ('fridge refrigerator', 'high', 1.45, 1.9, 'fridge 1.7 m high'), ('mug cup teacup', 'high', .055, .15, 'mug 0.09 m high'), ('plate saucer', 'long', .12, .34, 'plate 0.27 m across'),
        ('bottle', 'high', .14, .38, 'bottle 0.2 to 0.33 m high'), ('book', 'long', .14, .36, 'book 0.2 to 0.25 m'), ('brick', 'long', .17, .24, 'American brick 0.19 m long'),
        ('pencil pen', 'long', .10, .20, 'pencil 0.19 m long'), ('coin', 'long', .016, .032, 'quarter 24 mm across'), ('egg', 'long', .045, .07, 'egg 57 mm'), ('apple orange', 'long', .055, .10, 'apple 75 mm'),
        ('banana', 'long', .13, .26, 'banana 0.18 m'), ('laptop', 'long', .27, .42, 'laptop 0.30 to 0.36 m wide'), ('phone smartphone', 'long', .12, .18, 'phone 0.15 m'),
        ('person man woman adult figure', 'high', 1.50, 2.0, 'grown-up 1.6 to 1.8 m'), ('child kid boy girl', 'high', .75, 1.60, 'child 0.9 to 1.5 m'),
        ('car', 'long', 3.4, 5.8, 'American car 4.5 to 5 m long'), ('bus', 'long', 6.5, 18, 'school bus 11 m long'), ('truck', 'long', 5, 23, 'pickup 5.8 m, trailer truck 21 m'),
        ('bicycle bike', 'long', 1.4, 2.0, 'bicycle 1.75 m long'), ('hydrant', 'high', .55, 1.05, 'hydrant 0.75 m high'), ('stopsign', 'long', .55, .95, 'STOP sign 0.76 m across'),
        ('streetlight streetlamp lamppost', 'high', 3, 13, 'street lamp 4 to 10 m high'), ('switch outlet socket', 'high', .10, .14, 'American wall plate 0.114 m high'),
        ('microscope', 'high', .22, .60, 'microscope 0.35 m high'), ('beaker', 'high', .04, .20, '500 ml beaker 0.12 m high'), ('trashcan bin', 'high', .25, 1.2, 'kitchen bin 0.6 m')]:
    for w_ in words.split():
        REAL[w_] = (dim, lo, hi, text)
# names that say: this is not the door of a room, not a real car (Fridge_door, Toy_car)
DOOR_OF = set(
    'fridge refrigerator freezer oven stove cabinet cupboard closet car bus truck van locker microwave dishwasher washer dryer garage shower cage wardrobe furnace mailbox cat dog'.split())
SMALL = set('toy doll dollhouse miniature mini scale'.split())
# not for eating from
PLATE_OF = set('switch outlet socket wall cover lock name number license strike hot base face'.split())
# their edges are sharp or thin in reality
SHARP = set(
    'knife blade scissors razor paper sheet page card note label calendar envelope foil leaf glass pane'.split())


def srgb(v):
    v = min(max(v, 0), 1)
    return 255 * (12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055)


# ------------------------------------------------------------------ materials
def _surface(mat):
    """(node of the main shader, node tree it lives in) behind the material output; goes into groups and through mixes."""
    if not mat or not mat.use_nodes or not mat.node_tree:
        return None
    out = next((n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    if not out or not out.inputs['Surface'].is_linked:
        return None
    todo, seen, first = [out.inputs['Surface'].links[0].from_node], set(), None
    while todo:
        n = todo.pop(0)
        if n in seen:
            continue
        seen.add(n)
        if n.type == 'BSDF_PRINCIPLED':
            return n
        if n.type == 'GROUP' and n.node_tree:
            g = next((x for x in n.node_tree.nodes if x.type == 'BSDF_PRINCIPLED'), None)
            if g:
                return g
        if n.type.startswith('BSDF') or n.type in ('EMISSION', 'SUBSURFACE_SCATTERING'):
            first = first or n
        todo += [l.from_node for i in n.inputs if i.type == 'SHADER' for l in i.links]
    return first


def _upstream(sock, found=None):
    """All nodes that feed a socket, groups included."""
    found = found if found is not None else set()
    todo = [l.from_node for l in sock.links]
    while todo:
        n = todo.pop()
        if n in found:
            continue
        found.add(n)
        if n.type == 'GROUP' and n.node_tree:
            found.update(n.node_tree.nodes)
        todo += [l.from_node for i in n.inputs for l in i.links]
    return found


def _varies(node, name):
    s = node.inputs.get(name)
    return bool(s and s.is_linked
        and any(n.type.startswith('TEX_') or n.type in ('ATTRIBUTE', 'VERTEX_COLOR', 'AMBIENT_OCCLUSION',
                'NEW_GEOMETRY', 'GROUP_INPUT', 'WIREFRAME') for n in _upstream(s)))


def _num(node, name, d=0.0):
    s = node.inputs.get(name)
    return d if s is None or s.is_linked else s.default_value


def clear(mat, memo={}):
    """Can one look through it? Then the ray goes on."""
    if mat is None:
        return False
    k = mat.name_full
    if k not in memo:
        n = _surface(mat)
        memo[k] = bool(n and (n.type in ('BSDF_TRANSPARENT', 'BSDF_GLASS', 'BSDF_REFRACTION') or
                              n.type == 'BSDF_PRINCIPLED' and (_num(n, 'Transmission Weight') > .5 or _num(n, 'Alpha', 1) < .5)))
    return memo[k]


# ------------------------------------------------------------------ geometry
class Eye:
    """The scene at one picture, seen through its camera."""
    skip = ()  # names with * of things that are left out (look(..., skip=))
    # with more things than this the boxes are searched first: Blender itself asks every thing for every ray
    few = 300

    def __init__(self, scene, frame):
        self.sc = scene
        scene.frame_set(frame)
        self.dg = bpy.context.evaluated_depsgraph_get()
        self.mesh, self.cam = {}, scene.camera.evaluated_get(self.dg)
        M, r = self.cam.matrix_world, scene.render
        a = r.resolution_x * r.pixel_aspect_x / (r.resolution_y * r.pixel_aspect_y)
        self.w, self.h = (W, max(9, int(round(W / a)))) if a >= 1 else (max(9, int(round(W * a))), W)
        tr, br, bl, tl = [M @ v for v in scene.camera.data.view_frame(scene=scene)]
        self.o, self.ortho = M.translation.copy(), scene.camera.data.type == 'ORTHO'
        self.rays = []
        for j in range(self.h):
            for i in range(self.w):
                u, v = (i + .5) / self.w, (j + .5) / self.h
                p = tl.lerp(tr, u).lerp(bl.lerp(br, u), v)
                self.rays.append((p, (M.to_quaternion() @ Vector((0, 0, -1)))) if self.ortho else (self.o,
                        (p - self.o).normalized()))
        self.frame_w = (tr - tl).length
        self.frame_d = ((tr + bl) / 2 - self.o).length

    def pixel(self, dist):
        """Metres that one pixel of the 4K picture covers at this distance."""
        return self.frame_w / PIC * (1 if self.ortho else dist / self.frame_d)

    def data(self, ob):
        k = ob.name_full
        if k not in self.mesh:
            e = ob.evaluated_get(self.dg)
            me = e.data if ob.type == 'MESH' else None
            mi = None
            if me is not None and len(me.polygons):
                mi = np.empty(len(me.polygons), np.int32)
                me.polygons.foreach_get('material_index', mi)
            # not Blender's working copies
            mats = [s.material and s.material.original for s in e.material_slots] or [None]
            self.mesh[k] = (me, mi, mats)
        return self.mesh[k]

    def mat(self, ob, face):
        me, mi, mats = self.data(ob)
        i = int(mi[face]) if mi is not None and 0 <= face < len(mi) else 0
        return mats[min(i, len(mats) - 1)]

    def all(self):
        """Everything that is rendered: (low corner, high corner, object, matrix)."""
        if not hasattr(self, 'boxes'):
            self.boxes, out = [], {}
            for i in self.dg.object_instances:
                ob = i.object
                who = (i.parent or ob).original.name
                if who not in out:
                    out[who] = any(fnmatch.fnmatchcase(who, q) for q in Eye.skip)
                if out[who]:
                    continue
                if ob.type in ('MESH', 'CURVE', 'FONT', 'SURFACE') and not ob.hide_render and i.show_self:
                    M = i.matrix_world.copy()
                    c = np.array([M @ Vector(b) for b in ob.bound_box])
                    self.boxes.append((c.min(0), c.max(0), ob.original, M))
            if len(self.boxes) > 40000:
                print(
                    'TELLS %d single things: this will take many minutes. Leave the leaves out: --not "TREE_*|LITTER*" (or skip=)' % len(
                        self.boxes))
        return self.boxes

    def near(self, lo, hi):
        """Numbers of all things whose box meets this box."""
        if not hasattr(self, 'lo'):
            B = self.all()
            self.lo, self.hi, self.inv = np.array([b[0] for b in B]).reshape(-1,
                3), np.array([b[1] for b in B]).reshape(-1, 3), {}
        return np.nonzero(((self.lo <= hi) & (self.hi >= lo)).all(1))[0]

    def one(self, j, o, d, far, through=True):
        """First hit on thing number j."""
        ob, M = self.boxes[j][2:]
        if j not in self.inv:
            from mathutils.bvhtree import BVHTree
            e = ob.evaluated_get(self.dg)
            if e.type != 'MESH':  # curves and letters have no mesh to ask
                me = e.to_mesh()
                e = BVHTree.FromPolygons([v.co.copy() for v in me.vertices],
                    [tuple(p.vertices) for p in me.polygons]) if me and len(me.polygons) else None
            elif not len(e.data.polygons):
                e = None
            I = M.inverted_safe()
            self.inv[j] = (I, I.to_3x3(), I.to_3x3().transposed(), e)
        I, R, N, e = self.inv[j]
        if e is None:
            return None
        q, v, gone = I @ Vector(o), R @ Vector(d), 0.0
        s = v.length
        if s < 1e-12:
            return None
        v /= s
        for _ in range(24):
            h = e.ray_cast(q, v, distance=(far - gone) * s) if hasattr(e,
                'evaluated_get') else [(r[0] is not None, r[0], r[1],
                    r[2]) for r in [e.ray_cast(q, v, (far - gone) * s)]][0]
            if not h[0]:
                return None
            step = (h[1] - q).length / s
            if not (through and clear(self.mat(ob, h[3]))):
                return M @ h[1], (N @ h[2]).normalized(), ob, M, h[3], gone + step
            eps = max(2e-6, 1e-6 * (M @ h[1]).length)
            q, gone = h[1] + v * eps * s, gone + step + eps
        return None

    def cast(self, o, d, far=1e4, skip=None, through=True, among=None):
        """First thing hit that is rendered: (point, normal, object, matrix, face, distance) or None. skip(ob, matrix) -> go on. among = numbers from near()."""
        if len(self.all()) >= self.few:
            if not hasattr(self, 'lo'):
                self.near(0, 0)
            lo, hi = (self.lo, self.hi) if among is None else (self.lo[among], self.hi[among])
            p, v = np.array(o, float), np.array(d, float)
            v = 1 / np.where(np.abs(v) < 1e-12, 1e-12, v)
            a, b = (lo - 1e-6 - p) * v, (hi + 1e-6 - p) * v
            t0, t1 = np.maximum(np.minimum(a, b).max(1), 0), np.maximum(a, b).min(1)
            c = np.nonzero((t1 >= t0) & (t0 <= far))[0]
            best = None
            for k in c[np.argsort(t0[c])]:
                if best and t0[k] > best[5]:
                    break
                j = int(k if among is None else among[k])
                if skip and skip(*self.boxes[j][2:]):
                    continue
                h = self.one(j, o, d, best[5] if best else far, through)
                if h and (best is None or h[5] < best[5]):
                    best = h
            return best
        start, gone = Vector(o), 0.0
        for _ in range(24):
            ok, p, n, f, ob, m = self.sc.ray_cast(self.dg, start, d, distance=far - gone)
            if not ok:
                return None
            step = (p - start).length
            if not (ob.hide_render or skip and skip(ob, m) or through and clear(self.mat(ob, f))):
                return p, n, ob, m.copy(), f, gone + step
            eps = max(2e-6, 1e-6 * p.length)
            start, gone = p + Vector(d) * eps, gone + step + eps
        return None


def key(ob, m):
    return ob.name_full, tuple(round(x, 4) for r in m for x in r)


def _verts(eye, ob, m):
    me = eye.data(ob)[0]
    if me is None or not len(me.vertices):
        return np.zeros((0, 3)), np.zeros((0, 3))
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', v)
    n = np.empty(len(v), np.float32)
    me.vertices.foreach_get('normal', n)
    A = np.array(m)
    N = np.linalg.inv(A[:3, :3]).T if abs(np.linalg.det(A[:3, :3])) > 1e-18 else A[:3, :3]
    n = n.reshape(-1, 3) @ N.T
    return v.reshape(-1, 3) @ A[:3, :3].T + A[:3, 3], n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def scan(eye):
    """What the camera sees: per thing its share of the picture and its nearest distance, per material its share."""
    things, mats, hits = {}, {}, []
    one = 1 / len(eye.rays)
    for i, (o, d) in enumerate(eye.rays):
        h = eye.cast(o, d)
        hits.append(h)
        if not h:
            continue
        p, n, ob, m, f, dist = h
        t = things.setdefault(key(ob, m), dict(ob=ob, m=m, share=0, near=1e9))
        t['share'] += one
        t['near'] = min(t['near'], dist)
        ma = eye.mat(ob, f)
        if ma:
            q = mats.setdefault(ma.name_full, dict(mat=ma, share=0, near=1e9, obs=set()))
            q['share'] += one
            q['near'] = min(q['near'], dist)
            q['obs'].add(ob.name)
    for t in things.values():
        v, n = _verts(eye, t['ob'], t['m'])
        t['v'], t['n'] = v, n
        t['lo'], t['hi'] = (v.min(0), v.max(0)) if len(v) else (np.array(t['m'].translation),) * 2
        t['size'] = t['hi'] - t['lo']
    return things, mats, hits


# ------------------------------------------------------------------ the checks. Each gives rows (level, kind, text, weight)
def _points(eye, t, most=6000):
    """Corners and middles of the faces of a thing with their normals, in the scene."""
    me, A = eye.data(t['ob'])[0], np.array(t['m'])
    k = len(me.polygons)
    if not k or k > most:
        return t['v'], t['n']
    c, n = np.empty(k * 3, np.float32), np.empty(k * 3, np.float32)
    me.polygons.foreach_get('center', c)
    me.polygons.foreach_get('normal', n)
    n = n.reshape(-1, 3) @ np.linalg.inv(A[:3, :3])
    return np.concatenate([t['v'], c.reshape(-1, 3) @ A[:3, :3].T + A[:3, 3]]), np.concatenate([t['n'],
            n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)])


def _touched(eye, parts, ks, tol=.004):
    """Second chance for something that seems to float: a thread, a hook, a nail too thin for the grid of rays."""
    from mathutils.bvhtree import BVHTree
    def tree(ob, m):
        e = ob.evaluated_get(eye.dg)
        me = e.data if ob.type == 'MESH' else e.to_mesh()
        if me is None or not 0 < len(me.polygons) < 200000:
            return None
        return BVHTree.FromPolygons([m @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons],
            epsilon=tol)
    for t in parts:
        mine = None
        for j in eye.near(t['lo'] - tol, t['hi'] + tol):
            lo, hi, ob, m = eye.boxes[j]
            if key(ob, m) in ks:
                continue
            mine = mine or tree(t['ob'], t['m'])
            other = tree(ob, m)
            if mine is None or other is None or mine.overlap(other):
                return True
            P = t['pts'] if 'pts' in t else t['v']
            P = P[((P > lo - tol) & (P < hi + tol)).all(1)]
            # two sheets side by side never cross
            if any(other.find_nearest(Vector(p), tol)[0] is not None for p in P[:: max(1, len(P) // 200)]):
                return True
    return False


def floats(eye, things):
    loose = {k: t for k, t in things.items() if .012 < t['size'].max() < 3 and len(t['v']) and t['share'] > .0003}
    rng, up, parent, held = np.random.default_rng(1), {}, {k: k for k in loose}, set()

    def root(k):
        while parent[k] != k:
            k = parent[k]
        return k
    for k, t in loose.items():
        t['pts'], n = v, n = _points(eye, t)
        tol = min(max(.0015, eye.pixel(t['near'])), .01)
        low = np.argsort(v[:, 2])[:4000]
        low = low[v[low, 2] < t['lo'][2] + max(.002, .02 * t['size'][2])]
        t['low'] = low = low[rng.permutation(len(low))[:40]]
        pick = np.concatenate([low, rng.permutation(len(v))[:160]])
        me = lambda ob, m, k=k: key(ob, m) == k
        deep, side = [], eye.near(t['lo'] - .03, t['hi'] + .03)
        above = eye.near(t['lo'] - .001, t['hi'] + np.array((.001, .001, 5)))
        for j, i in enumerate(pick):
            p, q = Vector(v[i]), Vector(n[i])
            if q.length < .5:
                continue
            h = eye.cast(p - q * tol * .2, q, tol * 1.2, me, False, side) or eye.cast(p, -q, tol, me, False, side)
            if not h:  # or is this point inside something?
                g = eye.cast(p, Vector((0, 0, 1)), 5, me, False, above)
                if g and g[1].z > .3:
                    h = g
                    if j < len(low):
                        deep.append((g[5], g[2]))
            if h:
                o = key(h[2], h[3])
                if o in loose:
                    parent[root(k)] = root(o)
                else:
                    held.add(k)
        if len(deep) > .6 * len(low):
            t['deep'] = (float(np.median([d for d, _ in deep])), deep[0][1].name)
        # does something go right through it?
        top = Vector(((t['lo'][0] + t['hi'][0]) / 2, (t['lo'][1] + t['hi'][1]) / 2, t['hi'][2] - .01 * t['size'][2]))
        h = eye.cast(top, Vector((0, 0, -1)), .98 * t['size'][2], me, False, side)
        if h:
            o = things.get(key(h[2], h[3]))
            wide = o is None or (o['size'][:2] > 1.2 * t['size'][:2]).all()
            if key(h[2], h[3]) in loose:
                parent[root(k)] = root(key(h[2], h[3]))
            else:
                held.add(k)
            if wide and o is not None and h[1].z > .7:
                t['deep'] = max(t.get('deep', (0, '')), (float(h[0].z - t['lo'][2]), h[2].name))
    good = {root(k) for k in held}
    rows, groups = [], {}
    for k in loose:
        groups.setdefault(root(k), []).append(k)
    for g, ks in groups.items():
        if g not in good and _touched(eye, [loose[k] for k in ks], ks):
            good.add(g)
        big = max((loose[k] for k in ks), key=lambda t: t['size'].prod())
        name = big['ob'].name + (' (and %d parts)' % (len(ks) - 1) if len(ks) > 1 else '')
        if g not in good:
            inside = lambda ob, m: key(ob, m) in ks
            gaps = [h for k in ks for i in loose[k]['low']
                for h in [eye.cast(Vector(loose[k]['pts'][i]), Vector((0, 0, -1)), 50, inside, through=False)] if h]
            tall = max(loose[k]['hi'][2] for k in ks) - min(loose[k]['lo'][2] for k in ks)
            if not gaps:
                continue
            h = min(gaps, key=lambda h: h[5])
            small = h[5] < max(.05, .5 * tall)
            c, half = Vector((big['lo'] + big['hi']) / 2), (big['hi'] - big['lo']) / 2
            wall = [(g[5] - half[ax], g[2].name) for ax, sg in ((0, 1), (0, -1), (1, 1),
                    (1, -1)) for d in [Vector([sg * (i == ax) for i in range(3)])]
                for g in [eye.cast(c, d, half[ax] + .08, inside, through=False)] if g]
            if wall and not small:
                w = min(wall)
                rows.append(('B', 'floats',
                        '%s is %.0f mm in front of %s and nothing holds it: nail, hook or tape missing? Or move it to the wall' % (
                            name, max(w[0], 0) * 1000, w[1]), sum(loose[k]['share'] for k in ks)))
                continue
            rows.append(('A' if small else 'B', 'floats', '%s hangs %s above %s and touches nothing%s'
                         % (name, '%.0f mm' % (h[5] * 1000) if h[5] < .1 else '%.2f m' % h[5], h[2].name, '' if small else ': does it fly, or is its string missing?'), sum(loose[k]['share'] for k in ks)))
        for k in ks:
            t = loose[k]
            if 'deep' in t and t['deep'][0] > .3 * t['size'][2] and t['deep'][0] > .008:
                rows.append(('B', 'floats',
                        '%s is stuck %.0f %% deep in %s (origin in the middle instead of at the bottom?)' % (
                            t['ob'].name, 100 * t['deep'][0] / t['size'][2], t['deep'][1]), t['share']))
    return rows


def razor(eye, things):
    rows, done = [], set()
    for t in sorted(things.values(), key=lambda t: -t['share'] / max(t['near'], .05))[:80]:
        ob, px = t['ob'], eye.pixel(t['near'])
        me, _, mats = eye.data(ob)
        if me is None or px > .0015 or ob.name in done or not 4 <= len(me.polygons) <= 400000 or t['share'] < .0005:
            continue
        done.add(ob.name)
        if any(m and m.use_nodes and any(n.type == 'BEVEL' for n in m.node_tree.nodes)
            for m in mats) or SHARP & set(_words(ob.name)[-2:]):
            continue
        ne, nl, np_ = len(me.edges), len(me.loops), len(me.polygons)
        ei, tot, no, ev, ar = np.empty(nl, np.int32), np.empty(np_, np.int32), np.empty(np_ * 3,
            np.float32), np.empty(ne * 2, np.int32), np.empty(np_, np.float32)
        me.polygons.foreach_get('area', ar)
        me.loops.foreach_get('edge_index', ei)
        me.polygons.foreach_get('loop_total', tot)
        me.polygons.foreach_get('normal', no)
        me.edges.foreach_get('vertices', ev)
        no, ev, poly = no.reshape(-1, 3), ev.reshape(-1, 2), np.repeat(np.arange(np_), tot)
        order = np.argsort(ei, kind='stable')
        e, q = ei[order], poly[order]
        first = np.searchsorted(e, np.arange(ne))
        two = np.bincount(ei, minlength=ne) == 2
        idx = np.nonzero(two)[0]
        a, b = q[first[idx]], q[first[idx] + 1]
        # a corner of 160 degrees, rounded in 2 steps, still has 53
        sharp = idx[(no[a] * no[b]).sum(1) < math.cos(math.radians(62))]
        A, B = t['v'][ev[sharp, 0]], t['v'][ev[sharp, 1]]
        L = np.linalg.norm(A - B, axis=1)
        ok = L > max(8 * px, .01)
        wide = np.minimum(ar[a],
            ar[b])[(no[a] * no[b]).sum(1) < math.cos(math.radians(62))] * abs(t['m'].determinant()) ** (
            2 / 3) / np.maximum(L, 1e-9)
        ok &= wide > .004  # beside a strip of less than 4 mm it is rounded already, or a thin sheet
        seen, near = 0.0, 1e9
        for p0, p1, l in sorted(zip(A[ok], B[ok], L[ok]), key=lambda x: -x[2])[:60]:
            for s in (.25, .5, .75):
                p = Vector(p0 + (p1 - p0) * s)
                d = p - eye.o
                dist = d.length
                h = eye.cast(eye.o, d.normalized(), dist * 1.01) if not eye.ortho else None
                if h and abs(h[5] - dist) < .004 + dist * .002 and _inside(eye, p):
                    seen += l / 3
                    near = min(near, dist)
        px = eye.pixel(near) if near < 1e8 else 1
        if seen > .02 and .002 / px >= 1.5:
            # scanned things carry their rounding in a picture
            baked = any(s and s.type == 'BSDF_PRINCIPLED'
                and any(n.type == 'NORMAL_MAP' for n in _upstream(s.inputs['Normal'])) for s in map(_surface, mats))
            rows.append(('C' if baked else 'A' if .002 / px > 4 else 'B', 'razor', '%s: %.1f m of edges without rounding, %.1f m from the camera; 2 mm of rounding would be %.0f pixels wide (Bevel modifier, 2 segments)'
                         % (ob.name, seen, near, .002 / px), t['share']))
    return rows


def corners(eye, things):
    """Round outlines made of straight pieces. How far each piece runs beside the curve that its own shading promises, in pixels of the 4K picture: length * angle between the normals at its ends / 8. Seen from about 0.4 pixels on, when several follow each other."""
    rows, done = [], set()
    if eye.ortho:
        return rows
    for t in sorted(things.values(), key=lambda t: -t['share'] / max(t['near'], .05))[:80]:
        ob = t['ob']
        me, _, mats = eye.data(ob)
        if me is None or ob.name in done or not 24 <= len(me.polygons) <= 400000 or t['share'] < .0005 or SHARP & set(
            _words(ob.name)[-2:]):
            continue
        done.add(ob.name)
        ne, nl, np_ = len(me.edges), len(me.loops), len(me.polygons)
        ei, tot, no, ev, ce, sm = np.empty(nl, np.int32), np.empty(np_, np.int32), np.empty(np_ * 3,
            np.float32), np.empty(ne * 2, np.int32), np.empty(np_ * 3, np.float32), np.empty(np_, bool)
        me.loops.foreach_get('edge_index', ei)
        me.polygons.foreach_get('loop_total', tot)
        me.polygons.foreach_get('normal', no)
        me.polygons.foreach_get('center', ce)
        me.polygons.foreach_get('use_smooth', sm)
        me.edges.foreach_get('vertices', ev)
        no, ce, ev = no.reshape(-1, 3), ce.reshape(-1, 3), ev.reshape(-1, 2)
        here = np.array(t['m'].inverted_safe() @ eye.o)
        front = ((here - ce) * no).sum(1) > 0  # does this face look towards the camera?
        order = np.argsort(ei, kind='stable')
        q, first = np.repeat(np.arange(np_), tot)[order], np.searchsorted(ei[order], np.arange(ne))
        idx = np.nonzero(np.bincount(ei, minlength=ne) == 2)[0]
        a, b = q[first[idx]], q[first[idx] + 1]
        # the outline, where it is meant to be round
        rim = idx[(front[a] != front[b]) & ((no[a] * no[b]).sum(1) > math.cos(math.radians(50))) & (sm[a] | sm[b])]
        if len(rim) < 6:
            continue
        u, v = ev[rim].T
        A, B = t['v'][u], t['v'][v]
        mid = (A + B) / 2
        dist = np.maximum(np.linalg.norm(mid - np.array(eye.o), axis=1), .02)
        px = eye.frame_w / PIC * dist / eye.frame_d
        # length of the straight piece as the picture shows it
        run = np.linalg.norm(np.cross(B - A, (mid - np.array(eye.o)) / dist[:, None]), axis=1) / px
        # where the surface would run if it were as round as its shading says
        off = np.abs(((t['n'][u] - t['n'][v]) * (B - A)).sum(1)) / 8 / px
        bad = np.nonzero((off > .4) & (run > 6))[0]
        if len(bad) < 4 or run[bad].sum() < 60:
            continue
        seen = []
        for i in bad[np.argsort(-off[bad])][:40]:
            p = Vector(mid[i] + (t['n'][u[i]] + t['n'][v[i]]) / 2 * px[i])
            if not _inside(eye, p):
                continue
            d = p - eye.o
            h = eye.cast(eye.o, d.normalized(), d.length)
            if not h or h[5] > d.length * .99 - .003 or h[2].name == ob.name:
                seen.append(i)
                if len(seen) >= 4:
                    break
        if len(seen) < 4:
            continue
        w, l = float(np.median(off[seen])), float(np.median(run[seen]))
        rows.append(('A' if w > 1.2 else 'B', 'corner',
                '%s: its round outline shows straight pieces, about %.0f pixels long, %.1f pixels beside the curve; %.1f times as many segments would hide them (each step of Subdivision Surface quarters it)' % (
                    ob.name, l, w, math.sqrt(w / .15)), t['share']))
    return rows


def _inside(eye, p):
    from bpy_extras.object_utils import world_to_camera_view
    c = world_to_camera_view(eye.sc, eye.sc.camera, p)
    return 0 < c.x < 1 and 0 < c.y < 1 and c.z > 0


def surfaces(eye, mats):
    rows = []
    for q in sorted(mats.values(), key=lambda q: -q['share']):
        m, n = q['mat'], _surface(q['mat'])
        who = '%s (on %s)' % (m.name, ', '.join(sorted(q['obs'])[:2]))
        if q['share'] < .002 or clear(m):
            continue
        if n is None or n.type == 'EMISSION':
            continue
        col, ro = 'Base Color' if n.type == 'BSDF_PRINCIPLED' else 'Color', _num(n, 'Roughness', .5)
        glow = n.type == 'BSDF_PRINCIPLED' and not n.inputs['Emission Strength'].is_linked and n.inputs[
            'Emission Strength'].default_value > .05 and max(n.inputs['Emission Color'].default_value[:3]) > .05
        vc, vr, vn = _varies(n, col), _varies(n, 'Roughness'), _varies(n, 'Normal')
        disp = any(o.type == 'OUTPUT_MATERIAL' and o.inputs['Displacement'].is_linked for o in m.node_tree.nodes)
        if not (vc or vr or vn or disp or glow) and q['share'] > .01:
            rows.append(('A' if q['share'] > .04 else 'B', 'plastic',
                    '%s: one colour, one gloss (%.2f), no relief on %.0f %% of the picture' % (who, ro,
                        100 * q['share']), q['share']))
        elif not vr and not glow and q['share'] > .04 and 'Roughness' in n.inputs:
            rows.append(('B', 'plastic',
                    '%s: the gloss is the same everywhere (%.2f) on %.0f %% of the picture; let it change by 0.1 to 0.2' % (
                        who, ro, 100 * q['share']), q['share']))
        if n.type != 'BSDF_PRINCIPLED':
            continue
        me = _num(n, 'Metallic')
        if .1 < me < .9 and not n.inputs['Metallic'].is_linked:
            rows.append(('B', 'colour',
                    '%s: %.0f %% metal. A thing is metal (1) or not (0); rust, paint and dirt are not' % (who,
                        100 * me), q['share']))
        if not n.inputs[col].is_linked and not glow:
            c = n.inputs[col].default_value[:3]
            lum = srgb(float(np.dot(c, rl.Y)))
            if me < .5 and lum < 28:
                rows.append(('B', 'colour',
                        '%s: %.0f of 255 is blacker than coal (50), rubber (53) and black paint (about 40)' % (who,
                            lum), q['share']))
            elif me < .5 and lum > 243:
                rows.append(('B', 'colour',
                        '%s: %.0f of 255 is whiter than fresh snow (240); white paint 225 to 235, paper 230' % (who,
                            lum), q['share']))
            elif me >= .5 and srgb(max(c)) < 150 and ro <= .5:
                rows.append(('B', 'colour',
                        '%s: a clean metal is never so dark (%.0f of 255; real ones 170 to 255)' % (who,
                            srgb(max(c))), q['share']))
        if ro < .02 and not n.inputs['Roughness'].is_linked and me < .5 and q['share'] > .01 and not re.search(
            'water|liquid|glass|puddle|eye|mirror|lens', m.name + ' '.join(q['obs']), re.I):
            rows.append(('B', 'plastic',
                    '%s: a perfect mirror (gloss 0); only clean glass, water and mirrors are' % who, q['share']))
    return rows


def photos(eye, mats, hits):
    """Renders the coordinates with which every surface photo is laid on the things: how many copies are in view, how enlarged."""
    jobs, undo = {}, []
    for name, q in mats.items():
        n = _surface(q['mat'])
        if q['share'] < .005 or not n or n.type != 'BSDF_PRINCIPLED' or n.id_data != q['mat'].node_tree or q[
            'mat'].library:
            continue
        ups = _upstream(n.inputs['Base Color'])
        ims = [x for x in ups if x.type == 'TEX_IMAGE' and x.image and x.image.size[0] > 8
            and x.id_data == q['mat'].node_tree]
        if not ims:
            continue
        others = [x for x in ups if x.type in ('TEX_NOISE', 'TEX_VORONOI', 'TEX_WAVE', 'TEX_MUSGRAVE',
                'TEX_WHITE_NOISE', 'ATTRIBUTE', 'VERTEX_COLOR')]
        jobs[name] = (max(ims, key=lambda x: x.image.size[0]), bool(others) or len({x.image.name for x in ims}) > 1)
    if not jobs:
        return []
    sc, rows = eye.sc, []
    try:
        for name, (im, _) in jobs.items():
            nt = im.id_data
            out = next(x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL' and x.is_active_output)
            old = [(l.from_socket, l.to_socket) for s in ('Surface', 'Displacement') for l in out.inputs[s].links]
            made = [nt.nodes.new('ShaderNodeVectorMath'), nt.nodes.new('ShaderNodeEmission')]
            made[0].inputs[1].default_value = (1000, 1000, 1000)  # a lamp cannot shine less than nothing
            if im.inputs['Vector'].is_linked:
                nt.links.new(im.inputs['Vector'].links[0].from_socket, made[0].inputs[0])
            else:
                made.append(nt.nodes.new('ShaderNodeTexCoord'))
                nt.links.new(made[2].outputs['UV'], made[0].inputs[0])
            for l in list(out.inputs['Displacement'].links):
                nt.links.remove(l)
            nt.links.new(made[0].outputs[0], made[1].inputs[0])
            nt.links.new(made[1].outputs[0], out.inputs['Surface'])
            undo.append((nt, old, made))
        k = rl._Keep()
        k.set(*[(sc.cycles, n, v) for n, v in (('pixel_filter_type', 'BOX'), ('filter_width', 1.0),
                    ('sample_clamp_direct', 0), ('sample_clamp_indirect', 0))])
        try:
            pic = rl.shoot(sc, sc.camera, eye.w, eye.h, 1, 0)
        finally:
            k.back()
    finally:
        for nt, old, made in undo:
            for n in made:
                nt.nodes.remove(n)
            for a, b in old:
                nt.links.new(a, b)
    where = {}
    for i, h in enumerate(hits):
        if h:
            m = eye.mat(h[2], h[4])
            if m and m.name_full in jobs:
                where.setdefault((m.name_full, key(h[2], h[3])), []).append(i)
    worst = {}
    for (name, k), ids in where.items():
        if len(ids) < 40:
            continue
        im, broken = jobs[name]
        c = pic.reshape(-1, 3)[ids] - 1000
        c = c[(abs(c) < 900).all(1)]
        if len(c) < 40:
            continue
        cells = np.unique(np.floor(c + 1e-4), axis=0, return_counts=True)[1]
        copies = int((cells > max(2, .1 * cells.max())).sum())
        # how much the photo is enlarged: coordinate step between neighbouring rays, compared with the pixels of the
        # photo
        pos = {i: v for i, v in zip(ids, pic.reshape(-1, 3)[ids])}
        nrm = {i: hits[i][1] for i in ids}
        st = [np.linalg.norm(pos[i + 1] - pos[i]) for i in ids if i + 1 in pos and (i + 1) % eye.w
            and nrm[i].dot(nrm[i + 1]) > .999]
        big = 0
        if len(st) > 20:
            texel = float(np.median(st)) * max(im.image.size) / (PIC / eye.w)
            big = 1 / texel if texel > 1e-9 else 0
        w = worst.setdefault(name, dict(copies=0, big=0, ob=k[0], share=0))
        w['share'] += len(ids) / len(hits)
        if copies > w['copies']:
            w['copies'], w['ob'] = copies, k[0]
        if big > w['big'] and len(ids) / len(hits) > .004:
            w['big'], w['bob'] = big, k[0]
    for name, w in worst.items():
        im, broken = jobs[name]
        if w['copies'] >= 6 and not broken:
            rows.append(('A' if w['copies'] >= 12 else 'B', 'photo',
                    '%s: the same photo about %d times in view on %s, and nothing breaks the pattern (second photo, slow noise, stains with a cause)' % (
                        name, w['copies'], w['ob']), w['share']))
        if w['big'] > 2:
            rows.append(('A' if w['big'] > 4 else 'B', 'photo',
                    '%s: photo enlarged %.1f times on %s, blurred in 4K. Take it larger (%d pixels now) or cover less with one copy' % (
                        name, w['big'], w['bob'], max(im.image.size)), w['share']))
    return rows


def double(eye, hits, things):
    """Two surfaces in one place. Every thing whose box holds the point is asked by itself: one ray through the whole scene meets only one of two that lie together."""
    pairs, by, B, inv = {}, {t['ob'].name: t for t in things.values()}, eye.all(), {}
    if len(B) > 20000:  # a wood: only what the camera sees
        B = [(t['lo'], t['hi'], t['ob'], t['m']) for t in things.values() if len(t['v'])]
    lo, hi = np.array([b[0] for b in B]) - 1e-4, np.array([b[1] for b in B]) + 1e-4
    P = np.array([h[0] if h else (1e9,) * 3 for h in hits])
    cand = [[] for _ in hits]
    for j in range(len(B)):  # box by box: quick also with many things
        for i in np.nonzero(((P >= lo[j]) & (P <= hi[j])).all(1))[0]:
            cand[i].append(j)
    for (o, d), h, js in zip(eye.rays, hits, cand):
        if not h:
            continue
        p, n, ob, m, f, dist = h
        first = key(ob, m)
        for j in js:
            _, _, o2, M = B[j]
            if key(o2, M) == first:
                continue
            if j not in inv:
                inv[j] = (M.inverted_safe(), o2.evaluated_get(eye.dg))
            I, e = inv[j]
            q, q2 = I @ (p - Vector(d) * .0002), I @ (p + Vector(d) * .0004)
            if e.type != 'MESH' or (q2 - q).length < 1e-12:
                continue
            ok, at, nor, face = e.ray_cast(q, (q2 - q).normalized(), distance=(q2 - q).length)
            if ok and abs((I.to_3x3().transposed() @ nor).normalized().dot(n)) > .9995 and abs(
                (M @ at - p).dot(n)) < 4e-5 + 2e-7 * p.length and not clear(eye.mat(o2, face)):
                a = tuple(sorted((ob.name, o2.name)))
                pairs[a] = pairs.get(a, 0) + 1 / len(hits)
    rows = []
    for (a, b), s in sorted(pairs.items(), key=lambda x: -x[1]):
        if s <= .0004:
            continue
        text = '%s and %s lie in exactly the same place on %.1f %% of the picture (black patches): move one of them by 2 mm, away from the camera' % (
            a, b, 100 * s)
        if a in by and b in by and a != b:
            x, y = sorted((by[a], by[b]), key=lambda t: t['size'].prod())
            if x['size'][2] > .003 and abs(x['hi'][2] - y['hi'][2]) < 2e-4 and x['lo'][2] > y['lo'][2] - 1e-3:
                text = '%s is sunk into %s by its full %.0f mm: raise it by %.1f mm' % (x['ob'].name, y['ob'].name,
                    1000 * x['size'][2], 1000 * x['size'][2] - .5)
        rows.append(('A', 'double', text, s))
    return rows


def _spread(eye, t, n, seed=2):
    """n points spread evenly over the surface of a thing with the directions of its faces, in the scene."""
    me = eye.data(t['ob'])[0]
    me.calc_loop_triangles()
    k = len(me.loop_triangles)
    if not k:
        return []
    c = np.empty(k * 3, np.int32)
    me.loop_triangles.foreach_get('vertices', c)
    T = t['v'][c.reshape(-1, 3)]
    N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    a = np.linalg.norm(N, axis=1)
    if a.sum() <= 0:
        return []
    g = np.random.default_rng(seed)
    i, u, v = g.choice(k, n, p=a / a.sum()), g.random((n, 1)), g.random((n, 1))
    u, v = np.where(u + v > 1, 1 - u, u), np.where(u + v > 1, 1 - v, v)
    return list(zip(T[i, 0] + u * (T[i, 1] - T[i, 0]) + v * (T[i, 2] - T[i, 0]), N[i] / a[i, None]))


def dips(eye, things):
    """A sheet (paper, cloth, rug, label) that dips by a hair into what it lies or hangs on: a patch of it is missing, and
    the patch wanders when the sheet moves. First seen on a child's drawing on a fridge: waves of 1.6 mm, 0.9 mm in
    front of the door."""
    rows = []
    for k, t in things.items():
        if t['share'] < .0002 or not .02 < t['size'].max() < 3 or len(t['v']) < 4 or eye.data(t['ob'])[0] is None:
            continue
        s = np.linalg.svd((t['v'] - t['v'].mean(0))[::max(1, len(t['v']) // 2000)], compute_uv=False)
        if s[2] > .12 * s[1]:  # not a sheet
            continue
        me, other = (lambda ob, m: key(ob, m) == k), (lambda ob, m: key(ob, m) != k)
        side, n, under, over, names = eye.near(t['lo'] - .01, t['hi'] + .01), 0, {}, {}, {}
        for p, m in _spread(eye, t, 260):
            p, m = Vector(p), Vector(m)
            if not _inside(eye, p):
                continue
            d = eye.rays[0][1] if eye.ortho else (p - eye.o).normalized()
            o = p - d * 50 if eye.ortho else eye.o
            far = (p - o).length
            own = eye.cast(o, d, far + .001, other, False, side)
            if own and own[5] < far - 3e-4:  # the side that looks away
                continue
            n += 1
            h = eye.cast(o, d, far - 2e-6, me, False, side)
            if h:
                # it runs along the surface; the sides of a plate let into the wall do not
                if (far - h[5]) * abs(d.dot(h[1])) < .003 and abs(m.dot(h[1])) > .8:
                    q = key(h[2], h[3])
                    under[q], names[q] = under.get(q, 0) + 1, h[2].name
                continue
            h = eye.cast(p + d * 2e-6, d, .012, me, False, side)
            if h and h[5] * abs(d.dot(h[1])) < .006:
                over[key(h[2], h[3])] = over.get(key(h[2], h[3]), 0) + 1
        few = max(3, .015 * n)
        for q, c in under.items():
            # partly behind the same surface, partly in front of it: it goes through
            if c >= few and over.get(q, 0) >= few:
                rows.append(('A', 'double',
                        "%s dips into %s: %.0f %% of it is hidden a hair's breadth below the surface, a patch that wanders when it moves. Lift it by 1 mm or bend it less" % (
                            t['ob'].name, names[q], 100 * c / n), t['share']))
    return rows


def _free(eye, t):
    """Stands by itself: nothing at its sides or on top of it (not a table leg, a slat, a brick)."""
    c, half, own = (t['lo'] + t['hi']) / 2, (t['hi'] - t['lo']) / 2, t['ob'].name_full
    for ax, sg in ((0, 1), (0, -1), (1, 1), (1, -1), (2, 1)):
        d = Vector((0, 0, 0))
        d[ax] = sg
        mine = lambda ob, m: ob.name_full == own
        if eye.cast(Vector(c) + d * max(half[ax] - .001, 0), d, .006, mine, through=False):
            return False
        h = eye.cast(Vector(c) + d * (half[ax] + .003), d, 5, mine, through=False)
        if h and h[1].dot(d) > .3:  # 3 mm further one is inside another thing: a leg that ends exactly at the table
            return False
    return True


def twins(eye, things):
    kinds, shapes, rows = {}, {}, []
    for t in things.values():
        if t['ob'].data is not None and t['share'] > .0004 and .02 < t['size'].max() < 4:
            d = t['ob'].data
            kinds.setdefault((d.name, tuple(m.name if m else '' for m in d.materials)) if hasattr(d,
                    'materials') else d.name, []).append(t)
            # the same thing built again and again, each with a mesh of its own
            if t['ob'].type == 'MESH' and len(d.polygons):
                e = np.ptp(np.array(t['ob'].bound_box), axis=0) * np.abs(np.array(t['m'].to_scale()))
                same = shapes.setdefault((len(d.vertices), len(d.polygons)), [])
                g = next((g for g in same if np.allclose(g[0], e, rtol=.02)), None)
                g[1].append(t) if g else same.append((e, [t]))
    own = [(ts, False) for ts in kinds.values()] + [(ts,
            True) for same in shapes.values() for _, ts in same
        if len({t['ob'].data.name for t in ts}) > .5 * len(ts)]
    for ts, built in own:
        if len(ts) < (4 if built else 3):
            continue
        P = np.array([t['m'].translation if not built else (t['lo'] + t['hi']) / 2 for t in ts])
        Q = [t['m'].to_quaternion() for t in ts]
        S = np.array([t['m'].to_scale() for t in ts])
        alike = 0 if built else sum(1 for i in range(len(ts)) if any(j != i and min(Q[i].rotation_difference(Q[j]).angle, 2 * math.pi - Q[i].rotation_difference(Q[j]).angle) < math.radians(.6)
                                                                     and np.allclose(S[i], S[j], rtol=.006) for j in range(len(ts))))
        c = P - P.mean(0)
        ax = np.linalg.svd(c, full_matrices=False)[2][0]
        s = np.sort(c @ ax)
        gap = np.diff(s)
        off = np.linalg.norm(c - np.outer(c @ ax, ax), axis=1).max()
        row = len(ts) >= 4 and gap.min() > 1e-4 and gap.std() < .03 * gap.mean() and off < .03 * gap.mean()
        if (alike > .7 * len(ts) or row) and sum(_free(eye, t) for t in ts[:12]) > .5 * len(ts[:12]):
            rows.append(('B', 'twins', '%d x %s%s%s: if people put them there, turn each by 5 to 25 degrees, move it by a tenth of its size, change one in eight'
                         % (len(ts), ts[0]['ob'].name, ' stand exactly alike' if alike > .7 * len(ts) else '', ' in a line with equal gaps' if row else ''), sum(t['share'] for t in ts)))
    return rows


def _bends(mat):
    """Glass, water: light is bent when it goes in and must come out again."""
    n = _surface(mat) if mat else None
    return bool(n
        and (n.type in ('BSDF_GLASS', 'BSDF_REFRACTION') or n.type == 'BSDF_PRINCIPLED' and _num(n,
                'Transmission Weight') > .5))


def _pieces(T, n):
    """Which points hang together: every point gets the smallest number of its piece."""
    L = np.arange(n)
    while True:
        a = L[T]
        m = np.repeat(a.min(1), 3)
        K = L.copy()
        np.minimum.at(K, a.ravel(), m)
        np.minimum.at(K, T.ravel(), m)
        K = K[K]
        K = K[K]
        if (K == L).all():
            return L
        L = K


def shell_facts(me, faces=None):
    """Pieces of a mesh: dicts with open (edges of holes), turned (edges at which two neighbours look opposite ways), volume (below 0: it looks inward; measured from its own middle), lo, hi."""
    me.calc_loop_triangles()
    k = len(me.loop_triangles)
    T, P, co = np.empty(k * 3, np.int32), np.empty(k, np.int32), np.empty(len(me.vertices) * 3, np.float32)
    me.loop_triangles.foreach_get('vertices', T)
    me.loop_triangles.foreach_get('polygon_index', P)
    me.vertices.foreach_get('co', co)
    T, co = T.reshape(-1, 3), co.reshape(-1, 3).astype(float)
    T = T if faces is None else T[faces[P]]
    if not len(T):
        return []
    big = np.ptp(co[T.ravel()], 0).max() or 1
    # points in one place are one point (files often store them twice)
    _, same = np.unique(np.round(co / (big * 1e-6)).astype(np.int64), axis=0, return_inverse=True)
    first = np.full(same.max() + 1, -1)
    first[same.ravel()[::-1]] = np.arange(len(co))[::-1]
    T, co = same.ravel()[T], co[first]
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
    L = _pieces(T, len(co))
    ids, part = np.unique(L[T[:, 0]], return_inverse=True)
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    whose = np.tile(part, 3)
    u, back, count = np.unique(np.sort(E, 1), axis=0, return_inverse=True, return_counts=True)
    one = np.zeros(len(u), int)
    np.add.at(one, back.ravel(), np.where(E[:, 0] < E[:, 1], 1, -1))
    edge_of = np.empty(len(u), int)
    edge_of[back.ravel()] = whose
    out = []
    for i in range(len(ids)):
        Q = T[part == i]
        q = co[Q]
        c = q.reshape(-1, 3).mean(0)
        e = edge_of == i
        out.append(dict(faces=len(Q), open=int((count[e] == 1).sum()),
                turned=int(((count[e] == 2) & (one[e] != 0)).sum()),
                volume=float(np.einsum('ij,ij->i', q[:, 0] - c, np.cross(q[:, 1] - c, q[:, 2] - c)).sum() / 6),
                lo=q.min((0, 1)), hi=q.max((0, 1))))
    return out


def shells(eye, things):
    """Glass and liquids need a closed skin that looks outward; the wall of a hollow inside looks into the hollow."""
    from bpy_extras.object_utils import world_to_camera_view as view
    rows, done = [], set()
    for lo, hi, ob, M in eye.all():
        if ob.type != 'MESH' or ob.name_full in done:
            continue
        me, mi, mats = eye.data(ob)
        g = [_bends(m) for m in mats]
        if me is None or not any(g) or not 0 < len(me.polygons) < 300000:
            continue
        c = [view(eye.sc, eye.cam, M @ Vector(b)) for b in ob.bound_box]
        if all(v.z <= 0 for v in c) or max(v.x for v in c) < 0 or min(v.x for v in c) > 1 or max(v.y
            for v in c) < 0 or min(v.y for v in c) > 1:
            continue
        done.add(ob.name_full)
        near = max(min(v.z for v in c), .05)
        share = min(1.0,
            float(np.prod(np.sort(np.array(hi) - np.array(lo))[1:]) / (eye.frame_w * near / eye.frame_d) ** 2))
        S = shell_facts(me, np.array(g)[np.minimum(mi, len(g) - 1)] if mi is not None else None)
        size = max((np.ptp([s['lo'], s['hi']], 0).max() for s in S), default=1)
        S = [s for s in S if np.ptp([s['lo'], s['hi']], 0).max() > .03 * size]  # splinters do not count
        for s in S:
            flat = abs(s['volume']) < 1e-4 * np.ptp([s['lo'], s['hi']], 0).max() ** 3
            around = [q for q in S if q is not s and (q['lo'] <= s['lo'] + 1e-6).all()
                and (q['hi'] >= s['hi'] - 1e-6).all() and not q['open'] and q['volume'] > 0]
            if s['turned']:
                rows.append(('A', 'shell',
                        '%s (glass or liquid): %d neighbouring faces look opposite ways (Mesh, Normals, Recalculate Outside)' % (
                            ob.name, s['turned']), share))
            elif s['open'] and flat:
                rows.append(('B', 'shell',
                        '%s is a single sheet of glass without a back: everything behind it is shifted. Give it 3 mm (Solidify), or a clear material that does not bend light' % ob.name,
                        share))
            elif s['open']:
                rows.append(('A', 'shell',
                        '%s (glass or liquid) has a hole in its skin (%d open edges): light goes in and never comes out. Close it, or give the wall a thickness (Solidify)' % (
                            ob.name, s['open']), share))
            elif s['volume'] < 0 and not around:
                rows.append(('A', 'shell',
                        '%s (glass or liquid) looks inward: light is bent the wrong way (Mesh, Normals, Recalculate Outside)' % ob.name,
                        share))
            elif s['volume'] > 0 and around:
                rows.append(('B', 'shell',
                        '%s: a closed skin inside its skin looks outward too: glass filled with glass. If it is a hollow, turn that inner skin round' % ob.name,
                        share))
    return rows


def _words(name):
    return [w for w in re.findall('[a-z]+',
            re.sub(r'([a-z])([A-Z])', r'\1 \2', name).lower().replace('_', ' ')) if len(w) > 2 and w not in ('mesh',
            'low', 'high', 'lod', 'obj', 'geo', 'body')]


def sizes(eye, things):
    rows, done = [], set()
    for t in things.values():
        name = t['ob'].name
        words = _words(name)
        if not words or words[-1] not in REAL or name in done or SMALL & set(words[:-1]) or words[
            -1] == 'door' and DOOR_OF & set(words[:-1]) or words[-1] == 'plate' and PLATE_OF & set(words[:-1]):
            continue
        done.add(name)
        dim, lo, hi, text = REAL[words[-1]]
        e = sorted(np.array(t['ob'].bound_box).ptp(0) * np.abs(np.array(t['m'].to_scale()))) if hasattr(np.ndarray,
            'ptp') else sorted(np.ptp(np.array(t['ob'].bound_box), axis=0) * np.abs(np.array(t['m'].to_scale())))
        v = t['size'][2] if dim == 'high' else e[-1]
        if dim == 'top':  # its upper side above the floor, legs may be other objects
            c = (t['lo'] + t['hi']) / 2
            h = eye.cast(Vector((c[0], c[1], t['lo'][2] + 1e-3)), Vector((0, 0, -1)), 30, lambda ob,
                m: ob.name == name or max(ob.dimensions) < 2.5, through=False)
            v = t['hi'][2] - h[0].z if h else t['size'][2]
        if dim == 'high' and not lo <= v <= hi and lo <= e[-1] <= hi:
            continue  # it lies on its side
        if not lo <= v <= hi:
            rows.append(('A' if v < lo * .7 or v > hi * 1.4 else 'B', 'size',
                    '%s is %.3g m %s; real: %s. Beside it put a grown-up of 1.75 m (clay.py)' % (name, v,
                        'long' if dim == 'long' else 'high', text), t['share']))
    return rows


def camera_way(scene, limit=20):
    """Speed, height and jerks of the camera over the shot."""
    a, b = scene.frame_start, scene.frame_end
    if b - a < 6:
        return []
    fps, pos, t0 = scene.render.fps / scene.render.fps_base, {}, time.time()
    marks = np.unique(np.linspace(a, b - 3, 24).astype(int))
    for m in marks:
        for f in range(m, m + 4):
            if f not in pos:
                scene.frame_set(int(f))
                M = scene.camera.matrix_world
                pos[f] = (np.array(M.translation), M.to_quaternion())
        if time.time() - t0 > limit:
            break
    v = {f: np.linalg.norm(pos[f + 1][0] - pos[f][0]) * fps for f in pos if f + 1 in pos}
    acc = {f: np.linalg.norm(pos[f + 2][0] - 2 * pos[f + 1][0] + pos[f][0]) * fps * fps for f in pos if f + 2 in pos
        and f + 1 in pos}
    turn = {f: math.degrees(pos[f][1].rotation_difference(pos[f + 1][1]).angle) * fps for f in v}
    rows, top = [], max(v, key=v.get)
    dg = bpy.context.evaluated_depsgraph_get()
    hit = scene.ray_cast(dg, Vector(pos[top][0]), Vector((0, 0, -1)))
    h = pos[top][0][2] - hit[1].z if hit[0] else None
    if v[top] > 2.2 and h is not None and .9 < h < 2.1:
        rows.append(('B', 'camera',
                'moves with %.1f m/s at picture %d in the hand of somebody (%.1f m above the ground): people walk 1.2 to 1.5 m/s. In a vehicle this is fine' % (
                    v[top], top, h), .5))
    j = max(acc, key=acc.get)
    if acc[j] > 12 and v[top] < 6:
        rows.append(('B', 'camera',
                'jerks at picture %d (%.0f m/s2; a hand stays below 5): ease in and out' % (j, acc[j]), .5))
    w = max(turn, key=turn.get)
    if turn[w] > 90:
        rows.append(('B', 'camera',
                'turns with %.0f degrees a second at picture %d: people turn at most 90, and the picture smears' % (
                    turn[w], w), .5))
    if max(v.values()) < 1e-5 and max(turn.values()) < 1e-4:
        rows.append(('C', 'camera',
                'stands perfectly still. Real footage from a tripod moves by a few pixels (tremble.py of the NVlabs kit)',
                .1))
    return rows


def _ceiling(eye, at):
    """(hit, low corner, high corner) of a large flat thing above this place: we are in a room."""
    up = eye.cast(at, Vector((0, 0, 1)), 6)
    if up:
        c = np.array([up[3] @ Vector(b) for b in up[2].bound_box])
        if np.ptp(c[:, 2]) < .5 and min(np.ptp(c, axis=0)[:2]) > 2:
            return up, c.min(0), c.max(0)
    return None


def nothing_around(scene, eye, at):
    """Most fakes of rooms: three walls and a grey world. Lit from nowhere, and every mug mirrors nothing."""
    w, flat = scene.world, True
    if w and w.use_nodes:
        flat = not any(n.type.startswith('TEX_') for n in w.node_tree.nodes)
    n = 600
    around = [(math.sqrt(1 - z * z), z,
            i * math.pi * (3 - math.sqrt(5))) for i in range(n) for z in [1 - (2 * i + 1) / n]]
    share = 100 * sum(not eye.cast(at, Vector((r * math.cos(a), r * math.sin(a), z))) for r, z, a in around) / n
    if flat and share > 8:
        return [('A' if share > 25 else 'B', 'light', 'the world is one flat colour, and %d %% of all directions see it: light from nowhere, reflections of nothing. Outdoors a real sky (rl.daylight); '
                 'a room gets its missing walls and ceiling and a window' % share, .5)]
    roof, down = _ceiling(eye, at), eye.cast(at, Vector((0, 0, -1)), 6)
    if not (roof and down):
        return []
    up, lo, hi = roof
    for ax, x in ((0, lo[0]), (0, hi[0]), (1, lo[1]), (1, hi[1])):  # is there a wall below each of its four sides?
        free = 0
        for i in range(8):
            for j in range(5):
                p = Vector((0, 0, down[0].z + (up[0].z - down[0].z) * (j + .5) / 5))
                p[ax], p[1 - ax] = x, lo[1 - ax] + (hi - lo)[1 - ax] * (i + .5) / 8
                free += not eye.cast(at, (p - at).normalized(), 200)
        if free > 24:
            return [('A' if flat else 'B', 'light', 'a wall is missing on the %s side of the room (%d of 40 looks leave it)%s: light from nowhere, and mirrors show it. A porch, a garage or a front of glass may be open'
                     % (('left (x = %.1f)', 'right (x = %.1f)', 'near (y = %.1f)', 'far (y = %.1f)')[(ax * 2) + (x == hi[ax])] % x, free, ', behind it a world of one flat colour' if flat else ''), .5)]
    return []


def _brightest(scene, eye):
    """A place in front of the surface that gets most light in this picture (not a lamp, not the sky): there the main light arrives."""
    a = rl.shoot(scene, scene.camera, 96, 54, 64) @ rl.Y
    a = a.reshape(9, 6, 16, 6).mean((1, 3))
    lamps = [o.matrix_world.translation for o in scene.objects if o.type == 'LIGHT' and o.data.type != 'SUN'
        and not o.hide_render and not getattr(o.data.cycles, 'is_portal', False)]
    for i in np.argsort(-a.ravel())[:40]:
        v, u = divmod(int(i), 16)
        o, d = eye.rays[int((v + .5) / 9 * eye.h) * eye.w + int((u + .5) / 16 * eye.w)]
        h = eye.cast(o, d)
        if not h or any((h[0] - l).length < 1.2 for l in lamps):  # beside a lamp it is always bright
            continue
        m = _surface(eye.mat(h[2], h[4])) if eye.mat(h[2], h[4]) else None
        if m is not None and (m.type == 'EMISSION' or m.type == 'BSDF_PRINCIPLED'
            and (m.inputs['Emission Strength'].is_linked or m.inputs['Emission Strength'].default_value > .05
                and max(m.inputs['Emission Color'].default_value[:3]) > .05)):
            continue
        n = h[1] if h[1].dot(d) < 0 else -h[1]
        return [tuple(h[0] + n * .07)]
    return []


def light(scene, at, eye):
    rows = [('A' if 'stops too' not in s or float(re.search(r'([\d.]+) stops too', s).group(1)) > 2.5 else 'B',
            'light', s.lstrip('! '), .5) for s in rl.audit(scene) if s.startswith('!')]
    if at is None:
        best = None
        for i, (o, d) in enumerate(eye.rays):
            x, y = (i % eye.w + .5) / eye.w - .5, (i // eye.w + .5) / eye.h - .5
            if abs(x) < .17 and abs(y) < .2:
                h = eye.cast(o, d)
                if h and (best is None or h[5] < best[5]):
                    best = h
        if best:
            at = tuple(best[0] + (eye.o - best[0]).normalized() * .12 + Vector((0, 0, .08)))
        beside = _brightest(scene, eye)  # in a patch of sun one place tells half the truth
        if at is None and beside:
            at, beside = beside[0], []
    else:
        beside = []
    vt = scene.view_settings.view_transform
    if vt not in ('AgX', 'Khronos PBR Neutral'):
        rows.append(('B', 'light',
                "view transform '%s': bright places burn out like in a game. AgX with 'AgX - Medium High Contrast' (rl.camera sets it)" % vt,
                .4))
    if at is not None:
        rows += nothing_around(scene, eye, Vector(at))
        places = [(b['stops'], n, b) for n, p in zip(('in the middle', 'at the brightest place'),
                [at] + beside) for b in [rl.ball(scene, p)]]
        # a patch of sun is ten times brighter than the room, not twice
        places = places[:1] + [p for p in places[1:] if p[2]['lux'] > 3 * places[0][2]['lux']]
        st, _, b = max(places, key=lambda x: x[0])  # the main light counts where it arrives
        room = _ceiling(eye, Vector(at)) is not None
        lv = 'A' if st < .7 or st > 7 else 'B' if st < 1.1 or st > 5 or room and st < 2 else 'C'
        more = '; ' + ', '.join('%.1f %s' % (s, n) for s, n, _ in places) if len(places) > 1 else ''
        if room and st < 2:
            more += '. Flat for a room: by day a window gives 3 to 6, several lamps in the evening 1 to 2. Where does the light come from?'
        rows.append((lv, 'light', b['say'] + more, .5))
    return rows


def look(scene, frames=None, at=None, skip=()):
    Eye.skip = tuple(skip.split('|')) if isinstance(skip, str) else tuple(skip)
    frames = frames or sorted({scene.frame_start, (scene.frame_start + scene.frame_end) // 2})
    was, rows, best = scene.frame_current, [], {}
    for f in frames:
        eye = Eye(scene, f)
        things, mats, hits = scan(eye)
        for fn, args in ((floats, (eye, things)), (dips, (eye, things)), (shells, (eye, things)),
            (razor, (eye, things)), (corners, (eye, things)), (surfaces, (eye, mats)), (photos, (eye, mats, hits)),
            (double, (eye, hits, things)), (twins, (eye, things)), (sizes, (eye, things))):
            try:
                got = fn(*args)
            except Exception as e:  # one broken check must not hide the others
                got = [('B', fn.__name__,
                        'this check could not be done at picture %d: %s: %s' % (f, type(e).__name__, e), 1)]
            for lv, kind, text, share in got:
                k = (kind, re.sub(r'[\d.,]+', '#', text))
                if k not in best or share > best[k][3]:
                    best[k] = (lv, kind, text + (' [picture %d]' % f if len(frames) > 1 else ''), share)
    rows = list(best.values())
    sunk = {m.group(1) for r in rows for m in [re.match(r'(.+) is sunk into .+ by its full', r[2])] if m}
    rows = [r for r in rows if not any(r[2].startswith(n + ' is stuck') for n in sunk)]  # one fault, one line
    scene.frame_set(frames[0])
    for fn, args in ((light, (scene, at, Eye(scene, frames[0]))), (camera_way, (scene,))):
        try:
            rows += fn(*args)
        except Exception as e:
            rows.append(('B', fn.__name__, 'this check could not be done: %s: %s' % (type(e).__name__, e), 1))
    scene.frame_set(was)
    return sorted(rows, key=lambda r: (r[0], -r[3]))


if __name__ == '__main__' and '--' in sys.argv:
    a = sys.argv[sys.argv.index('--') + 1:]
    opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
    t0, sc = time.time(), bpy.context.scene
    if not sc.camera:
        sys.exit('TELLS the scene has no camera')
    rows = look(sc, [int(f) for f in opt('--frames').split(',')] if opt('--frames') else None,
        tuple(float(v) for v in opt('--at').split(',')) if opt('--at') else None, opt('--not', ''))
    for lv, kind, text, _ in rows:
        if lv != 'C' or '--all' in a:
            print('TELLS %s %-8s %s' % (lv, kind, text))
    n = {l: sum(r[0] == l for r in rows) for l in 'ABC'}
    print('TELLS %d A, %d B, %d C%s in %.0f s' % (n['A'], n['B'], n['C'], '' if '--all' in a else ' (--all shows C)',
            time.time() - t0))
    if opt('--json'):
        json.dump([dict(level=l, kind=k, text=t, share=s) for l, k, t, s in rows],
            open(opt('--json'), 'w', encoding='utf8'), indent=1, ensure_ascii=False)
