"""A phone, a monitor or a lit sign in the scene with a film on it, as bright as a real one, behind real glass.

The pictures on the screen come from screen_film.mjs (or are any pictures, also a single one).

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, screens
    p = screens.phone("Ann_phone", "FOLDER_WITH_PICTURES", at=(.2, .1, .75), turn=20)
                                                 # lies on its back, screen up, its top away from you at turn=0;
                                                 # p.location, p.rotation_euler: put it into a hand
    m = screens.monitor("Lab_monitor", "FOLDER", at=(0, .6, .74), turn=0, inches=24)      # stands at `at`, looks to -y
    s = screens.glowing("Bus_sign", "FOLDER", wide=1.4, high=.19, nits=3000)        # only the lit surface, upright
    screens.start(p, 48)                         # the first picture of the folder appears in film picture 48; before it
                                                 # the first one stands still
    screens.plate(scene, p, "PLATE")             # the camera stands still and nothing passes before the screen? Then
                                                 # one picture is enough: the scene with a dark screen, as light;
                                                 # screen_lay lays the film into it, 145 pictures in 18 s

How bright (nits= white parts, candela a square metre): phone 80 to 150 in a dim room, 300 to 500 by day, up to 1500
in the sun; monitor 120 to 250; television 200 to 400; lit sign 1000 to 5000, at night dimmed to 300. 1000 nits = 1
unit of glow (real_light.py), so a screen fits lamps and sun by itself: by a window it looks pale, as in life. The
camera exposes for the room: in a dark room turn the screen down, as its owner would.

No names, signs or shapes of real makers. Measured: white of 400 nits = .400 of our light; the phone is 71.5 x 147.5 x
7.9 mm. screens.plate needs `record` (skill look).
"""

# kit: runs=module card=no test=test_screens from=cult-ui

