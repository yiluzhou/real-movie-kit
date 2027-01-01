"""An ordinary American street corner in the late sun, seen from a low roof across the street. Copy from here.

    python kit.py run city_corner -- OUT.jpg [--frame 96] [--w 1920] [--spp 256] [--cpu] [--crop .3,.5,.6,.9]
                                     [--range 90,110] [--save FILE.blend] [--best]

Everything comes from city.py, light and camera from real_light.py: two streets, 21 houses, 13 cars that drive, 64
people. 1,550 objects, 2.4 million triangles, 60 to 80 s to build; 60 s for 1920 x 1080 at 200 samples on an RTX 3090.

    --crop      a piece at full size: left, top, right, bottom, 0 to 1
    --range     several pictures, to see it move
    --best      prints which picture shows how many cars and people
"""

# kit: runs=blender needs=citykit card=optional

import os, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, numpy as np
import real_light as rl
from mathutils import Vector
from citykit import city
a = sys.argv[sys.argv.index('--') + 1:]
get = lambda k, d: a[a.index(k) + 1] if k in a else d
FR, FPS = (1, 240), 24
frame = int(get('--frame', 96))
W = int(get('--w', 1920))
t0 = time.time()
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
s = bpy.context.scene
s.render.fps = FPS
s.frame_start, s.frame_end = FR

# ------------------------------------------------------------ the street
# building lines, metres from the middle
st = city.crossing(reach=(120, 110), seed=3)
ha, hb = st.half
E, N_ = hb + 3.6, ha + 3.6
for o in list(st.objects):
    # only the mast on the far corner stays, the others would hang in front of the camera
    if o.name.startswith('ck_signal') and (o.location.y < 0 or o.location.x < 0):
        st.objects.remove(o)
        bpy.data.objects.remove(o)
tr = city.traffic(st.lanes, n=13, seed=11, speed=8.5, frames=FR, fps=FPS,
    kinds=dict(sedan=4, suv=5, pickup=2, taxi=1.2, van=1, minivan=1))
kerb = [('suv', 17, -1, 'blue'), ('sedan', 23.4, -1, None), ('hatch', 29.6, -1, 'red'), ('pickup', 41.5, -1, None),
    ('sedan', 19.5, 1, 'silver'), ('minivan', 25.7, 1, None), ('sedan', 38, 1, None), ('suv', 50, 1, 'white')]
for i, (k, x, side, col) in enumerate(kerb):
    city.car(k, (x, side * (ha - 1.15 + (i % 3) * .06), 0), 0 if side < 0 else 180 + (i % 2) * .8, seed=i + 2,
        color=col)
for i, (k, y, side,
    col) in enumerate((('van', 21, 1, 'white'), ('sedan', 28, 1, 'charcoal'), ('suv', 34.5, 1, None),
        ('sedan', 24, -1, 'beige'), ('suv', 31, -1, 'black'))):
    city.car(k, (side * (hb - 1.15), y, 0), 90 if side > 0 else 270, seed=i + 20, color=col)
# ------------------------------------------------------------ houses. 0 = front to -y (north side of street A), -90 =
# front to -x (east side of street B), 90 = front to +x
def row(items, along, start, line, turn):
    p = start
    for w, d, fl, wall, kw in items:
        at = (p + w / 2, line, .15) if along == 'x' else (line, p + w / 2, .15)
        city.building(w, d, fl, at, turn, wall, **kw)
        p += w + .02


row([(17, 15, 2, 'brick_red', dict(fronts='SW', seed=21, clutter=9, roof='roof_silver')),
        (13, 15, 2, 'brick_tan', dict(seed=22, tank=True, clutter=3)),
        (15, 15, 5, 'brick_brown', dict(seed=23, escape=True)), (10, 15, 3, 'stucco_cream', dict(seed=24)),
        (18, 15, 4, 'brick_red', dict(seed=25)), (16, 15, 6, 'brick_tan', dict(seed=26)),
        (20, 15, 4, 'brick_brown', dict(seed=27))], 'x', E, N_, 0)
