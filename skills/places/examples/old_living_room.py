"""A corner of an old American living room with a low winter sun behind a sash window: floor, pane, dirt and tufts at work.

    python kit.py run old_living_room -- --still OUT.png [--pct 100] [--spp 160] [--card]
    python kit.py run old_living_room -- --still PLAIN.png --plain        the same view as it is usually built: floor
                                                                          from one photo, a hole instead of glass,
                                                                          clean things, a flat rug

    --no floor,pane,dirt,tufts     leaves single ones out
    --view floor|pane|rug|front|top     close by, as a piece of a 4K picture
    --crop x0,x1,y0,y1     only a piece;  --glass clean|usual|dirty;  --ev 10.7;  --threads 4

In front of another tool: blender -b --factory-startup -P old_living_room.py -P TOOL.py -- ...

Things of the object library it needs besides surfaces-rooms: python kit.py run library get "acg:Grass005 res=2k"
ph:painted_wooden_chair_01 ph:book_encyclopedia_set_01 ph:wall_clock (all CC0). 1920 x 1080 with 160 samples: 74 s on an
RTX 3090 that others used too, 2.4 GB there.
"""

# kit: runs=blender needs=nanolize,surfaces-rooms card=optional

import math, os, random, sys, time
import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.temporary_directory = moviekit.temp()
import objects as lib
import craft, real_light as rl
import numpy as np
from mathutils import Vector
import rooms_base as R, floor, pane
arg = lambda n, d: type(d)(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d
PLAIN, OLD = '--plain' in sys.argv, '--old-dirt' in sys.argv
NO = set(arg('--no', '').split(',')) | ({'floor', 'pane', 'dirt', 'tufts'} if PLAIN else set())
sc = bpy.context.scene
rnd = random.Random(5)
T0 = time.time()


# ------------------------------------------------------------------ helpers
def mat(n, rgb, r=.5, metal=0, relief=0, grain=250, vary=(.008, .06, .08), size=4.0):
    a, s, b = R.material(n)
    b.inputs['Base Color'].default_value, b.inputs['Roughness'].default_value, b.inputs[
        'Metallic'].default_value = R.rgba(rgb), r, metal
    if relief:
        s.put(b.inputs['Normal'],
            s.bump(s.mul(s.noise(s.new('ShaderNodeTexCoord').outputs['Object'], grain, 3), relief)))
    return craft.vary(a, *vary, scale=size) if vary else a


def box(n, lo, hi, m, bevel=.002, at=(0, 0, 0), rot=(0, 0, 0)):
    (a, b, c), (x, y, z) = lo, hi
    o = R.mesh(n, [(a, b, c), (x, b, c), (x, y, c), (a, y, c), (a, b, z), (x, b, z), (x, y, z), (a, y, z)],
        [[(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]], m, smooth=bool(bevel))
    o.location, o.rotation_euler = at, rot
    return craft.bevel(o, bevel) if bevel else o


def lathe(n, prof, m, at=(0, 0, 0), rot=(0, 0, 0), k=64):
    v = [(r * math.cos(2 * math.pi * i / k), r * math.sin(2 * math.pi * i / k), z) for r, z in prof for i in range(k)]
    o = R.mesh(n, v,
        [[(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k,
                    (j + 1) * k + i) for j in range(len(prof) - 1) for i in range(k)]], m)
    o.location, o.rotation_euler = at, rot
    return o


def tube(n, pts, r, m):
    c = bpy.data.curves.new(n, 'CURVE')
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.use_fill_caps = '3D', r, 4, True
    s = c.splines.new('POLY')
    s.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        s.points[i].co = (*p, 1)
    o = bpy.data.objects.new(n, c)
    sc.collection.objects.link(o)
    c.materials.append(m)
    return o


def strip(n, prof, p0, p1, u, w, m):
    """A planed strip of wood: its profile (across, off the wall) drawn from p0 to p1."""
    p0, p1, u, w = Vector(p0), Vector(p1), Vector(u), Vector(w)
    k = len(prof)
    V = [p + u * x + w * y for p in (p0, p1) for x, y in prof]
    o = R.mesh(n, V, [[(j, j + 1, k + j + 1, k + j) for j in range(k - 1)]], m)
    o.data.set_sharp_from_angle(angle=math.radians(35))
    return o


# ------------------------------------------------------------------ the room: x -2 to 2.2, y -2.6 to 2, 2.44 m high;
# the window is in the far wall
X0, X1, Y0, Y1, H = -2.0, 2.2, -2.6, 2.0, 2.44
WX = (-.98, .06)
WZ = (.62, 2.02)
NX = (-1.7, 1.3)
NZ = (.55, 2.10)
paint = mat('Wall_paint', (214, 208, 190), .62, relief=.55, grain=260, vary=(.004, .05, .10), size=1.3)
ceil = mat('Ceiling_paint', (232, 230, 224), .8, relief=.5, grain=180, vary=(.003, .03, .05), size=1)
trim = mat('Trim_paint', (228, 225, 214), .36, relief=.10, grain=60, vary=(.004, .05, .10), size=5)


def wall(n, y, x0, x1, hole, m, t=.15, flip=1):
    """A wall along x at y with one opening (a0, a1, z0, z1), t thick to the outside: one piece, so that it has one
    colour."""
    a, b, c, d = hole
    V = [(x, q, z) for q in (y, y + t * flip) for x, z in ((x0, 0), (x1, 0), (x1, H), (x0, H), (a, c), (b, c), (b, d),
            (a, d))]
    F = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    R.mesh(n, V,
        [[f if flip > 0 else f[::-1] for f in F] + [tuple(i + 8 for i in (f[::-1] if flip > 0 else f)) for f in F]
            + [(4, 5, 13, 12), (5, 6, 14, 13), (6, 7, 15, 14), (7, 4, 12, 15)]], m, smooth=False)


wall('Wall_far', Y1, X0 - .15, X1 + .15, (WX[0], WX[1], WZ[0] - .012, WZ[1]), paint)
wall('Wall_near', Y0, X0 - .15, X1 + .15, (*NX, *NZ), paint, flip=-1)
box('Wall_left', (X0 - .15, Y0, 0), (X0, Y1, H), paint, 0)
box('Wall_right', (X1, Y0, 0), (X1 + .15, Y1, H), paint, 0)
box('Ceiling', (X0 - .15, Y0 - .15, H), (X1 + .15, Y1 + .15, H + .1), ceil, 0)
BASE = ((0, .0), (0, .0150), (.104, .0150), (.110, .0138), (.114, .0112), (.119, .0100), (.127, .0092), (.133, .0070),
    (.137, .0030), (.138, 0))
for n, a, b, w in (('far', (X0, Y1, 0), (X1, Y1, 0), (0, -1, 0)), ('left', (X0, Y0, 0), (X0, Y1, 0), (1, 0, 0)),
    ('right', (X1, Y1, 0), (X1, Y0, 0), (-1, 0, 0))):
    strip('Baseboard_' + n, BASE, a, b, (0, 0, 1), w, trim)
    q = Vector(w) * .024
    tube('Shoe_' + n, [Vector(a) + q + Vector((0, 0, .008)), Vector(b) + q + Vector((0, 0, .008))], .009, trim)


def sash_window(n, y, a0, a1, z0, z1, m, out=1):
    """American double-hung window: two sashes of three by two panes, sill, casing."""
    # rails and bars end at the stiles: nothing lies twice in one place
    B = lambda k, a, b, c, d, e=0, t=.019: box('%s_%s' % (n, k), (a, y + e - t, c), (b, y + e + t, d), m, .0025)
    mid = (z0 + z1) / 2
    i, j = a0 + .0445, a1 - .0445
    for s, (c, d, e) in enumerate(((z0, mid + .02, 0), (mid - .02, z1, .045 * out))):
        B('l%d' % s, a0, a0 + .045, c, d, e)
        B('r%d' % s, a1 - .045, a1, c, d, e)
        B('b%d' % s, i, j, c, c + .05, e, .0186)
        B('t%d' % s, i, j, d - .045, d, e, .0186)
        B('m%d' % s, i, j, (c + d) / 2 - .011, (c + d) / 2 + .011, e, .0140)
        for k in (1, 2):
            q = a0 + (a1 - a0) * k / 3
            B('v%d%d' % (s, k), q - .011, q + .011, c + .0495, d - .0445, e, .0150)
    l = bpy.data.lights.new(n + '_portal', 'AREA')
    l.shape, l.size, l.size_y, l.cycles.is_portal = 'RECTANGLE', a1 - a0, z1 - z0, True
    o = bpy.data.objects.new(n + '_portal', l)
    sc.collection.objects.link(o)
    o.location = ((a0 + a1) / 2, y + .12 * out, (z0 + z1) / 2)
    o.rotation_euler = Vector((0, -out, 0)).to_track_quat('-Z', 'Y').to_euler()


sash_window('Window', Y1 + .075, *WX, *WZ, trim)
sash_window('Window_near', Y0 - .075, *NX, *NZ, trim, -1)
CASING = ((0, 0), (0, .0095), (.0035, .0112), (.0078, .0092), (.0088, .0078), (.030, .0088), (.052, .0108),
    (.0605, .0150), (.066, .0190), (.0775, .0178), (.079, 0))
strip('Casing_l', CASING, (WX[0] - .004, Y1, WZ[0]), (WX[0] - .004, Y1, WZ[1] + .083), (-1, 0, 0), (0, -1, 0), trim)
strip('Casing_r', CASING, (WX[1] + .004, Y1, WZ[0]), (WX[1] + .004, Y1, WZ[1] + .083), (1, 0, 0), (0, -1, 0), trim)
strip('Casing_t', CASING, (WX[0] - .083, Y1, WZ[1] + .004), (WX[1] + .083, Y1, WZ[1] + .004), (0, 0, 1), (0, -1, 0),
    trim)
box('Window_board', (WX[0] - .11, Y1 - .055, WZ[0] - .028), (WX[1] + .11, Y1 + .06, WZ[0]), trim, .006)
box('Apron', (WX[0] - .083, Y1 - .016, WZ[0] - .105), (WX[1] + .083, Y1, WZ[0] - .028), trim, .003)
tube('Sash_lift',
    [(-.60, Y1 + .050, WZ[0] + .030), (-.60, Y1 + .036, WZ[0] + .030), (-.52, Y1 + .036, WZ[0] + .030),
        (-.52, Y1 + .050, WZ[0] + .030)], .004, mat('Brass', (190, 160, 104), .35, 1, vary=(.01, .10, .12), size=30))

# ------------------------------------------------------------------ outside: lawn, the neighbour's house in its own
# shade, a bare tree
grass = lib.pbr('Lawn', 'acg_grass005', scale_m=1.6, variation=.3, saturation=.55, value=.8)
ground = R.mesh('Lawn', [(-40, Y1 + .15, -.55), (40, Y1 + .15, -.55), (40, 60, -.55), (-40, 60, -.55)],
    [[(0, 1, 2, 3)]], grass)
R.mesh('Yard', [(-40, -60, -.55), (40, -60, -.55), (40, Y0 - .15, -.55), (-40, Y0 - .15, -.55)], [[(0, 1, 2, 3)]],
    grass)
side, roof, dark = mat('Siding', (176, 182, 184), .6, vary=(.006, .06, .08), size=.6), mat('Shingles', (92, 88, 86),
    .85, relief=2, grain=9, size=2), mat('Dark_window', (40, 46, 54), .08, vary=None)
for i in range(30):
    box('Siding_%02d' % i, (-4.6, 13.0 + rnd.uniform(-.003, .003), -.35 + i * .115),
        (3.2, 13.02, -.35 + (i + 1) * .115 + .01), side, 0, rot=(math.radians(-.35), 0, 0))
box('House', (-4.55, 13.03, -.55), (3.15, 20, 3.1), side, 0)
R.mesh('House_roof', [(-5, 12.5, 2.95), (3.6, 12.5, 2.95), (3.6, 16.5, 5.4), (-5, 16.5, 5.4)], [[(0, 1, 2, 3)]], roof)
box('House_gutter', (-5, 12.42, 2.9), (3.6, 12.54, 3.02), trim, .02)
# 4 mm in front of the upright ones: two boards in one place show black squares
for x in (-3.4, -.9, 1.5):
    box('House_window', (x - .45, 12.96, .75), (x + .45, 13.0, 2.15), dark, 0)
    [box('House_trim', (x + a, 12.94, .68), (x + b, 12.98, 2.24), trim, .004) for a, b in ((-.55, -.45), (.45, .55),
            (-.02, .02))]
    [box('House_trim', (x - .55, 12.936, z), (x + .55, 12.98, z + .1), trim, .004) for z in (.66, 1.4, 2.15)]
# a hedge of old evergreens behind the lawn: dark against the sun, so that the glass shows
leaf = R.material('Evergreen')
s_ = leaf[1]
s_.put(leaf[2].inputs['Base Color'], s_.mix(s_.attr('shade'), R.rgba((30, 40, 26)), R.rgba((74, 90, 52))))
leaf[2].inputs['Roughness'].default_value = .5
G = R.rng('hedge')
K = 90000
hx, hz = G.uniform(-13, -3.6, K), G.random(K) ** .8
top = 2.5 + .8 * np.sin(hx * 1.7) + .45 * np.sin(hx * 4.1 + 1)
hy = 10.5 + (G.random(K) ** 2) * 1.2 + .35 * np.sin(hx * 3.1 + hz * 5)
C = np.stack([hx, hy - .5 * np.sin(hz * 2.6), -.55 + hz * (top + .55)], 1)
A = G.normal(0, 1, (K, 3))
A /= np.linalg.norm(A, axis=1)[:, None]
B_ = np.cross(A, G.normal(0, 1, (K, 3)))
B_ /= np.linalg.norm(B_, axis=1)[:, None]
q = G.uniform(.025, .06, K)[:, None]
o = R.mesh('Hedge', np.stack([C - A * q, C + B_ * q * .45, C + A * q, C - B_ * q * .45], 1).reshape(-1, 3),
    [np.arange(4 * K).reshape(K, 4)], leaf[0], smooth=False)
at_ = o.data.attributes.new('shade', 'FLOAT', 'POINT')
at_.data.foreach_set('value', np.repeat(G.random(K) ** 2, 4).astype(np.float32))
# no sky through its middle
u = np.linspace(-13, -3.7, 80)
V = [(x, 11.25 + .3 * math.sin(x * 3.1),
        z * (2.35 + .8 * math.sin(x * 1.7) + .45 * math.sin(x * 4.1 + 1)) - .55 * (1 - z)) for z in (0, .5,
        1) for x in u]
R.mesh('Hedge_core', V,
    [[(k * 80 + i, k * 80 + i + 1, k * 80 + i + 81, k * 80 + i + 80) for k in range(2) for i in range(79)]],
    mat('Hedge_inside', (26, 32, 22), .95, vary=(.01, .10, 0), size=3))
bark = mat('Bark', (88, 78, 68), .9, relief=4, grain=30)


TREE = bpy.data.curves.new('Tree', 'CURVE')
TREE.dimensions, TREE.bevel_depth, TREE.bevel_resolution = '3D', 1.0, 2
TREE.materials.append(bark)
sc.collection.objects.link(bpy.data.objects.new('Tree', TREE))


def grow(p, d, r, l, k):
    """A bare tree: every branch wanders, gets thinner and carries smaller ones."""
    pts = [p]
    for _ in range(7):
        d = (d + Vector((rnd.gauss(0, .13), rnd.gauss(0, .13), rnd.gauss(.04, .10)))).normalized()
        pts.append(pts[-1] + d * l / 7)
    q = TREE.splines.new('POLY')
    q.points.add(7)
    for i, v in enumerate(pts):
        q.points[i].co, q.points[i].radius = (*v, 1), r * (1 - .45 * i / 7)
    if k:
        for _ in range(rnd.randint(3, 5)):
            i = rnd.randint(3, 7)
            grow(pts[i], (d + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-.2, .7)))).normalized(),
                r * rnd.uniform(.40, .60), l * rnd.uniform(.55, .80), k - 1)


