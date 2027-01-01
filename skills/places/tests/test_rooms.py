"""Measures what matters in floor, pane, dirt and tufts, then feeds every check something broken: it has to complain.

    python kit.py test test_rooms        40 s, processor only (the first time longer: the maps are drawn); ends with
                                         ALL RIGHT or a list

Floor: gaps, joints, lean and steps, read from the finished mesh; the mirrored bar breaks from board to board; no seam
in a strip cut out of a photo. Pane: share of the sun that passes, mirror square on and flat, against real glass.
Dirt: grime round the handle and nowhere else, colour untouched by finger marks, chips at the edges, dust on what
looks up. Tufts: flat under furniture, more threads for a near camera. Broken on purpose: joints side by side, a floor
as flat as a mirror, solid glass, no glass, the wrong handle, a material dressed twice, a forgotten foot.
"""

# kit: runs=blender needs=nanolize,surfaces-rooms

import math, os, sys, time
import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.temporary_directory = moviekit.temp()
import rooms_base as R, floor, pane, dirt, tufts, real_light as rl
import objects as lib
sc = bpy.context.scene
T0 = time.time()
BAD = []
Y = np.array([.2126, .7152, .0722])


def check(what, faults, must_complain=False):
    ok = bool(faults) if must_complain else not faults
    print('TEST %-4s %-62s %s' % ('ok' if ok else 'BAD', what, '; '.join(faults)[:170]), flush=True)
    if not ok:
        BAD.append(what + ': ' + ('did not notice the fault' if must_complain else '; '.join(faults)))


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def look(at, to, wide, w=48, h=48, spp=24, up='Y'):
    """A small linear picture (thousands of nits), seen without perspective."""
    d = bpy.data.cameras.new('c')
    d.type, d.ortho_scale, d.clip_start, d.clip_end = 'ORTHO', wide, .001, 50
    c = bpy.data.objects.new('c', d)
    sc.collection.objects.link(c)
    v = rl.Vector(to) - rl.Vector(at)
    c.location, c.rotation_euler = at, v.to_track_quat('-Z', up).to_euler()
    a = rl.shoot(sc, c, w, h, spp, threads=4) @ Y
    bpy.data.objects.remove(c)
    return a


def world(k=1.0):
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (k, k, k, 1)


def plate(n, size, z, rgb=.8, glow=0.0, normal='z', at=(0, 0)):
    a, s, b = R.material(n)
    b.inputs['Base Color'].default_value = (rgb, rgb, rgb, 1)
    b.inputs['Roughness'].default_value = 1
    b.inputs['Specular IOR Level'].default_value = 0
    if glow:
        b.inputs['Emission Color'].default_value, b.inputs['Emission Strength'].default_value, b.inputs[
            'Base Color'].default_value = (1, 1, 1, 1), glow, (0, 0, 0, 1)
    h = size / 2
    V = [(-h, -h), (h, -h), (h, h), (-h, h)]
    return R.mesh(n, [(x + at[0], y + at[1], z) if normal == 'z' else (x + at[0], z, y + at[1]) for x, y in V],
        [[(0, 1, 2, 3)]], a)


# ------------------------------------------------------------------ floor
def tops(o):
    """From the finished mesh, not from the plan: lean across every board in mm per metre, height of its middle in mm."""
    P, me = R.points(o), o.data
    n = len(P)
    lab = np.arange(n)
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get('vertices', e)
    e = e.reshape(-1, 2)
    for _ in range(60):
        m = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
        new = lab.copy()
        np.minimum.at(new, e[:, 0], m)
        np.minimum.at(new, e[:, 1], m)
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    out = []
    for i in np.unique(lab):
        q = P[lab == i]
        q = q[q[:, 2] > q[:, 2].max() - .0004]
        if np.ptp(q[:, 0]) > .02:
            A = np.stack([q[:, 0] - q[:, 0].mean(), q[:, 1] - q[:, 1].mean(), np.ones(len(q))], 1)
            k = np.linalg.lstsq(A, q[:, 2], rcond=None)[0]
            out.append((1000 * k[0], 1000 * k[2]))
    return np.array(out)


