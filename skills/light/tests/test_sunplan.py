"""Does the patch of sun in the grey preview lie where the sun really puts it?

    python kit.py test test_sunplan             5 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=blender

import os, sys, math, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, sunplan, real_light as rl, numpy as np
from mathutils import Vector
T0, bad, W = time.time(), [], moviekit.temp("test_sunplan")
sc = bpy.context.scene


def ok(n, good, what=''):
    print(('ok    ' if good else 'WRONG ') + n + '  ' + str(what))
    good or bad.append(n)


def box(n, lo, hi, m=None):
    v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    me = bpy.data.meshes.new(n)
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    o = bpy.data.objects.new(n, me)
    sc.collection.objects.link(o)
    m and me.materials.append(m)
    return o


for o in list(sc.objects):
    bpy.data.objects.remove(o)
# a closed room of 4 x 4 m with one window in the south wall (x 0 to 1, z 1 to 2), seen from above through a hole just
# large enough for the camera
box('Floor', (-2, -2, -.1), (2, 2, 0))
box('North', (-2, 2, 0), (2, 2.1, 2.5))
box('East', (2, -2, 0), (2.1, 2, 2.5))
box('West', (-2.1, -2, 0), (-2, 2, 2.5))
[box('South', *q) for q in (((-2, -2.05, 0), (0, -2, 2.5)), ((1, -2.05, 0), (2, -2, 2.5)),
        ((0, -2.05, 0), (1, -2, 1)), ((0, -2.05, 2), (1, -2, 2.5)))]
box('Ceiling', (-2.1, -2.1, 2.5), (2.1, 2.1, 2.6))
g = bpy.data.materials.new('Glass')
g.use_nodes = True
g.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = 1
box('Pane', (0, -2.03, 1), (1, -2.02, 2), g)
cam = bpy.data.objects.new('C', bpy.data.cameras.new('C'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (0, 0, 2.45)
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 4
cam.data.clip_start = .01
sc.render.resolution_x = sc.render.resolution_y = 400


def seen(name):
    im = bpy.data.images.load(W + name + '.jpg')
    w, h = im.size
    a = np.array(im.pixels[:]).reshape(h, w, 4)[..., :3].mean(-1)
    bpy.data.images.remove(im)
    return a


def level(a, x, y):
    i, j = int((x + 2) / 4 * a.shape[1]), int((y + 2) / 4 * a.shape[0])
    return float(a[max(j - 2, 0):j + 3, max(i - 2, 0):i + 3].mean())


for k, (e, z) in enumerate(((45, 200), (30, 150), (60, 180))):
    if k < 2:
        rl.daylight(sc, elevation=e, azimuth=z)
        s = sunplan.film(sc, W, (1, 1), width=400)
    else:
        s = sunplan.film(sc, W, (1, 1), width=400,
            sun=Vector((0, -math.cos(math.radians(60)), math.sin(math.radians(60)))))
    want = Vector((math.sin(math.radians(z)) * math.cos(math.radians(e)),
            math.cos(math.radians(z)) * math.cos(math.radians(e)), math.sin(math.radians(e))))
    a = seen('')
    f = lambda x, h: (x - want.x / want.z * h, -2 - want.y / want.z * h)
    mid = f(.5, 1.5)
    L = level(a, *mid)
    out = [level(a, *f(q, h)) for q, h in ((-.25, 1.5), (1.25, 1.5), (.5, .75),
            (.5, 2.3)) if max(map(abs, f(q, h))) < 1.95]
    ok('sun %d high, direction %d: light where it must be, dark beside it' % (e, z),
        (s - want).length < 1e-3 and L > max(out) + .1 and len(out) >= 3,
        'patch %.2f, round it %s' % (L, ' '.join('%.2f' % v for v in out)))
o = bpy.data.objects.new('S', bpy.data.lights.new('S', 'SUN'))
sc.collection.objects.link(o)
o.rotation_euler = (math.radians(50), 0, 0)
sc.world = None
bpy.context.view_layer.update()
s = sunplan.sun_of(sc)
ok('reads a sun lamp', abs(s.z - math.cos(math.radians(50))) < 1e-4 and s.y < 0, tuple(round(v, 2) for v in s))
os.path.isfile(W + '.jpg') and os.remove(W + '.jpg')
print('%s  %.1f s' % ('ALL RIGHT' if not bad else 'WRONG: ' + ', '.join(bad), time.time() - T0))
sys.stdout.flush()
os._exit(bool(bad))