grow(Vector((-4.5, 8.2, -.6)), Vector((.05, 0, 1)), .085, 2.7, 5)

# ------------------------------------------------------------------ floor, glass
WALK = [(1.9, -2.3), (.75, -.8), (.1, .45), (-.45, 1.5)]
if 'floor' in NO:
    f = R.mesh('Floor', [(X0, Y0, 0), (X1, Y0, 0), (X1, Y1, 0), (X0, Y1, 0)], [[(0, 1, 2, 3)]])
    lib.assign(f, lib.pbr('Floor_photo', arg('--floor-photo', 'laminate_floor_03'), variation=.1))
else:
    f = floor.boards('Floor', (X0, Y0), (X1, Y1), path=WALK, spots=[(-.45, 1.5, .32, .8)],
        under=[(.62, 1.56, 1.86, 2.0), (-.9, 1.78, 0, 1.92)], sun=[(-.6, -.6, 1.6, 1.3)], seed=3)
    floor.litter('Crumbs', (X0, Y0), (X1, Y1), seed=3)
if 'pane' not in NO:
    pane.sash('Panes', 'y', Y1 + .075, *WX, *WZ, inside=-1, dirt=arg('--glass', 'usual'),
        touch=[(-.63, WZ[0] + .10), (-.44, WZ[0] + .13), (-.33, 1.24)], seed=4)
    pane.sash('Panes_near', 'y', Y0 - .075, *NX, *NZ, inside=1, dirt='clean', seed=9)
