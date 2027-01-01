"""A glass of water in the evening sun: Blender alone, and with the thrown light of caustics.py.

    python kit.py run glass_of_water -- OUT_FOLDER [--plain] [--cpu] [--spp 256] [--size 1280]

    --plain     without the thrown light, to compare
    --cpu       Blender draws on the processor (the pattern itself still needs the card, or LLVM)
"""

# kit: runs=blender needs=env-optics card=yes

import sys, os, math, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, numpy as np, caustics, real_light as rl
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]
opt = lambda n, d: type(d)(A[A.index(n) + 1]) if n in A else d
out = A[0]
os.makedirs(out, exist_ok=True)
[bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
sc = bpy.context.scene
Z = .76


def slab(n, lo, hi, col, rough=.6):
    me = bpy.data.meshes.new(n)
    v = [(x, y, z) for z in (lo[2], hi[2]) for x, y in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]),
            (lo[0], hi[1]))]
    me.from_pydata(v, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    me.materials.append(m)
    o = bpy.data.objects.new(n, me)
    sc.collection.objects.link(o)
    return o


slab('Table', (-1, -.6, Z - .03), (1, .7, Z), (.62, .58, .52), .55)
slab('Floor', (-9, -9, -.02), (9, 9, 0), (.30, .26, .22))
slab('Low_wall', (-9, 6, 0), (9, 6.1, 1.2), (.30, .34, .22))
sun = rl.daylight(sc, elevation=24, azimuth=opt('--azimuth', 318.0), haze=3)
parts = caustics.tumbler('Tumbler', at=(0, 0, Z), water=.62)
if '--plain' in A:  # as one usually builds it
    for o, *_ in parts:
        N = o.data.materials[0].node_tree
        m = next(n for n in N.nodes if n.type == 'MIX_SHADER')
        [N.links.remove(l) for l in list(m.inputs[0].links)]
        m.inputs[0].default_value = 0
else:
    M, box = caustics.throw(parts, sun, z=Z, name='tumbler', cpu='--cpu' in A)
    np.save(out + '/light.npy', M)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (-.10, -.62, Z + .33)
cam.rotation_euler = (Vector((.045, .03, Z + .030)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
print(rl.camera(sc, lens=58, f=16, ev=13.6, kelvin=5000, focus=.7)['say'])
r, c = sc.render, sc.cycles
r.engine = 'CYCLES'
r.resolution_x = opt('--size', 1280)
r.resolution_y = round(r.resolution_x * 9 / 16)
r.resolution_percentage = 100
c.samples = opt('--spp', 256)
c.use_denoising = True
c.max_bounces, c.transmission_bounces, c.transparent_max_bounces = 16, 12, 16
r.image_settings.file_format = 'PNG'
if '--cpu' not in A:
    q = bpy.context.preferences.addons['cycles'].preferences
    q.compute_device_type = 'OPTIX'
    q.get_devices()
    [setattr(d, 'use', d.type == 'OPTIX') for d in q.devices]
    c.device = 'GPU'
    c.denoising_use_gpu = True
t = time.time()
r.filepath = out + ('/plain.png' if '--plain' in A else '/thrown.png')
bpy.ops.render.render(write_still=True)
print('GLASS %s %.0f s' % ('plain' if '--plain' in A else 'thrown', time.time() - t))
sys.stdout.flush()
os._exit(0)
