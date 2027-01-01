"""An old laboratory bench by a window, twice: as one usually starts, and after working through the skills.

    python kit.py run bench -- --still OUT.png 25 48                 per cent of 4K, samples; processor, 40 s
    python kit.py run bench -- --first --still OUT.png 25 48         the usual start: three soft lamps, lit world, plain
                                                                     wall, all in a row
    python kit.py run tells -P skills/start/examples/bench.py -- --frames 1        (clay, walk, real_light the same way)
    python kit.py run bench -- --save OUT.blend

Measured against real photos (ruler, skill look): the first version was like them in 4 of 9 points, this one in 9 of 9.
Weak points left in on purpose, to compare with what the tools say: the photo of the table is too small for 4K, a word
on the strap of the goggles.

Fetch first: python kit.py get nanolize headless-cinema, then python kit.py run library get ph:industrial_microscope
ph:chemistry_set ph:wooden_table_02 ph:book_encyclopedia_set_01 ph:wood_floor_worn ph:worn_plaster_wall
"acg:PaintedPlaster015 res=4k" nv:labware_beaker_500ml_a01 nv:ppe_eyeprotection_goggles_a01
(the nv: things are NVIDIA's, CC BY 4.0: name them in the description of a film)
"""

# kit: runs=blender needs=nanolize,headless-cinema card=no from=polyhaven,ambientcg,simready,headless-cinema

import math
import os
import random
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

if '--help' in sys.argv:
    sys.exit(__doc__)
import objects as lib
import real_light as rl

FILM = '--first' not in sys.argv
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 120
sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
rnd = random.Random(7)


