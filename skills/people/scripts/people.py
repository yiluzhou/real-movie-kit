"""Makes people of every age for a film scene, dressed and with a skeleton, for the middle distance of the picture.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, people       # inside Blender, also without a window
    p = people.make("Joe", years=74, sex="m", height=1.72, weight=.62, at=(0, 2, 0), turn=20)       # 6 to 10 s a person
    p.body, p.rig, p.parts             # body, armature ("mixamo", 52 bones with fingers), clothes, shoes, hair
    people.make("Ann", years=29, sex="f", look="asian", clothes="female_casualsuit01", shirt="olive", trousers="khaki",
                shoes="shoes04", hair="ponytail01", hair_colour="dark")
    people.stand(p, frames=240)        # arms hang, weight on one leg, breathes and looks about for 240 pictures;
                                       # without stand, walk or act they look like dolls, arms away from the body
    people.fist(p, "Right")            # one hand closes round a strap or a rail; people.hands(p, .4) relaxed fingers
    people.wardrobe()                  # what is there: clothes, shoes, hair, skins
    import moves                       # recorded movement: walk, sit, drink ... see moves.py

    years 1 to 90; sex "m", "f" or 0 to 1; weight, muscle 0 to 1, .5 = average; height in metres (left out: usual for
    age and sex); look "caucasian", "african", "asian" or a mix {"asian": .5, "caucasian": .5}; turn in degrees, 0 = the
    person looks to -Y; shirt, trousers, hair_colour: a name in SHIRT, TROUSERS, HAIR, or r, g, b as amounts of light.
    The same call gives the same person, seed= another face.

Good from about 3 m away: up to 250 pixels high in a 1080p picture a person passes for filmed, up to 600 while moving
and not being the subject. Faces and hands close up look like a game; clothes that really fold: cloth.py.
The persons are invented. Real persons are not copied with it.

Made by MPFB 2.0.18 (a GPL-3 program that claims nothing of what it makes) with CC0 skins, clothes and hair of the
MakeHuman community: nobody has to be named. MPFB is loaded from the store, its settings stay in the folder made/mpfb of
the store, your own Blender is not changed. Shoes 05 and 06 carry signs of real makers and are refused; the MakeHuman
signs on the shirts are painted out by clean_logos.py (kit.py get makehuman-assets does it).
"""

# kit: runs=module needs=mpfb,makehuman-assets card=no test=test_people from=mpfb

import os, sys, math, types, importlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# MPFB's settings, caches and logs; what was fetched stays as it came
OWN = moviekit.made("mpfb")
os.environ['BLENDER_USER_EXTENSIONS'] = OWN
import bpy, addon_utils
from mathutils import Vector
S = types.SimpleNamespace(on=False)
SHIRT = dict(white=(.72, .72, .70), grey=(.30, .30, .31), black=(.025, .025, .028), navy=(.022, .035, .075),
    sky=(.32, .46, .62), olive=(.13, .14, .075), wine=(.17, .025, .035), mustard=(.48, .30, .06),
    sand=(.55, .45, .32), sage=(.27, .34, .26), brick=(.36, .12, .07))
TROUSERS = dict(jeans=None, dark=(.030, .042, .070), black=(.022, .022, .024), khaki=(.36, .27, .16),
    grey=(.16, .16, .165), brown=(.12, .075, .045))
HAIR = dict(black=(.022, .019, .017), dark=(.055, .036, .025), brown=(.12, .070, .042), light=(.24, .155, .09),
    blond=(.46, .33, .19), red=(.27, .10, .045))
# where the trousers lie on the picture of a suit
LEGS = dict(female_casualsuit01=[(0, .43, .735, 1)], female_casualsuit02=[(0, .39, .72, 1)],
    female_sportsuit01=[(0, .43, .74, 1)], male_casualsuit02=[(0, .42, .79, .60), (0, .60, .745, 1)],
    male_casualsuit04=[(0, .41, .78, 1)], male_casualsuit06=[(0, .43, .80, 1)])


