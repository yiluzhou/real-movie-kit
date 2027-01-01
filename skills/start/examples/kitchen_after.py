"""A kitchen corner in low morning sun, as if a real camera had recorded it, after working through the skills.

PLACE   breakfast corner in the kitchen of an old American wooden house; a clear December day, eleven in the morning
EVENT   the low sun has just reached the table and the wall; somebody was about to cook and has left for a moment
WEAR    ring of a mug on the table, scuffed baseboard, a chair not pushed in, a charger added later, a shopping list
CAMERA  a grown-up stands in the room (1.45 m), holds the camera and comes one small step closer
LIGHT   sun (26 degrees high) through the double-hung window left of the picture; the second time from the wall and the
        floor; a second window behind the camera lies in the shade and fills the dark side
END     4 s, 4K; sound: the fridge, a bird outside
Riskiest part: what is made by hand (door, mugs, chair).

    python kit.py run kitchen_after -- --still OUT.png [--pct 25] [--spp 160] [--frame 1]           processor, 2 to 5 min
    python kit.py run kitchen_after -- --save OUT.blend                            to go on with record, clay, tells ...

Made in half an hour by an agent that had never seen the skills, as a test of them: brightness, colour and detail were
like real photos in 8 of 9 points, in the first version in 3 of 9 (ruler, skill look). Still weak: door and chair too
clean and too straight, the wall's relief hardly visible, the table's photo only 2048 pixels wide, knife blade dark.

Fetch first: python kit.py get nanolize headless-cinema, then python kit.py run library get ph:wooden_table_02
ph:wood_floor_worn ph:oak_veneer_01 nv:food_produce_banana_bunch_a01 nv:food_produce_eggplant_a01
nv:food_produce_apple_c01 nv:cleaning_towel_folded_b02 nv:stationery_pencil_watercolor_azure_a01
(the nv: things are NVIDIA's, CC BY 4.0: name them in the description of a film)
"""

# kit: runs=blender needs=nanolize,headless-cinema card=no from=polyhaven,simready,nanolize,headless-cinema

import math
import os
import random
import sys

import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

if '--help' in sys.argv:
    sys.exit(__doc__)
import objects as lib  # brings the NVlabs kit along (craft, tremble)
import craft
import real_light as rl
import tremble
sys.path.append(moviekit.store('headless-cinema', 'tools'))
import grime_lib

arg = lambda n, d: type(d)(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
rnd = random.Random(4)
sc.render.engine = 'CYCLES'
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 96
sc.render.resolution_x, sc.render.resolution_y = 3840, 2160


# ------------------------------------------------------------------ helpers
def mat(n, rgb, r=.5, metal=0, coat=0, relief=0, grain=250, vary=(.008, .06, .08), size=4.0):
    """rgb as in a photo (0 to 255); relief in millimetres, grain = how many bumps a metre; nothing has one colour and one gloss."""
    a = bpy.data.materials.new(n)
    a.use_nodes = True
    t = a.node_tree
    b = t.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*[(c / 255 / 12.92 if c < 11 else ((c / 255 + .055) / 1.055) ** 2.4)
            for c in rgb], 1)
    b.inputs['Roughness'].default_value, b.inputs['Metallic'].default_value, b.inputs[
        'Coat Weight'].default_value, b.inputs['Coat Roughness'].default_value = r, metal, coat, .06
    if relief:
        c, s, u = t.nodes.new('ShaderNodeTexCoord'), t.nodes.new('ShaderNodeTexNoise'), t.nodes.new('ShaderNodeBump')
        s.inputs['Scale'].default_value, s.inputs['Detail'].default_value, u.inputs[
            'Distance'].default_value = grain, 3, relief / 1000
        t.links.new(c.outputs['Object'], s.inputs['Vector'])
        t.links.new(s.outputs['Fac'], u.inputs['Height'])
        t.links.new(u.outputs[0], b.inputs['Normal'])
    return craft.vary(a, *vary, scale=size) if vary else a