# ------------------------------------------------------------------ things: a painted sideboard, a chair, a rug, a
# radiator below the window
import dirt, tufts
DIRT, NEW = 'dirt' not in NO, not OLD


def dress(m, **k):
    """The new dirt, the old one (--old-dirt) or none (--plain)."""
    if not DIRT or m.get('dirt'):
        return m
    if NEW:
        return dirt.dress(m, **k)
    sys.path.append(moviekit.store('headless-cinema', 'tools'))
    import grime_lib
    grime_lib.dress(m, dust=k.get('dust', 0) * .7, smudge=max(k.get('fingers', 0), k.get('smear', 0)), breakup=.25)
    m['dirt'] = 'old'
    return m


GREEN = (124, 137, 121)
body, front = mat('Sideboard_paint', GREEN, .34, relief=.10, grain=70, vary=(.004, .05, .08),
    size=6), mat('Sideboard_doors', GREEN, .34, relief=.10, grain=70, vary=(.004, .05, .08), size=6)
wood = lib.pbr('Sideboard_top', 'oak_veneer_01', scale_m=.9, mapping='object', axis='z', rotation_deg=90, value=.62,
    saturation=1.05, rough_scale=.55, relief_mm=.25, variation=.12)
knob = mat('Knob', (214, 206, 190), .18, vary=(.004, .05, .06), size=30)
inside = mat('Inside', (60, 50, 40), .9)
BX, BZ, DY = (.60, 1.88), .845, 1.535
C = [box('Side_l', (BX[0], DY + .02, .0), (BX[0] + .02, Y1 - .018, BZ - .025), body),
    box('Side_r', (BX[1] - .02, DY + .02, .0), (BX[1], Y1 - .018, BZ - .025), body)]