def floor_faults(o, plan):
    t = tops(o)
    bad = floor.faults(plan)
    s, d = t[:, 0].std(), t[:, 1].std()
    if not .7 < s < 5:
        bad.append('mesh: boards lean by %.2f mm per metre' % s)
    if not .02 < d < .8:
        bad.append('mesh: heights differ by %.3f mm' % d)
    if len(t) < plan['l'].size * .9:
        bad.append('mesh: %d boards of %d' % (len(t), plan['l'].size))
    return bad


f = floor.boards('Floor', (-1, -1), (1, 1), path=[(-.8, -1), (.5, 1)], seed=1)
L = floor.boards.plan
t = tops(f)
n1 = R.points(f).sum(0)
print(
    '     %d boards, gaps and joints from the plan, lean %.2f mm/m, steps %.3f mm (one sigma), measured on the mesh' % (
        len(t), t[:, 0].std(), t[:, 1].std()))
check('floor: gaps, joints, lean, steps', floor_faults(f, L))
for k in ('plank', 'old'):
    q = floor.layout((-2, -2), (2, 2), k, 'y', 5)
    check('floor: plan of kind %s' % k, floor.faults(q))
q = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in L.items()}
i = np.flatnonzero(q['row'] == 5)[0]
j = np.flatnonzero(q['row'] == 6)[0]
q['l'][j] = q['y'][i] + q['l'][i] - q['y'][j]
check('  broken on purpose: two joints side by side', floor.faults(q), True)
f2 = floor.boards('Flat_floor', (-1, -1), (1, 1), tilt=0.0, seed=1)
check('  broken on purpose: floor as flat as a mirror', floor_faults(f2, floor.boards.plan), True)
f3 = floor.boards('Again', (-1, -1), (1, 1), path=[(-.8, -1), (.5, 1)], seed=1)
f4 = floor.boards('Other', (-1, -1), (1, 1), path=[(-.8, -1), (.5, 1)], seed=2)
check('floor: same seed, same numbers; other seed, others',
    ([] if np.array_equal(R.points(f), R.points(f3)) else ['same seed gave another floor'])
    + ([] if not np.allclose(R.points(f).sum(0), R.points(f4).sum(0)) else ['the seed does nothing']))
f5 = floor.boards('Across', (-1, -.6), (1, .6), along='x', seed=1)
P = R.points(f5)
n = np.empty(len(f5.data.polygons) * 3, np.float32)
f5.data.polygons.foreach_get('normal', n)
up = float((n.reshape(-1, 3)[:, 2] > -.01).mean())
check('floor: boards along x fill the room and look up',
    ([] if abs(np.ptp(P[:, 0]) - 2) < .01 and abs(np.ptp(P[:, 1]) - 1.2) < .01
        else ['size %.2f x %.2f' % (np.ptp(P[:, 0]), np.ptp(P[:, 1]))])
    + ([] if up > .99 else ['%.0f %% of the faces look down' % (100 - 100 * up)]))


def seams(photo, width=.0572):
    """Strips cut out of a photo of planks: none may carry a seam between two planks."""
    S = floor.strips((photo,), width)
    a = floor.strips.pictures[photo] @ np.array([.2126, .7152, .0722], np.float32)
    bad = 0
    for _, mpp, x, y, l in S:
        c = a[int(y):int(min(y + l / mpp, a.shape[0])), int(x):int(x + width / mpp)].mean(0)
        bad += float((R.blur(c[None], (0, .012 / mpp))[0] - c).max()) > .06
    floor.strips.pictures.clear()
    return len(S), ([] if len(S) >= 12 and bad <= len(S) * .06 else ['%d strips, %d with a seam' % (len(S), bad)])