import bpy, os, glob, math, re
from mathutils import Vector
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def surface(name, pictures, nits=300, rough=.06, off=.012):
    """black glass that shines by itself: reflections of the room lie on top"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n['Principled BSDF']
    b.inputs['Base Color'].default_value = (off, off, off, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['IOR'].default_value = 1.5
    t = n.new('ShaderNodeTexImage')
    t.name = 'SCREEN'
    t.extension = 'CLIP'
    t.interpolation = 'Cubic'
    F = sorted(glob.glob(glob.escape(pictures) + '/*.png')) if os.path.isdir(pictures) else [pictures]
    if not F or not os.path.exists(F[0]):
        raise SystemExit('no pictures for the screen: ' + pictures)
    i = bpy.data.images.load(F[0], check_existing=False)
    i.colorspace_settings.name = 'sRGB'
    t.image = i
    if len(F) > 1:
        i.source = 'SEQUENCE'
        u = t.image_user
        u.frame_duration = len(F)
        u.frame_start = 1
        u.frame_offset = int(re.findall(r'(\d+)\.\w+$', F[0])[0]) - 1
        u.use_auto_refresh = True
    # before the film on the screen begins its first picture stands still (Blender by itself shows a wrong one there)
    if len(F) > 1:
        o = n.new('ShaderNodeTexImage')
        o.extension, o.interpolation = 'CLIP', 'Cubic'
        o.image = bpy.data.images.load(F[0], check_existing=False)
        o.image.name += '_still'
        x = n.new('ShaderNodeMix')
        x.data_type = 'RGBA'
        x.name = 'SWITCH'
        l.new(o.outputs['Color'], x.inputs[6])
        l.new(t.outputs['Color'], x.inputs[7])
        x.inputs[0].default_value = 1
        l.new(x.outputs[2], b.inputs['Emission Color'])
    else:
        l.new(t.outputs['Color'], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = nits / 1000
    return m


def start(o, frame):
    """the film on the screen begins at this picture of the scene"""
    for q in [o, *o.children_recursive]:
        for s in q.material_slots:
            t = s.material and s.material.node_tree and s.material.node_tree.nodes.get('SCREEN')
            if t and 'SWITCH' in s.material.node_tree.nodes:
                t.image_user.frame_start = frame
                v = s.material.node_tree.nodes['SWITCH'].inputs[0]
                a = s.material.node_tree.animation_data
                if a and a.action:
                    s.material.node_tree.animation_data_clear()
                for f, k in ((frame - 1, 0.), (frame, 1.)):
                    v.default_value = k
                    v.keyframe_insert('default_value', frame=f)
                for c in s.material.node_tree.animation_data.action.fcurves:
                    c.extrapolation = 'CONSTANT'
                    [setattr(q, 'interpolation', 'CONSTANT') for q in c.keyframe_points]


def _round(w, h, r, k=10):
    return [(sx * (w / 2 - r) + r * math.cos(a), sy * (h / 2 - r) + r * math.sin(a)) for sx, sy, a0 in ((1, 1, 0),
            (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for a in (math.radians(a0 + 90 * i / k) for i in range(k + 1))]


def _plate(name, pts, z0, z1, mat, bevel=0., uv=None):
    """a flat piece with this outline, from z0 to z1; uv = (width, height): the picture lies on its upper side"""
    n = len(pts)
    V = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    F = [tuple(range(n, 2 * n)),
        tuple(range(n - 1, -1, -1))] + [(i, (i + 1) % n, n + (i + 1) % n,
            n + i) for i in range(n)] if z1 > z0 else [tuple(range(n))]
    V = V if z1 > z0 else V[:n]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    me.materials.append(mat)
    if uv:
        o['picture'] = uv
        u = me.uv_layers.new(name='UVMap')
        for i, q in enumerate(me.loops):
            x, y = me.vertices[q.vertex_index].co[:2]
            u.data[i].uv = (x / uv[0] + .5, y / uv[1] + .5)
    if bevel:
        b = o.modifiers.new('edge', 'BEVEL')
        b.width = bevel
        b.segments = 4
        b.limit_method = 'ANGLE'
        b.angle_limit = math.radians(50)
        [setattr(p, 'use_smooth', i > 1) for i, p in enumerate(me.polygons)]
    return o


def _stuff(name, colour, rough, metal=0.):
    m = bpy.data.materials.get(name)
    if not m:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*colour, 1)
        b.inputs['Roughness'].default_value = rough
        b.inputs['Metallic'].default_value = metal
    return m


def phone(name, pictures, at=(0, 0, 0), turn=0., nits=350, size=(.0715, .1475, .0079), rim=.0021):
    """a plain phone of no maker; the picture fills the glass up to a thin black edge (screen_film: 390x844)"""
    w, h, d = size
    body = _plate(name, _round(w, h, .0105), .0, d, _stuff('Phone_body', (.055, .06, .065), .33, .6), bevel=.0016)
    glass = _plate(name + '_glass', _round(w - .0016, h - .0016, .0098), d + .00005, d + .0003,
        _stuff('Phone_glass', (.006, .006, .007), .05))
    a = (w - 2 * rim - .0016, h - 2 * rim - .0016)
    k = 390 / 844
    a = (min(a[0], a[1] * k), min(a[1], a[0] / k))
    s = _plate(name + '_screen', _round(*a, .0072), d + .00042, d + .00042, surface(name + '_light', pictures, nits),
        uv=a)
    eye = _plate(name + '_eye', _round(.0034, .0034, .00169), d + .00044, d + .00044,
        _stuff('Phone_eye', (.002, .002, .003), .03))
    eye.location = (0, h / 2 - .0075, 0)
    for o in (glass, s, eye):
        o.parent = body
    body.location = at
    body.rotation_euler = (0, 0, math.radians(turn))
    return body


def glowing(name, pictures, wide, high, nits=300, at=(0, 0, 0), turn=0., rough=.25):
    s = _plate(name, [(wide / 2, high / 2), (-wide / 2, high / 2), (-wide / 2, -high / 2), (wide / 2, -high / 2)], 0,
        0, surface(name + '_light', pictures, nits, rough), uv=(wide, high))
    s.location = at
    s.rotation_euler = (math.radians(90), 0, math.radians(turn))
    return s


def monitor(name, pictures, at=(0, 0, 0), turn=0., inches=24, nits=180, shape=16 / 9):
    """flat monitor on a foot; at = where the foot stands on the table"""
    w = inches * .0254 * shape / math.hypot(shape, 1)
    h = w / shape
    dark = _stuff('Monitor_case', (.022, .023, .025), .42)
    foot = _plate(name, _round(.24, .19, .02), 0, .009, dark, bevel=.002)
    up = h / 2 + .115
    neck = _plate(name + '_neck', _round(.055, .03, .006), .009, up, dark)
    neck.location = (0, .035, 0)
    case = _plate(name + '_case', _round(w + .016, h + .03, .004), -.026, -.0008, dark, bevel=.002)
    s = _plate(name + '_screen', [(w / 2, h / 2), (-w / 2, h / 2), (-w / 2, -h / 2), (w / 2, -h / 2)], 0, 0,
        surface(name + '_light', pictures, nits, .32), uv=(w, h))
    s.parent = case
    case.location = (0, 0, up)
    case.rotation_euler = (math.radians(86), 0, 0)
    for o in (neck, case):
        o.parent = foot
    foot.location = at
    foot.rotation_euler = (0, 0, math.radians(turn))
    return foot


def plate(scene, o, folder):
    """for a camera that stands still: FOLDER/plate.exr = the scene with this screen dark, look.npy = the way from light
    to picture, plate.json = where the screen lies in the picture. Nothing may stand before the screen"""
    import json
    import record
    from bpy_extras.object_utils import world_to_camera_view as see
    os.makedirs(folder, exist_ok=True)
    bpy.context.view_layer.update()
    s = next(q for q in [o, *o.children_recursive] if 'picture' in q)
    b = s.active_material.node_tree.nodes['Principled BSDF']
    nits = b.inputs['Emission Strength'].default_value * 1000
    r = scene.render
    W, H = r.resolution_x * r.resolution_percentage // 100, r.resolution_y * r.resolution_percentage // 100
    px = lambda q, v: (lambda a: [a.x * W, (1 - a.y) * H])(see(scene, scene.camera, q.matrix_world @ Vector(v)))
    w, h = s['picture']
    eye = next((q for q in o.children_recursive if q.name.endswith('_eye')), None)
    json.dump(dict(size=[W, H], nits=nits,
            corners=[px(s, (x * w / 2, y * h / 2, s.data.vertices[0].co.z)) for x, y in ((-1, 1), (1, 1), (1, -1),
                    (-1, -1))], outline=[px(s, v.co) for v in s.data.vertices],
            eye=[px(eye, v.co) for v in eye.data.vertices] if eye else []), open(folder + '/plate.json', 'w'))
    b.inputs['Emission Strength'].default_value = 0
    i = r.image_settings
    keep = i.file_format
    i.file_format = 'OPEN_EXR'
    i.color_depth = '16'
    i.color_mode = 'RGB'
    r.filepath = folder + '/plate.exr'
    bpy.ops.render.render(write_still=True)
    b.inputs['Emission Strength'].default_value = nits / 1000
    i.file_format = keep
    record.look(scene, folder + '/look.npy')