def mesh(n, v, f, m, at=(0, 0, 0), rot=(0, 0, 0), smooth=True, bevel=0):
    d = bpy.data.meshes.new(n)
    d.from_pydata(v, [], f)
    d.update()
    d.validate()
    o = bpy.data.objects.new(n, d)
    sc.collection.objects.link(o)
    o.location, o.rotation_euler = at, rot
    d.materials.append(m)
    for p in d.polygons:
        p.use_smooth = smooth
    return craft.bevel(o, bevel) if bevel else o


def box(n, lo, hi, m, bevel=.002, at=(0, 0, 0), rot=(0, 0, 0)):
    (a, b, c), (x, y, z) = lo, hi
    return mesh(n, [(a, b, c), (x, b, c), (x, y, c), (a, y, c), (a, b, z), (x, b, z), (x, y, z), (a, y, z)],
        [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m, at, rot, bevel=bevel)


def lathe(n, prof, m, at=(0, 0, 0), rot=(0, 0, 0), k=72):
    v = [(r * math.cos(2 * math.pi * i / k), r * math.sin(2 * math.pi * i / k), z) for r, z in prof for i in range(k)]
    f = [(j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k,
            (j + 1) * k + i) for j in range(len(prof) - 1) for i in range(k)]
    return mesh(n, v, f, m, at, rot)


def tube(n, pts, r, m, at=(0, 0, 0), rot=(0, 0, 0), flat=1.0, radii=None):
    c = bpy.data.curves.new(n, 'CURVE')
    c.dimensions = '3D'
    c.bevel_depth, c.bevel_resolution, c.use_fill_caps, c.resolution_u = r, 6, True, 10
    s = c.splines.new('NURBS')
    s.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        s.points[i].co = (*p, 1)
        s.points[i].radius = radii[i] if radii else 1
    s.use_endpoint_u, s.order_u = True, min(4, len(pts))
    o = bpy.data.objects.new(n, c)
    sc.collection.objects.link(o)
    o.location, o.rotation_euler = at, rot
    c.materials.append(m)
    return o


def rounded(pts, steps=5):
    """A profile with soft corners: every point (r, z, radius of the corner)."""
    out = []
    for i, (r, z, q) in enumerate(pts):
        if q == 0 or i in (0, len(pts) - 1):
            out.append((r, z))
            continue
        p, a, b = Vector((r, z)), Vector(pts[i - 1][:2]), Vector(pts[i + 1][:2])
        u, w = p + (a - p).normalized() * q, p + (b - p).normalized() * q
        out += [tuple((1 - t) ** 2 * u + 2 * t * (1 - t) * p + t * t * w)
            for t in [k / steps for k in range(steps + 1)]]
    return out


def holed(n, axis, x, lo, hi, a0, a1, z0, z1, m, t=.13):
    """A wall with an opening, `t` thick to the outside, made of four pieces. axis 'x': the wall stands at x; 'y': at y."""
    for i, (a, b, c, d) in enumerate(((lo, a0, 0, 2.44), (a1, hi, 0, 2.44), (a0, a1, 0, z0), (a0, a1, z1, 2.44))):
        box('%s_%d' % (n, i), (x - t, a, c) if axis == 'x' else (a, x - t, c),
            (x, b, d) if axis == 'x' else (b, x, d), m, bevel=0)


def window(n, axis, x, a0, a1, z0, z1, m):
    """American double-hung window: two sashes with three by two panes each, and its portal."""
    B = lambda k, a, b, c, d, e=0: box('%s_%s' % (n, k), (x + e - .02, a, c) if axis == 'x' else (a, x + e - .02, c),
        (x + e + .02, b, d) if axis == 'x' else (b, x + e + .02, d), m, .003)
    mid = (z0 + z1) / 2
    for s, (c, d, e) in enumerate(((z0, mid + .02, .0), (mid - .02, z1, -.045))):
        B('l%d' % s, a0, a0 + .045, c, d, e)
        B('r%d' % s, a1 - .045, a1, c, d, e)
        B('b%d' % s, a0, a1, c, c + .05, e)
        B('t%d' % s, a0, a1, d - .045, d, e)
        B('m%d' % s, a0, a1, (c + d) / 2 - .011, (c + d) / 2 + .011, e)
        for k in (1, 2):
            q = a0 + (a1 - a0) * k / 3
            B('v%d%d' % (s, k), q - .011, q + .011, c, d, e)
    l = bpy.data.lights.new(n + '_portal', 'AREA')
    l.shape, l.size, l.size_y, l.cycles.is_portal = 'RECTANGLE', a1 - a0, z1 - z0, True
    o = bpy.data.objects.new(n + '_portal', l)
    sc.collection.objects.link(o)
    o.location = (x - .1, (a0 + a1) / 2, (z0 + z1) / 2) if axis == 'x' else ((a0 + a1) / 2, x - .1, (z0 + z1) / 2)
    o.rotation_euler = Vector((1, 0, 0) if axis == 'x' else (0, 1, 0)).to_track_quat('-Z', 'Y').to_euler()


# ------------------------------------------------------------------ the room, built as an American carpenter builds it
# rolled latex paint, pale sage: fine orange peel
paint = mat('Wall_paint', (212, 214, 200), .62, relief=.35, grain=260, vary=(.004, .05, .10), size=1.3)
trim = mat('Trim_paint', (229, 226, 216), .38, relief=.08, grain=60, vary=(.004, .05, .10), size=5)
ceil = mat('Ceiling_paint', (232, 230, 224), .8, relief=.5, grain=180, vary=(.003, .03, .05), size=1)
plate = mat('Switch_plate', (231, 226, 212), .3, vary=(.002, .02, .05))
slot = mat('Slot', (46, 44, 42), .6, vary=None)
screw = mat('Screw', (190, 186, 178), .35, 1, vary=None)
brass = mat('Brass', (222, 196, 140), .28, 1, vary=(.01, .10, .12), size=30)
floor = mesh('Floor', [(-2.1, -2.1, 0), (2.1, -2.1, 0), (2.1, 2.1, 0), (-2.1, 2.1, 0)], [(0, 1, 2, 3)], paint)
lib.assign(floor, lib.pbr('Floor_boards', 'wood_floor_worn', variation=.2, rough_add=.08))
mesh('Wall_back', [(-2.1, 2, 0), (2.1, 2, 0), (2.1, 2, 2.44), (-2.1, 2, 2.44)], [(0, 1, 2, 3)], paint)
mesh('Wall_right', [(2, 2.1, 0), (2, -2.1, 0), (2, -2.1, 2.44), (2, 2.1, 2.44)], [(0, 1, 2, 3)], paint)
mesh('Ceiling', [(-2.2, -2.2, 2.44), (-2.2, 2.2, 2.44), (2.2, 2.2, 2.44), (2.2, -2.2, 2.44)], [(0, 1, 2, 3)], ceil)
holed('Wall_left', 'x', -2, -2.1, 2.1, .62, 1.62, 1.0, 2.12, paint)
window('Window_left', 'x', -2.05, .62, 1.62, 1.0, 2.12, trim)
holed('Wall_front', 'y', -2, -2.1, 2.1, -.3, 1.1, .95, 2.12, paint)
window('Window_behind', 'y', -2.05, -.3, 1.1, .95, 2.12, trim)
mesh('Yard', [(-40, -40, -.5), (40, -40, -.5), (40, 40, -.5), (-40, 40, -.5)], [(0, 1, 2, 3)],
    mat('Winter_grass', (148, 140, 104), .9, vary=(.01, .1, 0), size=.4))
box('Eaves_front', (-3, -2.9, 2.75), (3, -2.1, 2.85), trim, 0)  # the roof shades the window behind the camera
# the house next door: no sun on that side
box('Neighbour', (-3.2, -9, -.5), (4, -6.5, 5.5), mat('Siding', (206, 204, 196), .7), 0)
bark = mat('Bark', (92, 82, 72), .9)  # a bare tree between sun and window: soft streaks in the patch of sun
S = Vector((-.845, -.307, .438))
for k in range(16):
    c = Vector((-2.05, 1.12, 1.6)) + S * rnd.uniform(2.5,
        6.5) + Vector((0, rnd.uniform(-.75, .75), rnd.uniform(-.9, .5)))
    d = Vector((rnd.uniform(-.2, .2), rnd.uniform(-1, 1), rnd.uniform(.25, 1))).normalized()
    pts = [c + d * (t * .28 - 1.1) + Vector((rnd.gauss(0, .05), rnd.gauss(0, .05), rnd.gauss(0, .05)))
        for t in range(9)]
    tube('Branch.%02d' % k, pts, rnd.choice((.008, .012, .02, .035)), bark, radii=[1.2 - .1 * i for i in range(9)])

# door: six panels, 32 inches wide, casing, knob
x0, x1 = -1.700, -.887
for n, a, b, c, d in (('stile_l', x0, x0 + .11, 0, 2.03), ('stile_r', x1 - .11, x1, 0, 2.03),
    ('stile_m1', -1.3435, -1.2435, .22, .80), ('stile_m2', -1.3435, -1.2435, .98, 1.60),
    ('stile_m3', -1.3435, -1.2435, 1.71, 1.92), ('rail_1', x0 + .11, x1 - .11, 0, .22),
    ('rail_2', x0 + .11, x1 - .11, .80, .98), ('rail_3', x0 + .11, x1 - .11, 1.60, 1.71),
    ('rail_4', x0 + .11, x1 - .11, 1.92, 2.03)):
    box('Door_' + n, (a, 1.984, c + .008), (b, 2.01, d), trim, .0025)
box('Door_field', (x0, 1.9965, .008), (x1, 2.01, 2.03), trim, 0)
for a, b in ((x0 + .11, -1.3435), (-1.2435, x1 - .11)):
    for c, d in ((.22, .80), (.98, 1.60), (1.71, 1.92)):
        box('Door_panel', (a + .022, 1.988, c + .022), (b - .022, 2.01, d - .022), trim, .007)
for n, a, b, c, d in (('l', x0 - .072, x0 - .004, 0, 2.034), ('r', x1 + .004, x1 + .072, 0, 2.034),
    ('t', x0 - .072, x1 + .072, 2.034, 2.104)):
    box('Door_casing_' + n, (a, 1.978, c), (b, 2.01, d), trim, .005)
lathe('Doorknob',
    rounded([(0, 0, 0), (.031, 0, .002), (.031, .006, .003), (.012, .010, .003), (.010, .030, .004),
            (.026, .040, .012), (.027, .058, .012), (0, .064, 0)]), brass, (x1 - .062, 1.984, .925),
    (math.pi / 2, 0, 0))
for n, a, b in (('Baseboard_r', x1 + .072, 2.0), ('Baseboard_l', -2.0, x0 - .072)):
    box(n, (a, 1.985, 0), (b, 2.01, .135), trim, .004)
    tube(n + '_shoe', [(a, 1.98, .008), (b, 1.98, .008)], .010, trim)


def wall_plate(n, x, z, kind):
    box(n, (-.035, -.006, -.057), (.035, .004, .057), plate, .003, (x, 2, z), (0, math.radians(.8), 0))
    for s in ((-.030, .030) if kind == 'switch' else (0,)):
        tube(n + '_screw%+.2f' % s, [(x, 1.9945, z + s), (x, 1.9925, z + s)], .0032, screw)
    if kind == 'switch':
        box(n + '_toggle', (-.005, -.016, -.010), (.005, 0, .010), plate, .0015, (x, 1.996, z),
            (math.radians(-22), 0, 0))
        return
    for s in (-.0195, .0195):
        box(n + '_face', (-.0165, -.0085, -.0135), (.0165, 0, .0135), plate, .005, (x, 2, z + s))
        for q, h in ((-.0063, .0042), (.0063, .0035)):
            box(n + '_slot', (q - .0011, -.0089, -h + .003), (q + .0011, -.002, h + .003), slot, 0, (x, 2, z + s))


wall_plate('Light_switch', -.715, 1.21, 'switch')
wall_plate('Outlet', .335, 1.09, 'outlet')

# fridge with the freezer on top, 1.70 m, handles on the side of the table
fr = mat('Fridge_enamel', (230, 230, 226), .32, relief=.012, grain=300, vary=(.002, .02, .06), size=2)
dark = mat('Rubber', (56, 55, 54), .7)
F = .80
box('Fridge_body', (F, 1.33, .03), (F + .74, 1.94, 1.70), fr, .010)
box('Fridge_gasket', (F + .012, 1.315, .11), (F + .728, 1.335, 1.69), dark, .003)
box('Fridge_kick', (F + .02, 1.35, 0), (F + .72, 1.9, .06), dark, .003)
box('Fridge_door_low', (F, 1.255, .10), (F + .74, 1.316, 1.142), fr, .012)
box('Fridge_door_top', (F, 1.255, 1.150), (F + .74, 1.316, 1.70), fr, .012)
for n, a, b in (('low', .62, 1.10), ('top', 1.19, 1.48)):
    tube('Fridge_handle_' + n,
        [(F + .055, 1.256, a), (F + .055, 1.222, a + .02), (F + .055, 1.208, a + .07), (F + .055, 1.208, b - .07),
            (F + .055, 1.222, b - .02), (F + .055, 1.256, b)], .011, fr)

# ------------------------------------------------------------------ table, chair and what somebody has left there
table = lib.model('wooden_table_02')[0]
table.name = 'Table'
table.location, table.rotation_euler, table.scale = (-.02, 1.59, 0), (0, 0, math.radians(.9)), (1, 1, .95)
bpy.context.view_layer.update()
grime_lib.dress(table.data.materials[0], dust=.06, smudge=.35)
top = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), (0, 1.5, 1.2), (0, 0, -1))[1].z