def start():
    """loads MPFB for this run of Blender only"""
    if S.on:
        return S
    S.program, S.data = moviekit.store('mpfb', 'src', 'mpfb'), moviekit.store('makehuman-assets')
    # its log book would otherwise land in the folder of the user's own Blender
    keep = bpy.utils.resource_path
    bpy.utils.resource_path = lambda t, **k: OWN + '/blender' if t == 'USER' else keep(t, **k)
    try:
        R = bpy.context.preferences.extensions.repos
        if 'video_tools' not in [r.module for r in R]:
            R.new(name='Video tools', module='video_tools', custom_directory=os.path.dirname(S.program))
        out = os.dup(1)
        null = os.open(os.devnull, os.O_WRONLY)
        sys.stdout.flush()
        os.dup2(null, 1)
        try:
            ok = addon_utils.enable('bl_ext.video_tools.mpfb', default_set=True, persistent=True)
        finally:
            sys.stdout.flush()
            os.dup2(out, 1)
            os.close(null)
            os.close(out)
    finally:
        bpy.utils.resource_path = keep
    if not ok:
        raise RuntimeError('MPFB did not start. Is %s complete, and is this Blender 4.2 or newer?' % S.program)
    g = lambda m, n: getattr(importlib.import_module('bl_ext.video_tools.mpfb.' + m), n)
    S.H = g('services.humanservice', 'HumanService')
    S.T = g('services.targetservice', 'TargetService')
    S.A = g('services.assetservice', 'AssetService')
    S.on = True
    return S


def wardrobe():
    """what is there: names for clothes=, shoes=, hair=, skin="""
    d = start().data
    return {k: sorted(os.listdir(os.path.join(d, k))) for k in ('clothes', 'hair', 'skins',
            'eyebrows') if os.path.isdir(os.path.join(d, k))}


def _file(kind, name, end='.mhclo'):
    d = os.path.join(S.data, kind, name)
    f = [n for n in (os.listdir(d) if os.path.isdir(d) else []) if n.endswith(end)]
    if not f:
        raise ValueError('%s %r is not there; people.wardrobe() shows what is' % (kind, name))
    return os.path.join(d, f[0])


def _macro(years, sex, weight, muscle, look, height=.5):
    return dict(gender=sex, age=float(_age(years)), muscle=muscle, weight=weight, proportions=.5, height=height,
        cupsize=.45, firmness=.55 if years < 45 else .35,
        race={k: look.get(k, 0) / sum(look.values()) for k in ('asian', 'caucasian', 'african')})


def _age(y):
    """years -> slider of MakeHuman: 1 year = 0, 10 = .1875, 25 = .5, 90 = 1"""
    P = ((1, 0), (10, .1875), (25, .5), (90, 1))
    y = min(max(y, 1), 90)
    for (a, p), (b, q) in zip(P, P[1:]):
        if y <= b:
            return p + (q - p) * (y - a) / (b - a)


def usual_height(y, sex):
    P = ((1, .75), (2, .87), (4, 1.02), (6, 1.15), (8, 1.28), (10, 1.38), (12, 1.50), (14, 1.63), (16, 1.72),
        (18, 1.76), (50, 1.76), (70, 1.73), (90, 1.69))
    Q = ((1, .74), (2, .86), (4, 1.01), (6, 1.15), (8, 1.27), (10, 1.38), (12, 1.51), (14, 1.59), (16, 1.62),
        (50, 1.63), (70, 1.60), (90, 1.55))
    def at(T):
        return next((p + (q - p) * (y - a) / (b - a) for (a, p), (b, q) in zip(T, T[1:]) if y <= b), T[-1][1])
    return at(P) * sex + at(Q) * (1 - sex)


