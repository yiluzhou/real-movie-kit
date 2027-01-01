"""An afternoon in a lounge: five people live in a furnished room. Copy from here for every room with people.

    python kit.py run lounge -- LOUNGE.blend                            1 minute, processor; then film it:
    python kit.py run room_film LOUNGE.blend -- FOLDER                  again and again until all are there
    python kit.py run develop FOLDER OUT.mp4 --camera --calm 4          exposure, calm walls, the slight camera look

    --cloth FOLDER     the three people near the camera get clothes that really fold (skill people: cloth, cloth_solve)
    --moves FOLDER     movements of your own instead of those of the skill people

What goes where: room.seat(name) says where a chair is, how high and which way it looks; moves.made(...) puts somebody
on it whose movement was made for that seat height; the cup stands on the table until the palm has it, then it follows
the palm upright, then it stands again where the hand let go. The camera stands where a person with a camera could
stand and moves 0.6 m in 8 s. When and where the walker's shoes touch the floor is written beside the .blend, for
lounge_sound.

The room is Evermotion's (CC BY 4.0): room.credit("AI57_009") has to stand in the description of the film.
"""

# kit: runs=blender needs=room-lounge,nanolize card=no

import sys, os, math, time, json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, numpy as np, room, people, moves
from mathutils import Vector, Matrix, Quaternion
A = sys.argv[sys.argv.index('--') + 1:]
opt = lambda n, d: type(d)(A[A.index(n) + 1]) if n in A else d
# a folder with movements of your own; without it the ones of the skill people
MOVES = opt('--moves', '')
T0 = time.time()
N = 192
OUT = os.path.abspath(A[0])
r = room.enter('AI57_009')
sc = r.scene
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, N
P = {}
find = lambda n: os.path.join(os.path.abspath(MOVES), n + '.bvh') if MOVES else n


def on(name, chair, clip, frame=1, back=.0, up=0.0, **who):
    """somebody on a chair; back = metres further back on the seat, up = metres higher"""
    s = room.seat(chair)
    p = people.make(name, **who)
    at = (s['at'][0] - s['look'][0] * back, s['at'][1] - s['look'][1] * back, up)
    m = moves.made(p, clip, frame=frame, at=at, turn=s['turn'])
    P[name] = (p, m, s)
    print('SITS %s on %s (seat %.2f m, size %.3f)' % (name, chair, s['height'], m['k']))
    return p, m


# two loud patterned chairs in front of the couple
for n in ('AM225_031_obj_006', 'AM225_031_obj_010'):
    bpy.data.objects[n].hide_render = True
# ---------------------------------------------------------------- people
FOLD = opt('--cloth', '')  # with a folder: the three people near the camera get clothes that really fold
# suit 01 is one piece and cannot fold
joe, _ = on('Joe', 'AI57_009_ChairB_009', find('talk_at_table'), back=.05, years=62, sex='m', height=1.75,
    shoes='shoes04', hair='short04',
    **(dict(clothes='male_casualsuit02', shirt='navy',
            trousers='dark') if FOLD else dict(clothes='male_casualsuit01')))
mei, mm = on('Mei', 'AI57_009_ChairB_008', find('listen_at_table'), back=.05, years=45, sex='f', height=1.68,
    look='asian', clothes='female_casualsuit01', shirt='wine', trousers='dark', shoes='shoes04', hair='bob01',
    hair_colour='black')
ann, am = on('Ann', 'AI57_007_Hoker_003', find('drink_at_bar'), back=.02, years=31, sex='f', height=1.70,
    clothes='female_casualsuit01', shirt='sage', trousers='jeans', shoes='shoes04', hair='ponytail01',
    hair_colour='light')
bob = people.make('Bob', years=34, sex='m', height=1.74, clothes='male_casualsuit02', shirt='black', trousers='dark',
    shoes='shoes01', hair='short02', hair_colour='dark')
bm = moves.made(bob, find('wipe_counter'), at=(-4.88, -2.02, 0), turn=90)
P['Bob'] = (bob, bm, None)
sam = people.make('Sam', years=27, sex='m', height=1.80, look='african', clothes='male_casualsuit05', shirt='mustard',
    trousers='jeans', shoes='shoes03', hair='short01')
sw = moves.walk(sam, [(1.95, 6.15), (1.05, 5.0), (-.2, 4.35), (-2.0, 4.05), (-3.02, 2.9), (-3.06, -1.2)], z=.0,
    frame=1, pace=.92, phase=.35, seconds=(N + 6) / 24)


for q, z in ((joe, .72), (mei, .72), (ann, 1.20), (bob, .872)):
    moves.above(q, z, N)