wood = mat('Chair_paint', (74, 84, 78), .42, relief=.12, grain=90, vary=(.01, .14, .12), size=9)
ch = Matrix.Translation((.50, .93, 0)) @ Matrix.Rotation(math.radians(-19), 4, 'Z')
P = lambda *v: ch @ Vector(v)
for s in (-1, 1):
    tube('Chair_post',
        [P(s * .190, -.01, 0), P(s * .190, 0, .25), P(s * .192, 0, .47), P(s * .198, -.035, .72),
            P(s * .203, -.085, .945)], .0165, wood, radii=(.72, 1, 1.05, 1, .72))
    tube('Chair_leg', [P(s * .195, .375, 0), P(s * .185, .355, .25), P(s * .180, .345, .445)], .017, wood,
        radii=(.72, 1.05, 1))
    tube('Chair_rung', [P(s * .19, 0, .17), P(s * .19, .36, .17)], .0095, wood)
tube('Chair_rung', [P(-.19, .355, .22), P(.19, .355, .22)], .0095, wood)
tube('Chair_rung', [P(-.19, 0, .26), P(.19, 0, .26)], .0095, wood)
for z, y in ((.585, -.012), (.715, -.034), (.850, -.062)):
    n, h, V, Q = 14, .034, [], []
    for i in range(n + 1):
        u = 2 * i / n - 1
        b = y - .028 * (1 - u * u)
        a = u * .197
        for q, r in ((-.0045, -h), (.0045, -h), (.0045, h * (1.12 - .25 * u * u)),
            (-.0045, h * (1.12 - .25 * u * u))):
            V.append(P(a, b + q - .25 * r, z + r))
    for i in range(n):
        Q += [(4 * i + k, 4 * i + (k + 1) % 4, 4 * i + 4 + (k + 1) % 4, 4 * i + 4 + k) for k in range(4)]
    mesh('Chair_slat', V, Q + [(3, 2, 1, 0), tuple(4 * n + k for k in range(4))], wood, bevel=.0025)