for k in ('wood_floor', 'wood_floor_worn'):
    n, bad = seams(k)
    check('floor: %d clean strips out of the photo %s' % (n, k), bad)
# the picture of a bright bar in the floor has to break from board to board
# a bright bar behind the floor, seen at 12 degrees, slantwise over the boards
clear()
f = floor.boards('Floor', (-1, -1), (1, 1), haze=0, wear=0, dirt=0, scratches=0, marks=0, gloss=.05, relief=0, seed=1)
bar = plate('Bar', .5, 0, glow=5, normal='y')
bar.scale = (4, 1, .04)
bar.location, bar.rotation_euler = (.707, .707, .207), (0, 0, math.radians(-45))
world(0)


def broken(o):
    a = look((-2.1, -2.1, .62), (0, 0, 0), .5, 240, 60, 16)
    top = a.max(0)
    v = top > .3 * a.max()
    a = np.maximum(a - .35 * top, 0)
    m = (a * np.arange(60)[:, None]).sum(0) / np.maximum(a.sum(0), 1e-9)
    return float(m[v].std()) if v.sum() > 60 else 0.0


b1 = broken(f)
bpy.data.objects.remove(f)
f = floor.boards('Flat_floor', (-1, -1), (1, 1), tilt=0.0, haze=0, wear=0, dirt=0, scratches=0, marks=0, gloss=.05,
    relief=0, seed=1)
b0 = broken(f)
check('floor: a mirrored bar swings by %.2f rows, on the flat floor by %.2f' % (b1, b0),
    [] if b1 > 2 * b0 and b1 > .4 else ['the reflection does not break'])

# ------------------------------------------------------------------ pane
# a plate in the sun with and without glass; a lamp mirrored in it
def sunlight(dirty, spoil=False):
    clear()
    world(0)
    plate('Plate', 1.0, 0)
    l = bpy.data.lights.new('sun', 'SUN')
    l.energy, l.angle = 100, .009
    o = bpy.data.objects.new('sun', l)
    sc.collection.objects.link(o)
    o.rotation_euler = (math.radians(20), 0, 0)
    a = look((0, 0, .5), (0, 0, 0), .3, 32, 32, 16)
    # laid flat above the plate
    g = pane.panes('Glass', [(-.6, .6, .2, 1.4, 0)], 'y', 0, 1, dirty, touch=[(0, .5)], seed=2)
    g.rotation_euler, g.location = (math.radians(-90), 0, 0), (0, -.8, .8)
    if spoil:
        m = bpy.data.materials.new('Glass_block')
        m.use_nodes = True
        t = m.node_tree
        q = t.nodes.new('ShaderNodeBsdfGlass')
        t.links.new(q.outputs[0], t.nodes['Material Output'].inputs[0])
        g.data.materials[0] = m
        sc.cycles.caustics_refractive = False
    b = look((0, 0, .5), (0, 0, 0), .3, 32, 32, 16)
    r = float(b.mean() / a.mean())
    return r, [] if .87 <= r <= .945 else ['%.3f of the sun passes (real glass .88 to .94)' % r]


for d in ('clean', 'usual'):
    r, bad = sunlight(d)
    check('pane: %s, %.3f of the sun reaches the floor' % (d, r), bad)
r, bad = sunlight('usual', True)
check('  broken on purpose: a glass surface as everybody takes it (%.3f)' % r, bad, True)