row([(14, 14, 4, 'brick_brown', dict(seed=31, escape=True)), (15, 14, 3, 'brick_tan', dict(seed=32)),
        (18, 14, 4, 'brick_red', dict(seed=33)), (22, 14, 6, 'brick_brown', dict(seed=34)),
        (20, 14, 4, 'brick_tan', dict(seed=35))], 'y', N_ + 15.1, E, -90)
row([(16, 14, 3, 'brick_tan', dict(seed=41, fronts='SW', roof='roof_silver')),
        (14, 14, 4, 'brick_red', dict(seed=42, escape=True)), (20, 14, 5, 'brick_brown', dict(seed=43)),
        (20, 14, 3, 'brick_tan', dict(seed=44)), (24, 14, 5, 'brick_red', dict(seed=45))], 'y', N_, -E, 90)
row([(18, 14, 3, 'brick_brown', dict(seed=51, roof='roof_silver')), (16, 14, 4, 'brick_red', dict(seed=52)),
        (20, 14, 3, 'brick_tan', dict(seed=53)), (22, 14, 5, 'brick_brown', dict(seed=54))], 'x', E, -N_, 180)
# the street ends at houses, not at the sky
for i, (x, w, fl,
    wall) in enumerate(((-34, 22, 5, 'brick_brown'), (-14, 17, 4, 'brick_red'), (4, 18, 5, 'brick_tan'),
        (23, 19, 6, 'brick_red'), (43, 20, 5, 'brick_brown'))):
    city.building(w, 14, fl, (x, 116, .15), 0, wall, seed=60 + i, clutter=3)
b = city.MB('own house')
b.box((-E - 30, -N_ - 24, 0), (-E - .6, -N_ - .6, 14.4), 'brick_brown')
b.box((-E - 30, N_, 0), (-E - 14.2, N_ + 60, 9), 'brick_brown')
b.box((-900, -900, -.14), (900, 900, -.13), 'concrete_dirty')
[b.box((x, y, 0), (x + w, y + d, z), m) for x, y, w, d, z, m in ((-75, 60, 44, 56, 13, 'brick_brown'),
        (28, 60, 40, 50, 19, 'brick_red'), (75, 45, 50, 60, 24, 'brick_brown'), (130, 20, 40, 60, 18, 'brick_red'),
        (130, -40, 40, 50, 22, 'brick_tan'))]
b.obj('house behind the camera', city._coll(None))

# ------------------------------------------------------------ what stands on the pavement
TREES = ((E + 11, ha + .95, 6.6), (E + 24, ha + .95, 6.0), (E + 40, ha + .95, 7.2), (hb + .95, N_ + 13, 6.3),
    (hb + .95, N_ + 27, 7), (-hb - .95, N_ + 9, 6.8), (-hb - .95, N_ + 24, 6), (E + 17, -ha - .95, 6.4))
THINGS = (('hydrant', hb + 5.6, ha + .55, 0, .3), ('mailbox', hb + 4.4, ha + 3.1, 0, .45),
    ('bin', hb + 3.3, ha + 3.0, 0, .4), ('newsbox', E + 5.2, ha + .6, 180, 1.2), ('bench', E + 15, N_ - .5, 0, .9),
    ('bin', -hb - .8, ha + 4.6, 0, .4), ('hydrant', -hb - .55, ha + 7.5, 0, .3), ('planter', E + 2.2, N_ - .8, 0, .7),
    ('planter', E + 6.2, N_ - .8, 0, .7), ('bikerack', E + 20.5, ha + .8, 0, 1.0))
for x, y, h in TREES:
    city.tree((x, y, .15), height=h, seed=int(x * 7 + y))
    city.prop('treebox', (x, y, -.26), scale=.72)
for k, x, y, t, _ in THINGS:
    city.prop(k, (x, y, .15), t, seed=int(x * 3))
for x, y in ((3.2, -1.6), (-1.4, 9.5), (14.5, 1.7), (1.8, 21)):
    city.prop('manhole', (x, y, .001), 30)
