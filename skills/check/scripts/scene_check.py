"""Checks in seconds what the renderer will really get from a Blender scene, without rendering and without the card.

It looks at what a render engine is handed (subdivision, hair, every copy), not at what the viewport shows. Run it
before every long render.

    python kit.py run scene_check SCENE.blend -- [--frames 1,120,240] [--eye 12] [--top 10] [--far 500] [--million 40]
    python kit.py run scene_check -P build.py -- --frames 1,120,240           a scene that is built by a script

    --eye 12       warns when a surface is nearer than so many cm to the camera (0 = do not look; fur is not seen)
    --far 500      warns of things that reach further out than so many metres
    --million 40   warns above so many million triangles and hair points

FAIL = the picture will be wrong: missing pictures (pink), broken drivers, places that are not a number, no camera,
pictures that come out differently depending on which were rendered before them. WARN = look at it: colour pictures used
as gloss or relief, live simulations, two suns, things far away or right in front of the lens, too heavy. It also names
the heaviest things. The exit code is 1 if anything is FAIL, so a night script can stop.

In a Blender that is already open, without quitting it:

    PATH = KIT + "/skills/check/scripts/scene_check.py"
    R = dict(ARGS=["--frames", "336,392"], say=print, __file__=PATH)
    exec(open(PATH, encoding="utf-8").read(), R); print(R["VERDICT"])

Measured: scenes with 4.6 and 8.2 million hair points 3 and 6 s.
"""

# The idea and the part about pictures are adapted from core/check.py of headless-cinema,
# https://github.com/Zgh332358/headless-cinema (MIT, Copyright (c) 2026 POV Film Agent Workflow Contributors).
# The test "same number, same picture" and the distance to the camera are new.

# kit: runs=blender card=no test=test_scene_check from=headless-cinema

import collections
import math
import os
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

