"""A short moving piece of the rainforest gorge in Blender, small, on the processor: wind, falling water, a hand-held
camera.

    python kit.py run ravine_clip -- RAVINE OUT_FOLDER 640 48 16 600        shapes (ravine_build grow), pictures, width,
                                                                            number of pictures, samples, time limit (s)

Every picture depends on its number alone; finished ones are skipped, so start it again to go on.
"""

# kit: runs=blender needs=nanolize card=no from=ravine

import sys, os, math, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

T0 = time.time()
# the hand that trembles comes from NVlabs' film kit
sys.path.append(moviekit.store('nanolize', 'nano-code2video/harness/kit'))
import bpy, ravine_to_blender as rv, real_light as rl, tremble
from mathutils import Vector
F, OUT, W, N, SPP, LIMIT = sys.argv[-6], os.path.abspath(sys.argv[-5]), int(sys.argv[-4]), int(sys.argv[-3]), int(sys.argv[-2]), float(
    sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
r = sc.render
r.engine = 'CYCLES'
r.resolution_x, r.resolution_y = W, W * 9 // 16
r.fps = 24
sc.frame_start, sc.frame_end = 1, N
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.sensor_width = 36
cam.data.lens = 18 / math.tan(math.radians(45.75))
A, B = Vector((0, 0, 1.631)), Vector((-.02, .11 * N / 24, 1.60))
cam.rotation_euler = Vector((0, math.cos(.101), math.sin(.101))).to_track_quat('-Z', 'Y').to_euler()
for f, p in ((1, A), (N, B)):
    cam.location = p
    cam.keyframe_insert('location', frame=f)
for c in cam.animation_data.action.fcurves:
    for k in c.keyframe_points:
        k.interpolation = 'LINEAR'
sc.frame_set(1)
obs = rv.load(sc, F, [tuple(A), tuple(B)], W, float(os.environ.get('FINE', 1.2)),
    float(os.environ.get('OUTSIDE', .2)))
obs.append(rv.moss(sc, F, A, 2.2))
rv.water(sc, step=.2)
rv.light(sc, .7)
c = sc.cycles
c.device = 'CPU'
r.threads_mode = 'FIXED'
r.threads = 6
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 6, 4, 2, 4, 8
c.caustics_reflective = c.caustics_refractive = False
c.sample_clamp_indirect = 8
rv.fall(sc, F)
print('CLIP', rl.camera(sc, lens=cam.data.lens, f=8, ev='meter', kelvin=5600, over=-.35)['say'], flush=True)
cam.data.dof.use_dof = False
bpy.data.objects.remove(bpy.data.objects['Ravine_fall'])
print('CLIP', tremble.bake(cam, frames=N, seed=5, preset='handheld', strength=.5)['say'][:160], flush=True)
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'
c.samples = SPP
c.use_denoising = True
c.use_adaptive_sampling = False
r.use_persistent_data = True
r.use_motion_blur = True
r.motion_blur_shutter = .5
r.image_settings.file_format = 'PNG'
os.makedirs(OUT, exist_ok=True)
t, n = time.time(), 0
for f in range(1, N + 1):
    p = '%s/%04d.png' % (OUT, f)
    if os.path.exists(p):
        continue
    if time.time() - T0 > LIMIT:
        print('CLIP time is over at', f)
        break
    sc.frame_set(f)
    s = (f - 1) / 24
    rv.blow(obs, s)
    old = bpy.data.objects.get('Ravine_fall')
    if old:
        m = old.data
        bpy.data.objects.remove(old)
        bpy.data.meshes.remove(m)
    rv.fall(sc, F, time_s=s)
    r.filepath = p
    bpy.ops.render.render(write_still=True)
    n += 1
    if n in (1, 2, 5) or n % 12 == 0:
        print('CLIP picture %d, %.1f s each' % (f, (time.time() - t) / n), flush=True)