box('Chair_seat', (-.215, -.02, .440), (.215, .385, .468), wood, .009).matrix_world = ch

china = [mat('China_white', (228, 224, 214), .12, coat=.6, vary=(.004, .05, .06), size=12),
    mat('China_blue', (92, 116, 134), .16, coat=.6, vary=(.01, .12, .06), size=18),
    mat('China_oat', (205, 190, 163), .22, coat=.4, vary=(.01, .12, .08), size=25)]
bowl = craft.bowl('Fruit_bowl', (.03, 1.665, top - .0005), radius=.140, height=.082, material=china[0], wall_mm=4.5)


def mug(n, x, y, turn, m, r=.041, h=.095):
    o = lathe(n,
        rounded([(0, .004, 0), (r * .70, .004, .001), (r * .74, 0, .001), (r * .80, 0, .002), (r, .010, .008),
                (r, h, .0019), (r - .004, h, .0019), (r - .004, .012, .010), (0, .007, 0)]), m, (x, y, top - .0005),
        (0, 0, turn))
    k = tube(n + '_handle',
        [(r - .003, 0, h * .80), (r + .012, 0, h * .84), (r + .030, 0, h * .74), (r + .031, 0, h * .46),
            (r + .016, 0, h * .24), (r - .003, 0, h * .20)], .0055, m, radii=(1.35, 1.05, .95, .95, 1.0, 1.3))
    k.parent = o
    return o


