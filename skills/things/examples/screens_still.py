"""Two pictures with screens in them: a phone on a table by the window, a monitor beside a microscope.

1280 x 720, processor only, 2 to 4 minutes each. First film the two screens, then draw the scene round them:

    S=skills/things/examples/screens
    python kit.py run screen_film $S/messages.json OUT/talk --to 145
    python kit.py run screen_film $S/viewer.json OUT/lab --from 140 --to 140
    python kit.py run screens_still -- OUT phone|monitor                OUT/still_phone.png, OUT/still_monitor.png

The camera stands still, so for the moving phone one picture as light is enough:

    python kit.py run screens_still -- OUT phone plate
    python kit.py run screen_lay OUT/plate OUT/talk OUT/phone.mp4 --camera

It needs four things of the object library (python kit.py run library get ...): ph:wooden_table_02,
ph:book_encyclopedia_set_01, ph:industrial_microscope (CC0) and nv:food_produce_apple_c01 (NVIDIA, CC BY 4.0: name it).
"""

# kit: runs=blender needs=nanolize,node-modules card=no

import bpy, sys, math
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

A = sys.argv[sys.argv.index('--') + 1:]
sys.argv = sys.argv[:1]
import objects as lib, screens, real_light as rl
from mathutils import Vector
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
V = os.path.abspath(A[0]).replace(os.sep, '/') + '/'
what = A[1]
rl.daylight(sc, elevation=24, azimuth=250, haze=4)


def box(n, lo, hi, c, r=.8):
    me = bpy.data.meshes.new(n)
    x, y, z = zip(lo, hi)
    me.from_pydata([(x[i], y[j], z[k]) for i in (0, 1) for j in (0, 1) for k in (0, 1)], [],
        [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    o = bpy.data.objects.new(n, me)
    sc.collection.objects.link(o)
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*c, 1)
    b.inputs['Roughness'].default_value = r
    me.materials.append(m)
    return o


W = (.62, .60, .55)
box('Floor', (-2.5, -2.5, -.1), (2.5, 2, 0), (.28, .19, .12), .5)
box('Back', (-2.5, 2, 0), (2.5, 2.1, 2.6), W)
box('Right', (2.5, -2.5, 0), (2.6, 2, 2.6), W)
box('Ceiling', (-2.5, -2.5, 2.6), (2.6, 2.1, 2.7), (.75, .75, .72))
box('Front', (-2.5, -2.6, 0), (2.5, -2.5, 2.6), W)
for n, lo, hi in (('L1', (-2.6, -2.5, 0), (-2.5, 2, .75)), ('L2', (-2.6, -2.5, 2.2), (-2.5, 2, 2.6)),
    ('L3', (-2.6, -2.5, .75), (-2.5, -.9, 2.2)), ('L4', (-2.6, .9, .75), (-2.5, 2, 2.2)),
    ('L5', (-2.56, -.03, .75), (-2.52, .03, 2.2))):
    box(n, lo, hi, W)
rl.panel('Second_window', 9000, 6500, (1.2, 1.3), at=(.4, -2.45, 1.5), to=(.2, 1, 1))
t = lib.model('wooden_table_02')[0]
t.location = (0, 0, 0)
bpy.context.view_layer.update()
top = max((t.matrix_world @ Vector(c)).z for c in t.bound_box)
print('STILL table', top)
cam = bpy.data.objects.new('C', bpy.data.cameras.new('C'))
sc.collection.objects.link(cam)
sc.camera = cam


def aim(a, b):
    cam.location = a
    cam.rotation_euler = (Vector(b) - Vector(a)).to_track_quat('-Z', 'Y').to_euler()


if what == 'phone':
    p = screens.phone('Phone', V + 'talk/0145.png', at=(.03, -.10, top + .0005), turn=14, nits=420)
    a = lib.model('nv_food_produce_apple_c01')[0]
    a.location = (-.16, .06, top)
    b = lib.model('book_encyclopedia_set_01')[0]
    b.location = (.33, .14, top)
    b.rotation_euler = (0, 0, .5)
    aim((.10, -.46, top + .44), (.03, -.07, top))
    say = rl.camera(sc, cam, lens=45, f=11, ev='meter', kelvin=5200, focus=.55)
else:
    m = screens.monitor('Monitor', V + 'lab/0140.png', at=(.17, .12, top), turn=-12, inches=24, nits=230)
    s = lib.model('industrial_microscope')[0]
    s.location = (-.34, -.02, top)
    s.rotation_euler = (0, 0, .6)
    aim((-.10, -1.15, top + .52), (.02, .06, top + .22))
    say = rl.camera(sc, cam, lens=38, f=11, ev='meter', kelvin=5200, focus=1.2)
print('STILL', say['say'])
cam.data.dof.use_dof = False
r, c = sc.render, sc.cycles
r.engine = 'CYCLES'
c.device = 'CPU'
c.samples = 72
c.use_denoising = True
c.denoiser = 'OPENIMAGEDENOISE'
c.diffuse_bounces = 6
c.max_bounces = 10
c.sample_clamp_indirect = 10
r.use_simplify = True
c.texture_limit_render = '2048'
r.resolution_x, r.resolution_y = 1280, 720
r.image_settings.file_format = 'PNG'
r.filepath = V + 'still_%s.png' % what
if 'plate' in A:
    screens.plate(sc, p if what == 'phone' else m, V + 'plate')
else:
    bpy.ops.render.render(write_still=True)
print('STILL done')
