"""Builds the furred Shiba for dog.py out of the free model "Animated Dog, Shiba Inu" by quander (CC BY 4.0).

    python kit.py run build_shiba                            once, 15 to 60 s on the processor; writes 140 MB into the
                                                             folder made/shiba of the store
    python kit.py run build_shiba -- hairs=.5 out=OTHER.blend           fewer hairs, another file

What it does: true size (39 cm at the shoulder), plain bone names, skin in one piece, real hairs instead of painted
ones (undercoat, guard hairs, bushy tail, ruff, trousers), dark dog eyes instead of round toy eyes, a wet nose, real
whiskers. The five movements of the model stay: standing, sitting, shake (gives paw), rollover, play_dead. Use it
through dog.py.

Change the coat here: length for every region (cm), direction (aim), colours (RED, SAND, CREAM, measured in photos of
real dogs: red : green : blue = 1 : .47 : .13 for the red coat, 1 : .82 : .56 for cream), numbers of hairs. It is also
the example for another animal: true size, regions out of the bone weights, hair for each region, colours, then the
coat.
"""

# kit: runs=blender needs=shiba card=no test=test_dog from=shiba

import bpy, bmesh, sys, os, re, time, numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import fur
OPT = dict(a.split('=') for a in (sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []))
HAIRS = float(OPT.get('hairs', 1))
OUT = os.path.abspath(OPT.get('out', moviekit.made('shiba') + '/shiba.blend'))
K = .0061
T0 = time.time()


def say(*a):
    print('SHIBA %5.1f s ' % (time.time() - T0), *a)
    sys.stdout.flush()