def make(name, years=35, sex='m', height=None, weight=.5, muscle=.5, look='caucasian', at=(0, 0, 0), turn=0,
    skin=None, hair=None, clothes=None, shoes=None, eyes='brown', hair_colour=None, shirt=None, trousers=None, seed=0,
    rig='mixamo', fine=1):
    """turn: degrees round the upright axis, 0 = looks along -Y"""
    import random
    start()
    g = random.Random('%s %s' % (name, seed))
    sx = {'m': 1.0, 'f': 0.0}.get(sex, sex)
    lk = {look: 1.0} if isinstance(look, str) else dict(look)
    child = years < 14
    before = set(bpy.data.objects)
    main = max(lk, key=lk.get)
    word = 'male' if sx > .5 else 'female'
    H = S.H
    b = H.create_human(macro_detail_dict=_macro(years, sx, weight, muscle, lk))
    b.name = name
    _face(b, g, .35 if child else .5)
    tall = _tall(b)
    r = H.add_builtin_rig(b, rig)
    r.name = name + '_rig'
    skin = skin or '%s_%s_%s' % ('young' if years < 38 else 'middleage' if years < 60 else 'old', main, word)
    H.set_character_skin(_file('skins', skin, '.mhmat'), b, skin_type='ENHANCED_SSS')
    P = {}
    dark = lk.get('african', 0) / sum(lk.values())
    # as it comes, MPFB mixes red into every skin and lets much light in: dark skin turned brick red
    for m in b.data.materials:
        for n in m.node_tree.nodes:
            if n.type == 'GROUP' and 'SSS strength' in n.inputs:
                n.inputs['colorMixInStrength'].default_value *= .8 - .8 * dark
                n.inputs['SSS strength'].default_value = .16 - .11 * dark
                n.inputs['Clearcoat'].default_value = .04
                n.inputs['Roughness'].default_value = max(.42, n.inputs['Roughness'].default_value)
    _tone(b, g.uniform(.88, 1.12))
    def put(kind, n, typ, mat='MAKESKIN'):
        o = H.add_mhclo_asset(_file(kind, n), b, asset_type=typ, subdiv_levels=fine, material_type=mat)
        P[typ.lower()] = o
        return o
    put('eyes', 'low-poly', 'Eyes')
    put('eyebrows', 'eyebrow%03d' % g.choice((1, 3, 6, 9, 10)), 'Eyebrows')
    put('eyelashes', 'eyelashes01', 'Eyelashes')
    suits = ['male_casualsuit0%d' % i for i in range(1, 7)] if sx > .5 else ['female_casualsuit01',
        'female_casualsuit01', 'female_elegantsuit01']
    c = clothes or g.choice(suits)
    put('clothes', c, 'Clothes')
    sh = shoes or g.choice(('shoes01', 'shoes03', 'shoes04'))
    if sh in ('shoes05', 'shoes06'):
        raise ValueError(sh + ' shows the sign of a real maker')
    if c in LEGS:
        top = shirt or g.choice(sorted(SHIRT))
        leg = trousers or g.choice(('jeans', 'jeans', 'dark', 'black', 'khaki', 'grey'))
        _dye(P['clothes'], c, top, leg)
        # cloth.py asks which fabric it is
        P['clothes']['trousers'] = leg if isinstance(leg, str) else 'khaki'
    P['shoes'] = H.add_mhclo_asset(_file('clothes', sh), b, asset_type='Clothes', subdiv_levels=fine,
        material_type='MAKESKIN')
    _stiff(P['shoes'], r)
    if hair is not False:
        curly = lk.get('african', 0) > .5 * sum(lk.values())
        put('hair',
            hair
            or g.choice((('short01', 'short01', 'afro01') if curly else ('short02', 'short03', 'short04')) if sx > .5
                else (('afro01', 'braid01', 'short01', 'ponytail01') if curly else ('bob01', 'bob02', 'long01',
                        'ponytail01'))), 'Hair')
    tone = (.62, .60, .57) if years > 66 else (.30, .28,
        .26) if years > 55 else HAIR[g.choice(('black',) if lk.get('african',
                0) > .5 * sum(lk.values()) else ('black', 'black', 'dark') if lk.get('caucasian',
                0) < .5 * sum(lk.values()) else ('dark', 'brown', 'brown', 'light', 'blond', 'red'))]
    grey = HAIR.get(hair_colour, hair_colour) if hair_colour else tone
    if grey and 'hair' in P:
        _tint(P['hair'], grey, 1.0)
    if grey and 'eyebrows' in P:
        _tint(P['eyebrows'], [.6 * c for c in grey], 1.0)
    _folds(P['clothes'], tall, seed + sum(map(ord, name)))
    _tuck(P['shoes'], P['clothes'], tall)
    _skirt(b, P['clothes'], tall)
    k = (height or usual_height(years, sx)) / tall
    sole = -_low(P['shoes']) * k
    r.scale = (k,) * 3
    r.location = (at[0], at[1], at[2] + sole)
    r.rotation_euler = (0, 0, math.radians(turn))
    bpy.context.view_layer.update()
    for o in [b, *P.values()]:
        for m in o.modifiers:
            if m.type == 'SUBSURF':
                m.levels = m.render_levels = fine
    q = types.SimpleNamespace(name=name, body=b, rig=r, parts=P, scale=k, sole=sole, height=tall * k,
        new=[o for o in bpy.data.objects if o not in before])
    print('PERSON %s: %g years, %.2f m (scaled %.2f), %s, %s, %s' % (name, years, q.height, k, skin, c, sh))
    return q


def _tall(b):
    """height before anything is put on: later the clothes hide parts of the body"""
    bpy.context.view_layer.update()
    D = b.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = D.to_mesh()
    z = [v.co.z for v in me.vertices]
    D.to_mesh_clear()
    return max(z) - min(z)


