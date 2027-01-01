"""Films a woman who walks her dog along an American sidewalk, then the dog alone, closer, waiting on its leash.

To copy from for somebody with a dog on a leash: 12.7 s, two shots, clothes that fold, steps and paws for the sound.
W = a folder for this film.

    python kit.py run dog_walk -- set W                      the place: sidewalk, lawn, fence, trees, sky (10 s; the
                                                             very first time a minute)
    python kit.py run dog_walk -- cast W walk                woman, dog, leash into the place (25 s); the same with sit
    python kit.py run cloth_solve W/walk_ann.npz             her clothes (100 s on the card; W/sit_ann.npz 30 s)
    python kit.py run dog_walk -- preview W walk             the movement in grey, no card (90 s): look at it before the
                                                             long part
    python kit.py run dog_walk -- render W walk 60 170 110 1920 72       single finished pictures: first, last, step,
                                                             width, samples
    python kit.py run room_film W/walk.blend -- W/light_walk 30          the film as pure light, 30 minutes at a time:
                                                             walk 192 pictures of 10 s, sit 112 of 20 s (RTX 3090)
    python kit.py run develop W/light_walk W/walk.mp4 --greens .8 --camera --ev .1
    python kit.py run dog_walk_sound W ...                   the sound, see there

x along the sidewalk to the right, y away from the camera, z up. The sidewalk lies at y = -.75 to .75.
Names for the description of such a film: dog.CREDIT. The recorded dog movements: only for films without money.
"""

# kit: runs=blender needs=mpfb,makehuman-assets,nanolize,shiba,dog-motion,physika card=optional
# from=shiba,ai4animation,mpfb,cmu-mocap

import sys, os, time, json, math

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, numpy as np
from mathutils import Vector, Matrix
A = sys.argv[sys.argv.index('--') + 1:]
MODE, W = A[0], os.path.abspath(A[1]).replace('\\', '/')
os.makedirs(W, exist_ok=True)
T0 = time.time()
sc = bpy.context.scene
SLAB = .035
FPS = 24


def say(*a):
    print('DOGWALK %5.1f s ' % (time.time() - T0), *a)
    sys.stdout.flush()


OX = 2.3  # where the dog sits: in the sun, not under the tree
CAMS = dict(walk=dict(at=(.35, -6.5, 1.48), to=[(1, (-2.35, 0, .80)), (192, (2.75, 0, .80))], lens=42, f=11,
        focus=6.3, hand=.30),
    sit=dict(at=(OX - .28, -2.80, .52), to=[(1, (OX - .10, -.05, .295)), (132, (OX - .07, -.05, .300))], lens=75,
        f=11, focus=2.7, hand=.35))
EV = 14.25


def camera(name):
    q = CAMS[name]
    c = bpy.data.objects.get('CAMERA_' + name) or bpy.data.objects.new('CAMERA_' + name,
        bpy.data.cameras.new('CAMERA_' + name))
    c.name in sc.collection.objects or sc.collection.objects.link(c)
    c.data.lens = q['lens']
    c.data.clip_start = .02
    c.data.clip_end = 400
    c.location = q['at']
    c.rotation_mode = 'XYZ'
    (f0, p0), (f1, p1) = q['to']
    for f in range(f0 - 2, f1 + 3):
        u = (f - f0) / (f1 - f0)
        w = Vector(p0).lerp(Vector(p1), u)
        c.rotation_euler = (w - Vector(q['at'])).to_track_quat('-Z', 'Y').to_euler()
        c.keyframe_insert('rotation_euler', frame=f)
    return c


def calm(o, colour=None, share=.6, grey=None):
    """takes painted folds and patches out of the colour picture of a piece of clothing. colour + share: towards
    one colour; grey = (saturation, brightness)"""
    for s in o.material_slots:
        if not s.material or not s.material.use_nodes:
            continue
        s.material = s.material.copy()
        T = s.material.node_tree
        for n in [n for n in T.nodes if n.type == 'BSDF_PRINCIPLED']:
            i = n.inputs['Base Color']
            if not i.is_linked:
                continue
            a = i.links[0].from_socket
            if grey:
                h = T.nodes.new('ShaderNodeHueSaturation')
                h.inputs['Saturation'].default_value, h.inputs['Value'].default_value = grey
                T.links.new(a, h.inputs['Color'])
                T.links.new(h.outputs[0], i)
            else:
                x = T.nodes.new('ShaderNodeMix')
                x.data_type = 'RGBA'
                x.inputs[0].default_value = share
                T.links.new(a, x.inputs[6])
                x.inputs[7].default_value = (*colour, 1)
                T.links.new(x.outputs[2], i)


