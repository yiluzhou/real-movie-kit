"""Is a screen in Blender as bright, as large, as upright and as punctual as it should be?

    python kit.py test test_screens        20 s, processor only; must end with ALL RIGHT

Checks: white of 400 nits = .4 of our light; size of the phone; upper left of the picture lies at the upper left of
phone and monitor, nothing mirrored; the film on the screen begins at the picture it was told and stands still before
and after.
"""

# kit: runs=blender

import os
import shutil
import sys
import tempfile

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import screens

d = tempfile.mkdtemp(dir=moviekit.temp())
ok = []
say = lambda w, q, e='': (ok.append(bool(q)), print('TEST', 'ok ' if q else 'BAD', w, e))


def png(path, f):
    im = bpy.data.images.new('q', 78, 168)
    a = np.ones((168, 78, 4), np.float32)
    a[:, :, :3] = f
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw = path
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def shot(at, rot, wide, frame=1, px=90):
    sc = bpy.context.scene
    c = bpy.data.objects.new('C', bpy.data.cameras.new('C'))
    sc.collection.objects.link(c)
    c.location = at
    c.rotation_euler = rot
    c.data.type = 'ORTHO'
    c.data.ortho_scale = wide
    c.data.clip_start = .001
    sc.camera = c
    r = sc.render
    r.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    r.resolution_x = r.resolution_y = px
    r.image_settings.file_format = 'OPEN_EXR'
    r.image_settings.color_depth = '32'
    r.filepath = d + '/o.exr'
    sc.view_settings.view_transform = 'Raw'
    sc.world.color = (0, 0, 0)
    w = sc.world
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[1].default_value = 0
    sc.frame_set(frame)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(d + '/o.exr', check_existing=False)
    a = np.empty(px * px * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(px, px, 4)[:, :, :3]


clear()
png(d + '/white.png', 1.)
p = screens.phone('P', d + '/white.png', nits=400)
bpy.context.view_layer.update()
I = shot((0, 0, .5), (0, 0, 0), .03)
say('white of a phone with 400 nits = .4 of our light', abs(I.mean() - .4) < .006, '%.3f' % I.mean())
say('a phone is 71.5 x 147.5 x 7.9 mm', all(abs(a - b) < .0004 for a, b in zip(p.dimensions, (.0715, .1475, .0079))),
    ' '.join('%.1f' % (1000 * q) for q in p.dimensions))
clear()
f = np.zeros((168, 78, 3), np.float32)
f[:, :, 2] = .2
f[84:, :39] = (1, 0, 0)
png(d + '/quarter.png', f)
screens.phone('P', d + '/quarter.png', nits=1000)
I = shot((0, 0, .5), (0, 0, 0), .16)
q = lambda x, y: I[int(45 + y * 560), int(45 + x * 560)]
say('upper left of the picture lies at the upper left of the phone',
    q(-.015, .03)[0] > .8 and q(.015, .03)[0] < .1 and q(-.015, -.03)[0] < .1)
clear()
screens.monitor('M', d + '/quarter.png', nits=1000)
I = shot((0, -.9976, .2645 + .0698), (np.radians(86), 0, 0), .2)
say('a monitor stands upright, looks at us, nothing is mirrored',
    I[70, 20, 0] > .8 and I[70, 70, 0] < .1 and I[20, 20, 0] < .1,
    str([np.round(I[a, b], 2).tolist() for a, b in ((70, 20), (70, 70), (20, 20))]))
clear()
os.makedirs(d + '/s')
[png(d + '/s/%04d.png' % (i + 1), (i + 1) / 10) for i in range(4)]
g = screens.glowing('S', d + '/s', 1, 1, nits=1000)
screens.start(g, 48)
lin = lambda v: ((v + .055) / 1.055) ** 2.4
V = {k: float(shot((0, -1, 0), (np.radians(90), 0, 0), .2, k, 8).mean()) for k in (40, 48, 49, 51, 60)}
say('the film on the screen begins at picture 48, stands still before and after',
    all(abs(V[k] - lin(w)) < .004 for k, w in ((40, .1), (48, .1), (49, .2), (51, .4), (60, .4))),
    ' '.join('%d: %.3f' % q for q in V.items()))
shutil.rmtree(d)
print('ALL RIGHT' if all(ok) else 'WRONG: %d of %d' % (len(ok) - sum(ok), len(ok)))