def _low(o):
    """lowest point of the shoes when the bare foot stands on 0: people are lifted by their soles"""
    D = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = D.to_mesh()
    z = min((o.matrix_world @ v.co).z for v in me.vertices)
    D.to_mesh_clear()
    return z


def _stiff(shoes, rig):
    """as they come, the heels of all shoes hang at the shin (measured: 70 %) and every shoe bends like rubber at
    each step. Here: the sole goes with the foot, the tip with the toes, only the shaft above the ankle with the
    leg"""
    B = rig.data.bones
    name = lambda n: next((b.name for b in B if b.name.split(':')[-1] == n), None)
    if not name('LeftToeBase'):
        return
    M = rig.matrix_world.inverted() @ shoes.matrix_world
    own = {b.name for b in B}
    G = {g.name: g for g in shoes.vertex_groups if g.name in own}
    every = range(len(shoes.data.vertices))
    [g.remove(list(every)) for g in G.values()]
    soft = lambda q: (lambda q: q * q * (3 - 2 * q))(min(1.0, max(0.0, q)))
    size = (B[name('LeftFoot')].head_local - B[name('LeftToeBase')].head_local).length / .15
    for s in ('Left', 'Right'):
        F, T, L = name(s + 'Foot'), name(s + 'ToeBase'), name(s + 'Leg')
        ankle, ball = B[F].head_local, B[T].head_local
        d = ball - ankle
        d.z = 0
        d.normalize()
        g = {n: G.get(n) or shoes.vertex_groups.new(name=n) for n in (F, T, L)}
        left = ankle.x > 0
        for v in shoes.data.vertices:
            p = M @ v.co
            if (p.x > 0) != left:
                continue
            up = soft((p.z - ankle.z) / (.05 * size))
            t = soft(((p - ball).dot(d) + .012 * size) / (.028 * size)) * (1 - up)
            for n, w in ((L, up), (T, t), (F, 1 - up - t)):
                if w > 1e-4:
                    g[n].add([v.index], w, 'REPLACE')


def _tuck(shoes, suit, tall):
    """socks and shafts end inside the trousers, otherwise they poke through"""
    bpy.context.view_layer.update()
    z = [(suit.matrix_world @ v.co).z for v in suit.data.vertices]
    hem = min(z)
    if hem > .25 * tall:
        return
    g = shoes.vertex_groups.new(name='inside_trousers')
    g.add([v.index for v in shoes.data.vertices if (shoes.matrix_world @ v.co).z > hem + .012 * tall], 1, 'REPLACE')
    m = shoes.modifiers.new('Tuck', 'MASK')
    m.vertex_group = g.name
    m.invert_vertex_group = True
    shoes.modifiers.move(len(shoes.modifiers) - 1, 0)


def _tone(b, light=1.0):
    """the skin pictures of dark people are far too red (red 3 to 5 times green; measured skin: 1.8 to 2.1), those
    of light people too bright: a corrected copy is made once for each"""
    import numpy as np, OpenImageIO as oiio
    trees = [m.node_tree for m in b.data.materials]
    trees += [n.node_tree for t in list(trees) for n in t.nodes if n.type == 'GROUP']
    for n in {n for t in trees for n in t.nodes if n.type == 'TEX_IMAGE' and n.image
        and 'diffuse' in n.image.filepath.lower()}:
        f = bpy.path.abspath(n.image.filepath)
        d = moviekit.made('people', 'dyed')
        q = '%s/skin_%s_%d.png' % (d, os.path.splitext(os.path.basename(f))[0], round(light * 10))
        if 'dyed' in f:
            continue
        if not os.path.exists(q):
            i = oiio.ImageInput.open(f)
            a = i.read_image(0, 0, 0, 3, oiio.FLOAT)
            i.close()
            h, w = a.shape[:2]
            lin = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
            v = lin[::4, ::4].reshape(-1, 3)
            v = v[(v.sum(1) > .01) & (v.max(1) < .97)]
            m = np.median(v, 0)
            Y = np.array([.2126, .7152, .0722])
            rg, gb = np.clip(m[0] / m[1], 1.5, 2.05), np.clip(m[1] / m[2], 1.3, 1.6)
            c = np.array([rg, 1, 1 / gb])
            c *= min((m @ Y) / (c @ Y) * light, .54 / rg)
            o = np.clip(lin * (c / m), 0, 1)
            o = np.where(o <= .0031308, o * 12.92, 1.055 * np.maximum(o, 1e-9) ** (1 / 2.4) - .055)
            u = oiio.ImageOutput.create(q)
            u.open(q, oiio.ImageSpec(w, h, 3, 'uint8'))
            u.write_image(o.astype(np.float32))
            u.close()
        n.image = bpy.data.images.load(q, check_existing=True)