def place():
    import garden_base as gb, lawn, leaves, sky_for_sun, stains
    for o in list(sc.objects):
        bpy.data.objects.remove(o)
    sc.render.engine = 'CYCLES'
    sc.render.fps = FPS
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    K = sky_for_sun.light(sc, 31, 246, sky_lux=17000, clouds=2.3)
    cams = [camera(n) for n in CAMS]
    sc.camera = cams[0]
    S = [stains.Sheet('W_SLAB%d' % i, 'slab', 6.0, 1.5, px=700, seed=4 + 5 * i,
            joints=dict(x=[1.5, 3.0, 4.5], y=[])) for i in (0, 1)]
    for i, s in enumerate(S):
        s.cause('lane', way=[(0, .72), (3, .80), (6, .74)], width=.8).cause('edge', side='y0',
            of='lawn').cause('edge', side='y1', of='lawn').cause('tree', n=7 + 3 * i)
    S[0].cause('crack', a=(1.5, .5), b=(2.6, 1.5))
    S[1].cause('crack', a=(4.5, 1.1), b=(5.2, 0))
    slabs = [s.slab(thick=.12) for s in S]
    things = []
    for i, x in enumerate((-12, -6, 0, 6)):
        o = slabs[i % 2] if i < 2 else slabs[i % 2].copy()
        i < 2 or sc.collection.objects.link(o)
        turn = i >= 2
        o.rotation_euler = (0, 0, math.pi if turn else 0)
        o.location = (x + 6 * turn, -.75 + 1.5 * turn, SLAB)
        things.append(lawn.thing('slab', gb.box(x, -.75, x + 6, .75), top=SLAB))
    say('sidewalk')
    F = [stains.Sheet('W_FENCE%d' % i, 'boards', 2.38, 1.83, px=560, seed=5 + i).cause('rails',
            y=(.25, .95, 1.62)).cause('soil').cause('top') for i in (0, 1, 2)]
    for i in range(12):
        P = F[(i * 2 + i // 3) % 3]
        x = -14.4 + 2.40 * i
        for o in P.fence():
            o.location = (x, 4.70, .03)
        things.append(lawn.thing('fence', gb.box(x, 4.67, x + 2.40, 4.72), top=.05))
        things += [lawn.thing('post', gb.box(x + a - .045, 4.70 + b - .045, x + a + .045, 4.70 + b + .045),
                top=1.8) for a, b in P.posts]
    say('fence')
    L = lawn.grow(gb.box(-12, -3.6, 12, 5.0), things, cams=cams, width=1920, seed=11, clover=.38, weeds=.45)
    leaves.litter(L, 'fallen', per_m2=.8, seed=3)
    g = gb.rng(5, 'on the walk')
    spots = [(float(g.uniform(-7, 8)), float(g.choice([-1, 1]) * g.uniform(.35, .72))) for _ in range(14)]
    # none in front of the sitting dog: near by one sees that they stand on their tips
    leaves.lay('fallen', [q for q in spots if abs(q[0] - OX) > 1.0], SLAB, seed=8, tilt=.03, sink=.004)
    for i, (n, x, y, h,
        r) in enumerate((('maple', -7.6, 8.2, 7.4, 2.6), ('beech', -3.2, 9.6, 8.6, 2.9),
            ('maple', 1.4, 8.6, 7.0, 2.5), ('maple', 5.6, 9.4, 8.4, 2.9), ('beech', 10.2, 8.8, 7.6, 2.7),
            ('beech', -12.4, 10.5, 8.0, 2.9), ('maple', 14.8, 9.8, 8.2, 2.8), ('maple', -16.8, 9.4, 7.6, 2.8),
            ('maple', -10.6, -4.6, 7.2, 2.5))):
        leaves.crown(n, (x, y, 0), h, r, seed=70 + i)
    c = sc.cycles
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 10, 4, 3, 8, 8
    c.sample_clamp_indirect = 40
    say('trees')
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=W + '/set.blend', compress=False)
    say('saved', round(os.path.getsize(W + '/set.blend') / 1e6), 'MB')


def light(cam):
    import real_light as rl
    q = CAMS[cam]
    sc.camera = bpy.data.objects['CAMERA_' + cam]
    r = rl.camera(sc, sc.camera, ev=EV, kelvin=5400, lens=q['lens'], f=q['f'], focus=q['focus'])
    sc.camera.data.dof.use_dof = False
    say(r['say'])
    return r


def shaken(name, last):
    """held by hand, very quietly"""
    import objects, tremble
    say('camera',
        tremble.bake(bpy.data.objects['CAMERA_' + name], frames=last + 2, seed=dict(walk=5, sit=9)[name],
            preset='handheld', strength=CAMS[name]['hand'])['say'][:160])


def cast(shot):
    bpy.ops.wm.open_mainfile(filepath=W + '/set.blend')
    globals().update(sc=bpy.context.scene)
    sc.render.fps = FPS
    import dog, people, moves, cloth
    [camera(n) for n in CAMS]
    p = people.make('Ann', years=34, sex='f', clothes='female_casualsuit01', shirt='sky', trousers='denim',
        shoes='shoes02', hair='ponytail01', height=1.66)
    d = dog.make('Rex')
    calm(p.parts['shoes'], grey=(.12, 1.9))
    say('woman and dog')
    if shot == 'walk':
        first, last = 1, 192
        r = moves.walk(p, [(-6.55, .28), (8.0, .28)], frame=-29, seconds=9.6, z=SLAB, pace=1.0, phase=.1)
        v = r['speed']
        hips = {}
        with moves.bones_only():
            for f in range(-35, last + 8):
                sc.frame_set(f)
                b = people.bone(p, 'Hips')
                hips[f] = p.rig.matrix_world @ b.head
        # her right hand, elbow bent
        hand = lambda f: Vector((hips[int(f)].x + .20 + .012 * math.sin(f * .52), hips[int(f)].y - .255,
                SLAB + 1.00 + .012 * math.sin(f * .52 + 1)))
        moves.grip(p, 'Right', hand, range(-29, last + 1), blend=0)
        people.fist(p, 'Right')
        x0 = hips[1].x + .62
        w = dog.go(d, 'trot', [(x0, -.24), (x0 + 12, -.20)], frame=1, seconds=last / FPS + .1, speed=v * .975,
            before=4, phase=.3, ground=lambda x, y: SLAB)
        say('dog', {k: q for k, q in w.items() if k != 'lands'})
        json.dump(dict(dog=w['lands'], woman=r['steps'], speed=v), open(W + '/walk_steps.json', 'w'),
            default=lambda v: v.tolist() if hasattr(v, 'tolist') else str(v))
        s = cloth.sew(p, -29, last, W + '/walk_ann.npz')
    else:
        first, last = 1, 112
        p.rig.location = (OX + 1.02, .22, p.rig.location.z + SLAB)
        p.rig.rotation_euler = (0, 0, math.radians(-24))
        people.stand(p, seed=3, frames=last + 8)
        dog.act(d, 'sitting', at=(OX + .02, -.02, SLAB), turn=-66, frame=-3, last=last + 4, start=30, mouth='closed')
        bpy.context.view_layer.update()
        hip = p.rig.matrix_world @ people.bone(p, 'Hips').head
        f_ = Vector((-math.sin(math.radians(24)), -math.cos(math.radians(24)), 0))
        r_ = Vector((f_.y, -f_.x, 0))
        moves.grip(p, 'Right',
            lambda f: Vector((hip.x, hip.y, SLAB + .93)) + f_ * .20 + r_ * .25
            + Vector((0, 0, .004 * math.sin(f * .09))), range(1, last + 5), blend=4)
        people.fist(p, 'Right')
        s = cloth.sew(p, first, last, W + '/sit_ann.npz')
    calm(s.parts['trousers'], (.060, .125, .235), .66)
    palm = {}
    with moves.bones_only():
        for f in range(-3, last + 5):
            sc.frame_set(f)
            palm[f] = np.array(moves.palm(p, 'Right'))
    dog.collar(d)
    dog.leash(d, lambda f: palm[int(f)] + [0, 0, -.01], '%s/%s_leash.pc2' % (W, shot),
        length=1.14 if shot == 'walk' else None, side=(0, 1, 0))
    shaken(shot, last)
    say('leash %.2f m for a way of up to %.2f m, lowest %.2f' % (d.leash_length,
            np.linalg.norm(d.leash_way[:, 0] - d.leash_way[:, -1], axis=1).max(), d.leash_way[..., 2].min()))
    sc.frame_start, sc.frame_end = first, last
    light(shot)
    settings(spp=72 if shot == 'walk' else 96)
    sc.view_layers[0].cycles.denoising_store_passes = False
    sc.cycles.denoising_prefilter = 'ACCURATE'
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath='%s/%s.blend' % (W, shot), compress=False)
    say('saved')
    s and print('NOW', s.file if hasattr(s, 'file') else s)


