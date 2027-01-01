"""Puts two people into the garden of the skill places: an old man walks past, a young woman stands and looks about.

    python kit.py run garden -- build W/garden.blend                   once: the garden (1 to 3 minutes, processor)
    python kit.py run garden_people W/garden.blend -- OUT_FOLDER       pictures 30 and 58: garden_30.png, garden_58.png
                                                [--width 1920] [--samples 128]      with --cpu on the processor (slow)

This is the distance at which people hold: 4 to 5 m, moving, not the subject. references/garden.jpg shows the result.
"""

# kit: runs=blender needs=mpfb,makehuman-assets,nanolize card=optional from=mpfb,cmu-mocap

import sys, os, time, json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, people, moves
A = sys.argv[sys.argv.index('--') + 1:]
opt = lambda n, d: type(d)(A[A.index(n) + 1]) if n in A else d
sc = bpy.context.scene
t = time.time()
sc.render.fps = 24
a = people.make('Joe', years=74, sex='m', clothes='male_casualsuit02', shirt='sage', trousers='khaki',
    shoes='shoes01')
print(moves.walk(a, [(3.6, -1.2), (.2, -1.35)], z=.04, frame=1, phase=.2, pace=.88, seconds=3.4))
b = people.make('Mei', years=30, sex='f', look='asian', at=(-1.75, -.75, 0), turn=48, clothes='female_casualsuit01',
    shirt='wine', trousers='dark', shoes='shoes04', hair='ponytail01')
people.stand(b, frames=120)
shots = json.loads(sc['shots'])
sc.camera = bpy.data.objects['CAMERA_eye']
sc.view_settings.exposure = shots['eye']['exposure']
r, c = sc.render, sc.cycles
r.resolution_x, r.resolution_y, r.resolution_percentage = opt('--width', 1920), opt('--width', 1920) * 9 // 16, 100
c.samples = opt('--samples', 128)
c.use_adaptive_sampling = True
c.adaptive_threshold = .02
c.use_denoising = True
r.use_simplify = True
c.texture_limit_render = '4096'
if os.environ.get('CUDA_VISIBLE_DEVICES') != '-1':  # kit.py run ... --cpu hides the card
    q = bpy.context.preferences.addons['cycles'].preferences
    q.compute_device_type = 'OPTIX'
    q.get_devices()
    [setattr(d, 'use', d.type == 'OPTIX') for d in q.devices]
    c.device = 'GPU'
    c.denoising_use_gpu = True
r.use_motion_blur = True
r.motion_blur_shutter = .5
r.image_settings.file_format = 'PNG'
r.use_persistent_data = True
for f in (30, 58):
    sc.frame_set(f)
    r.filepath = os.path.join(os.path.abspath(A[0]), 'garden_%d.png' % f)
    bpy.ops.render.render(write_still=True)
print('GARDEN %.0f s' % (time.time() - t))
sys.stdout.flush()
os._exit(0)
