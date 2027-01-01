"""Are the faults of a film found, and only those? For shots_measure, shots_check and film_pages.

A tiny film of two heads, a board, a car and a sun, with 17 faults built in on purpose, is measured in Blender and
checked; then a small film is made in which every shot has its own brightness, and the pages have to show the right
pictures.

    python kit.py test test_shots             20 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=python needs=blender

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

sys.dont_write_bytecode = True
CHECK, PAGES = (moviekit.skill('camera', 'scripts', n) for n in ('shots_check.py', 'film_pages.py'))
# shot: the words that have to appear among its findings (A or B); every other finding of a shot is a false alarm
WANT = {
    'clean': [],
    'board': ["Anna's mouth cannot be seen", 'covered by board'],
    'arm': ["Ben's eyes cannot be seen", 'covered by own'],
    'profile': ['Anna is seen in strict profile'],
    'edge': ["left edge of the picture cuts through Anna's face"],
    'fast': ['sweeps too fast'],
    'blur': ['background is blurred'],
    'rest': [],
    'jump': ['can look like a jump'],
    'line': ['change sides'],
    'gone': ['Ben could be seen in line; the same place is in this picture (middle), and nobody is there'],
    'back': [],
    'swapped': ['they have changed places'],
    'behind': [],
    'car1': [],
    'car2': ['car goes to the left'],
    'beside': [],
    'noon': [],
    'dusk': ['the sun stands'],
    'holds1': [],
    'empty_hand': ['Anna holds guitar'],
    'holds2': [],
    'words': ["Anna's mouth lies in the strip of the words"],
    'chin': [],
    'lip': ["the words reach over Anna's lower lip"],
    'bag1': [],
    'bag2': ['the bag stood beside Ben at the end of bag1 (0.4 m) and now stands 1.6 m away, beside Anna'],
    'bag3': [],
    'bag4': ['the bag stood beside Anna in bag3; Anna is still there, the bag is not'],
    'bag5': [],
    'bag6': [],
    'bag7': [],
}


def scene(out):
    import bpy, shots_measure
    from mathutils import Vector, Matrix
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    O = lambda n, d=None: (sc.collection.objects.link(o := bpy.data.objects.new(n, d)), o)[1]

    def ball(n, r, at):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=at, segments=24, ring_count=12)
        o = bpy.context.object
        o.name = n
        return o

    def box(n, size, at):
        bpy.ops.mesh.primitive_cube_add(size=1, location=at)
        o = bpy.context.object
        o.name = n
        o.scale = size
        return o
    H = {n: ball(n + '_head', 0.12, (x, 0, 1.6)) for n, x in (('Anna', -0.4), ('Ben', 0.4))}
    arm = box('Ben_arm', (0.3, 0.05, 0.12), (0.4, -9, 1.62))
    board = box('board', (0.3, 0.02, 0.12), (-0.4, 9, 0))
    box('floor', (40, 40, 0.1), (0, 0, -0.05))
    car = box('car', (4, 1.6, 1.4), (0, 30, 0.7))
    guitar = box('guitar', (0.3, 0.1, 0.9), (-0.4, -0.2, 1.0))
    guitar.hide_render = True
    bag = box('bag', (0.35, 0.16, 0.26), (0.8, 0, 0.13))
    bag.hide_render = True
    sun = O('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 3
    cam = O('cam', bpy.data.cameras.new('cam'))
    cam.data.sensor_width = 36
    ad = bpy.data.armatures.new('rig')
    rig = O('Anna_rig', ad)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    b = ad.edit_bones.new('hand.R')
    b.head, b.tail = (0, 0, 1), (0, 0, 1.1)
    bpy.ops.object.mode_set(mode='OBJECT')

    def person(n):
        o = H[n]
        return shots_measure.Person(n,
            lambda: (o.matrix_world.translation.copy(), -(o.matrix_world.to_3x3().col[1]).normalized(),
                Vector((0, 0, 1)), 0.12), [o.name] + (['Ben_arm'] if n == 'Ben' else []), 1.72, None,
            rig if n == 'Anna' else None)
    M = shots_measure.Film(24, title='faults')
    at = [0]

    def shot(sid, eye, to, lens=50, who=('Anna', 'Ben'), end=None, n=48, place='room', **k):
        f0 = at[0]
        at[0] += n
        cam.animation_data_clear()
        cam.rotation_mode = 'QUATERNION'
        for f, (e, t) in ((f0, (eye, to)), (f0 + n - 1, end or (eye, to))):
            cam.location = e
            cam.rotation_quaternion = (Vector(t) - Vector(e)).to_track_quat('-Z', 'Y')
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_quaternion', frame=f)
        cam.data.lens = lens
        M.shot(sid, sc, cam, f0, f0 + n, [person(w) for w in who], {'car': car} if 'car' in sid else {}, None, place,
            props={'bag': bag})
    wide = lambda sid, x=0.0, **k: shot(sid, (x, -4, 1.7), (0, 0, 1.45), 50, **k)
    wide('clean')
    board.location = (-0.4, -0.35, 1.55)
    shot('board', (-0.5, -2.2, 1.6), (-0.2, 0, 1.55), 50)
    board.location = (0, 90, 0)
    arm.location = (0.4, -0.3, 1.62)
    shot('arm', (0.9, -2.0, 1.7), (0.25, 0, 1.58), 60)
    arm.location = (0, 95, 0)
    H['Anna'].rotation_euler = (0, 0, math.radians(90))
    shot('profile', (-0.4, -1.7, 1.6), (-0.4, 0, 1.6), 60, who=('Anna',), place='p2')
    H['Anna'].rotation_euler = (0, 0, 0)
    shot('edge', (0.05, -2.4, 1.6), (0.47, 0, 1.55), 50, place='p3')
    shot('fast', (0, -6, 1.6), (-0.5, 0, 1.6), 50, end=((0, -6, 1.6), (2.4, 0, 1.6)), place='p4', who=('Anna',))
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = 3.2
    cam.data.dof.aperture_fstop = 1.8
    shot('blur', (-0.1, -3.2, 1.65), (0, 0, 1.55), 85, place='p5')
    cam.data.dof.use_dof = False
    wide('rest', 0.6)
    shot('jump', (0.85, -3.85, 1.7), (0, 0, 1.45), 50)
    H['Ben'].rotation_euler = H['Anna'].rotation_euler = (0, 0, math.pi)
    shot('line', (0.3, 4, 1.7), (0, 0, 1.45), 50)
    H['Ben'].rotation_euler = H['Anna'].rotation_euler = (0, 0, 0)
    H['Ben'].hide_render = True
    shot('gone', (-2.6, -2.6, 2.0), (0, 0, 1.45), 45, who=('Anna',))
    H['Ben'].hide_render = False
    wide('back')
    H['Ben'].location.x, H['Anna'].location.x = -0.4, 0.4
    wide('swapped', 0.9)
    H['Ben'].location.x, H['Anna'].location.x = 0.4, -0.4
    board.location = (0.0, -0.3, 1.5)
    shot('behind', (0, -1.4, 1.62), (0, 0, 1.6), 24, place='far')
    board.location = (0, 90, 0)
    for sid, x0, x1 in (('car1', -3, 3), ('car2', 3, -3)):
        f = at[0]
        car.animation_data_clear()
        car.location = (x0, 14, 0.7)
        car.keyframe_insert('location', frame=f)
        car.location = (x1, 14, 0.7)
        car.keyframe_insert('location', frame=f + 47)
        shot(sid, (0, -4, 1.7 if sid == 'car1' else 2.6), (0, 14, 0.9), 40, who=(), place='street ' + sid)
    f = at[0]
    car.location = (-3, 14, 0.7)
    car.keyframe_insert('location', frame=f)
    car.location = (3, 14, 0.7)
    car.keyframe_insert('location', frame=f + 47)
    wheel = box('wheel', (0.9, 0.1, 0.9), (0, 0, 0))
    wheel.parent = car
    wheel.matrix_parent_inverse = Matrix()
    wheel.scale = (0.25, 0.08, 0.6)
    wheel.location = (0, -0.6, 0)
    wheel.keyframe_insert('rotation_euler', frame=f)
    wheel.rotation_euler = (0, 12, 0)
    wheel.keyframe_insert('rotation_euler', frame=f + 47)
    shot('beside', (-3, 9, 1.2), (-3, 14, 0.7), 40, who=(), end=((3, 9, 1.2), (3, 14, 0.7)), place='street 3')
    car.animation_data_clear()
    car.location = (0, 60, 0.7)
    shot('noon', (-3, -5, 2.5), (0, 0, 1), 35, who=(), place='yard')
    sun.rotation_euler = (math.radians(60), 0, 0)
    shot('dusk', (3, -5, 2.5), (0, 0, 1), 35, who=(), place='yard')
    guitar.parent, guitar.parent_type, guitar.parent_bone, guitar.hide_render = rig, 'BONE', 'hand.R', False
    shot('holds1', (-1.6, -3.0, 1.7), (-0.4, 0, 1.4), 50, who=('Anna',), place='stage')
    guitar.hide_render = True
    shot('empty_hand', (1.2, -2.4, 1.9), (-0.4, 0, 1.5), 60, who=('Anna',), place='stage 2')
    guitar.hide_render = False
    shot('holds2', (-0.4, -5, 1.4), (-0.4, 0, 1.2), 50, who=('Anna',), place='stage 3')
    # words over the mouth; words only over the neck
    guitar.hide_render = True
    shot('words', (-0.4, -2.0, 1.6), (-0.4, 0, 1.93), 50, who=('Anna',), place='low')
    shot('chin', (0.8, -1.6, 1.6), (-0.4, 0, 1.80), 50, who=('Anna',), place='low 2')
    # words over the lower lip only; then a bag that jumps from one to the other at a cut, and one that is gone
    shot('lip', (-0.4, -2.0, 1.6), (-0.4, 0, 1.823), 50, who=('Anna',), place='low 3')
    H['Anna'].location.x = -0.8
    bag.hide_render = False
    shot('bag1', (0.5, -5, 1.6), (0, 0, 0.9), 35, place='kerb')
    bag.location.x = -1.2
    shot('bag2', (-1.5, -4.0, 1.8), (-0.1, 0, 0.9), 32, place='kerb')
    shot('bag3', (0.9, -5, 1.6), (0, 0, 0.9), 35, place='kerb')
    bag.hide_render = True
    shot('bag4', (-1.5, -4.0, 1.8), (-0.1, 0, 0.9), 32, place='kerb')
    shot('bag5', (0.9, -5, 1.6), (0, 0, 0.9), 35, place='kerb')
    # said once is enough; and in bag7 she has it in her hand
    bag.hide_render = False
    shot('bag6', (-1.5, -4.0, 1.8), (-0.1, 0, 0.9), 32, place='kerb')
    bag.hide_render = True
    mine = box('small_bag', (0.2, 0.1, 0.2), (0, 0, 0))
    mine.parent, mine.parent_type, mine.parent_bone = rig, 'BONE', 'hand.R'
    shot('bag7', (0.9, -5, 1.6), (0, 0, 0.9), 35, place='kerb')
    M.write(out)
    # the way for a .blend file: cuts are markers with cameras, named "shot@place"
    for k, n in enumerate(('a@room', 'b@yard', 'c@room')):
        c = O('cam_' + n, bpy.data.cameras.new(n))
        c.location, c.rotation_euler = (3 * k, -4, 1.7), (math.radians(85), 0, 0)
        sc.timeline_markers.new(n, frame=1 + 24 * k).camera = c
    sc.frame_start, sc.frame_end = 1, 72
    shots_measure.blend(argparse.Namespace(who='', things='', props='', ground='', only='a,c', out=out + '.markers'))


if 'bpy' in sys.modules or '--inside' in sys.argv:
    scene(sys.argv[-1])
else:
    B, FF = moviekit.tool("blender"), moviekit.tool("ffmpeg")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        q = os.path.join(d, 'shots.json')
        r = subprocess.run([B, '-b', '--factory-startup', '-t', '2', '-P', os.path.abspath(__file__), '--',
                '--inside', q], capture_output=True, text=True, encoding='utf-8', errors='replace',
            env={**os.environ, 'CUDA_VISIBLE_DEVICES': '-1', 'PYTHONUTF8': '1'})
        if not os.path.exists(q):
            sys.exit('Blender failed:\n' + '\n'.join((r.stdout + r.stderr).splitlines()[-15:]))
        t = subprocess.run([sys.executable, CHECK, q, '--json', os.path.join(d, 'f.json'),
                '--text', '0.13', *sys.argv[1:]], capture_output=True, text=True, encoding='utf-8',
            env={**os.environ, 'PYTHONUTF8': '1'})
        F = json.load(open(os.path.join(d, 'f.json'),
                encoding='utf-8')) if t.returncode == 0 else sys.exit(t.stderr[-1500:])
        J = json.load(open(q, encoding='utf-8'))
        K = [(s['id'], s['place'], s['f0'], s['f1']) for s in json.load(open(q + '.markers', encoding='utf-8'))['shots']]
    bad = int(K != [('a', 'room', 1, 25), ('c', 'room', 49, 73)])
    print('TEST %s %-11s %s' % ('BAD' if bad else 'ok ', 'markers', K if bad else ''))
    # the page with all cuts, made from a film whose shots are dark and bright by turns: the last picture before the
    # cut on the left, the first one after it on the right
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        import numpy as np
        from PIL import Image
        q, film, page = (os.path.join(d, x) for x in ('shots.json', 'film.mp4', 'cuts.jpg'))
        json.dump(J, open(q, 'w'))
        V = np.concatenate([np.full((s['f1'] - s['f0'], 90, 160), 40 + 160 * (i % 2),
                    np.uint8) for i, s in enumerate(J['shots'])])
        subprocess.run([FF, '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s',
                '160x90', '-r', '24', '-i', '-', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p',
                film], input=V.tobytes(), check=True)
        subprocess.run([sys.executable, CHECK, q, '--film', film, '--sheet', page],
            capture_output=True, check=True, env={**os.environ, 'PYTHONUTF8': '1'})
        P = np.asarray(Image.open(page).convert('L'), float)
        wrong = [s['id'] for j, s in enumerate(J['shots'][1:])
            if any(abs(P[(y := 12 + j // 4 * 277) + 60:y + 100,
                        (x := 14 + j % 4 * 620 + k * 306) + 100:x + 200].mean() - 40 - 160 * ((j + k) % 2)) > 30
                for k in (0, 1))]
        bad += bool(wrong)
        print('TEST %s %-11s %s' % ('ok ' if not wrong else 'BAD', 'cut page',
                'wrong pictures at the cuts to ' + ', '.join(wrong[:6]) if wrong else ''))
        # film_pages.py: finds every cut to the picture, puts the right two side by side, shows the first and the last
        # picture of a shot
        V[:, :, :25] = 250 - V[:, 45:46, 80:81]
        C = [s['f0'] for s in J['shots'][1:]]
        subprocess.run([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray',
                '-s', '160x90', '-r', '24', '-i', '-', '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt',
                'yuv420p', film], input=V.tobytes(), check=True)
        run = lambda *x: subprocess.run([sys.executable, PAGES, film,
                os.path.join(d, 'p'), *x], capture_output=True, text=True, encoding='utf-8', check=True,
            env={**os.environ, 'PYTHONUTF8': '1'}).stdout
        said = [int(x) for x in re.findall(r'p(\d+) \(', run('cuts'))]
        json.dump(C, open(os.path.join(d, 'c.json'), 'w'))
        shade = lambda P, x, y: P[y - 20:y + 20, x - 40:x + 40].mean()
        wrong = [] if said == C else ['cuts found %d of %d, wrong %s' % (len(set(said) & set(C)), len(C),
                sorted(set(said) ^ set(C))[:4])]
        for how in ((), ('--cuts', os.path.join(d, 'c.json'))):
            run('cuts', *how)
            P = [np.asarray(Image.open(os.path.join(d, 'p_cuts_%d.jpg' % (k + 1))).convert('L'),
                    float) for k in range(-(-len(C) // 8))]
            wrong += ['wrong pictures at p%d%s' % (c,
                    ' with a list' if how else '') for j, c in enumerate(C)
                if any(abs(shade(P[j // 8], j % 2 * 1236 + 302 + k * 608,
                            j % 8 // 2 * 378 + 204) - 40 - 160 * ((j + k) % 2)) > 30 for k in (0, 1))][:3]
        run('shot', '--at', 'p%d' % (C[4] + 20), '--n', '4')
        P = np.asarray(Image.open(next(os.path.join(d, x) for x in os.listdir(d) if '_shot_' in x)).convert('L'),
            float)
        wrong += ['the shot page shows a neighbour'] if any(abs(shade(P, 515 + i % 2 * 1040,
                    290 + i // 2 * 589) - 40 - 160 * (5 % 2)) > 30 for i in range(4)) else []
        run('every', '--step', '2', '--from', '0:01')
        P = np.asarray(Image.open(os.path.join(d, 'p_every_1.jpg')).convert('L'), float)
        wrong += ['the page with one picture every 2 seconds is wrong'] if any(abs(shade(P, 302 + i % 4 * 612,
                    200 + i // 4 * 374) - 40 - 160 * (i % 2)) > 30 for i in range(16)) else []
        # four pictures of one shot, then the next
        run('shots')
        P = np.asarray(Image.open(os.path.join(d, 'p_shots_1.jpg')).convert('L'), float)
        wrong += ['the page with every shot in a row is wrong'] if any(abs(shade(P, 302 + i % 4 * 612,
                    200 + i // 4 * 374) - 40 - 160 * (i // 4 % 2)) > 30 for i in range(16)) else []
        for k in (1, 2):
            run('piece', '--at', 'p%d,p%d@0.3,0.2,0.5,0.6;p%d@0.4,0.3,0.3,0.6' % (C[0] - 1, C[0], C[2]))
        # right at a cut, two places at once, a second run beside the first
        P = np.asarray(Image.open(os.path.join(d, 'p_piece_2.jpg')).convert('L'), float)
        wrong += [] if [round((P[40:50, x:x + 30].mean() - 40) / 160) for x in (30, 120, 190)] == [0, 1,
            1] and os.path.exists(os.path.join(d, 'p_piece_1.jpg')) else ['pieces are wrong or overwritten']
        run('shot', '--at', 'p%d,p%d,p%d' % (C[6] - 1, C[6], C[6] + 5))
        wrong += [] if all(os.path.exists(os.path.join(d, 'p_shot_p%d.jpg' % q)) for q in (C[5],
                C[6])) else ['two shots of the same second share one page']
        bad += bool(wrong)
        print('TEST %s %-11s %s' % ('ok ' if not wrong else 'BAD', 'film pages', '; '.join(wrong)))
    for s, want in WANT.items():
        got = [f['text'] for f in F if f['shot'] == s and f['severity'] != 'C']
        miss = [w for w in want if not any(w in g for g in got)]
        extra = [g for g in got if not any(w in g for w in want)]
        bad += bool(miss or extra)
        print('TEST %s %-11s %s' % (('ok ', s, '') if not miss and not extra
                else ('BAD', s, '; '.join(['MISSED: ' + m for m in miss] + ['FALSE ALARM: ' + x for x in extra]))))
    print('ALL RIGHT: %d shots, every built-in fault found, no false alarm' % len(WANT) if not bad
        else 'WRONG: %d of %d points' % (bad, len(WANT) + 3))
    sys.exit(1 if bad else 0)