def mirror(glass=True):
    """A lamp plate of brightness 1 seen in the pane, square on (5 degrees) and flat (72 degrees)."""
    out = []
    for deg in (5, 72):
        clear()
        world(0)
        a = math.radians(deg)
        d = 1.2
        l = plate('Lamp', .5, 0, glow=1.0)
        l.location = (math.sin(a) * d, 0, math.cos(a) * d)
        l.rotation_euler = (0, a, 0)
        l.data.flip_normals()
        if glass:
            g = pane.panes('Glass', [(-.3, .3, .0, .6, 0)], 'y', 0, 1, 'clean', bulge=0, lean=0, seed=2)
            g.rotation_euler, g.location = (math.radians(-90), 0, 0), (0, -.3, 0)
        out.append(float(np.median(look((-math.sin(a) * 1.0, 0, math.cos(a) * 1.0), (0, 0, 0), .05, 16, 16, 64))))
    return out, ([] if .06 < out[0] < .11 and .20 < out[1] < .42
        else ['mirrors %.3f and %.3f (real glass .08 and .31)' % tuple(out)])


r, bad = mirror()
check('pane: mirrors %.3f square on, %.3f at 72 degrees (real .08, .31)' % tuple(r), bad)
check('  broken on purpose: no glass in the frame', mirror(False)[1], True)

# ------------------------------------------------------------------ dirt
def door(grip=0.0, at=(.31, -.01, .40), **k):
    clear()
    world(1)
    a, s, b = R.material('Paint')
    b.inputs['Base Color'].default_value, b.inputs['Roughness'].default_value = R.rgba((190, 188, 176)), .4
    P = [(x, y, z) for y in (-.01, .01) for z in (0, .5) for x in (0, .36)]
    o = R.mesh('Door', P, [[(0, 1, 3, 2), (5, 4, 6, 7), (4, 0, 2, 6), (1, 5, 7, 3), (2, 3, 7, 6), (4, 5, 1, 0)]], a,
        smooth=False)
    dirt.grip(o, at)
    dirt.edges(o)
    if grip or k:
        dirt.dress(a, grip=grip, blotch=0, **k)
    return look((.18, -1, .25), (.18, 0, .25), .5, 100, 100, 24)


clean = door()


def grime(at=(.31, -.01, .40)):
    r = door(.35, at) / np.maximum(clean, 1e-6)
    x, z = np.meshgrid((np.arange(100) + .5) / 200 - .07, .5 - (np.arange(100) + .5) / 200)
    d = np.hypot(x - .31, z - .40)
    on = (x > .01) & (x < .35) & (z > .01) & (z < .49)
    dark = [1 - float(r[on & (d >= a) & (d < b)].mean()) for a, b in ((0, .025), (.05, .07), (.16, .5))]
    return dark, ([] if dark[0] > dark[1] > dark[2] - .002 and .05 < dark[0] < .45 and abs(dark[2]) < .02
        else ['darker by %.2f at the handle, %.2f at 6 cm, %.2f far away' % tuple(dark)])


r, bad = grime()
check('dirt: grime %.2f at the handle, %.2f at 6 cm, %.2f far away' % tuple(r), bad)
check('  broken on purpose: grime round the wrong place', grime((.05, -.01, .08))[1], True)
r = float(np.abs(door(fingers=1.0, smear=1.0) / np.maximum(clean, 1e-6) - 1)[10:90, 20:80].mean())
check('dirt: finger marks leave the colour alone (%.3f in even light)' % r,
    [] if r < .03 else ['they change it by %.3f' % r])
q = door(chips=.7) / np.maximum(clean, 1e-6)
on = q[:, 14:86]
edge = np.ones_like(on, bool)
edge[2:-2, 2:-2] = False
e, m = float((np.abs(on - 1) > .05)[edge].mean()), float((np.abs(on - 1) > .05)[~edge].mean())
check('dirt: paint chipped on %.0f %% of the edge, %.0f %% of the middle' % (100 * e, 100 * m),
    [] if e > 1.5 * m and e > .03 else ['edges are not where it chips'])