m1 = mug('Mug.1', .405, 1.455, math.radians(-35), china[1])
mug('Mug.2', -.455, 1.845, math.radians(205), china[2], .039, .101)
mug('Mug.3', -.352, 1.872, math.radians(70), china[0], .042, .090)
coffee = lathe('Coffee', [(0, 0), (.030, 0), (.0355, .0002), (.0371, .0012)],
    mat('Coffee_black', (62, 40, 28), .04, vary=None), (.405, 1.455, top + .066))
ring = mat('Coffee_ring', (70, 40, 22), .35, vary=None)
rn = ring.node_tree
no = rn.nodes.new('ShaderNodeTexNoise')
no.inputs['Scale'].default_value = 55
ra = rn.nodes.new('ShaderNodeMapRange')
ra.inputs[1].default_value, ra.inputs[2].default_value, ra.inputs[4].default_value = .42, .70, .55
rn.links.new(no.outputs[0], ra.inputs[0])
rn.links.new(ra.outputs[0], rn.nodes['Principled BSDF'].inputs['Alpha'])
lathe('Mug_ring', [(.0305, 0), (.0335, .0001), (.0350, 0)], ring, (.318, 1.372, top + .0004))

board = box('Cutting_board', (-.175, -.115, 0), (.175, .115, .019),
    lib.pbr('Board_oak', 'oak_veneer_01', scale_m=.5, rough_add=.12, value=.92), .004, (-.325, 1.475, top - .0005),
    (0, 0, math.radians(13)))