# only where the camera looks
da, db = ha + 2, hb + 2
ways = [[(-30, da), (62, da)], [(db, 62), (db, da), (62, da)], [(-db, 50), (-db, da), (-32, da)],
    [(-20, -da), (45, -da)]]
# nobody walks through a mailbox
cr = city.crowd(ways, n=64, stand=9, seed=6, width=2.4, frames=FR, fps=FPS, z=st.ground, season='summer', poses=40,
                avoid=st.posts + [(x, y, .75) for x, y, _ in TREES] + [(x, y, r_) for _, x, y, _, r_ in THINGS] + [(E + 20.5 + q, ha + .8, 1.0) for q in (-1.6, 1.6)])

print(
    f'BUILD {time.time() - t0:.0f} s, {len(bpy.data.objects)} objects, {sum(len(m.loops) - 2 * len(m.polygons) for m in bpy.data.meshes):,} triangles')

# ------------------------------------------------------------ late sun and a camera at the window
rl.daylight(s, elevation=17, azimuth=256, haze=4.5)
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
s.collection.objects.link(cam)
s.camera = cam
cam.location = (-E - .4, -N_ - .3, 15.6)
cam.rotation_euler = (Vector((11.0, 14.0, 6.9)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam.data.clip_end = 2000
r, c = s.render, s.cycles
r.engine = 'CYCLES'
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 8, 4, 4, 16
c.sample_clamp_indirect = 10
c.samples = int(get('--spp', 224))
c.use_adaptive_sampling = True
c.adaptive_threshold = .012
c.use_denoising = True
c.denoiser = 'OPENIMAGEDENOISE'
r.resolution_x, r.resolution_y, r.resolution_percentage = W, W * 9 // 16, 100
s.frame_set(frame)
print(rl.camera(s, lens=25, f=5.6, ev=float(get('--ev', 12.4)), kelvin=5400, focus=28)['say'])
r.use_persistent_data = False
if '--cpu' in a:
    c.device = 'CPU'
else:
    p = bpy.context.preferences.addons['cycles'].preferences
    for k in ('OPTIX', 'CUDA'):
        try:
            p.compute_device_type = k
            p.get_devices()
        except TypeError:
            continue
        if any(d.type == k for d in p.devices):
            break
    for d in p.devices:
        d.use = d.type == p.compute_device_type
    c.device = 'GPU'
    c.denoising_use_gpu = True
if '--best' in a:  # which picture shows how many cars and people?
    from bpy_extras.object_utils import world_to_camera_view as see
    bpy.context.view_layer.update()
    inside = lambda q: 0 < q.x < 1 and 0 < q.y < 1 and 0 < q.z < 75
    for f in range(12, 238, 12):
        k = f - tr.first
        print('frame', f, 'cars',
            sum(bool(c.shown(tr.s[c.i, k])) and inside(see(s, cam, Vector((*tr.x[c.i, k, :2], .8)))) for c in tr.sim),
            'people', sum(inside(see(s, cam, Vector(q))) for q in cr.table['pos'][:, k]))
if '--save' in a:
    bpy.ops.wm.save_as_mainfile(filepath=get('--save', ''), compress=True)
r.image_settings.file_format = 'JPEG'
r.image_settings.quality = 95
t1 = time.time()
# a piece at full size: left, top, right, bottom, 0 to 1
if '--crop' in a:
    r.use_border = r.use_crop_to_border = True
    q = [float(v) for v in get('--crop', '').split(',')]
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = q[0], q[2], 1 - q[3], 1 - q[1]
if '--range' in a:
    for f in range(*[int(q) for q in get('--range', '').split(',')]):
        s.frame_set(f)
        r.filepath = a[0].replace('.jpg', f'_{f:04d}.jpg')
        bpy.ops.render.render(write_still=True)
elif not a[0].startswith('--'):
    r.filepath = a[0]
    bpy.ops.render.render(write_still=True)
print(f'PICTURE {time.time() - t1:.0f} s')