mx = (BX[0] + BX[1]) / 2
for a, b in ((BX[0], BX[0] + .045), (mx - .0225, mx + .0225), (BX[1] - .045, BX[1])):
    C.append(box('Frame_stile', (a, DY, 0), (b, DY + .02, BZ - .025), body, .0015))
for c0, d in ((.075, .115), (.615, .650), (.798, .820)):
    C.append(box('Frame_rail', (BX[0] + .045, DY + .0004, c0), (BX[1] - .045, DY + .0196, d), body, .0012))
box('Behind', (BX[0] + .02, DY + .05, .08), (BX[1] - .02, Y1 - .02, BZ - .03), inside, 0)
top = box('Sideboard_top', (BX[0] - .022, DY - .028, BZ - .025), (BX[1] + .022, Y1 - .003, BZ), wood, .004)
D = []
for i, (a, b) in enumerate(((BX[0] + .048, mx - .0255), (mx + .0255, BX[1] - .048))):
    W, k = b - a, .062
    e = bpy.data.objects.new('Front_%d' % i, None)
    sc.collection.objects.link(e)
    e.location = (a, DY + .0005, .1185)
    HZ = .4935
    kx = W - .032 if i == 0 else .032
    kz = HZ - .075
    J = []
    for n, lo, hi in (('l', (0, -.019, 0), (k, 0, HZ)), ('r', (W - k, -.019, 0), (W, 0, HZ)),
        ('b', (k, -.0188, 0), (W - k, 0, k)), ('t', (k, -.0188, HZ - k), (W - k, 0, HZ)),
        ('p', (k - .002, -.0105, k - .002), (W - k + .002, -.004, HZ - k + .002))):
        J.append(box('Front_%d_%s' % (i, n), lo, hi, front, .0014))
    for q in J:
        q.parent = e
    dirt.edges(J, together=True)
    dirt.grip(J, (kx, -.019, kz))
    D += J
    lathe('Front_knob',
        [(0, .0), (.007, 0), (.006, .010), (.0135, .016), (.0165, .022), (.0150, .028), (.008, .0315), (0, .032)],
        knob, (kx, -.019, kz), (math.pi / 2, 0, 0)).parent = e
    if DIRT:
        dirt.hang(e, seed=31 + i, hinge='left' if i == 0 else 'right')
    e2 = bpy.data.objects.new('Drawer_%d' % i, None)
    sc.collection.objects.link(e2)
    e2.location = (a, DY + .0005 - (.004 if i and DIRT else 0), .653)
    q = box('Drawer_%d' % i, (0, -.019, 0), (W, 0, .142), front, .0018)
    q.parent = e2
    dirt.edges(q)
    dirt.grip(q, (W / 2, -.019, .071))
    D.append(q)
    lathe('Drawer_knob',
        [(0, .0), (.007, 0), (.006, .010), (.0135, .016), (.0165, .022), (.0150, .028), (.008, .0315), (0, .032)],
        knob, (W / 2, -.019, .071), (math.pi / 2, 0, 0)).parent = e2
    if DIRT:
        e2.rotation_euler.y, e2.location.z = math.radians(.13 - .3 * i), .653 + .0008 * i
