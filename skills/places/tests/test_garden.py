"""Measures what matters in the garden modules (lawn, leaves, stains, breeze) and in sky_for_sun of the skill light.

    python kit.py test test_garden        40 to 60 s, processor only (the first time longer: leaf sheets and skies are
                                          prepared once); ends with ALL RIGHT or a list

Lawn: nothing grows inside hard things, mowing height, fringe over the slab, pressed under a hose, colour in the sun
beside a white card. Leaves: light that comes through, dark veins, no leaf through another. Stains: rust follows the
chair, all causes paint something, nonsense is refused. Wind: loops without a jump, leaves and motion blur. Sky: lux
on the ground, one sun and at the right place.
"""

# kit: runs=blender needs=nanolize,surfaces-garden

import importlib.util
import json
import math
import os
import sys
import time
import types


import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import breeze, garden_base as gb, lawn, leaves, real_light as rl, sky_for_sun, stains

BAD, T0 = [], time.time()


def ok(good, text):
    print('TEST %s %5.1f s  %s' % ('ok ' if good else 'BAD', time.time() - T0, text), flush=True)
    if not good:
        BAD.append(text)


def clean():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_recursive=True)


sc = bpy.context.scene
clean()
sc.render.engine = 'CYCLES'
sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.transmission_bounces = 8, 4, 6

# ------------------------------------------------------------------ lawn
things = [lawn.thing('slab', gb.box(-1.2, -1.0, 1.2, 0), top=.03), lawn.thing('post', gb.box(.55, .75, .65, .85), top=1.2), lawn.thing('stone', gb.disc(-.5, .9, .09), top=.05),
          lawn.thing('hose', gb.box(-.9, .5, -.2, .53), top=.02, soft=True), lawn.lane([(1.0, 0), (1.0, 1.5)], .3)]
L = lawn.grow(gb.box(-1.2, 0, 1.2, 1.5), things, seed=5)
said = lawn.check(L)
ok(not said,
    'lawn: %.0f shoots a square metre (evenness %.2f), %s' % (L.per_m2, L.spread,
        '; '.join(said) or 'nothing grows inside slab, post or stone'))
t = L.tips()
ok(abs(np.median(t) / L.cut - 1) < .1 and .03 < t.std() / L.cut < .3,
    'mown at %.1f mm (wanted %.0f, spread %.1f), %s cut tips' % (np.median(t) * 1000, L.cut * 1000, t.std() * 1000,
        format(len(t), ',')))


def points(L, start):
    """All mesh points of some layers in the world."""
    out = []
    for l, o in ((l,
            bpy.data.objects['LAWN_' + l['name']]) for l in L.layers if l['name'].startswith(start) and 'LAWN_'
        + l['name'] in bpy.data.objects):
        store = sorted(o.modifiers[0][next(k for k in o.modifiers[0].keys() if k.startswith('Socket'))].objects,
            key=lambda q: q.name)
        for i in np.unique(l['pick']):
            v = np.empty(len(store[i].data.vertices) * 3, np.float32)
            store[i].data.vertices.foreach_get('co', v)
            v = v.reshape(-1, 3)
            for k in np.nonzero(l['pick'] == i)[0]:
                out.append(gb.turn(np.broadcast_to(l['turn'][k], (len(v), 4)), v * l['size'][k]) + l['at'][k])
    return np.concatenate(out)


F, C = points(L, 'fringe0'), points(L, 'clumps')
far = C[(C[:, 1] > .3) & (np.abs(C[:, 0]) < .4) & ((C[:, 1] < .42) | (C[:, 1] > 1.1))]
hf, hc = np.percentile(F[:, 2], 95), np.percentile(far[:, 2], 95)
over = (F[:, 1] < -.004).mean()
ok(hf > hc * 1.12 and over > .05,
    'fringe at the slab: %.0f mm high, the lawn %.0f; %.0f %% of its points hang over the concrete' % (hf * 1000,
        hc * 1000, over * 100))
inside = ((F[:, 1] < -.002) & (F[:, 2] < .029)).sum()
ok(inside == 0, 'blades inside the concrete: %d' % inside)
P = C[(np.abs(C[:, 0] + .55) < .3) & (np.abs(C[:, 1] - .515) < .012)]
ok(np.percentile(P[:, 2], 95) < .66 * hc,
    'pressed down under the hose: %.0f mm' % (np.percentile(P[:, 2], 95) * 1000))