grime_lib.dress(board.data.materials[0], dust=.04, smudge=.4)
egg = lib.model('nv_food_produce_eggplant_a01')[0]
egg.name = 'Eggplant'
egg.location, egg.rotation_euler = (-.320, 1.505, top + .0180), (0, 0, math.radians(101))
steel = mat('Knife_steel', (196, 195, 192), .24, 1, vary=(.002, .06, .10), size=40)
hand = mat('Knife_handle', (52, 48, 46), .45, relief=.1, grain=300)
kn = Matrix.Translation((-.335, 1.402, top + .0188)) @ Matrix.Rotation(math.radians(20), 4, 'Z')
prof = [(0, .021), (0, -.021), (.075, -.021), (.120, -.016), (.155, -.004), (.172, .012), (.120, .0185)]
mesh('Knife_blade', [(x, y, 0) for x, y in prof] + [(x, y, .0004 + .0014 * (y + .021) / .042) for x, y in prof],
    [tuple(range(7))[::-1], tuple(range(7, 14))] + [(i, (i + 1) % 7, 7 + (i + 1) % 7, 7 + i) for i in range(7)],
    steel, smooth=False).matrix_world = kn
box('Knife_handle', (-.115, .001, -.0002), (.002, .022, .0150), hand, .005).matrix_world = kn
for q in (-.095, -.058, -.02):
    tube('Knife_rivet', [(q, .0115, .0140), (q, .0115, .0153)], .0032, steel).matrix_world = kn


def printed(n, picture, r=.75):
    m = mat(n, (240, 238, 230), r, vary=None)
    t = m.node_tree
    i = t.nodes.new('ShaderNodeTexImage')
    i.image = bpy.data.images.load(moviekit.skill('start', 'examples', 'kitchen', picture))
    t.links.new(i.outputs[0], t.nodes['Principled BSDF'].inputs['Base Color'])
    craft.vary(m, .002, .03, .08, scale=30)
    return m