dirt.edges(C)
dress(front, grip=.40, chips=.36, layers=((186, 178, 154), (214, 210, 200), (134, 104, 74)), fingers=.35, smear=.25,
    scratches=.3, dust=.25, seed=2)
dress(body, chips=.34, layers=((186, 178, 154), (214, 210, 200), (134, 104, 74)), fingers=.2, dust=.35, seed=3)
dress(wood, fingers=.55, smear=.35, scratches=.6, dust=.42, seed=4)
dress(knob, fingers=.5, scratches=.4, seed=5)
dress(trim, fingers=.15, dust=.45, seed=6)
dress(paint, smear=.35, scratches=.25, blotch=.1, seed=11)
chair = lib.model('painted_wooden_chair_01')[0]
chair.name = 'Chair'
chair.location, chair.rotation_euler = (1.68, .66, .0), (0, 0, math.radians(203))
[dress(q.material, dust=.30, fingers=.25, scratches=.4, seed=7) for q in chair.material_slots]
RUG = dict(size=(1.22, 1.86), at=(1.26, .16), turn=-3.5)
if 'tufts' in NO:
    tufts.flat('Rug', **RUG, faded=1.3, seed=2)
    chair.location.z = .009
else:
    tufts.rug('Rug', **RUG, picture='tribal', faded=1.3, path=[(1.9, -2.3), (1.1, -.2), (1.2, 1.4)],
        feet=tufts.feet_of(chair), nearest=1.7, seed=2)
    chair.location.z = .0022
