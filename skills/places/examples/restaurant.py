"""Lunch time: six people in the sunny restaurant. The same way as the example lounge; read that one first.

    python kit.py run restaurant -- RESTAURANT.blend [--moves FOLDER]          then film it like the lounge

It shows besides: one movement used by several people (another start), a waitress who walks through the room, chairs
that are pulled back a little for those who sit on them, plates that leave where hands come. Nobody is nearer than 6
m: in bright daylight people out of code look like a game when they are close.

The room is Evermotion's (CC BY 4.0): room.credit("AI57_010") has to stand in the description of the film.
"""

# kit: runs=blender needs=room-restaurant,nanolize card=no

import sys, os, math, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, numpy as np, room, people, moves
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]
opt = lambda n, d: type(d)(A[A.index(n) + 1]) if n in A else d
# a folder with movements of your own; without it the ones of the skill people
MOVES = opt('--moves', '')
T0 = time.time()
N = 192
OUT = os.path.abspath(A[0])
r = room.enter('AI57_010')
sc = r.scene
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, N
P = {}
find = lambda n: os.path.join(os.path.abspath(MOVES), n + '.bvh') if MOVES else n


def on(name, chair, clip, frame=1, back=.05, drink=False, **who):
    """somebody at a table: the chair is pulled back until the edge of the table is 24 cm before the middle of the
    seat, the hands lie on the table; drink = gets a glass from the shelf and drinks once"""
    s = room.seat(chair)
    e = room.edge(s)
    pull = max(0, .24 - e['gap'])
    f = Vector((*s['look'], 0))
    [setattr(o, 'location', o.location - f * pull) for o in room.group(chair)]
    at = (s['at'][0] - f.x * (back + pull), s['at'][1] - f.y * (back + pull), s['height'] - .46)
    p = people.make(name, **who)
    m = moves.made(p, clip, frame=frame, at=at, turn=s['turn'])
    moves.above(p, e['z'], N)
    keep = []
    if drink:
        sc.frame_set(frame + 67)
        h = moves.palm(p, 'Right')
        keep = [min((n for n in room.find('Glasses') if n not in GLASS),
                key=lambda n: (Vector(np.mean(room.box(bpy.data.objects[n]), 0)) - h).length)]
        GLASS.update(keep)
        moves.hold(p, keep, frame + 67, frame + 149, on=e['z'])
    W = []
    with moves.bones_only():
        for q in range(1, N + 1, 6):
            sc.frame_set(q)
            W += [tuple(p.rig.matrix_world @ v) for S in ('Left',
                    'Right') for v in (people.bone(p, S + 'HandMiddle3').tail, people.bone(p, S + 'Hand').head,
                    (people.bone(p, S + 'Hand').head + people.bone(p, S + 'ForeArm').head) / 2)]
    P[name] = p
    print('SITS %s on %s: seat %.2f m, size %.3f, chair pulled back %.2f m, table %.2f m, away: %s' % (name, chair,
            s['height'], m['k'], pull, e['z'], room.clear(W, keep=set(GLASS))))
    return p, m


GLASS = set()
talk, listen, talk2, listen2 = (find(n) for n in ('talk_at_table', 'listen_at_table', 'talk_at_table_2',
        'listen_at_table_2'))
# nobody nearer than 6 m: in bright daylight our people look like a game when they are close (tried: a waitress who came
# up to 3 m, a couple at the round table in front)
C = room.find('ChairB') + room.find('ChairC')
pick = lambda x, y: min(C, key=lambda n: math.hypot(room.seat(n)['at'][0] - x, room.seat(n)['at'][1] - y))
eva, _ = on('Eva', pick(-1.55, -6.55), listen2, frame=-10, drink=True, years=52, sex='f', height=1.68,
    clothes='female_casualsuit01', shirt='sky', trousers='dark', shoes='shoes04', hair='bob02', hair_colour='brown')
tom, _ = on('Tom', pick(-.75, -6.55), talk, years=33, sex='m', height=1.76, clothes='male_casualsuit04',
    shirt='olive', trousers='khaki', shoes='shoes04', hair='short02', hair_colour='dark')
rae, _ = on('Rae', pick(-1.55, -5.55), listen, frame=-6, drink=True, years=63, sex='f', height=1.68,
    clothes='female_casualsuit01', shirt='wine', trousers='grey', shoes='shoes04', hair='bob01')
lea, _ = on('Lea', pick(-4.3, -4.95), listen, years=29, sex='f', height=1.68, clothes='female_casualsuit01',
    shirt='sand', trousers='jeans', shoes='shoes04', hair='ponytail01', hair_colour='dark')
kim, _ = on('Kim', pick(-3.65, -4.0), talk2, frame=-8, years=48, sex='m', height=1.75, look='asian',
    clothes='male_casualsuit04', shirt='navy', trousers='dark', shoes='shoes04', hair='short03', hair_colour='black')
mia = people.make('Mia', years=24, sex='f', height=1.70, look={'caucasian': .5, 'african': .5},
    clothes='female_casualsuit01', shirt='black', trousers='black', shoes='shoes04', hair='ponytail01',
    hair_colour='dark')
mw = moves.walk(mia, [(-2.56, -5.8), (-2.76, -3.6), (-2.94, -.6), (-2.70, 2.7)], frame=1, pace=.84, phase=.1,
    seconds=(N + 6) / 24)
print('STEPS', mw['steps'])
cam = bpy.data.objects.new('CAMERA', bpy.data.cameras.new('CAMERA'))
sc.collection.objects.link(cam)
sc.camera = cam
c = cam.data
c.sensor_width = 36
c.lens = 32
c.clip_start = .05
c.dof.use_dof = False
a, b = Vector((-1.05, -13.35, 1.42)), Vector((-1.38, -12.95, 1.40))
la, lb = Vector((-1.75, -6.0, 1.02)), Vector((-1.85, -6.0, 1.02))
for f in range(0, N + 2):
    u = (f - 1) / (N - 1)
    w = u - .12 * math.sin(2 * math.pi * u) / (2 * math.pi)
    p = a.lerp(b, w)
    q = (la.lerp(lb, w) - p).to_track_quat('-Z', 'Y')
    cam.location = p
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = q
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_quaternion', frame=f)
try:
    import objects, tremble
    print(tremble.bake(cam, frames=N, seed=5, preset='handheld', strength=.35)['say'][:120])
except Exception as e:
    print('no hand', e)
R, C_ = sc.render, sc.cycles
R.resolution_x, R.resolution_y, R.resolution_percentage = 1280, 720, 100
C_.samples = 64
C_.use_adaptive_sampling = True
C_.adaptive_threshold = .03
C_.use_denoising = True
C_.denoiser = 'OPENIMAGEDENOISE'
R.use_motion_blur = True
R.motion_blur_shutter = .5
R.image_settings.file_format = 'PNG'
R.image_settings.color_mode = 'RGB'
R.image_settings.color_depth = '16'
R.use_persistent_data = True
R.use_simplify = True
C_.texture_limit_render = '2048'
sc['credit'] = room.credit('AI57_010')
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=False)
print('SAVED %s %.0f s' % (OUT, time.time() - T0))
sys.stdout.flush()
os._exit(0)