def sheet(n, w, h, m, depth, at, k=(12, 18)):
    """A sheet of paper on a wall that looks towards the camera; depth(a, b) = how far each point stands off the wall."""
    g = [(x / k[0], y / k[1]) for y in range(k[1] + 1) for x in range(k[0] + 1)]
    q = k[0] + 1
    o = mesh(n, [((a - .5) * w, -depth(a, b), (b - .5) * h) for a, b in g],
        [(j * q + i, j * q + i + 1, j * q + i + q + 1, j * q + i + q) for j in range(k[1]) for i in range(k[0])], m,
        at)
    u = o.data.uv_layers.new(name='UVMap')
    for l in o.data.loops:
        u.data[l.index].uv = g[l.vertex_index]
    return o


pm = printed('Legal_pad', 'pad.jpg')
sheet('Calendar', .279, .432, printed('Calendar_print', 'calendar.jpg', .5), lambda a,
    b: .0025 + .0012 * math.sin(7 * a + 3 * b) + (.004 * (1 - abs(b - .53) / .03) if abs(b - .53) < .03 else 0)
    + .011 * max(0, .4 - b) ** 2 * (2 * abs(a - .5)) ** 3 * 20,
    (.045, 1.9995, 1.405)).rotation_euler[1] = math.radians(-.9)
tube('Calendar_nail', [(.049, 2.0, 1.611), (.049, 1.9935, 1.6115)], .0022, screw)
sheet('Sticky_note', .076, .076, printed('Note_paper', 'note.jpg', .8), lambda a,
    b: .0004 + .013 * max(0, .8 - b) ** 2, (.925, 1.2548, 1.385), (6, 6)).rotation_euler[1] = math.radians(4)
for x, z, c in ((.922, 1.414, (176, 52, 44)), (.952, 1.02, (58, 92, 128))):
    lathe('Magnet', rounded([(0, 0, 0), (.012, 0, .001), (.012, .006, .002), (0, .007, 0)]),
        mat('Magnet_plastic', c, .35), (x, 1.2552, z), (math.pi / 2, 0, 0), 40)
sheet('Receipt', .072, .165, mat('Receipt_paper', (228, 227, 222), .7), lambda a,
    b: .0008 + .016 * max(0, .75 - b) ** 2 + .003 * math.sin(5 * b), (.955, 1.2548, .945),
    (4, 14)).rotation_euler[1] = math.radians(-3)
for n, x, y, m in (('Salt_shaker', -.215, 1.868, 'China_white'), ('Pepper_shaker', -.168, 1.838, 'China_blue')):
    lathe(n, rounded([(0, 0, 0), (.021, 0, .003), (.0165, .052, .006), (.0155, .058, 0)]), bpy.data.materials[m],
        (x, y, top - .0005))
    lathe(n + '_top', rounded([(.0162, .055, 0), (.0165, .066, .004), (.009, .074, .004), (0, .0755, 0)]), screw,
        (x, y, top - .0005))
g = [(x / 10, y / 16) for y in range(17) for x in range(11)]  # 5 x 8 inch, the corner curls up a little
pad = mesh('Legal_pad_sheet',
    [((a - .5) * .127, (b - .5) * .203,
            .0062 + .016 * max(0, (a - .45) / .55) ** 2 * max(0, (.35 - b) / .35) ** 2) for a, b in g],
    [(j * 11 + i, j * 11 + i + 1, j * 11 + i + 12, j * 11 + i + 11) for j in range(16) for i in range(10)], pm,
    (.165, 1.375, top), (0, 0, math.radians(-17)))
uv = pad.data.uv_layers.new(name='UVMap')
[setattr(uv.data[l.index], 'uv', g[l.vertex_index]) for l in pad.data.loops]
box('Legal_pad', (-.0635, -.1015, 0), (.0635, .1015, .0058),
    mat('Pad_paper', (232, 218, 138), .8, vary=(.004, .04, .05), size=60), .0004, (.165, 1.375, top - .0003),
    (0, 0, math.radians(-17)))