def _skirt(b, suit, tall):
    """legs that show through a skirt: everything between waist and a hand above the hem is hidden"""
    bpy.context.view_layer.update()
    z = sorted((suit.matrix_world @ v.co).z for v in suit.data.vertices)
    hem = z[0]
    if hem < .25 * tall:
        return
    top = .62 * tall
    g = b.vertex_groups.new(name='under_skirt')
    hand = .30 * tall
    g.add([v.index for v in b.data.vertices if hem + .02 * tall < v.co.z < top and abs(v.co.x) < .105 * tall], 1,
        'REPLACE')
    m = b.modifiers.new('Under_skirt', 'MASK')
    m.vertex_group = g.name
    m.invert_vertex_group = True


def _folds(o, tall, seed=0, deep=1.0):
    """cloth hangs in folds; the wardrobe's shirts are as smooth as paint. Long ones that run down the shirt,
    short ones across the trousers, deepest at waist, knees and ankles; they stick to the cloth when it moves"""
    box = [Vector(c) for c in o.bound_box]
    lo = Vector([min(c[i] for c in box) for i in range(3)])
    hi = Vector([max(c[i] for c in box) for i in range(3)])
    d = hi - lo
    for s in o.material_slots:
        t = s.material.node_tree
        N, K = t.nodes, t.links
        for b in [n for n in N if n.type == 'BSDF_PRINCIPLED']:
            c = N.new('ShaderNodeTexCoord')
            S = N.new('ShaderNodeSeparateXYZ')
            K.new(c.outputs['Generated'], S.inputs[0])
            H = []
            for k, (sx, sy, sz, w) in enumerate(((11, 9, 3.6, .9), (6, 6, 13, .7))):
                m = N.new('ShaderNodeMapping')
                m.inputs['Scale'].default_value = (sx * d.x, sy * d.y, sz * d.z)
                m.inputs['Location'].default_value = (seed * 1.37 % 50, k * 9.1, seed * .77 % 50)
                K.new(c.outputs['Generated'], m.inputs[0])
                n = N.new('ShaderNodeTexNoise')
                n.inputs['Scale'].default_value = 1
                n.inputs['Detail'].default_value = 2.2
                n.inputs['Roughness'].default_value = .45
                n.inputs['Distortion'].default_value = w
                K.new(m.outputs[0], n.inputs['Vector'])
                a = N.new('ShaderNodeMath')
                a.operation = 'SUBTRACT'
                a.inputs[1].default_value = .5
                K.new(n.outputs[0], a.inputs[0])
                q = N.new('ShaderNodeMath')
                q.operation = 'ABSOLUTE'
                K.new(a.outputs[0], q.inputs[0])
                r = N.new('ShaderNodeMapRange')
                r.interpolation_type = 'SMOOTHERSTEP'
                r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[
                    4].default_value = 0, .17, 1, 0
                K.new(q.outputs[0], r.inputs[0])
                H.append(r)
            z = lambda v: (v * tall - lo.z) / d.z
            legs = N.new('ShaderNodeMapRange')
            legs.inputs[1].default_value, legs.inputs[2].default_value = z(.57), z(.60)
            K.new(S.outputs['Z'], legs.inputs[0])
            mix = N.new('ShaderNodeMix')
            mix.data_type = 'FLOAT'
            K.new(legs.outputs[0], mix.inputs[0])
            K.new(H[1].outputs[0], mix.inputs[2])
            K.new(H[0].outputs[0], mix.inputs[3])
            e = N.new('ShaderNodeValToRGB')
            e.color_ramp.interpolation = 'EASE'
            E = e.color_ramp.elements
            pts = [(0, .9), (z(.10), .9), (z(.18), .35), (z(.27), .85), (z(.36), .25), (z(.50), .7), (z(.58), .5),
                (z(.63), 1), (z(.72), .45), (z(.80), .35)]
            for i, (x, v) in enumerate([(min(max(x, 0), 1), v) for x, v in pts]):
                k = E[i] if i < 2 else E.new(x)
                k.position = x
                k.color = (v, v, v, 1)
            K.new(S.outputs['Z'], e.inputs[0])
            g = N.new('ShaderNodeMath')
            g.operation = 'MULTIPLY'
            K.new(mix.outputs[0], g.inputs[0])
            K.new(e.outputs[0], g.inputs[1])
            u = N.new('ShaderNodeBump')
            u.inputs['Strength'].default_value = .75
            u.inputs['Distance'].default_value = .011 * deep
            K.new(g.outputs[0], u.inputs['Height'])
            old = b.inputs['Normal'].links
            if old:
                K.new(old[0].from_socket, u.inputs['Normal'])
            K.new(u.outputs[0], b.inputs['Normal'])