def lin(c):
    c = np.asarray(c, float)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def step(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

# ---------------------------------------------------------------- 1. the file: only skeleton and body stay, in metres
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.fps = 24
bpy.ops.import_scene.gltf(filepath=moviekit.store('shiba', 'shiba.glb'))
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
ob = max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
arm.data.pose_position = 'REST'
bpy.context.view_layer.update()
for o, w in ((ob, ob.matrix_world.copy()), (arm, arm.matrix_world.copy())):
    o.parent = None
    o.matrix_world = Matrix()
    o.data.transform(Matrix.Scale(K, 4) @ w)
for o in list(bpy.data.objects):
    if o not in (ob, arm):
        bpy.data.objects.remove(o)
for m in list(ob.modifiers):
    ob.modifiers.remove(m)
arm.name = arm.data.name = 'Shiba'


def plain(n):
    n = n.split('.')[0]
    return re.sub('_jnt$', '', n).lstrip('_')


drop = [b.name for b in arm.data.bones if '_end_' in b.name]
new = {b.name: plain(b.name) for b in arm.data.bones if b.name not in drop}
assert len(set(new.values())) == len(new), 'two bones with one name'
bpy.context.view_layer.objects.active = arm
arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
[arm.data.edit_bones.remove(arm.data.edit_bones[n]) for n in drop]
bpy.ops.object.mode_set(mode='OBJECT')
for a, b in new.items():
    arm.data.bones[a].name = b
for g in ob.vertex_groups:
    g.name = new.get(g.name, g.name)
# a few bones (eyelids, whiskers, toes) stand at an offset that has no keys
fixed = {pb.name: (np.array(pb.location) * K, np.array(pb.rotation_quaternion),
        np.array(pb.scale)) for pb in arm.pose.bones}
for act in list(bpy.data.actions):  # the model's own movements: names, size, no curves of removed bones
    act.name = 'Shiba_' + re.sub(r'^\d+\|', '', act.name).rstrip('_0123456789')
    act.use_fake_user = True
    bag = act.layers[0].strips[0].channelbags[0]
    gone = 0
    for c in list(bag.fcurves):
        n = re.search(r'"(.*?)"', c.data_path)
        n = n and n.group(1)
        q = new.get(n, n)
        if q not in arm.data.bones:
            bag.fcurves.remove(c)
            gone += 1
            continue
        if q != n:
            c.data_path = c.data_path.replace('"%s"' % n, '"%s"' % q)
        if c.data_path.endswith('location'):
            [setattr(k, 'co_ui', (k.co[0], k.co[1] * K)) for k in c.keyframe_points]
            c.update()
    have = {(c.data_path, c.array_index) for c in bag.fcurves}
    plus = 0
    for n, v in fixed.items():
        for ch, a, rest in (('location', v[0], (0, 0, 0)), ('rotation_quaternion', v[1], (1, 0, 0, 0)),
            ('scale', v[2], (1, 1, 1))):
            if np.abs(a - rest).max() < 1e-6 and not any(q[0] == 'pose.bones["%s"].%s' % (n, ch) for q in have):
                continue
            for i, x in enumerate(a):
                q = 'pose.bones["%s"].%s' % (n, ch)
                if (q, i) not in have:
                    bag.fcurves.new(q, index=i).keyframe_points.insert(0, float(x))
                    plus += 1
    say(act.name, 'pictures', [int(x) for x in act.frame_range], 'curves', len(bag.fcurves), 'of them fixed offsets',
        plus)
arm.animation_data.action = None
for pb in arm.pose.bones:
    pb.rotation_mode = 'QUATERNION'
    pb.matrix_basis = Matrix()

# ---------------------------------------------------------------- 2. the body: seams closed, then skin, eyes, mouth
# and claws, whiskers apart
bm = bmesh.new()
bm.from_mesh(ob.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6 if K < .01 else 1e-4)
bm.verts.ensure_lookup_table()
seen = np.zeros(len(bm.verts), bool)
parts = []
for v in bm.verts:
    if seen[v.index]:
        continue
    st, q = [v], []
    seen[v.index] = True
    while st:
        x = st.pop()
        q.append(x.index)
        for e in x.link_edges:
            o = e.other_vert(x)
            if not seen[o.index]:
                seen[o.index] = True
                st.append(o)
    parts.append(q)
names = [g.name for g in ob.vertex_groups]
dl = bm.verts.layers.deform.active
kind = np.zeros(len(bm.verts), int)
hairs_ = []
for q in parts:
    w = {}
    for i in q:
        for g, x in bm.verts[i][dl].items():
            w[names[g]] = w.get(names[g], 0) + x
    top = max(w, key=w.get)
    k = 0 if len(q) > 5000 else 1 if len(q) == 382 else 3 if len(q) in (52,
        82) and any(('whisker' in n or 'lid' in n) and x > .3 * len(q) for n, x in w.items()) else 2
    kind[q] = k
    if k == 3:
        hairs_.append(np.array([bm.verts[i].co[:] for i in q]))
bm.to_mesh(ob.data)
bm.free()
say('parts', {n: int((kind == i).sum()) for i, n in enumerate(('skin', 'eyes', 'mouth and claws', 'whiskers'))},
    'whiskers', len(hairs_))
for a in ('custom_normal',):
    if a in ob.data.attributes:
        ob.data.attributes.remove(ob.data.attributes[a])


def piece(name, k):
    o = ob.copy()
    o.data = ob.data.copy()
    o.name = o.data.name = name
    s.collection.objects.link(o)
    b = bmesh.new()
    b.from_mesh(o.data)
    b.verts.ensure_lookup_table()
    bmesh.ops.delete(b, geom=[b.verts[i] for i in np.nonzero(kind != k)[0]], context='VERTS')
    b.to_mesh(o.data)
    b.free()
    o.data.polygons.foreach_set('use_smooth', np.ones(len(o.data.polygons), bool))
    o.parent = arm
    m = o.modifiers.new('Skeleton', 'ARMATURE')
    m.object = arm
    return o


skin, eyes, mouth = piece('Shiba_skin', 0), piece('Shiba_eyes', 1), piece('Shiba_mouth', 2)
image = ob.data.materials[0].node_tree.nodes
image = next(n.image for n in image if n.type == 'TEX_IMAGE' and n.image.colorspace_settings.name == 'sRGB')
image.name = 'Shiba_colours'
bpy.data.objects.remove(ob)

# ---------------------------------------------------------------- 3. colour, region, length, direction of the coat
# for every point of the skin
S = fur.Skin(skin)
V = S.n
H, Wd = image.size[1], image.size[0]
px = np.empty(H * Wd * 4, np.float32)
image.pixels.foreach_get(px)
px = lin(px.reshape(H, Wd, 4)[...,
        :3]) if image.colorspace_settings.name != 'sRGB' or not image.is_float else px.reshape(H, Wd, 4)[..., :3]
uv = np.empty(len(skin.data.loops) * 2, np.float32)
skin.data.uv_layers[0].data.foreach_get('uv', uv)
uv = uv.reshape(-1, 2)
lv = np.empty(len(skin.data.loops), np.int32)
skin.data.loops.foreach_get('vertex_index', lv)


def blur(a, r):
    for ax in (0, 1):
        a = sum(np.roll(a, i, ax) for i in range(-r, r + 1)) / (2 * r + 1)
    return a


def picked(a):
    c = a[np.clip((uv[:, 1] * H).astype(int), 0, H - 1), np.clip((uv[:, 0] * Wd).astype(int), 0, Wd - 1)]
    o = np.zeros((V, 3))
    np.add.at(o, lv, c)
    return o / np.maximum(np.bincount(lv, minlength=V), 1)[:, None]


fine, soft = picked(blur(px, 1)), picked(blur(blur(px, 3), 3))
dark = fine @ [.2126, .7152, .0722]
W = np.zeros((V, len(skin.vertex_groups)))
[W.__setitem__((v.index, g.group), g.weight) for v in skin.data.vertices for g in v.groups]
gn = [g.name for g in skin.vertex_groups]
W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
cols = lambda f: W[:, [i for i, n in enumerate(gn) if f(n)]].sum(1)
face = ('lip', 'brow', 'lid', 'squint', 'tongue', 'whisker', 'nostril', 'mouth', 'nose', 'eye', 'jaw', 'head')
R = dict(head=cols(lambda n: any(k in n for k in face)), ear=cols(lambda n: 'ear_' in n),
    neck=cols(lambda n: 'neck' in n),
    trunk=cols(lambda n: n in ('chest', 'spine_1', 'spine_2', 'COG', 'root', 'pelvis', 'breathe',
            'central_corrective')), scapula=cols(lambda n: 'clavicle' in n), arm=cols(lambda n: 'shoulder' in n),
    forearm=cols(lambda n: 'elbow' in n), wrist=cols(lambda n: 'wrist' in n),
    paw=cols(lambda n: 'hand' in n or n[1:3] in ('F_', 'B_') or 'foot' in n),
    thigh=cols(lambda n: '_hip' in n or 'leg_corrective' in n), shin=cols(lambda n: 'knee' in n),
    hock=cols(lambda n: 'ankle' in n), tail=cols(lambda n: n.startswith('tail')))
bone = arm.data.bones
at = lambda n: np.array(bone[n].head_local) / K
# P in units of the model: 1 = 6.1 mm
P, N = S.P / K, S.N
x, y, z = P.T
nose = np.array([0, -62.5, 65.5])
far = np.linalg.norm(P - nose, axis=1)
say('skin', V, 'points,', round(S.area.sum(), 3), 'm2; regions', {k: int(v.sum()) for k, v in R.items()}, 'none',
    int((sum(R.values()) < .5).sum()))
cm = dict(head=.80, ear=.36, neck=3.7, trunk=2.5, scapula=2.6, arm=2.0, forearm=1.05, wrist=.85, paw=.70, thigh=2.4,
    shin=1.5, hock=.95, tail=5.5)
L = sum(R[k] * v for k, v in cm.items())
# muzzle very short (one must see lips, chin and whisker spots), cheeks longer
snout = R['head'] * step(-far, -15.5, -8)
L = L * (1 - .68 * snout) + R['head'] * 1.5 * step(far, 17, 25) * step(np.abs(x), 3, 9) * step(-z, -72, -62)
# trousers, feathers, belly, chest
L += (R['thigh'] + R['shin'] * .5) * 2.3 * step(N[:, 1], .15, .8) * step(z, 24, 38)
L += (R['arm'] + R['forearm']) * .8 * step(N[:, 1], .2, .9)
L += R['trunk'] * .5 * step(-N[:, 2], .3, .9) + (R['trunk'] + R['neck']) * .9 * step(-N[:, 1], .4, .9)
tk = R['tail'] * step(y, 21, 30)
L = L * (1 - tk) + tk * (4.2 + 1.5 * step(y, 26, 40))
L = np.maximum(S.even(L, 6), .3)
grey = soft @ [.2126, .7152, .0722]
plainness = 1 - step((fine.max(1) - fine.min(1)) / np.maximum(fine.max(1), 1e-3), .30, .50)
bare = np.maximum(1 - step(dark, .008, .030), (1 - step(dark, .05, .17)) * plainness)
bare = np.where((R['head'] + R['ear'] + R['paw']) > .5, bare, 0)
say('without fur', int((bare > .5).sum()), 'points')
D = np.zeros((V, 3))


def aim(n):
    if n in ('chest', 'spine_1', 'spine_2', 'COG', 'root', 'pelvis', 'breathe', 'central_corrective'):
        return np.array([0, 1, -.30])
    if 'neck' in n:
        return np.array([0, .84, -.54])
    if 'ear_' in n:
        return at(n[0] + '_ear_tip') - at(n[0] + '_ear_base')
    if 'hand' in n or 'foot' in n or n[1:3] in ('F_', 'B_'):
        return np.array([0, -1, -.45])
    if n.startswith('tail'):
        i = int(n.split('_')[1])
        return at('tail_%d' % min(i + 1, 7)) - at('tail_%d' % min(i, 6))
    n = {'r_leg_corrective': 'R_hip', 'l_leg_corrective': 'L_hip'}.get(n, n)
    a, b = n.split('_')[0], n.split('_', 1)[-1]
    to = dict(clavicle='shoulder', shoulder='elbow', elbow='wrist', wrist='hand', hip='knee', knee='ankle',
        ankle='foot').get(b)
    return at(a + '_' + to) - at(n) if to else None


for i, n in enumerate(gn):
    d = None if any(k in n for k in face) else aim(n)
    if d is not None:
        D += W[:, i:i + 1] * fur.unit(d)
D += R['head'][:, None] * fur.unit(P - nose + [0, 0, 1.5])
flow = S.flow(D, 22)
lift = .33 * R['trunk'] + .46 * R['neck'] + .24 * R['head'] + .15 * R['ear'] + .34 * R['scapula'] + .28 * R[
    'arm'] + .17 * (R['forearm']
    + R['wrist']) + .16 * R['paw'] + .33 * R['thigh'] + .24 * R['shin'] + .17 * R['hock'] + .62 * R['tail']
lift += .25 * (R['thigh'] + .5 * R['shin']) * step(N[:, 1], .15, .8) * step(z, 24, 38) + .05 * R['head'] * step(far,
    17, 25) + .10 * (R['trunk'] + R['neck']) * step(-N[:, 1], .4, .9)
lift = np.clip(S.even(lift, 6), .08, .85)

corner = np.exp(-(np.minimum(np.linalg.norm(P - at('L_mouth_corner'), axis=1),
            np.linalg.norm(P - at('R_mouth_corner'), axis=1)) / 2.4) ** 2) * R['head']
S.P = S.P + corner[:, None] * np.array([0, -.35, -.75]) * K
S.shrink(np.zeros(V))
bare = bare * (1 - step(corner, .30, .75) * step(y, -53.5, -51.5))

# ---------------------------------------------------------------- 4. colours of a real red Shiba, the painted light
# and seams taken out
body = 1 - np.clip(R['head'] + R['ear'], 0, 1)
c = S.even(soft, 5)
c = fine * (1 - body[:, None]) + c * body[:, None]
sat = np.clip((c[:, 0] - c[:, 2]) / np.maximum(c[:, 0], 1e-3), 0, 1)
red = step(sat, .28, .80)
red = S.even(red, 3)[:, None]
RED, SAND, CREAM = np.array([.40, .186, .048]), np.array([.58, .39, .20]), np.array([.82, .725, .555])
tone = np.clip(S.even(grey, 3) / .17, .55, 1.45)[:, None] ** .75
back = step(N[:, 2], .1, .9) * R['trunk'] + .6 * R['neck'] * step(N[:, 2], .1, .8)
want = CREAM * (1 - red) ** 1.0 + (red * (1 - red) * 1.6) * (SAND - .5 * CREAM - .5 * RED) + RED * red
want = want * (1 - red * (1 - tone))
want = want * (1 - .22 * back[:, None])
hd = (R['head'] + R['ear'])[:, None]
# the painted face knows where lips, whisker spots and eyelids are dark: keep it
near_eye = R['head'] * step(-np.minimum(np.linalg.norm(P - at('L_eye'), axis=1),
        np.linalg.norm(P - at('R_eye'), axis=1)), -5.5, -3.2)
drawn = hd * np.maximum(.60, np.maximum(.96 * snout, .92 * near_eye))[:, None]
want = want * (1 - drawn) + drawn * np.clip(fine * [1.03, .95, .83], .010, .80)
pale = .50 * (1 - .75 * hd)
under = (1 - pale) * want + pale * np.maximum(want, [.66, .51, .33])
a = skin.data.color_attributes.new('hide', 'FLOAT_COLOR', 'POINT')
a.data.foreach_set('color', np.c_[want * .40 + .010, np.ones(V)].astype(np.float32).ravel())
a = skin.data.attributes.new('bare', 'FLOAT', 'POINT')
a.data.foreach_set('value', bare.astype(np.float32))
leather = S.even(bare * step(-np.linalg.norm(P - [0, -61.2, 66.0], axis=1), -3.6, -2.6), 1)
a = skin.data.attributes.new('leather', 'FLOAT', 'POINT')
a.data.foreach_set('value', leather.astype(np.float32))

# ---------------------------------------------------------------- 5. hairs. The neck of the model is thin and has a
# dent at the shoulders: thicker and smooth. Then the skin gives way, so that skin plus coat has the shape of the
# model
nk = S.even(R['neck'], 6)
S.shrink(-S.even(R['tail'] * step(y, 24, 32), 3) * .7 / 100)
throat = S.even((R['neck'] + .6 * R['head'] * step(far, 16, 24)) * step(-N[:, 2] - .55 * N[:, 1], .25, .85) * step(-y,
        28, 36) * step(-z, -66, -58), 5)
S.shrink((throat * 1.6 - nk * 1.5 * (1 - throat) * (1 - .75 * step(-N[:, 1], .3, .9))) / 100)
w = S.even(step(y, -34, -24) * step(-y, 6, 14) * step(z, 50, 58), 4)[:, None]
q = S.even(S.P, 14)
S.shrink(0 * nk)
S.P = S.P * (1 - w) + q * w
S.shrink(0 * nk)
S.shrink((L * lift * .42 + .02) / 100 * (1 - R['paw']) * (1 - bare) * (1 - .6 * R['neck']))
hair = fur.hair_material()
ok = np.clip(1 - 1.6 * bare, 0, 1)
fill = ok * (1 / (L + .55)) ** .85 * (1 + 5.0 * R['tail']) * (1 + 1.2 * R['ear'])
guard = fur.coat('Shiba_guard', S, int(290000 * HAIRS), L / 100, flow, lift=lift, colour=want, root=under * .88,
    tip=.84 - .24 * back - .06 * R['tail'], thick=.052e-3 * (1 + .15 * step(L, 2, 5)), weight=fill, points=7, seed=3,
    tuft=30, gather=.68 * step(L, .5, 2.2) + .06, vary=.22, wild=.17, wave=.045, stray=.03, sag=.05)
lead = S.lead
soft_ = fur.coat('Shiba_undercoat', S, int(310000 * HAIRS), L / 100 * (.60 - .12 * step(L, 2, 5)), flow,
    lift=np.clip(lift * 1.25 + .06, .1, .9), colour=under * .55 + want * .45, root=under * .80, tip=1.0,
    thick=.045e-3, weight=fill, points=5, seed=4, lead=lead, gather=.55 * step(L, .5, 2.2) + .06, wild=.30, wave=.11,
    stray=.05, sag=.03)
# third layer: short and dense everywhere, most of all where the hairs part (behind the ears, over the hips), so that
# never a bald place shows
apart = np.zeros(V)
e_ = S.E
dv = ((flow[e_[:, 1]] - flow[e_[:, 0]]) * fur.unit(S.P[e_[:, 1]] - S.P[e_[:, 0]])).sum(1)
np.add.at(apart, e_[:, 0], dv)
np.add.at(apart, e_[:, 1], dv)
apart = step(S.even(apart / S.deg, 4), .02, .25)
fuzz = fur.coat('Shiba_fuzz', S, int(330000 * HAIRS), np.clip(L * .36, .35, 1.0) / 100, flow,
    lift=np.clip(lift * .9 + .12, .1, .7), colour=want * .80 + under * .20, root=want * .72, tip=.95, thick=.055e-3,
    weight=ok * (1 + 2.2 * apart + 1.3 * R['neck'] + .5 * step(L, 1.5, 3)), points=4, seed=6, lead=lead, gather=.30,
    wild=.30, wave=.08, stray=.02, vary=.30)
for o in (guard, soft_, fuzz):
    fur.follow(o, skin)
    o.parent = arm
inner = R['ear'] * step(-N[:, 1], -.1,
    .5) * step(-np.minimum(np.linalg.norm(P - at('L_ear_base'), axis=1),
        np.linalg.norm(P - at('R_ear_base'), axis=1)), -7.6, -3.6)
say('hairs', len(guard.data.curves), len(soft_.data.curves), len(fuzz.data.curves), 'parting at',
    int((apart > .5).sum()), 'points')
if inner.max() > .2:
    e = fur.coat('Shiba_ear_hair', S, int(15000 * HAIRS), .013 * np.ones(V),
        S.flow(D + .8 * np.sign(x)[:, None] * [-1, 0, 0] * R['ear'][:, None], 6), lift=.42,
        colour=np.tile([.62, .53, .42], (V, 1)), root=np.tile([.55, .46, .36], (V, 1)), tip=.95, thick=.045e-3,
        weight=inner ** 2, points=6, seed=8, tuft=12, gather=.4, wild=.35, wave=.12)
    fur.follow(e, skin)
    e.parent = arm
lines = []  # whiskers: the middle line of every painted strip becomes a hair
for q in hairs_:
    m = q.mean(0)
    d = np.linalg.svd(q - m, full_matrices=False)[2][0]
    t = (q - m) @ d
    hd_ = np.array(bone['head'].head_local)
    d, t = (d, t) if np.linalg.norm(m + d * t.min() - hd_) < np.linalg.norm(m + d * t.max() - hd_) else (-d, -t)
    e = np.linspace(t.min(), t.max(), 9)
    lines.append([q[np.abs(t - v) <= (e[1] - e[0]) * .75].mean(0) if (np.abs(t - v) <= (e[1] - e[0]) * .75).any()
            else m + d * v for v in e])
wk = fur.lines('Shiba_whiskers', S, lines, .00022, fur.hair_material('Whisker', rough=.3, plain=(.10, .08, .07)))
fur.follow(wk, skin)
wk.parent = arm

# ---------------------------------------------------------------- 6. skin, nose, eyes, mouth
def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes['Principled BSDF']


m, n, l, p = material('Shiba_skin')
im = n.new('ShaderNodeTexImage')
im.image = image
a = n.new('ShaderNodeAttribute')
a.attribute_name = 'hide'
b = n.new('ShaderNodeAttribute')
b.attribute_name = 'bare'
mx = n.new('ShaderNodeMix')
mx.data_type = 'RGBA'
l.new(b.outputs['Fac'], mx.inputs[0])
l.new(a.outputs['Color'], mx.inputs[6])
g = n.new('ShaderNodeMix')
g.data_type = 'RGBA'
g.blend_type = 'ADD'
g.inputs[0].default_value = 1
g.inputs[7].default_value = (.006, .005, .0045, 1)
dk = n.new('ShaderNodeVectorMath')
dk.operation = 'SCALE'
dk.inputs['Scale'].default_value = .50
l.new(im.outputs[0], dk.inputs[0])
l.new(dk.outputs[0], g.inputs[6])
l.new(g.outputs[2], mx.inputs[7])
l.new(mx.outputs[2], p.inputs['Base Color'])
ro = n.new('ShaderNodeMapRange')
ro.inputs['To Min'].default_value = .85
ro.inputs['To Max'].default_value = .40
l.new(b.outputs['Fac'], ro.inputs[0])
l.new(ro.outputs[0], p.inputs['Roughness'])
tc = n.new('ShaderNodeAttribute')
tc.attribute_name = 'rest'
vo = n.new('ShaderNodeTexVoronoi')
vo.inputs['Scale'].default_value = 1000
l.new(tc.outputs['Vector'], vo.inputs['Vector'])
bu = n.new('ShaderNodeBump')
bu.inputs['Distance'].default_value = .00016
l.new(vo.outputs['Distance'], bu.inputs['Height'])
ns = n.new('ShaderNodeAttribute')
ns.attribute_name = 'leather'
l.new(ns.outputs['Fac'], bu.inputs['Strength'])
l.new(bu.outputs[0], p.inputs['Normal'])
skin.data.materials.clear()
skin.data.materials.append(m)
a = skin.data.attributes.new('rest', 'FLOAT_VECTOR', 'POINT')
a.data.foreach_set('vector', S.P.astype(np.float32).ravel())
m, n, l, p = material('Shiba_eye')
a = n.new('ShaderNodeAttribute')
# 0 = where the dog looks, 1 = 90 degrees away
a.attribute_name = 'off_axis'
r = n.new('ShaderNodeValToRGB')
l.new(a.outputs['Fac'], r.inputs[0])
l.new(r.outputs[0], p.inputs['Base Color'])
e = r.color_ramp.elements
e[0].position, e[1].position = 0, 1
for pos, col in ((.0, (.002, .002, .002)), (.17, (.002, .002, .002)), (.21, (.018, .007, .003)),
    (.36, (.036, .014, .005)), (.45, (.010, .005, .003)), (.52, (.016, .011, .009)), (.68, (.07, .05, .042)),
    (1.0, (.07, .04, .035))):
    q = e[0] if pos == 0 else e[len(e) - 1] if pos == 1 else e.new(pos)
    q.position = pos
    q.color = (*col, 1)
p.inputs['Roughness'].default_value = .6
p.inputs['Specular IOR Level'].default_value = 0
p.inputs['Coat Weight'].default_value = 1
p.inputs['Coat Roughness'].default_value = .02
p.inputs['Coat IOR'].default_value = 1.38
eyes.data.materials.clear()
eyes.data.materials.append(m)
eu = np.empty(len(eyes.data.loops) * 2, np.float32)
eyes.data.uv_layers[0].data.foreach_get('uv', eu)
eu = eu.reshape(-1, 2)
ev = np.empty(len(eyes.data.loops), np.int32)
eyes.data.loops.foreach_get('vertex_index', ev)
Q = np.array([v.co[:] for v in eyes.data.vertices])
off = np.zeros(len(Q))
look = {}
for sd in (-1, 1):
    k = np.nonzero(np.sign(Q[:, 0]) == sd)[0]
    ce = np.array([(Q[k][:, i].max() + Q[k][:, i].min()) / 2 for i in range(3)])
    li = np.isin(ev, k)
    d2 = np.linalg.norm(eu - [210 / 1024, 1 - 87 / 1024], axis=1)
    d2[~li] = 9
    ax = fur.unit(Q[ev[np.argsort(d2)[:6]]].mean(0) - ce)
    off[k] = np.arccos(np.clip(fur.unit(Q[k] - ce) @ ax, -1, 1)) / (np.pi / 2)
    look['L' if sd > 0 else 'R'] = [round(float(v), 3) for v in ax]
a = eyes.data.attributes.new('off_axis', 'FLOAT', 'POINT')
a.data.foreach_set('value', np.clip(off, 0, 1).astype(np.float32))
say('eyes look', look)
m, n, l, p = material('Shiba_mouth')
im = n.new('ShaderNodeTexImage')
im.image = image
g = n.new('ShaderNodeMix')
g.data_type = 'RGBA'
g.blend_type = 'MULTIPLY'
g.inputs[0].default_value = 1
g.inputs[7].default_value = (.74, .62, .50, 1)
l.new(im.outputs[0], g.inputs[6])
l.new(g.outputs[2], p.inputs['Base Color'])
p.inputs['Roughness'].default_value = .32
p.inputs['Coat Weight'].default_value = .5
p.inputs['Coat Roughness'].default_value = .12
p.inputs['Subsurface Weight'].default_value = .15
p.inputs['Subsurface Radius'].default_value = (.004, .0015, .001)
p.inputs['Subsurface Scale'].default_value = 1
mouth.data.materials.clear()
mouth.data.materials.append(m)

# ---------------------------------------------------------------- 7. kept in one file
arm.data.pose_position = 'POSE'
arm['units'] = K
arm['maker'] = '"Animated Dog, Shiba Inu" by quander, sketchfab.com, CC BY 4.0; fur, eyes and movement added'
col = bpy.data.collections.new('Shiba')
s.collection.children.link(col)
for o in list(s.collection.objects):
    s.collection.objects.unlink(o)
    col.objects.link(o)
for d in (bpy.data.images,):
    [x.pack() for x in d if x == image]
    [d.remove(x) for x in list(d) if x != image]
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
say('saved', OUT, round(os.path.getsize(OUT) / 1e6, 1), 'MB')