def plain(name, rgb, rough=.5, metal=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m


def quad(name, pts, m, uv=1.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts, [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    me.materials.append(m)
    a, b = Vector(pts[1]) - Vector(pts[0]), Vector(pts[3]) - Vector(pts[0])
    L = me.uv_layers.new()
    for i, c in enumerate(((0, 0), (a.length, 0), (a.length, b.length), (0, b.length))):
        L.data[i].uv = (c[0] / uv, c[1] / uv)
    return o


def box(name, lo, hi, m, bevel=.003):
    bpy.ops.mesh.primitive_cube_add(size=1, location=[(a + b) / 2 for a, b in zip(lo, hi)])
    o = bpy.context.object
    o.name = name
    o.scale = [b - a for a, b in zip(lo, hi)]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(m)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL')
        b.width = bevel
        b.segments = 2
    return o

X0, X1, Y0, Y1, Z = -2.0, 2.0, -2.2, 1.6, 2.7
WY0, WY1, WZ0, WZ1, T = -.55, .92, .95, 2.25, .22
wall = lib.pbr('WALL_plaster', 'acg_paintedplaster015', scale_m=1.8, mapping='uv', repeat=1, variation=.12,
    value=.93) if FILM else plain('WALL', (.62, .57, .47), .6)
floor = lib.pbr('FLOOR_wood', 'wood_floor_worn', mapping='uv', repeat=1) if FILM else plain('FLOOR', (.24, .15, .08),
    .4)
quad('Floor', [(X0, Y0, 0), (X1, Y0, 0), (X1, Y1, 0), (X0, Y1, 0)], floor, 2.0)
quad('Ceiling', [(X0, Y1, Z), (X1, Y1, Z), (X1, Y0, Z), (X0, Y0, Z)], plain('CEILING', (.7, .68, .63), .9))
quad('Wall_back', [(X0, Y1, 0), (X1, Y1, 0), (X1, Y1, Z), (X0, Y1, Z)], wall, 1.8)
quad('Wall_right', [(X1, Y1, 0), (X1, Y0, 0), (X1, Y0, Z), (X1, Y1, Z)], wall, 1.8)
quad('Wall_front', [(X1, Y0, 0), (X0, Y0, 0), (X0, Y0, Z), (X1, Y0, Z)], wall, 1.8)
# left wall with the window: four pieces, a reveal as deep as the wall, a wooden frame with six panes
def left(n, y0, y1, z0, z1):
    o = quad(n, [(X0, y0, z0), (X0, y1, z0), (X0, y1, z1), (X0, y0, z1)], wall)
    for i, (y, z) in enumerate(((y0, z0), (y1, z0), (y1, z1), (y0, z1))):
        o.data.uv_layers[0].data[i].uv = (y / 1.8, z / 1.8)


left('Wall_left_a', Y0, WY0, 0, Z)
left('Wall_left_b', WY1, Y1, 0, Z)
left('Wall_left_c', WY0, WY1, 0, WZ0)
left('Wall_left_d', WY0, WY1, WZ1, Z)
wood = lib.pbr('FRAME_paint', 'worn_plaster_wall', scale_m=.7, tint=(1.02, 1.03, .98), rough_scale=.6,
    relief_mm=.4) if FILM else plain('FRAME', (.8, .8, .78), .3)
for n, a, b in (('Reveal_low', (X0 - T, WY0, WZ0 - .03), (X0 + .06, WY1, WZ0)),
    ('Reveal_top', (X0 - T, WY0, WZ1), (X0, WY1, WZ1 + .02)),
    ('Reveal_a', (X0 - T, WY0 - .02, WZ0), (X0 - .003, WY0, WZ1)),
    ('Reveal_b', (X0 - T, WY1, WZ0), (X0 - .003, WY1 + .02, WZ1))):
    box(n, a, b, wood)
XF = X0 - T + .03
for y in (WY0 + .03, (WY0 + WY1) / 2, WY1 - .03):
    box('Window_post', (XF, y - .025, WZ0), (XF + .05, y + .025, WZ1), wood)
for z in (WZ0 + .025, WZ0 + .45, WZ0 + .87, WZ1 - .025):
    box('Window_bar', (XF + .005, WY0, z - .016), (XF + .045, WY1, z + .016), wood)
quad('Ground_outside', [(-40, -40, -.6), (X0 - T - .01, -40, -.6), (X0 - T - .01, 40, -.6), (-40, 40, -.6)],
    plain('GARDEN', (.13, .15, .07), .95))

# things on the table
TX, TY = -.62, 1.16
tab = lib.model('wooden_table_02')[0]
tab.name = 'Table'
tab.location = (TX, TY, 0)
bpy.context.view_layer.update()
top = max((tab.matrix_world @ Vector(c)).z for c in tab.bound_box)
hit = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), (TX, TY, 2), (0, 0, -1))
top = hit[1].z
CHEM = {}


def put(model, name, x, y, turn=0, z=None):
    if model.startswith('chem:'):
        if model not in CHEM:
            CHEM.update({'chem:' + o.name.replace('chemistry_set_',
                        '').split('.')[0]: o for o in lib.model('chemistry_set')})
        o = CHEM.pop(model)
    else:
        # three different volumes
        many = lib.model(model)
        many = list(many) if isinstance(many, (list, tuple)) else [many]
        o = many.pop((7 * int(name[-1]) + 2) % len(many) if name.startswith('Book_') else 0)
        for q in many:
            bpy.data.objects.remove(q)
    o.name = name
    o.location = (TX + x, TY + y, (top if z is None else z) - .0008)
    o.rotation_euler[2] = math.radians(turn)
    return o


if FILM:
    put('industrial_microscope', 'Microscope', .10, -.05, 28)
    put('chem:clamp_stand', 'Clamp_stand', -.36, .2, 24)
    put('chem:bunsen_burner', 'Burner', -.33, .03, 70)
    put('chem:beaker_large', 'Cylinder', -.13, .24, 15)
    for i, (k, x, y,
        r) in enumerate((('dark_c', -.47, .1, 20), ('dark_a', -.44, .03, -35), ('dark_e', -.05, .17, 65),
            ('dark_b', .015, .245, 10), ('clear_c', -.49, -.09, 200), ('clear_a', -.205, .1, 130),
            ('dark_d', .23, .27, -50))):
        put('chem:bottle_' + k, 'Bottle_' + k, x, y, r)
    put('chem:bottle_content_d', 'Powder_a', -.49, -.09, 30, top + .004)
    put('chem:bottle_content_a', 'Powder_b', -.205, .1, 75, top + .004)
    put('chem:test_tube_a', 'Test_tube', -.30, -.23, 0)
    put('chem:clamp_tool', 'Clamp', .20, -.27, 158)
    put('nv_labware_beaker_500ml_a01', 'Beaker', -.13, -.17, 40)
    put('nv_ppe_eyeprotection_goggles_a01', 'Goggles', .37, -.21, -118)
    b = [put('book_encyclopedia_set_01', 'Book_%d' % i, .40, .15) for i in range(3)]
else:
    put('chem:beaker_large', 'Cylinder', -.38, 0)
    put('chem:bottle_dark_c', 'Bottle', -.27, 0)
    put('nv_labware_beaker_500ml_a01', 'Beaker', -.12, 0)
    put('industrial_microscope', 'Microscope', .1, 0)
    put('nv_ppe_eyeprotection_goggles_a01', 'Goggles', .3, 0)
    b = [put('book_encyclopedia_set_01', 'Book_%d' % i, .42 + .045 * i, .1) for i in range(3)]
bpy.context.view_layer.update()
D = b[0].dimensions.copy()
if FILM:  # three books lie on each other, each turned a little
    z = top
    for i, o in enumerate(b):
        o.rotation_mode = 'XYZ'
        o.rotation_euler = (0, math.radians(90), math.radians((8, -13, 21)[i]))
        o.location = (TX + .40 - D.z / 2 + (0, .012, -.01)[i], TY + .16 + (0, .008, .015)[i], 0)
    bpy.context.view_layer.update()
    for o in b:
        lo = min((o.matrix_world @ Vector(c)).z for c in o.bound_box)
        o.location.z += z - lo - .0006
        bpy.context.view_layer.update()
        z = max((o.matrix_world @ Vector(c)).z for c in o.bound_box)
# the test tube lies on the table; what is left of the set goes away again; dust and fingerprints on everything
if FILM:
    o = bpy.data.objects['Test_tube']
    o.rotation_euler = (math.radians(90), 0, math.radians(37))
    bpy.context.view_layer.update()
    lo = min((o.matrix_world @ Vector(c)).z for c in o.bound_box)
    o.location.z += top - lo - .0004
    sys.path.append(moviekit.store('headless-cinema', 'tools'))
    import grime_lib
    done = set()
    for o in sc.objects:
        if o.name in ('Table', 'Microscope', 'Clamp_stand', 'Burner',
            'Goggles') or o.name.startswith(('Bottle_dark', 'Book_')):
            for sl in o.material_slots:
                if sl.material and sl.material.name not in done:
                    done.add(sl.material.name)
                    grime_lib.dress(sl.material, dust=.34 if o.name == 'Table' else .22, smudge=.3, breakup=.2,
                        seed=len(done))
for o in CHEM.values():
    bpy.data.objects.remove(o)
# camera: where a person would stand; a slow step forward in five seconds
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
sc.collection.objects.link(cam)
sc.camera = cam
look_at = Vector((TX + .02, TY, top + .125))
for f, p in ((1, (.23, -.24, 1.23)), (120, (.17, -.10, 1.20))):
    cam.location = p
    cam.rotation_euler = (look_at - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_euler', frame=f)
sc.cycles.use_denoising = True
sc.cycles.samples = 64
if FILM:
    to_sun = rl.daylight(sc, elevation=27, azimuth=243, haze=4)
    l = bpy.data.lights.new('Portal', 'AREA')
    l.shape = 'RECTANGLE'
    l.size, l.size_y = WY1 - WY0, WZ1 - WZ0
    l.cycles.is_portal = True
    o = bpy.data.objects.new('Portal', l)
    sc.collection.objects.link(o)
    o.location = (X0 - T - .005, (WY0 + WY1) / 2, (WZ0 + WZ1) / 2)
    o.rotation_euler = Vector((1, 0, 0)).to_track_quat('-Z', 'Y').to_euler()
    # a second window behind us, blue sky only
    rl.panel('Window_behind', 16000, 8000, (1.1, 1.3), (.75, Y0 + .02, 1.6), (.75, 1, 1.3))
    sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.glossy_bounces, sc.cycles.transmission_bounces = 12, 7, 5, 10
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.frame_set(1)
    print('BENCH',
        rl.camera(sc, lens=35, f=16, ev=float(os.environ.get('EV', 0)) or 'meter', kelvin=5200, focus=1.32,
            over=float(os.environ.get('OVER', -.5)))['say'])
else:
    cam.data.lens = 35
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (.5, .5, .5, 1)
    for n, p, e in (('Key', (-1.2, -.9, 2.3), 60), ('Fill', (1.3, -.9, 2.0), 40), ('Rim', (.4, 1.3, 2.4), 30)):
        o = rl.panel(n, e * 1000, 6500, .8, p, look_at)
    sc.view_settings.view_transform = 'Filmic'
    sc.view_settings.exposure = -1.5
if '--save' in sys.argv:
    bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index('--save') + 1], compress=True)
if '--still' in sys.argv:
    i = sys.argv.index('--still')
    sc.render.resolution_percentage = int(sys.argv[i + 2])
    sc.cycles.samples = int(sys.argv[i + 3])
    sc.render.threads_mode = 'FIXED'
    sc.render.threads = 6
    sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = sys.argv[i + 1]
    sc.cycles.device = 'CPU'
    sc.render.use_motion_blur = False
    bpy.ops.render.render(write_still=True)