f_ = lambda s: int(round(1 + 24 * s))
moves.hold(mei, 'AI57_009_kitchen_cup_V2_005', f_(2.8), f_(6.2))
moves.hold(ann, ['AM213_009_Glass_01', 'AM213_009_Glass_01.001'], f_(1.6), f_(4.9))
# afterwards, each about 2 minutes on the card: python kit.py run cloth_solve FOLDER/Joe.npz (Mei, Ann)
if FOLD:
    import cloth
    for q, chair, c in ((joe, 'AI57_009_ChairB_009', dict(cut=.9, ease=.12, fabric=('shirt', None))),
        (mei, 'AI57_009_ChairB_008', dict(cut=.6, ease=.07)), (ann, 'AI57_007_Hoker_003', dict(cut=.6, ease=.07))):
        cloth.sew(q, 1, N, os.path.join(os.path.abspath(FOLD), q.name + '.npz'), on=[bpy.data.objects[chair]], **c)
# the barkeeper's cloth: goes with his right hand on the worktop
me = bpy.data.meshes.new('Cloth')
nx, ny = 26, 20
g = np.random.default_rng(3)
X, Y = np.meshgrid(np.linspace(-.12, .12, nx), np.linspace(-.09, .09, ny))
Z = .006 + .010 * np.abs(np.sin(X * 46 + 1.3 * np.sin(Y * 38)) * np.cos(Y * 31 + X * 12)) + .004 * np.sin(X * 90
    + Y * 70)
X = X + .012 * np.sin(Y * 40)
Y = Y + .010 * np.sin(X * 35 + 1)
me.from_pydata(np.stack([X, Y, Z], -1).reshape(-1, 3).tolist(), [],
    [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1,
            (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)])
me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
cl = bpy.data.objects.new('Cloth', me)
sc.collection.objects.link(cl)
m = bpy.data.materials.new('Cloth')
m.use_nodes = True
q = m.node_tree.nodes['Principled BSDF'].inputs
q['Base Color'].default_value = (.62, .60, .55, 1)
q['Roughness'].default_value = .95
me.materials.append(m)
s = cl.modifiers.new('s', 'SUBSURF')
s.levels = s.render_levels = 2
s = cl.modifiers.new('t', 'SOLIDIFY')
s.thickness = .0016
with moves.bones_only():
    WP = {f: (sc.frame_set(f), moves.palm(bob, 'Right').copy())[1] for f in range(1, N + 1)}
for f, w in WP.items():
    cl.location = (w.x, w.y, .862)
    cl.rotation_euler = (0, 0, .35 * math.sin(f / 24 * 2.6))
    cl.keyframe_insert('location', frame=f)
    cl.keyframe_insert('rotation_euler', frame=f)
# when and where his shoes touch the floor: for lounge_sound.py
with moves.bones_only():
    ST = []
    for s, foot in sw['steps']:
        sc.frame_set(1 + round(24 * s))
        q = sam.rig.matrix_world @ people.bone(sam, {'L': 'Left', 'R': 'Right'}[foot] + 'Foot').head
        ST.append((s, foot, round(q.x, 2), round(q.y, 2)))
json.dump(ST, open(os.path.splitext(OUT)[0] + '_steps.json', 'w'))
# ---------------------------------------------------------------- camera
cam = bpy.data.objects.new('CAMERA', bpy.data.cameras.new('CAMERA'))
sc.collection.objects.link(cam)
sc.camera = cam
c = cam.data
c.sensor_width = 36
c.lens = 35
c.clip_start = .05
c.dof.use_dof = False
a, b = Vector((-2.46, -9.06, 1.50)), Vector((-2.60, -8.46, 1.47))
look_a, look_b = Vector((-2.62, -2.4, 1.13)), Vector((-2.72, -2.0, 1.13))
for f in range(0, N + 2):
    u = (f - 1) / (N - 1)
    w = u + .12 * math.sin(2 * math.pi * u) / (2 * math.pi) * -1
    p = a.lerp(b, w)
    t = look_a.lerp(look_b, w)
    cam.location = p
    q = (t - p).to_track_quat('-Z', 'Y')
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = q
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_quaternion', frame=f)
try:
    import objects, tremble
    print(tremble.bake(cam, frames=N, seed=11, preset='handheld', strength=.35)['say'][:120])
except Exception as e:
    print('no hand', e)
R, C = sc.render, sc.cycles
R.resolution_x, R.resolution_y, R.resolution_percentage = 1280, 720, 100
C.samples = 64
C.use_adaptive_sampling = True
C.adaptive_threshold = .03
C.use_denoising = True
C.denoiser = 'OPENIMAGEDENOISE'
R.use_motion_blur = True
R.motion_blur_shutter = .5
R.image_settings.file_format = 'PNG'
R.image_settings.color_mode = 'RGB'
R.image_settings.color_depth = '16'
R.use_persistent_data = True
R.use_simplify = True
C.texture_limit_render = '2048'
sc['credit'] = room.credit('AI57_009')
sc.view_settings.look = 'High Contrast'
sc.view_settings.exposure += .35
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=False)
print('SAVED %s %.0f s' % (OUT, time.time() - T0))
sys.stdout.flush()
os._exit(0)