print('      ', L.report)

# colour in the sun beside a white card
sun = rl.daylight(sc, 35, 215)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
sc.collection.objects.link(cam)
cam.location, cam.data.lens = (0, -1.0, 1.5), 50
cam.rotation_euler = (Vector((0, 1.15, 0)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.camera = cam
bpy.context.view_layer.update()
a = rl.shoot(sc, cam, 56, 32, 40, threads=4).reshape(-1, 3).mean(0)
card = rl.lux(sc, (0, .5, .4), spp=64)[1] / math.pi
c = a / card
ok(abs(c[0] / c[1] - .80) < .09 and abs(c[2] / c[1] - .25) < .07 and .065 < c @ gb.Y < .15,
   'sunlit lawn beside a white card: red/green %.2f (.80), blue/green %.2f (.25), brightness %.3f' % (c[0] / c[1], c[2] / c[1], c @ gb.Y))


def mark(L):
    return [(l['name'], len(l['at']),
            round(float(np.abs(l['at']).sum() + np.abs(l['turn']).sum() + l['pick'].sum()), 3)) for l in L.layers]


small = gb.box(0, 0, .5, .5)
m1, m2, m3 = [mark(lawn.grow(small, seed=s, soil=False, name='S%d' % i)) for i, s in enumerate((7, 7, 8))]
ok(m1 == m2 and m1 != m3, 'the same seed gives the same lawn, another seed another one')
wrong = lawn.grow(gb.box(-.5, -.3, .5, .3), [], seed=2, soil=False, name='W')
said = lawn.check(wrong, [lawn.thing('slab', gb.box(-.5, -.3, .5, 0))])
ok(any('inside the slab' in s for s in said),
    'a lawn that was not told of its slab is noticed: %s' % (said[0] if said else 'NOTHING SAID'))
clean()

# ------------------------------------------------------------------ leaves
sp = leaves.species('maple')
n = [len(leaves.shape(sp, 0, lv, 3)['tris']) for lv in ('near', 'mid', 'far')]
ok(n[0] > 500 > n[1] > n[2] > 20, 'maple leaf: %d, %d, %d triangles near, mid, far' % tuple(n))
T = gb.read(sp['through'], 1)
v, b = [], []
for q in sp['cards']:
    uv = q['map'][0] + q['vein'][q['vk'] > .6][:, :1] * q['map'][1] + q['vein'][q['vk'] > .6][:, 1:] * q['map'][2]
    uv = uv[40:]
    v.append(T[((1 - uv[:, 1]) * T.shape[0]).astype(int), (uv[:, 0] * T.shape[1]).astype(int)].mean())
    b.append(.5)
ok(np.mean(v) < .42,
    'veins in the light that comes through: %.0f %% of the brightness of the blade' % (100 * np.mean(v) / np.mean(b)))
sc.world.node_tree.nodes.clear()
l = bpy.data.lights.new('s', 'SUN')
l.energy, l.angle = 100, .01
so = bpy.data.objects.new('s', l)
sc.collection.objects.link(so)
leaves.one('maple', (0, 0, 0), seed=9, faults=0, stalk=.05)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
sc.collection.objects.link(cam)
cam.data.type, cam.data.ortho_scale = 'ORTHO', .035
sc.camera = cam
cam.location = (.0, .062, .4)
share = []
for turn in (math.pi, 0):  # light from below comes through, light from above is thrown back
    so.rotation_euler = (turn, 0, 0)
    bpy.context.view_layer.update()
    p = rl.shoot(sc, cam, 32, 18, 24, threads=4).reshape(-1, 3)
    share.append(np.median(p, 0) * math.pi / 100)
want = np.array(sp['thr'])
ok(np.abs(share[0][:2] / want[:2] - 1).max() < .35,
    'light through a maple leaf: %.3f %.3f %.4f (wanted %.3f %.3f %.4f), thrown back %.3f %.3f %.3f' % (*share[0],
        *want, *share[1]))
clean()
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
sc.collection.objects.link(cam)
cam.location = (0, -.6, 0)
B = leaves.branch('maple', (.5, 0, 0), (-1, 0, .1), .7, (0, .5, .8), cam, 6)
k = leaves.crossings(B)
ok(k == 0 and len(B.at) > 25, '%d leaves on the branch, %d cut through each other' % (len(B.at), k))
B.at[1], B.turn[1], B.middle[1] = B.at[0] + .004, B.turn[0], B.middle[0]
ok(leaves.crossings(B) > 0, 'a leaf put into another one is noticed')
clean()

# ------------------------------------------------------------------ stains
def rust(at):
    s = stains.Sheet('T', 'slab', 1.0, .8, px=260, seed=2, grain=None).cause('feet', at=[at]).paint()
    m = s.M['rust']
    i, j = np.unravel_index(m.argmax(), m.shape)
    return j / 260, .8 - i / 260


a, b = rust((.3, .3)), rust((.7, .5))
ok(math.dist(a, (.3, .3)) < .05 and math.dist(b, (.7, .5)) < .05,
    'rust stands under the chair foot (%.2f %.2f) and moves with it (%.2f %.2f)' % (*a, *b))
W = stains.Sheet('T', 'lap', 2.0, 1.6, px=260, seed=2).cause('sill', x0=.6, x1=1.4, y=1.2).paint()
lum = W.C @ gb.Y
row = slice(int(.42 * 260), int(.75 * 260))
end = np.minimum(lum[row, int(.55 * 260):int(.65 * 260)].mean(), lum[row, int(1.35 * 260):int(1.45 * 260)].mean())
clear = lum[row, int(.05 * 260):int(.40 * 260)].mean()
ok(end < clear * .93,
    'below the ends of the sill the wall is %.0f %% darker than beside it' % (100 * (1 - end / clear)))
for what, k in (('sill', dict(x0=3, x1=4, y=1)), ('ghost', {})):
    try:
        W.cause(what, **k)
        ok(False, 'a cause that cannot be was accepted: ' + what)
    except ValueError as e:
        ok(True, 'refused: %s' % str(e)[:90])
clean()

# every cause paints something, every mesh can be built
used = {'lap': [('soffit', {}), ('sill', dict(x0=.2, x1=.7, y=.7)), ('nails', {}), ('tap', dict(x=.8, y=.4)), ('soil', {}), ('lamp', dict(x=.5, y=.8)), ('scuffs', dict(x0=.1, x1=.4, y=.3)), ('joint', dict(x=.5))],
        'slab': [('lane', dict(way=[(.2, 0), (.6, 1)])), ('pot', dict(x=.5, y=.5)), ('pot', dict(x=.5, y=.5, was=True)), ('feet', dict(at=[(.3, .3)])), ('tap', dict(x=.5, y=.5)), ('edge', dict(side='x0', of='bed')),
                 ('grill', dict(x=.5, y=.5)), ('tree', dict(n=3)), ('crack', dict(a=(.1, .1), b=(.8, .7)))],
        'boards': [('rails', dict(y=(.2, .8))), ('soil', {}), ('top', {}), ('sprinkler', dict(y=.5))]}
dull, wild = [], []
for kind, causes in used.items():
    bare = stains.Sheet('U', kind, 1.12, 1.0, px=130, seed=2, grain=None).paint()
    for what, k in causes:
        s = stains.Sheet('U', kind, 1.12, 1.0, px=130, seed=2, grain=None).cause(what, **k).paint()
        if np.abs(s.C - bare.C).max() < .01:
            dull.append(what)
        if not (np.isfinite(s.C).all() and np.isfinite(s.R).all() and np.isfinite(s.Z).all()):
            wild.append(what)
ok(not dull and not wild,
    'all %d causes paint something%s' % (sum(len(v) for v in used.values()),
        '' if not dull + wild else ', but not: %s; not a number: %s' % (dull, wild)))

# ------------------------------------------------------------------ wind
W = breeze.Wind(loop=8)
t = np.array((0, 8.0))
jump = max(abs(np.diff(W.at(t + d, 1.3, 2.1))[0]) for d in (0, .01, -.01))
ok(jump < 1e-9, 'wind at the end of the loop: jump %.1e' % jump)
try:
    core = moviekit.store('headless-cinema', 'core', 'wind.py')
    sys.modules['layout'] = types.SimpleNamespace(FPS=30)
    m = importlib.util.module_from_spec(s := importlib.util.spec_from_file_location('hc_wind', core))
    s.loader.exec_module(m)
    g = gb.rng(1)
    q = g.uniform(0, 14, 400), g.uniform(-8, 8, 400), g.uniform(-2, 12, 400)
    d = np.abs(breeze.Wind.headless().at(*q) - np.asarray(m.at(*q))).max()
    ok(d < 1e-6, 'the same wind as headless-cinema: largest difference %.1e' % d)
except moviekit.Missing:
    print('     (headless-cinema is not here: its wind was not compared)')
G = lawn.grow(gb.box(0, 0, .6, .6), [], seed=4, wind=W.dir, soil=False, name='G')
step = breeze.grass(G, W, 1, 192)
ok(.0002 < step < .02, 'grass in the wind: at most %.1f mm from picture to picture' % (step * 1000))
v = gb.Soup().add([(x, 0, z) for z in (0, .5, 1) for x in (0, .1)], [(0, 1, 3, 2), (2, 3, 5, 4)]).mesh('reed')
reed = gb.link('reed', v)
step = breeze.sway(reed, W, 1, 192, lean=.2, flutter=.004)


def reed_top(f):
    sc.frame_set(f)
    return np.array(reed.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices[5].co[:])


a, b, c = reed_top(1), reed_top(70), reed_top(193)
ok(np.abs(a - c).max() < 1e-6 and max(a[0], b[0]) > .11,
    'a reed leans downwind (%.0f mm) and begins again without a jump' % ((max(a[0], b[0]) - .1) * 1000))
clean()
B = leaves.branch('maple', (.35, 0, 0), (-1, 0, .1), .5, (0, .5, .8), None, 6, level='mid')
step = breeze.branch(B, W, 1, 192)


def leaf_places(f):
    sc.frame_set(int(f), subframe=f % 1)
    dg = bpy.context.evaluated_depsgraph_get()
    return np.array([i.matrix_world.translation[:] for i in dg.object_instances if i.is_instance])


a, b, c = leaf_places(1), leaf_places(60.0), leaf_places(193)
ok(np.abs(a - c).max() < 1e-5 and np.abs(a - b).max() > .002,
    'leaves move up to %.0f mm and stand after 192 pictures where they began (%.1e)' % (np.abs(a - b).max() * 1000,
        np.abs(a - c).max()))
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
sc.collection.objects.link(cam)
cam.location, cam.rotation_euler, cam.data.lens = (0, -.8, .05), (math.pi / 2, 0, 0), 50
sc.camera = cam
fast = int(np.argmax([np.abs(W.at((f + 1) / 24) - W.at(f / 24)) for f in range(190)])) + 1
sc.frame_set(fast)
rl.daylight(sc, 40, 200)
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage, sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.device = 120, 68, 100, 12, False, 'CPU'
r.threads_mode, r.threads, r.image_settings.file_format, r.motion_blur_shutter = 'FIXED', 4, 'OPEN_EXR', 2.0
pic = []
for blur in (False, True):
    r.use_motion_blur, r.filepath = blur, moviekit.temp() + '/garden_blur_%d.exr' % os.getpid()
    bpy.ops.render.render(write_still=True)
    pic.append(gb.read(r.filepath))
    os.remove(r.filepath)
d = np.abs(pic[0] - pic[1]).mean() / pic[0].mean()
ok(d > .01, 'motion blur sees the moving leaves (pictures differ by %.0f %%)' % (100 * d))
clean()

# ------------------------------------------------------------------ sky
def _up(gain):  # what the camera sees when it looks at the open sky, and what lands on the ground
    K_ = sky_for_sun.light(sc, 30, 235, clouds=gain)
    K_['sun'].hide_render = True
    lx, _ = rl.lux(sc, (0, 0, 1), spp=300)
    c_ = bpy.data.objects.new('UP', bpy.data.cameras.new('UP'))
    sc.collection.objects.link(c_)
    c_.location = (0, 0, 60)
    c_.rotation_euler = (math.pi * .75, 0, 0)
    r_ = sc.render
    keep = (sc.camera, r_.resolution_x, r_.resolution_y, r_.resolution_percentage, r_.filepath,
        r_.image_settings.file_format, sc.cycles.samples)
    sc.camera = c_
    r_.resolution_x = r_.resolution_y = 16
    r_.resolution_percentage = 100
    sc.cycles.samples = 4
    r_.image_settings.file_format = 'OPEN_EXR'
    r_.filepath = moviekit.temp() + '/up_%d.exr' % os.getpid()
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(r_.filepath)
    v_ = float(np.mean(np.array(im.pixels[:]).reshape(-1, 4)[:, 1]))
    bpy.data.images.remove(im)
    os.remove(r_.filepath)
    sc.camera, r_.resolution_x, r_.resolution_y, r_.resolution_percentage, r_.filepath, r_.image_settings.file_format, sc.cycles.samples = keep
    bpy.data.objects.remove(c_)
    return lx, v_


_a, _b = _up(1.0), _up(2.3)
ok(abs(_b[0] / _a[0] - 1) < .05 and 2.1 < _b[1] / _a[1] < 2.7,
    'clouds=2.3: the camera sees the sky %.2f times as bright, the ground gets %.2f times as much light' % (
        _b[1] / _a[1], _b[0] / _a[0]))
K = sky_for_sun.light(sc, 30, 235)
ok(abs(K['sky_lux'] / K['wanted'] - 1) < .02, 'sky, added up: %.0f lux of %.0f' % (K['sky_lux'], K['wanted']))
K['sun'].hide_render = True
e, _ = rl.lux(sc, (0, 0, 1), spp=600)
ok(abs(e / K['wanted'] - 1) < .08, 'sky, rendered on a white card: %.0f lux' % e)
K['sun'].hide_render = False
e, _ = rl.lux(sc, (0, 0, 1), normal=K['to_sun'], spp=300)
ok(abs(e / (K['sun_lux'] + K['wanted']) - 1) < .20, 'across the rays with the sun: %.0f lux' % e)
A = gb.read(K['path'])
f = A[:A.shape[0] // 2].reshape(32, A.shape[0] // 64, 128, A.shape[1] // 128, 3).mean((1, 3)) @ gb.Y
el, az = sky_for_sun._angles(64, 128)
i, j = np.unravel_index(f.argmax(), f.shape)
off = math.degrees(sky_for_sun._away(el[i:i + 1], az[j:j + 1], math.radians(30), math.radians(235))[0, 0])
ok(off < 14 and f.max() < 30 * np.median(f),
    'the glow stands round our sun (%.0f degrees off), no second sun (brightest place %.0f x the usual sky)' % (off,
        f.max() / np.median(f)))

clean()
# a drawn sky with a note where its sun is: brightest is the edge of a cloud 12 degrees beside it
for hidden in (True, False):
    S = np.zeros((128, 256, 3), np.float32) + (.8, 1.0, 1.4)
    el, az = sky_for_sun._angles(128, 256)
    S += 9 * np.exp(-(np.degrees(sky_for_sun._away(el, az, math.radians(27), math.radians(102))) / 3) ** 2)[..., None]
    if not hidden:
        S[np.degrees(sky_for_sun._away(el, az, math.radians(27), math.radians(90))) < 1.2] = 4000
    p = moviekit.temp() + '/drawn_%d_%d.exr' % (os.getpid(), hidden)
    im = bpy.data.images.new('drawn', 256, 128, alpha=False, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.concatenate([S[::-1], np.ones((128, 256, 1))], -1).astype(np.float32).ravel())
    im.filepath_raw, im.file_format = p, 'OPEN_EXR'
    im.save()
    json.dump({'sun': {'height': 27, 'compass': 90}}, open(p[:-4] + '.json', 'w'))
    K = sky_for_sun.light(sc, 27, 235, p)
    A = gb.read(K['path']) @ gb.Y
    el, az = sky_for_sun._angles(*A.shape)
    i, j = np.unravel_index(np.where(el[:, None] > .1, A, 0).argmax(), A.shape)
    ok(K['taken'] != hidden and abs(math.degrees(az[j]) % 360 - 247) < 4 and np.allclose(K['wb'], 1),
       'drawn sky, sun %s: %s; its cloud edge stands at %.0f, 12 degrees beside our sun at 235' % ('hidden' if hidden else 'in view', 'taken out' if K['taken'] else 'left alone', math.degrees(az[j]) % 360))
    for f in (p, p[:-4] + '.json', K['path'], K['path'][:-4] + '.npz'):
        os.remove(f)

print('%s   (%.0f s)' % ('ALL RIGHT' if not BAD else 'WRONG: ' + '; '.join(BAD), time.time() - T0), flush=True)