def _dye(o, suit, shirt, trousers):
    """another colour for shirt and trousers: weave, folds and wear of the picture stay"""
    import numpy as np, OpenImageIO as oiio
    sh, tr = SHIRT.get(shirt, shirt) if isinstance(shirt, str) else shirt, TROUSERS.get(trousers,
        None) if isinstance(trousers, str) else trousers
    f = _file('clothes', suit, '_diffuse.png')
    d = moviekit.made('people', 'dyed')
    tag = lambda c: 'own' if c is None else '%02x%02x%02x' % tuple(int(min(1, v) ** (1 / 2.2) * 255) for v in c)
    q = '%s/%s_%s_%s.png' % (d, suit, tag(sh), tag(tr))
    if not os.path.exists(q):
        i = oiio.ImageInput.open(f)
        a = i.read_image(0, 0, 0, 3, oiio.FLOAT)
        i.close()
        h, w = a.shape[:2]
        lin = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
        legs = np.zeros((h, w), bool)
        for x0, y0, x1, y1 in LEGS[suit]:
            legs[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)] = True
        Y = lin @ [.2126, .7152, .0722]
        for m, c in ((~legs, sh), (legs, tr)):
            if c is None:
                continue
            y = Y[m]
            use = y[(y > .004) & (y < .60)] if suit != 'male_casualsuit06' or c is tr else y
            k = (Y / max(float(np.median(use)), 1e-4)) ** (.55 if c is sh else .85)
            lin[m] = (np.clip(k, .25, 2.2)[..., None] * np.array(c))[m]
        o_ = np.clip(np.where(lin <= .0031308, lin * 12.92, 1.055 * np.maximum(lin, 1e-9) ** (1 / 2.4) - .055), 0, 1)
        u = oiio.ImageOutput.create(q)
        u.open(q, oiio.ImageSpec(w, h, 3, 'uint8'))
        u.write_image(o_.astype(np.float32))
        u.close()
    for s in o.material_slots:
        for n in s.material.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image and n.image.filepath.replace(os.sep, '/').endswith('_diffuse.png'):
                n.image = bpy.data.images.load(q, check_existing=True)


def bone(p, n):
    B = p.rig.pose.bones
    return B[n] if n in B else B['mixamorig:' + n]


def aim(p, n, to, roll=0):
    """turns a bone (and all that hangs on it) until it points to `to`, in the person's own directions: x = their
    left, y = behind them, z = up"""
    from mathutils import Matrix, Quaternion
    bpy.context.view_layer.update()
    b = bone(p, n)
    h = b.head.copy()
    q = (b.tail - b.head).rotation_difference(Vector(to))
    b.matrix = Matrix.Translation(h) @ (Quaternion(Vector(to).normalized(),
            math.radians(roll)) @ q).to_matrix().to_4x4() @ Matrix.Translation(-h) @ b.matrix


def hands(p, curl=.35):
    """relaxed fingers instead of a flat spread hand; 0 = straight, 1 = fist"""
    from mathutils import Quaternion
    R = {b.name: b.head_local for b in p.rig.data.bones}
    for S, sg in (('Left', 1), ('Right', -1)):
        k = 'mixamorig:%sHand' % S
        if k + 'Middle1' not in R:
            return
        al, ac = R[k + 'Middle1'] - R[k], R[k + 'Pinky1'] - R[k + 'Index1']
        ax = -al.cross(al.cross(ac) * sg).normalized()
        for f, more in (('Index', .8), ('Middle', 1), ('Ring', 1.1), ('Pinky', 1.2)):
            for i, a in ((1, 40), (2, 60), (3, 35)):
                b = p.rig.data.bones[k + f + str(i)]
                q = p.rig.pose.bones[b.name]
                q.rotation_mode = 'QUATERNION'
                q.rotation_quaternion = Quaternion(b.matrix_local.to_3x3().inverted() @ ax,
                    math.radians(a * more * curl))