iron = mat('Radiator_paint', (206, 202, 190), .42, relief=.35, grain=60, vary=(.004, .05, .10), size=9)
dress(iron, dust=.7, scratches=.3, blotch=.6, seed=8)
g = []
for i in range(13):
    x = -.88 + i * .066
    for k, y in enumerate((1.785, 1.845, 1.905)):
        lathe('Radiator',
            [(0, .070), (.018, .074), (.021, .095), (.0165, .13), (.0165, .47), (.021, .505), (.018, .528),
                (0, .532)], iron, (x, y, 0), k=20).scale = (1.25, 1, 1)
    for z in (.098, .505):
        box('Radiator_link', (x - .021, 1.785, z - .018), (x + .021, 1.905, z + .018), iron, .010)
for z in (.098, .505):
    tube('Radiator_pipe', [(-.90, 1.845, z), (-.07, 1.845, z)], .017, iron)
for x in (-.88, -.088):
    for y in (1.79, 1.90):
        box('Radiator_foot', (x - .013, y - .013, 0), (x + .013, y + .013, .08), iron, .005)
tube('Radiator_riser', [(-.02, 1.845, .0), (-.02, 1.845, .098), (-.07, 1.845, .098)], .013, iron)
have = lib.names('model')
if 'book_encyclopedia_set_01' in have:
    B = lib.model('book_encyclopedia_set_01')
    [bpy.data.objects.remove(o) for o in B[3:]]
    z = BZ
    for i, o in enumerate(B[:3]):
        o.rotation_mode = 'XYZ'
        o.location, o.rotation_euler = (0, 0, 0), (0, math.radians(90), math.radians((84, 71, 96)[i]))
        bpy.context.view_layer.update()
        P = R.points(o) @ np.array(o.matrix_world)[:3, :3].T
        m, h = (P.min(0) + P.max(0)) / 2, np.ptp(P[:, 2])
        o.location = (1.60 - m[0] + (0, .012, -.018)[i], 1.77 - m[1] + (0, -.010, .008)[i], z - P[:, 2].min() - .0004)
        z += h - .0006
        [dress(q.material, dust=.55, fingers=.3, seed=9) for q in o.material_slots]
