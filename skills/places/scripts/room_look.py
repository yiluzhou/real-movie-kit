"""Draws one picture of a scene that is ready to render, for looking: any camera, size, number of samples.

    python kit.py run room_look ROOM.blend -- OUT.png [--cam Cam1] [--size 960x540] [--samples 64] [--cpu] [--sharp]
                                              [--exposure 0.5]

    --cpu         on the processor; without it an NVIDIA card with OptiX is used
    --sharp       no depth of field
    --exposure    so many stops brighter than the scene is set
"""

# kit: runs=blender card=optional

import bpy, sys, time
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if not a:
    sys.exit(__doc__)
g = lambda k, d: a[a.index(k) + 1] if k in a else d
sc = bpy.context.scene
t = time.time()
if '--cam' in a:
    sc.camera = bpy.data.objects[g('--cam', '')]
w, h = map(int, g('--size', '960x540').split('x'))
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
c = sc.cycles
c.samples = int(g('--samples', 64))
c.use_adaptive_sampling = True
c.adaptive_threshold = .02
c.use_denoising = True
c.denoiser = 'OPENIMAGEDENOISE'
if '--sharp' in a:
    sc.camera.data.dof.use_dof = False
if '--exposure' in a:
    sc.view_settings.exposure += float(g('--exposure', 0))
if '--cpu' not in a:
    p = bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type = 'OPTIX'
    p.get_devices()
    [setattr(d, 'use', d.type == 'OPTIX') for d in p.devices]
    c.device = 'GPU'
r.image_settings.file_format = 'PNG'
r.filepath = a[0]
bpy.ops.render.render(write_still=True)
print('LOOK %s %s %dx%d %d samples, %.0f s' % (a[0], sc.camera.name, w, h, c.samples, time.time() - t))