def dusty(kind):
    out = []
    for dust in (0, .8):
        clear()
        world(1)
        a = lib.pbr('W', 'oak_veneer_01') if kind == 'pbr' else R.material('Black')[0]
        if kind != 'pbr':
            a.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.02, .02, .02, 1)
        o = R.mesh('Box', [(x, y, z) for z in (0, .2) for y in (-.1, .1) for x in (-.1, .1)],
            [[(4, 5, 7, 6), (0, 1, 5, 4)]], a, smooth=False)
        if dust:
            dirt.dress(a, dust=dust, blotch=0)
        out.append((look((0, 0, 1), (0, 0, 0), .15, spp=16).mean(),
                look((0, -1, .1), (0, 0, .1), .15, spp=16).mean()))
    return float(out[1][0] - out[0][0]), float(out[1][1] - out[0][1])


for k in ('black', 'pbr'):
    u, s_ = dusty(k)
    check('dirt: dust on %s: top %+.3f, upright side %+.3f' % (k, u, s_),
        [] if u > .008 and abs(s_) < .004 else ['dust does not lie on what looks up'])
try:
    a = R.material('Twice')[0]
    dirt.dress(a, dust=.1)
    dirt.dress(a, dust=.1)
    check('  broken on purpose: a material dressed twice', [], True)
except ValueError as e:
    check('  broken on purpose: a material dressed twice', [str(e)], True)

# ------------------------------------------------------------------ tufts
def tips(o):
    a = np.empty(len(o.data.points) * 3, np.float32)
    o.data.points.foreach_get('position', a)
    return a.reshape(-1, len(o.data.points) // len(o.data.curves), 3)


def pressed(P, feet):
    bad = []
    h = P[:, :, 2].max(1)
    for x, y, r in feet:
        u = np.hypot(P[:, -1, 0] - x, P[:, -1, 1] - y) < r
        if u.sum() < 5 or h[u].max() > np.percentile(h[~u], 10):
            bad.append('under the foot at %.2f, %.2f a tuft stands %.1f mm high (the rest %.1f)' % (x, y,
                    1000 * h[u].max(), 1000 * np.median(h)))
    return bad


clear()
feet = [(.1, .1, .02), (-.2, -.15, .03)]
a = tufts.rug('Rug', (.7, .6), picture='tribal', feet=feet, path=[(-.3, 0), (.3, .1)], nearest=1.0, seed=3)
P = tips(a[0])
check('tufts: pressed flat under furniture feet', pressed(P, feet))
check('  broken on purpose: a foot that nobody told the rug about', pressed(P, [(.2, -.2, .02)]), True)
b = tufts.rug('Rug2', (.7, .6), picture='tribal', feet=feet, path=[(-.3, 0), (.3, .1)], nearest=1.0, seed=3)
c = tufts.rug('Rug3', (.7, .6), picture='tribal', feet=feet, nearest=1.0, seed=4)
check('tufts: same seed, same rug; other seed, another',
    ([] if np.array_equal(P, tips(b[0])) else ['same seed gave another rug'])
    + ([] if tips(c[0]).shape != P.shape or not np.allclose(tips(c[0]), P) else ['the seed does nothing']))
n = [len(tufts.rug('N', (.5, .4), kind=k, nearest=d, seed=1)[0].data.curves) for k in ('rug', 'door',
        'bath') for d in (2.0, .4)]
check('tufts: more threads for a near camera (%s)' % ', '.join(map(str, n)),
    [] if n[1] > 3 * n[0] and n[3] > n[2] and n[5] > n[4] else ['the distance changes nothing'])

# ------------------------------------------------------------------ the file
live = [o.name for o in bpy.data.objects
    if any(m.type in ('CLOTH', 'SOFT_BODY', 'FLUID', 'PARTICLE_SYSTEM', 'DYNAMIC_PAINT',
            'NODES') for m in o.modifiers) or (o.animation_data and o.animation_data.drivers)]
check('file: no live simulation, no scripts, no drivers', live + [t.name for t in bpy.data.texts])
print('%d s' % (time.time() - T0))
print('ALL RIGHT' if not BAD else 'WRONG: ' + '; '.join(BAD), flush=True)