china = mat('Mug', (222, 219, 208), .14, vary=(.003, .03, .05), size=20)
lathe('Mug',
    [(0, .002), (.030, .002), (.033, .004), (.040, .010), (.0415, .030), (.0415, .092), (.0408, .0945), (.0385, .092),
        (.0385, .02), (.034, .010), (0, .009)], china, (.93, 1.72, BZ))
tube('Mug_handle',
    [(.93 + .040 * math.cos(.5) + d * math.cos(-.6), 1.72 - .040 * math.sin(.5) + d * math.sin(-.6),
            BZ + z) for d, z in ((-.002, .076), (.016, .080), (.029, .068), (.030, .048), (.020, .032), (0, .026))],
    .0052, china)
dress(china, fingers=.4, dust=.1, seed=10)
if 'wall_clock' in have:
    e = bpy.data.objects.new('Clock', None)
    sc.collection.objects.link(e)
    e.location = (1.26, Y1 - .0005, 1.50)
    for q in lib.model('wall_clock'):
        q.parent = e

# on the wall: an old map in a black frame, an outlet
def contour():
    g = R.rng('map', 3)
    S = (900, 1200)
    h = R.noise(S, 330, g, 5, .47)
    d = np.abs((h * 34) % 1 - .5) * 2
    gy, gx = np.gradient(h * 34)
    w = np.clip(1 - (1 - d) / np.maximum(np.hypot(gx, gy) * 1.7, 1e-4), 0, 1)
    k = (np.floor(h * 34) % 5 == 0) * .35 + .45
    a = np.ones((*S, 3)) * (.86, .81, .68)
    green = R.smooth(h, .47, .40)[..., None]
    a = a * (1 - .30 * green) + .30 * green * np.array((.62, .70, .48))
    lake = (h < .285)[..., None]
    a = np.where(lake, (.60, .70, .72), a * (1 - (w * k)[..., None] * np.array((.45, .62, .75))))
    river = np.abs(R.noise(S, 420, g, 4) - .5) < .0035
    a[river & ~lake[..., 0]] = (.45, .60, .68)
    e = np.minimum.outer(np.minimum(np.arange(900), 899 - np.arange(900)), np.full(1200, 9999))
    e = np.minimum(e, np.minimum(np.arange(1200), 1199 - np.arange(1200))[None])
    a[(e > 44) & (e < 48)] = .22
    a[e <= 44] = (.88, .84, .73)
    return a * (1 - .10 * R.noise(S, 200, g, 3)[..., None])


pr, s_, b_ = R.material('Map')
s_.put(b_.inputs['Base Color'], s_.img(R.store('example_map', 1, contour), s_.uv('map'), data=False))
b_.inputs['Roughness'].default_value, b_.inputs['Coat Weight'].default_value, b_.inputs[
    'Coat Roughness'].default_value = .7, 1.0, .02
