"""Does tells.py find what it should and stay quiet about what is right?

One room full of faults, the same one without, and three corners of a room.

    python kit.py test test_tells             40 s, processor only; must end with ALL RIGHT
"""

# kit: runs=blender

import math
import os
import re
import sys
import time

import bmesh
import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import real_light as rl
import tells


def mat(name, rgb=(.5, .4, .3), rough=.5, metal=0, vary=True):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if vary:
        n = nt.nodes.new('ShaderNodeTexNoise')
        r = nt.nodes.new('ShaderNodeMapRange')
        r.inputs['To Min'].default_value = max(rough - .1, .02)
        r.inputs['To Max'].default_value = min(rough + .1, 1)
        nt.links.new(n.outputs[0], r.inputs[0])
        nt.links.new(r.outputs[0], b.inputs['Roughness'])
    return m


def photo(name, copies, px=1024, broken=False):
    im = bpy.data.images.new(name, px, px)
    im.generated_type = 'COLOR_GRID'
    m = mat(name)
    nt = m.node_tree
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = im
    c, p = nt.nodes.new('ShaderNodeTexCoord'), nt.nodes.new('ShaderNodeMapping')
    p.inputs['Scale'].default_value = (copies,) * 3
    nt.links.new(c.outputs['UV'], p.inputs[0])
    nt.links.new(p.outputs[0], t.inputs[0])
    s = t.outputs[0]
    if broken:
        x, n = nt.nodes.new('ShaderNodeMix'), nt.nodes.new('ShaderNodeTexNoise')
        x.data_type = 'RGBA'
        nt.links.new(s, x.inputs[6])
        nt.links.new(n.outputs[0], x.inputs[0])
        s = x.outputs[2]
    nt.links.new(s, nt.nodes['Principled BSDF'].inputs['Base Color'])
    return m


def box(name, size, at, m, bevel=.002, rot=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at, rotation=(0, 0, math.radians(rot)))
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(m)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL')
        b.width = bevel
        b.segments = 2
    return o