def settings(width=1920, spp=72):
    r, c = sc.render, sc.cycles
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, width * 9 // 16, 100
    c.samples = spp
    c.use_adaptive_sampling = True
    c.adaptive_threshold = .02
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    r.use_simplify = True
    c.texture_limit_render = '4096'
    r.use_motion_blur = True
    r.motion_blur_shutter = .5
    r.use_persistent_data = True


def preview(shot, step=1):
    """the movement only, grey and quick, no graphics card"""
    bpy.ops.wm.open_mainfile(filepath='%s/%s.blend' % (W, shot))
    globals().update(sc=bpy.context.scene)
    sc.camera = bpy.data.objects['CAMERA_' + shot]
    r = sc.render
    r.engine = 'BLENDER_WORKBENCH'
    s = sc.display.shading
    s.light = 'STUDIO'
    s.color_type = 'MATERIAL'
    s.show_cavity = True
    s.show_shadows = True
    r.resolution_x, r.resolution_y, r.resolution_percentage = 640, 360, 100
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.exposure = 0
    sc.view_settings.look = 'None'
    r.use_motion_blur = False
    for o in bpy.data.objects:
        if o.type == 'CURVES' or any(k in o.name for k in ('LAWN', 'CROWN', 'crown', 'LITTER', 'maple', 'beech')):
            o.hide_render = True
            o.hide_viewport = True
    for m in bpy.data.materials:
        n = m.name.lower()
        m.diffuse_color = (.75, .42, .18, 1) if 'shiba_skin' in n else (.02, .02, .02, 1) if 'eye' in n else (.5, .05,
            .05, 1) if 'collar' in n else (.05, .05, .06, 1) if 'leash' in n else (.45, .45, .44,
            1) if 'slab' in n else (.45, .36, .28, 1) if 'fence' in n else m.diffuse_color
    os.makedirs('%s/%s_grey' % (W, shot), exist_ok=True)
    for f in range(sc.frame_start, sc.frame_end + 1, step):
        sc.frame_set(f)
        r.filepath = '%s/%s_grey/%04d.png' % (W, shot, f)
        bpy.ops.render.render(write_still=True)
    say('preview', shot)