pen = lib.model('nv_stationery_pencil_watercolor_azure_a01')[0]
pen.name = 'Pencil'
pen.location, pen.rotation_euler = (.164, 1.407, top + .0063), (0, 0, math.radians(18))
towel = lib.model('nv_cleaning_towel_folded_b02')[0]
towel.name = 'Dish_towel'
towel.location, towel.rotation_euler = (.425, 1.715, top - .001), (0, 0, math.radians(108))
box('Phone', (-.0365, -.0745, 0), (.0365, .0745, .0078),
    mat('Phone_glass', (44, 45, 48), .07, coat=1, vary=(.002, .04, .05), size=50), .0032, (.225, 1.835, top - .0003),
    (0, 0, math.radians(63)))
white = mat('Charger_plastic', (226, 225, 221), .35, vary=(.002, .03, .06))
box('Charger', (-.0145, -.034, -.0145), (.0145, 0, .0145), white, .003, (.335, 1.9915, 1.0725))
tube('Charger_cable',
    [(.335, 1.957, 1.066), (.335, 1.943, 1.040), (.338, 1.950, .95), (.350, 1.962, .85), (.372, 1.945, top + .010),
        (.395, 1.900, top + .0016), (.345, 1.868, top + .0016), (.310, 1.878, top + .003), (.293, 1.869, top + .004)],
    .0017, white)

# the fruit really fell into the bowl once (objects.fall, 52 s in a script of its own); here is how it came to rest,
# measured from the bowl
REST = (('Apple.0', (-.0408, -.0188, .0176), (.9823, -.0278, .1122, .1472), 1.05), ('Apple.1', (.0459, -.0160, .0182), (.3351, -.1391, .0019, .9319), .98), ('Apple.2', (.0029, .0587, .0250), (.6104, .0891, .0729, -.7837), 1.10),
        ('Apple.3', (.1851, -.1100, .0004), (.8553, .0055, .0110, -.5179), 1.0), ('Bananas', (.0504, -.0450, .0744), (.9471, .1521, -.0271, .2814), 1.0))
for n, p, q, s in REST:
    o = lib.model('nv_food_produce_banana_bunch_a01' if n == 'Bananas' else 'nv_food_produce_apple_c01')[0]
    o.name, o.rotation_mode = n, 'QUATERNION'
    o.location, o.rotation_quaternion, o.scale = bowl.location + Vector(p), q, (s, s, s)
craft.flecks('Crumbs', (-.17, 1.36, top), .11, count=70, seed=3, color=(.42, .25, .10), size=.0011)
craft.flecks('Crumbs_2', (.31, 1.42, top), .09, count=26, seed=5, color=(.38, .22, .09), size=.0009)
gone = [o for o in bpy.data.objects if o.name.startswith('book_')]
[bpy.data.objects.remove(o) for o in gone]

# ------------------------------------------------------------------ light and camera in real numbers
to_sun = rl.daylight(sc, elevation=26, azimuth=250, haze=3)
assert (to_sun - S.normalized()).length < .02, to_sun
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
sc.collection.objects.link(cam)
sc.camera = cam
for f, p in ((1, (.56, -.52, 1.45)), (96, (.50, -.38, 1.43))):
    cam.location = p
    cam.rotation_euler = (Vector((.02, 1.62, .97)) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_euler', frame=f)
sc.frame_set(1)
c = sc.cycles
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.sample_clamp_indirect = 12, 8, 6, 8, arg(
    '--clamp', 0.0)
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'
c.use_denoising = True
c.device = 'CPU'
print('KITCHEN',
    rl.camera(sc, lens=35, f=11, ev=arg('--ev', 0.0) or 'meter', kelvin=arg('--kelvin', 4600), focus=2.2,
        over=arg('--over', .15))['say'])
sc.render.image_settings.color_depth = '8'
print('KITCHEN', tremble.bake(cam, frames=96, seed=3, preset='handheld', strength=.5)['say'][:300])

if '--save' in sys.argv:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(arg('--save', '')), compress=True)
if '--still' in sys.argv:
    sc.render.filepath = arg('--still', '')
    sc.render.resolution_percentage = arg('--pct', 25)
    c.samples = arg('--spp', 160)
    sc.frame_set(arg('--frame', 1))
    bpy.ops.render.render(write_still=True)
