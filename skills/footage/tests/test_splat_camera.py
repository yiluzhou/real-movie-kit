"""Does splats.camera write down what Blender's camera sees? Three shapes of picture, a moving camera.

    python kit.py test test_splat_camera         5 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=blender

import bpy, sys, os, json, tempfile, numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import splats
from camfile import Cam
from bpy_extras.object_utils import world_to_camera_view as see
from mathutils import Vector
sc = bpy.context.scene
c = sc.camera or next(o for o in bpy.data.objects if o.type == 'CAMERA')
sc.camera = c
ok = []
for W, H, fit in ((1920, 1080, 'AUTO'), (1080, 1920, 'AUTO'), (1600, 1000, 'VERTICAL')):
    r = sc.render
    r.resolution_x, r.resolution_y = W, H
    c.data.sensor_fit = fit
    c.data.lens = 31
    c.animation_data_clear()
    sc.frame_start, sc.frame_end = 5, 9
    for f, p, q in ((5, (4, -5, 3), (1.1, .05, .7)), (9, (3, -6, 2.4), (1.2, -.03, .5))):
        c.location = p
        c.rotation_euler = q
        c.keyframe_insert('location', frame=f)
        c.keyframe_insert('rotation_euler', frame=f)
    p = tempfile.mktemp('.json', dir=moviekit.temp())
    splats.camera(sc, p)
    J = Cam(p)
    worst = 0
    for f in range(5, 10):
        sc.frame_set(f)
        for X in ((0, 0, 0), (.5, .4, 1), (-.7, .2, .3)):
            a = see(sc, c, Vector(X))
            uv, z = J.project(np.array([X], float), f)
            worst = max(worst, abs(uv[0, 0] - a.x * W), abs(uv[0, 1] - (1 - a.y) * H), 100 * abs(z[0] - a.z))
    os.remove(p)
    ok.append(worst < .02)
    print('TEST', 'ok ' if ok[-1] else 'BAD', '%d x %d, %s: worst %.4f pixels' % (W, H, fit, worst))
print('ALL RIGHT' if all(ok) else 'WRONG')