def fist(p, side='Right', knuckle=62, middle=88, end=48, thumb=(28, 22, 38, 42)):
    """ONE hand closes round a strap, a rail, a handle: fingers all the way, the thumb across them (hands(p, 1)
    leaves it half open). The other hand stays as it is. After moves.walk and moves.grip. Angles in degrees"""
    from mathutils import Quaternion
    R = {b.name: b.head_local.copy() for b in p.rig.data.bones}
    B = p.rig.pose.bones
    k = 'mixamorig:%sHand' % side
    sg = 1 if side == 'Left' else -1
    ad = p.rig.animation_data
    if ad and ad.action:  # keys of these fingers would win against the pose
        for bag in [b for l in ad.action.layers for s in l.strips for b in s.channelbags]:
            [bag.fcurves.remove(c) for c in list(bag.fcurves)
                if any(k + f in c.data_path for f in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb'))]
    al, ac = R[k + 'Middle1'] - R[k], R[k + 'Pinky1'] - R[k + 'Index1']
    ax = -al.cross(al.cross(ac) * sg).normalized()
    def turn(n, axis, deg):
        q = B[n]
        q.rotation_mode = 'QUATERNION'
        q.rotation_quaternion = Quaternion(p.rig.data.bones[n].matrix_local.to_3x3().inverted() @ axis,
            math.radians(deg))
    for f, m in (('Index', .96), ('Middle', 1), ('Ring', 1.03), ('Pinky', 1.05)):
        [turn(k + f + str(i), ax, g * m) for i, g in ((1, knuckle), (2, middle), (3, end))]
    q = B[k + 'Thumb1']
    q.rotation_mode = 'QUATERNION'
    inv = p.rig.data.bones[k + 'Thumb1'].matrix_local.to_3x3().inverted()
    q.rotation_quaternion = Quaternion(inv @ al.normalized(), math.radians(thumb[0] * sg)) @ Quaternion(inv @ ax,
        math.radians(thumb[1]))
    fl = (R[k + 'Thumb3'] - R[k + 'Thumb2']).cross(ac).normalized()
    turn(k + 'Thumb2', fl, thumb[2])
    turn(k + 'Thumb3', fl, thumb[3])


def stand(p, seed=0, frames=0, fps=24):
    """a person who waits: arms hang, elbows a little bent, weight on one leg, head a little turned. frames: they
    breathe, shift and look about for so many pictures (nobody stands like a statue)"""
    import random
    from mathutils import Euler
    g = random.Random('%s stand %s' % (p.name, seed))
    e = lambda a: g.uniform(-a, a)
    w = g.choice((1, -1))
    for s, x in (('Left', 1), ('Right', -1)):
        aim(p, s + 'Arm', (x * (.16 + e(.04)), .04 + e(.05), -1))
        aim(p, s + 'ForeArm', (x * (.06 + e(.04)), -.20 + e(.08), -1))
        aim(p, s + 'Hand', (x * (.02 + e(.04)), -.16 + e(.06), -1), roll=x * -20)
    hands(p, .4 + e(.15))
    low = lambda: min(bone(p, k + 'ToeBase').tail.z for k in ('Left', 'Right'))
    z = low()
    # as made they stand with legs apart; one leg carries, the other stands a little forward and out
    for s, x in (('Left', 1), ('Right', -1)):
        f = (bone(p, s + 'Foot').tail - bone(p, s + 'Foot').head).copy()
        free = x != w
        aim(p, s + 'UpLeg', (x * (.10 if free else .035), -.10 if free else 0, -1))
        aim(p, s + 'Leg', (x * (.05 if free else .02), .10 if free else .02, -1))
        aim(p, s + 'Foot', (f.x + x * .02, f.y, f.z))
    h = bone(p, 'Hips')
    h.location = h.bone.matrix_local.to_3x3().inverted() @ Vector((w * .02, 0, z - low()))
    T = []
    for n, a in (('Head', (.06, .25, .04)), ('Neck', (.03, .10, .02)), ('Spine', (.03, .05, .03)),
        ('Spine1', (.02, .04, .02))):
        b = bone(p, n)
        b.rotation_mode = 'XYZ'
        b.rotation_euler = Euler([e(v) for v in a])
        T.append((b, a, Vector(b.rotation_euler)))
    bpy.context.view_layer.update()
    if frames:
        from mathutils import noise
        for f in range(1, frames + 6, 6):
            t = f / fps
            br = math.sin(2 * math.pi * t / g.choice((3.9,)) + seed)
            for k, (b, a, r) in enumerate(T):
                o = Vector(
                    [
                        noise.noise(Vector((t / (2.6 if k < 2 else 6), 7.3 * k + i,
                                hash(p.name) % 97 * 0 + sum(map(ord, p.name)) * .37))) for i in range(3)])
                b.rotation_euler = [r[i] + 1.6 * a[i] * o[i] * (1 if k < 2 else .5)
                    + (.008 * br if i == 0 and k >= 2 else 0) for i in range(3)]
                b.keyframe_insert('rotation_euler', frame=f)
    return p


def _face(b, g, much):
    """a face of its own: small steps on a few dozen sliders, symmetric in both halves"""
    d = os.path.join(S.program, 'data', 'targets')
    n = 0
    for part, count in (('nose', 5), ('mouth', 4), ('chin', 3), ('head', 2), ('cheek', 2), ('eyes', 3),
        ('forehead', 2), ('ears', 1)):
        F = sorted(f for f in os.listdir(os.path.join(d, part)) if f.endswith('.target.gz')
            and not f.startswith(('l-', 'r-')) and not any(w in f for w in ('trans-', 'angry', 'open')))
        for f in g.sample(F, min(count, len(F))):
            S.T.load_target(b, os.path.join(d, part, f), weight=round(g.uniform(.1, much), 2), name=f.split('.')[0])
            n += 1
    return n


def _tint(o, c, grey):
    """hair and brows in another colour: a dyed copy of their picture whose middle is exactly this colour, strands
    and shadows stay"""
    import numpy as np, OpenImageIO as oiio
    c = np.array(c[:3], float)
    d = moviekit.made('people', 'dyed')
    for s in o.material_slots:
        t = s.material.node_tree
        for n in [n for n in t.nodes if n.type == 'BSDF_PRINCIPLED' and n.inputs['Base Color'].links]:
            k = n.inputs['Base Color'].links[0].from_node
            while k.type != 'TEX_IMAGE' and any(i.links for i in k.inputs):
                k = next(i.links[0].from_node for i in k.inputs if i.links)
            if k.type != 'TEX_IMAGE' or not k.image:
                continue
            f = bpy.path.abspath(k.image.filepath)
            q = '%s/%s_v2_%s.png' % (d, os.path.splitext(os.path.basename(f))[0],
                '%02x%02x%02x' % tuple(int(min(1, v) ** (1 / 2.2) * 255) for v in c))
            if not os.path.exists(q):
                i = oiio.ImageInput.open(f)
                ch = i.spec().nchannels
                a = i.read_image(0, 0, 0, ch, oiio.FLOAT)
                i.close()
                h, w = a.shape[:2]
                al = a[..., 3] if ch == 4 else np.ones((h, w), np.float32)
                x = a[..., :3] / np.maximum(al, 1e-3)[..., None] if ch == 4 else a[..., :3]
                x = np.clip(x, 0, 1)
                lin = np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
                Y = lin @ [.2126, .7152, .0722]
                on = al > .5
                m = max(float(np.median(Y[on])), .002)
                hi = max(float(np.percentile(Y[on], 90)) / m, 1.05)
                g = np.clip((np.maximum(Y, 1e-5) / m) ** min(1.35, math.log(2.6) / math.log(hi)), .12, 3.5)
                r = np.clip(g[..., None] * c, 0, 1)
                r = np.where(r <= .0031308, r * 12.92, 1.055 * np.maximum(r, 1e-9) ** (1 / 2.4) - .055)
                u = oiio.ImageOutput.create(q)
                sp = oiio.ImageSpec(w, h, 4, 'uint8')
                sp.attribute('oiio:UnassociatedAlpha', 1)
                u.open(q, sp)
                u.write_image(np.dstack([r, al]).astype(np.float32))
                u.close()
            k.image = bpy.data.images.load(q, check_existing=True)
            k.image.alpha_mode = 'CHANNEL_PACKED'
            # the strands of the picture as fine relief: without it hair from behind looks like a helmet
            u = t.nodes.new('ShaderNodeBump')
            u.inputs['Strength'].default_value = .55
            u.inputs['Distance'].default_value = .0025
            w = t.nodes.new('ShaderNodeRGBToBW')
            t.links.new(k.outputs['Color'], w.inputs[0])
            v = t.nodes.new('ShaderNodeMath')
            v.operation = 'MULTIPLY'
            v.inputs[1].default_value = .5 / max(float(c @ [.2126, .7152, .0722]), .004)
            t.links.new(w.outputs[0], v.inputs[0])
            t.links.new(v.outputs[0], u.inputs['Height'])
            if n.inputs['Normal'].links:
                t.links.new(n.inputs['Normal'].links[0].from_socket, u.inputs['Normal'])
            t.links.new(u.outputs[0], n.inputs['Normal'])
            # not leather
            n.inputs['Roughness'].default_value = .68
            n.inputs['Specular IOR Level'].default_value = .28