av = globals().get('ARGS')
INSIDE = av is not None
av = list(av) if INSIDE else (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
opt = lambda n, d: type(d)(av[av.index('--' + n) + 1]) if '--' + n in av else d
sc = bpy.context.scene
FR = [int(x) for x in opt('frames',
        '%d,%d,%d' % (sc.frame_start, (sc.frame_start + sc.frame_end) // 2, sc.frame_end)).split(',')]
FR = list(dict.fromkeys(FR))
EYE = opt('eye', 12.0)
FAR = opt('far', 500.0)
BUDGET = opt('million', 40.0)
TOP = opt('top', 10)
F, W, I = [], [], []
GOT = {}
some = lambda L, n=6: ', '.join(list(L)[:n]) + (' ... (%d in all)' % len(L) if len(L) > n else '')


class SceneProbe(bpy.types.RenderEngine):
    """Renders nothing; looks at exactly the data that a render engine is handed."""
    bl_idname = 'SCENE_PROBE'
    bl_label = 'Scene probe'

    def render(self, dg):
        geo, n, tot = {}, collections.Counter(), dict(nan=set(), far={}, sums={})
        lights = []
        for it in dg.object_instances:
            o = it.object
            if o.type == 'LIGHT':
                lights.append((o.name, o.data.type, o.data.energy))
                continue
            if o.type not in ('MESH', 'CURVES', 'CURVE', 'SURFACE', 'FONT', 'META', 'POINTCLOUD',
                'VOLUME') or not it.show_self:
                continue
            d = o.data
            k = (d.as_pointer(), o.type)
            if k not in geo:
                kind, a = 'faces', None
                if o.type == 'MESH':
                    c = max(0, len(d.loops) - 2 * len(d.polygons))
                    a = np.empty(3 * len(d.vertices), np.float32)
                    d.vertices.foreach_get('co', a)
                elif o.type == 'CURVES':
                    c, kind = len(d.points), 'hair'
                    a = np.empty(3 * c, np.float32)
                    d.attributes['position'].data.foreach_get('vector', a)
                elif o.type in ('POINTCLOUD', 'VOLUME'):
                    c, kind = len(getattr(d, 'points', ())) or 1, 'other'
                else:
                    try:
                        m = o.to_mesh()
                        c = max(0, len(m.loops) - 2 * len(m.polygons))
                        o.to_mesh_clear()
                    except RuntimeError:
                        c = 0
                geo[k] = (c, kind, o.name, [Vector(q) for q in o.bound_box])
                tot['sums'][o.name] = [float(np.abs(a).sum(dtype=np.float64)) if a is not None and len(a) else 0.0,
                    0.0]
            c, kind, name, box = geo[k]
            if not c:
                continue
            n[k] += 1
            M = it.matrix_world
            tot['sums'].setdefault(name, [0.0, 0.0])[1] += sum(abs(x) for row in M for x in row if math.isfinite(x))
            if n[k] > 50 and n[k] % 11:
                continue
            P = [M @ q for q in box]
            P = [tuple(q) for q in P]
            if not all(math.isfinite(x) for q in P for x in q):
                tot['nan'].add(o.name)
                continue
            m = max(abs(x) for q in P for x in q)
            if m > FAR:
                tot['far'][o.name] = m
        GOT[dg.scene_eval.frame_current] = dict(geo=geo, n=n, lights=lights, **tot)
        q = self.begin_result(0, 0, self.resolution_x, self.resolution_y)
        self.end_result(q)


def look(f):
    t = time.time()
    GOT.pop(f, None)
    sc.frame_set(f)
    bpy.ops.render.render()
    return time.time() - t


def trees(x):
    out, todo = [], [getattr(x, 'node_tree', None)]
    while todo:
        t = todo.pop()
        if t and t not in out:
            out.append(t)
            todo += [n.node_tree for n in t.nodes if getattr(n, 'node_tree', None)]
    return out


# ---- pictures, materials, movement: what can be read without evaluating anything
gone, mb, big, wrong, empty = [], 0.0, [], set(), set()
for im in bpy.data.images:
    if im.source in ('VIEWER', 'GENERATED') or not im.users:
        continue
    p = bpy.path.abspath(im.filepath, library=im.library).replace('<UDIM>', '1001')
    if not im.packed_file and im.source != 'SEQUENCE' and not os.path.isfile(p):
        gone.append('%s -> %s' % (im.name, im.filepath))
        continue
    s = im.size[0] * im.size[1] * max(im.channels, 1) * (4 if im.is_float else 1) / 2 ** 20
    mb += s
    big.append((s, '%s %dx%d' % (im.name, *im.size)))
for m in [*bpy.data.materials, *bpy.data.worlds]:
    for t in trees(m) if m.users else ():
        for n in t.nodes:
            if n.bl_idname in ('ShaderNodeTexImage',
                'ShaderNodeTexEnvironment') and any(q.is_linked for q in n.outputs):
                if n.image is None:
                    empty.add(m.name)
                elif n.image.colorspace_settings.name.lower().startswith('srgb') and any(
                    l.to_node.bl_idname in ('ShaderNodeNormalMap', 'ShaderNodeBump',
                        'ShaderNodeDisplacement')
                    or (l.to_node.bl_idname == 'ShaderNodeBsdfPrincipled' and l.to_socket.name in ('Roughness',
                            'Metallic', 'Normal')) for q in n.outputs for l in q.links):
                    wrong.add(n.image.name)
if gone:
    F.append('missing pictures, will be pink: ' + some(gone))
if empty:
    F.append('picture node without a picture in: ' + some(sorted(empty)))
if wrong:
    W.append('read as colour but used as roughness, metal or relief (set Non-Color): ' + some(sorted(wrong)))
I.append('pictures: %d, %.0f MB unpacked; largest %s' % (len(big), mb,
        some(['%s %.0f MB' % (b, a) for a, b in sorted(big, reverse=True)], 3) or 'none'))
seen = {o.name for o in bpy.context.view_layer.objects if not o.hide_render}
live = ['%s (%s)' % (o.name,
        m.type) for o in bpy.data.objects if o.name in seen for m in o.modifiers if m.type in ('CLOTH', 'SOFT_BODY',
        'FLUID',
        'DYNAMIC_PAINT') and m.show_render] + ['%s (rigid body)' % o.name for o in bpy.data.objects if o.name in seen
    and o.rigid_body]
if live:
    W.append('live simulations, each picture depends on the ones before; store them or turn them into keyframes: '
        + some(live))
bad = [x.name + ':' + d.data_path for kind in ('objects', 'materials', 'shape_keys', 'lights', 'cameras',
        'node_groups') for x in getattr(bpy.data, kind) for h in (x,
        getattr(x, 'node_tree', None)) if h and h.animation_data for d in h.animation_data.drivers
    if not d.driver.is_valid]
if bad:
    F.append('broken drivers: ' + some(bad))
NOCAM = None
# only for this check: Blender does not start a render without one
if not sc.camera:
    F.append('the scene has no camera')
    NOCAM = bpy.data.objects.new('scene_check_cam', bpy.data.cameras.new('scene_check_cam'))
    sc.collection.objects.link(NOCAM)
    sc.camera = NOCAM

# ---- the data a render engine is handed
old = {k: getattr(sc.render, k) for k in ('engine', 'resolution_x', 'resolution_y', 'resolution_percentage',
        'use_motion_blur', 'filepath')}
now = sc.frame_current
try:
    bpy.utils.register_class(SceneProbe)
    sc.render.engine = 'SCENE_PROBE'
    sc.render.resolution_x = sc.render.resolution_y = 16
    sc.render.resolution_percentage = 100
    T = [look(f) for f in FR]
    # the middle picture on two other ways: straight back from the last one, and after its own forerunners, as in a
    # film that is rendered in one go
    if len(FR) > 1:
        m = FR[len(FR) // 2]
        was = GOT[m]['sums']
        moved = set()
        for way in ((), (m - 3, m - 2, m - 1)):
            [look(f) for f in way if f >= sc.frame_start]
            look(m)
            now_ = GOT[m]['sums']
            moved |= {k for k, v in was.items() if k not in now_
                or any(abs(x - y) > 1e-5 * max(1, abs(y)) for x, y in zip(now_[k], v))}
        if moved:
            F.append('picture %d comes out differently depending on which pictures were made before it: %s' % (m,
                    some(sorted(moved))))
        else:
            I.append('picture %d is the same whichever pictures were made before it' % m)
    for f in FR:
        g = GOT[f]
        faces = sum(c for c, kind, *_ in g['geo'].values() if kind == 'faces')
        hair = sum(c for c, kind, *_ in g['geo'].values() if kind == 'hair')
        shown = sum(v[0] * g['n'][k] for k, v in g['geo'].items() if v[1] == 'faces')
        n = sum(g['n'].values())
        g['faces'] = faces
        (W if (faces + hair) > BUDGET * 1e6
            else I).append(
            'picture %d: %s triangles and %s hair points in memory, %s things to draw, %s triangles with all copies' % (
                f, *('{:,}'.format(x) for x in (faces, hair, n, shown))))
    g = GOT[max(FR, key=lambda f: GOT[f]['faces'])]
    I.append('heaviest: '
        + some(['%s %s%s' % (nm, '{:,}'.format(c) + (' hair points' if kind == 'hair' else ''),
                    ' x %d' % g['n'][k] if g['n'][k] > 1 else '') for k, (c, kind, nm, _) in sorted(g['geo'].items(),
                    key=lambda q: -q[1][0]) if c], TOP))
    nan = sorted({x for f in FR for x in GOT[f]['nan']})
    far = {k: v for f in FR for k, v in GOT[f]['far'].items()}
    suns = [x for x in g['lights'] if x[1] == 'SUN']
    if nan:
        F.append('place or size is not a number: ' + some(nan))
    if far:
        W.append('reaches further out than %.0f m: %s' % (FAR,
                some(['%s %.0f m' % kv for kv in sorted(far.items(), key=lambda q: -q[1])])))
    if len(suns) > 1:
        W.append('%d suns, so double shadows: %s' % (len(suns), some([x[0] for x in suns])))
    I.append('lamps: %d (%s); preparing a picture: first %.1f s, then %.1f s' % (len(g['lights']),
            some(['%s %.0f W' % (a, c) for a, b, c in sorted(g['lights'], key=lambda q: -q[2])], 4) or 'none', T[0],
            min(T[1:] or T)))
finally:
    for k, v in old.items():
        setattr(sc.render, k, v)
    bpy.utils.unregister_class(SceneProbe)
    if NOCAM:
        bpy.data.objects.remove(NOCAM)
if EYE and sc.camera:  # rays from the camera into its picture and to all sides
    near = []
    for f in FR:
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        c = sc.camera.evaluated_get(dg)
        M = c.matrix_world.copy()
        q = M.to_3x3()
        a = math.tan(c.data.angle / 2) if c.data.type == 'PERSP' else 1.0
        b = a * sc.render.resolution_y / max(sc.render.resolution_x, 1)
        R = [Vector((a * x, b * y, -1)) for x in np.linspace(-1, 1, 17) for y in np.linspace(-1, 1,
                9)] + [Vector(v) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1))]
        for v in R:
            hit, at, _, _, ob, _ = sc.ray_cast(dg, M.translation, (q @ v).normalized(), distance=100.0)
            if hit:
                near.append(((at - M.translation).length, f, ob.name))
    if near:
        d, f, nm = min(near)
        (W if d * 100 < EYE else I).append('nearest surface to the camera: %.1f cm, %s in picture %d' % (d * 100, nm,
                f))
sc.frame_set(now)
VERDICT = 'FAIL' if F else 'WARN' if W else 'OK'
TEXT = '\n'.join(['SCENE CHECK %s, pictures %s -> %s' % (os.path.basename(bpy.data.filepath) or sc.name,
            ','.join(map(str, FR)), VERDICT)] + ['  FAIL ' + x for x in F] + ['  WARN ' + x for x in W]
    + ['  info ' + x for x in I])
globals().get('say', print)(TEXT)
sys.stdout.flush()
if not INSIDE:
    os._exit(1 if F else 0)