def render(shot, a, b, step, width, spp, tag=''):
    bpy.ops.wm.open_mainfile(filepath='%s/%s.blend' % (W, shot))
    globals().update(sc=bpy.context.scene)
    light(shot)
    settings(width, spp)
    r, c = sc.render, sc.cycles
    q = bpy.context.preferences.addons['cycles'].preferences
    q.compute_device_type = 'OPTIX'
    q.get_devices()
    [setattr(x, 'use', x.type == 'OPTIX') for x in q.devices]
    c.device = 'GPU'
    c.denoising_use_gpu = True
    r.image_settings.file_format = 'PNG'
    os.makedirs('%s/%s_%d' % (W, shot, width), exist_ok=True)
    if os.environ.get('PIECE'):
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_min_y, r.border_max_x, r.border_max_y = [float(v)
            for v in os.environ['PIECE'].split(',')]
        tag = '_piece'
    for f in range(a, b + 1, step):
        o = '%s/%s_%d%s/%04d.png' % (W, shot, width, tag, f)
        if os.path.isfile(o):
            continue
        t = time.time()
        sc.frame_set(f)
        r.filepath = o
        bpy.ops.render.render(write_still=True)
        print('PICTURE %s %d %.1f s' % (shot, f, time.time() - t))
        sys.stdout.flush()


if MODE == 'set':
    place()
elif MODE == 'cast':
    cast(A[2])
elif MODE == 'preview':
    preview(A[2], int(A[3]) if len(A) > 3 else 1)
elif MODE == 'render':
    render(A[2], *[int(x) for x in A[3:8]])
sys.stdout.flush()
os._exit(0)