dress(pr, dust=.12, fingers=.15, seed=12)
fw, y0, z0, w, h = mat('Frame', (44, 38, 34), .35, vary=(.004, .10, .12), size=12), 1.02, 1.28, .78, .585
o = R.mesh('Map',
    [(X0 + .014, y0, z0), (X0 + .014, y0 + w, z0), (X0 + .014, y0 + w, z0 + h), (X0 + .014, y0, z0 + h)],
    [[(0, 1, 2, 3)]], pr)
R.uv_map(o, 'map', [(0, 0), (1, 0), (1, 1), (0, 1)])
for a, b, c, d in ((y0 - .022, y0 + .004, z0 - .022, z0 + h + .022),
    (y0 + w - .004, y0 + w + .022, z0 - .022, z0 + h + .022), (y0 + .004, y0 + w - .004, z0 - .022, z0 + .004),
    (y0 + .004, y0 + w - .004, z0 + h - .004, z0 + h + .022)):
    box('Map_frame', (X0 + .0005, a, c), (X0 + .024, b, d), fw, .003)
plate = mat('Outlet_plate', (228, 222, 206), .3, vary=(.002, .02, .05))
box('Outlet', (.300, Y1 - .006, .300), (.370, Y1 + .002, .414), plate, .003)
slot = mat('Slot', (40, 38, 36), .6, vary=None)
for z in (.336, .378):
    box('Outlet_face', (.319, Y1 - .0082, z - .0135), (.351, Y1 - .004, z + .0135), plate, .006)
    [box('Outlet_slot', (.335 + q - .001, Y1 - .0085, z - .002), (.335 + q + .001, Y1 - .0078, z + .006), slot,
            0) for q in (-.0063, .0063)]

# ------------------------------------------------------------------ light and camera
rl.daylight(sc, elevation=27, azimuth=331)
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (1.18, -2.15, 1.38)
look = Vector((-.16, 2.0, .60))
cam.data.clip_start = .02
# --view NAME: close by, as a piece of a 4K picture
NEAR = {'floor': ((-.62, .08, .62), (-.20, .86, 0)), 'pane': ((-.30, 1.50, 1.36), (-.80, 2.07, 1.28)),
    'rug': ((.42, -.95, .78), (.98, -.10, 0)), 'front': ((.98, .86, .92), (1.02, 1.52, .60)),
    'top': ((.86, 1.06, 1.25), (1.18, 1.72, .84))}
if '--view' in sys.argv:
    cam.location, look = Vector(NEAR[arg('--view', '')][0]), Vector(NEAR[arg('--view', '')][1])
cam.rotation_euler = (look - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.render.engine = 'CYCLES'
c = sc.cycles
c.samples, c.use_denoising, c.denoiser, c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces, c.caustics_reflective, c.caustics_refractive = arg(
    '--spp', 160), True, 'OPENIMAGEDENOISE', 12, 7, 5, 16, False, False
c.use_adaptive_sampling, c.adaptive_threshold, c.sample_clamp_indirect, c.seed = True, .012, 12, 3
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = 1920, 1080, arg('--pct', 100), 24
r.threads_mode, r.threads = 'FIXED', arg('--threads', 4)
EV = arg('--ev', 10.7)
close = '--view' in sys.argv
print(rl.camera(sc, cam, lens=35 if close else 24, f=16 if close else 11, ev=EV, kelvin=5300,
        focus=(look - cam.location).length if close else 2.6, angle=0, look='AgX - Medium High Contrast')['say'])
if '--card' in sys.argv:
    q = bpy.context.preferences.addons['cycles'].preferences
    q.compute_device_type = 'OPTIX'
    q.get_devices()
    [setattr(d, 'use', d.type == 'OPTIX') for d in q.devices]
    c.device = 'GPU'
    c.denoising_use_gpu = False
    c.time_limit = 130
if '--still' in sys.argv:
    if close:
        r.resolution_x, r.resolution_y = 3840, 2160
    if '--crop' in sys.argv:
        r.use_border = r.use_crop_to_border = True
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = [float(v) for v in arg('--crop',
                '').split(',')]
    r.image_settings.file_format, r.filepath = 'PNG', os.path.abspath(arg('--still', ''))
    print('built in %.0f s' % (time.time() - T0), flush=True)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print('ROOM picture in %.0f s: %s' % (time.time() - t, r.filepath), flush=True)