def plane(name, w, h, at, rot, m):
    bpy.ops.mesh.primitive_plane_add(size=1, location=at, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = (w, h, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(m)
    return o


def cyl(name, r, h, at, m, bevel=.001):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=at, vertices=48)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(m)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL')
        b.width = bevel
        b.segments = 2
        b.limit_method = 'ANGLE'
    return o


def scene(bad):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.render.fps = 24
    s.frame_start, s.frame_end = 1, 96
    s.cycles.max_bounces, s.cycles.diffuse_bounces = (8, 1) if bad else (8, 6)
    wall, wood = mat('Plaster', (.62, .58, .5), .8), mat('Wood', (.25, .14, .07), .45)
    plane('Floor', 5, 5, (0, 0, 0), (0, 0, 0), photo('Tiles', 9 if bad else 9, 2048, broken=not bad))
    plane('Back', 5, 2.6, (0, 2.5, 1.3), (math.pi / 2, 0, 0),
        mat('Paint', (.62, .58, .5), .8, vary=False) if bad else wall)
    plane('Right', 5, 2.6, (2.5, 0, 1.3), (math.pi / 2, 0, -math.pi / 2), wall)
    plane('Ceiling', 5, 5, (0, 0, 2.6), (math.pi, 0, 0), wall)
    plane('Left', 5, 2.6, (-2.5, 0, 1.3), (math.pi / 2, 0, math.pi / 2), wall)
    plane('Front', 5, 2.6, (0, -2.5, 1.3), (-math.pi / 2, 0, 0), wall)
    box('Table', (1.4, .7, .04), (0, .6, .72), wood, 0 if bad else .002)
    for x in (-.6, .6):
        for y in (.3, .9):
            box('Table_leg', (.05, .05, .70), (x, y, .35), wood)
    up = .009 if bad else -.0005
    # 15 mm in front of the wall, or 2 (a nail)
    plane('Calendar', .3, .4, (.7, 2.5 - (.015 if bad else .002), 1.6), (math.pi / 2, 0, 0),
        mat('Paper', (.7, .7, .66), .7))
    # sunk into the table up to its upper side
    box('Board', (.3, .2, .02), (.45, .7, .73 if bad else .7495), mat('Beech', (.5, .35, .2), .5))
    if not bad:
        # sharp, as it should be
        box('Knife_blade', (.16, .022, .002), (.02, .75, .7408), mat('Steel', (.78, .78, .76), .25, 1), 0)
        # a curved slat, its two long corners are far wider than 90 degrees
        import bmesh
        b, me = bmesh.new(), bpy.data.meshes.new('Slat')
        X = np.linspace(-.02, .02, 9)
        ring = [(x, .006 * (1 - (x / .02) ** 2)) for x in X] + [(x, 0) for x in X[-2:0:-1]]
        A, B = [[b.verts.new((s, x - .1, z + .7398)) for x, z in ring] for s in (-.65, -.35)]
        b.faces.new(A[::-1])
        b.faces.new(B)
        [b.faces.new((A[i], A[(i + 1) % 16], B[(i + 1) % 16], B[i])) for i in range(16)]
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        b.to_mesh(me)
        o = bpy.data.objects.new('Slat', me)
        s.collection.objects.link(o)
        o.location = (0, .5, 0)
        me.materials.append(wood)
        v = o.modifiers.new('b', 'BEVEL')
        v.width = .001
        v.segments = 2
    cyl('Mug', .04, .09, (-.2, .5, .74 + .045 + up), mat('Glaze', (.75, .72, .65), .25))  # hangs 9 mm above the table
    # half in the table
    cyl('Jar', .05, .14, (.25, .55, .74 + .07 - .0005 - (.07 if bad else 0)), mat('Clay', (.4, .2, .12), .7))
    box('Door', (.8, .04, 2.95 if bad else 2.03), (1.4, 2.46, 1.475 if bad else 1.015),
        mat('Door paint', (.5, .55, .5), .4))
    # not the door of a room, not a real car
    if not bad:
        en = mat('Enamel', (.7, .7, .68), .3)
        box('Fridge', (.7, .7, 1.7), (2.13, 1.76, .85), en, .006)
        box('Fridge_door', (.05, .7, 1.04), (1.757, 1.76, .55), en, .006)
        box('Toy_car', (.12, .05, .04), (-.45, .75, .7595), mat('Red', (.5, .05, .04), .3), .003)
    box('Coal', (.25, .25, .3), (-1.3, 1.6, .15), mat('Black', (0, 0, 0) if bad else (.035, .035, .035), .6), .004)
    box('Can', (.3, .3, .5), (1.75, 1.2, .25), mat('Tin', (.75, .74, .7) if not bad else (.08, .08, .08), .3, 1),
        .003)
    box('Pipe', (.1, .1, 1.2), (-1.8, 2.3, .6), mat('Half', (.5, .5, .5), .4, .5 if bad else 0), .003)
    gl = mat('Glass', (1, 1, 1), .02)
    gl.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value = 1
    for i, (n,
        how) in enumerate((('Beaker', 'inward'), ('Vial', 'hole'), ('Bottle', 'filled'),
            ('Pane', 'sheet')) if bad else (('Beaker', 'right'), ('Vial', 'right'), ('Bottle', 'bottle'))):
        glass(n, (-.62 + .11 * i, .86 - .05 * (i % 2), .7396), gl, h=.10 + .013 * i, how=how)
    # round only by its shading, or really
    bpy.ops.mesh.primitive_uv_sphere_add(segments=18 if bad else 128, ring_count=10 if bad else 64, radius=.11,
        location=(.85, -.62, .1095))
    o = bpy.context.object
    o.name = 'Melon'
    o.data.materials.append(mat('Melon', (.45, .5, .2), .5))
    [setattr(q, 'use_smooth', True) for q in o.data.polygons]
    st = mat('Stool', (.3, .2, .1), .5)
    me = None
    for i in range(5):
        o = box('Stool.%d' % i, (.32, .32, .45),
            (-1.6 + i * .8 + (0 if bad else (.09, -.07, .05, -.11, .02)[i]),
                -.2 + (0 if bad else (.05, -.12, .1, 0, -.06)[i]), .225), st, .003,
            0 if bad else (12, -8, 31, 3, -19)[i])
        if me:
            o.data = me
        me = o.data
    if bad:
        plane('Rug', 1.2, .8, (0, -.9, 0), (0, 0, 0), mat('Wool', (.4, .1, .08), .9))
    else:
        box('Rug', (1.2, .8, .008), (0, -.9, .004), mat('Wool', (.4, .1, .08), .9))
    plane('Poster', .6, .8, (-.7, 2.499 if not bad else 2.499, 1.5), (math.pi / 2, 0, 0),
        photo('Print', 1, 64 if bad else 4096))
    # hangs from the ceiling: right
    box('Lamp_shade', (.3, .3, .2), (0, .6, 1.9), mat('Shade', (.7, .6, .4), .8))
    cyl('Cable', .004, .62, (0, .6, 2.3), mat('Rubber', (.04, .04, .04), .6), 0)
    # a wavy sheet of paper: 0.5 mm in front of the wall it dips into it, 3.5 mm are enough
    g = [(x / 20, y / 20) for y in range(21) for x in range(21)]
    me = bpy.data.meshes.new('Letter')
    me.from_pydata([((a - .5) * .3, -(.0005 if bad else .0035) - .002 * math.sin(9 * a + 5 * b),
                (b - .5) * .4) for a, b in g], [],
        [(j * 21 + i, j * 21 + i + 1, j * 21 + i + 22, j * 21 + i + 21) for j in range(20) for i in range(20)])
    o = bpy.data.objects.new('Letter', me)
    s.collection.objects.link(o)
    o.location = (-1.45, 2.5, 1.2)
    me.materials.append(mat('Letter_paper', (.7, .7, .66), .7))
    # let into the wall by half its thickness, a little crooked: right
    box('Switch_plate', (.07, .010, .115), (-1.1, 2.499, 1.25), mat('Plate', (.75, .72, .62), .3), .003, .8)
    rl._light('Bulb', 'POINT', 100 if bad else 1.6, 2700, (0, .6, 1.72))
    rl.panel('Window', 20 if bad else 6000, 6500, (1, 1.2), (-2.45, 0, 1.5), (0, 0, 1.2))
    if bad:
        s.world = bpy.data.worlds.new('w')
        s.world.use_nodes = True
        s.world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
        s.world.node_tree.nodes['Background'].inputs[1].default_value = 8
    c = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    s.collection.objects.link(c)
    s.camera = c
    c.data.lens = 24
    c.rotation_euler = (math.radians(66), 0, 0)
    c.location = (0, -2.35, 1.6)
    c.keyframe_insert('location', frame=1)
    if not bad:
        c.location = (0, -1.95, 1.6)
        c.keyframe_insert('location', frame=96)
    else:
        c.keyframe_insert('location', frame=49)
        c.location = (1.2, -2.35, 1.6)
        c.keyframe_insert('location', frame=57)
        [setattr(k, 'interpolation', 'LINEAR') for f in c.animation_data.action.fcurves for k in f.keyframe_points]
    bpy.context.view_layer.update()
    s.view_settings.view_transform = 'Filmic' if bad else 'AgX'
    s.view_settings.exposure = 0 if bad else rl.GREY - rl.meter(s)[0]
    return s


def glass(name, at, m, r=.035, h=.12, wall=.003, how='right'):
    """a beaker: outside, rim, inside, one closed skin. how: right, inward, hole (no bottom outside), bottle (closed, with a hollow), filled (the hollow looks the wrong way), sheet"""
    b, me, k = bmesh.new(), bpy.data.meshes.new(name), 40
    ring = lambda q, z: [b.verts.new((q * math.cos(2 * math.pi * i / k), q * math.sin(2 * math.pi * i / k), z))
        for i in range(k)]
    side = lambda A, B: [b.faces.new((A[i], A[(i + 1) % k], B[(i + 1) % k], B[i])) for i in range(k)]
    if how == 'sheet':
        b.faces.new([b.verts.new(v) for v in ((-r, 0, 0), (r, 0, 0), (r, 0, h), (-r, 0, h))])
    elif how in ('bottle', 'filled'):
        for q, z0, z1, out in ((r, 0, h, True), (r - wall, wall, h - wall, how == 'filled')):
            A, B = ring(q, z0), ring(q, z1)
            F = side(A, B) + [b.faces.new(A[::-1]), b.faces.new(B)]
            out or bmesh.ops.reverse_faces(b, faces=F)
    else:
        A, B, C, D = ring(r, 0), ring(r, h), ring(r - wall, h), ring(r - wall, wall)
        F = side(A, B) + side(B, C) + side(C,
            D) + [b.faces.new(D)] + ([] if how == 'hole' else [b.faces.new(A[::-1])])
        how == 'inward' and bmesh.ops.reverse_faces(b, faces=F)
    b.to_mesh(me)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = at
    me.materials.append(m)
    return o


WANT = [
    ('shell', 'Beaker.*looks inward'), ('shell', 'Vial.*hole in its skin'), ('shell', 'Bottle.*filled with glass'),
    ('shell', 'Pane is a single sheet'), ('floats', 'Mug'), ('floats', 'Jar'), ('razor', 'Table'),
    ('corner', 'Melon'), ('plastic', 'Paint'), ('colour', 'Black'), ('colour', 'Tin'), ('colour', 'Half'),
    ('photo', 'Tiles'), ('photo', 'Print'), ('double', 'Rug'), ('twins', 'Stool'), ('size', 'Door'),
    ('camera', 'jerks|moves'), ('light', 'bounce'), ('light', '20,000 lumen'),
    ('floats', 'Calendar is 15 mm in front of Back'), ('double', 'Board is sunk into Table by its full 20 mm'),
    ('light', "view transform 'Filmic'"), ('double', 'Letter dips into Back'),
]


def corner(room):
    """Two walls in a grey world, cups built one by one in a row; next to them what may stand in a row: legs, slats of a chair. room: with ceiling, but the wall behind the camera is missing."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.frame_start = s.frame_end = 1
    s.cycles.diffuse_bounces = 6
    wall, wood = mat('Plaster', (.62, .58, .5), .8), mat('Wood', (.25, .14, .07), .45)
    plane('Floor', 5, 5, (0, 0, 0), (0, 0, 0), wood)
    plane('Back', 5, 2.6, (0, 2.5, 1.3), (math.pi / 2, 0, 0), wall)
    plane('Left', 5, 2.6, (-2.5, 0, 1.3), (math.pi / 2, 0, math.pi / 2), wall)
    if room:
        plane('Ceiling', 5, 5, (0, 0, 2.6), (math.pi, 0, 0), wall)
        plane('Right', 5, 2.6, (2.5, 0, 1.3), (math.pi / 2, 0, -math.pi / 2), wall)
        rl.daylight(s, 35, 200)
    else:
        s.world = bpy.data.worlds.new('w')
        s.world.use_nodes = True
        s.world.node_tree.nodes['Background'].inputs[0].default_value = (.8, .8, .8, 1)
    # closed, three soft lamps
    if room == 2:
        plane('Front', 5, 2.6, (0, -2.5, 1.3), (-math.pi / 2, 0, 0), wall)
        [rl.panel('Soft.%d' % i, 3000, 5000, 1.5, at,
                (0, .6, .8)) for i, at in enumerate(((-2, -1, 2.3), (2, -1, 2.3), (0, 2.2, 2.4)))]
    box('Table', (1.4, .7, .04), (0, .6, .72), wood)
    for i in range(4):
        box('Cup.%d' % i, (.07, .07, .09),
            (-.3 + .1 * i + (.013 * (i % 2) if room else 0), .6 + (.02 * i if room else 0), .7845),
            mat('China', (.6, .58, .5), .2))
        box('Bench_leg.%d' % i, (.04, .04, .70), (-.6 + .4 * i, .28, .35), wood)
    for x in (1.05, 1.5):
        box('Chair_post', (.04, .04, 1), (x, .3, .5), wood)
    for i in range(5):
        box('Chair_slat.%d' % i, (.411, .015, .06), (1.275, .3, .5 + .1 * i), wood)
    c = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    s.collection.objects.link(c)
    s.camera = c
    c.data.lens = 28
    c.location = (.3, -1.7, 1.4)
    c.rotation_euler = (math.radians(74), 0, 0)
    bpy.context.view_layer.update()
    return s


wrong = []


def fault(text):
    print('TEST BAD  ' + text)
    wrong.append(text[:90])


for room, want, never in ((2, [('light', 'Where does the light come from')],
        'leg|slat|post|Cup|flat colour|a wall is'),
    (False, [('twins', 'Cup'), ('light', 'one flat colour')], 'leg|slat|post|a wall is'),
    (True, [('light', r'a wall is missing on the near')], 'leg|slat|post|Cup|flat colour')):
    rows = tells.look(corner(room), [1])
    for kind, name in want:
        if not any(k == kind and re.search(name, tx) and lv in 'AB' for lv, k, tx, _ in rows):
            fault('not found in the corner: %s %s' % (kind, name))
    for lv, k, tx, _ in rows:
        if lv in 'AB' and k in ('twins', 'light') and re.search(never, tx):
            fault('false alarm in the corner: %s %s' % (k, tx[:150]))
for bad in (True, False):
    t = time.time()
    s = scene(bad)
    t1 = time.time()
    before = (len(s.objects), len(bpy.data.materials), [len(m.node_tree.nodes) for m in bpy.data.materials])
    rows = tells.look(s, [1])
    t2 = time.time()
    print('---- %s: scene %.1f s, check %.1f s' % ('with faults' if bad else 'without faults', t1 - t, t2 - t1))
    for lv, kind, text, share in rows:
        print('   %s %-8s %s' % (lv, kind, text))
    if before != (len(s.objects), len(bpy.data.materials), [len(m.node_tree.nodes) for m in bpy.data.materials]):
        fault('the scene was changed')
    if any(tx.startswith('Board is stuck') for _, _, tx, _ in rows):
        fault('one fault in two lines')
    if bad:
        for kind, name in WANT:
            hit = any(k == kind and re.search(name, tx) and lv in 'AB' for lv, k, tx, _ in rows)
            print('TEST ok   found: %s %s' % (kind, name)) if hit else fault('not found: %s %s' % (kind, name))
        extra = [r for r in rows if r[0] == 'A' and not any(r[1] == k and re.search(n, r[2]) for k, n in WANT)]
        for r in extra:
            print('?   more than planned:', r[1], r[2][:110])
    else:
        for r in rows:
            if r[0] in 'AB':
                fault('false alarm: %s %s' % (r[1], r[2][:140]))
print('ALL RIGHT: %d faults found, no false alarm' % (len(WANT) + 4) if not wrong else 'WRONG: ' + '; '.join(wrong))
