"""Makes a filmed clip the stage for 3D things inside Blender, with camera, shadows and light, steps 5 and 7.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, footage
    shot = footage.stage(scene, "PLACE.json")
          the camera with a key in every picture and its true lens; picture 1 of the scene = the first solved picture
    shot.floor("Table", (-.6, 1.2, .5, 2.0), z=.76, grey=(.23, .08, .03))
          a real surface (x0, y0, x1, y1): not drawn, but it catches shadows. grey = how light it really is
    shot.wall("Wall", (-2, 2.6), (2, 2.6), 0, 2.4)
          the same upright, from (x, y) to (x, y), between two heights; `place wall` prints the line
    shot.block("Chair", (.2, .8, 0), (.6, 1.2, .95))
          a real thing that stands in front: hides the 3D things behind it
    shot.light("ENV.exr", elevation=24, azimuth=263)
          soft light and reflections out of the film itself (over env) and one sun (numbers of place sun; compass from
          above: 0 = the sun stands at +y, 90 at +x). No elevation = no sun
    shot.grey("FOLDER", frame=100)
          a light meter: FOLDER/grey_env.exr and grey_sun.exr, the real surfaces alone under each light alone. Then run
          over learn
    shot.use("LIGHT.json")
          strength and colour of both lights as learned from the film, picture by picture
    shot.sunlit([[(905, 722), (1290, 700), (1130, 752)]], frame=169, z=.78, far=1.5)
          rooms, trees: the sun comes only through here. Outlines of the sunny patches on a surface, in pixels; far =
          how far away the window frame or the leaves are, metres
    ... put the 3D things in ...
    shot.render("FOLDER", frames=range(1, 241), samples=64, box=(700, 480, 1260, 900), minutes=8)
          FOLDER/c0001.exr ...: the 3D things and what their shadow does to the film. box = only this piece of the
          picture is drawn, many times faster. gpu=True: on the NVIDIA card, only after a look at who else uses it

Then `over lay` puts everything over the film. Units are metres, z up, ground z = 0, as place made them.
Pictures that are there are skipped; when the scene has changed since, render() refuses to mix: a new folder after every
change. It stops by itself after `minutes`, or when a file FOLDER/stop appears; start again and it goes on.
"""

# kit: runs=module card=optional test=test_footage

import bpy, os, sys, math, json, time
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

from camfile import Cam


class Shot:
    def __init__(s, scene, path, width=None, shutter=.5):
        s.sc, s.C = scene, Cam(path)
        C = s.C
        s.W = int(width or C.W)
        s.H = int(round(s.W * C.H / C.W / 2) * 2)
        k = s.W / C.W
        u = np.r_[np.linspace(0, C.W, 65), np.full(65, 0), np.linspace(0, C.W, 65), np.full(65, C.W)]
        v = np.r_[np.full(65, 0), np.linspace(0, C.H, 65), np.full(65, C.H), np.linspace(0, C.H, 65)]
        x, y = C.straight((u - C.W / 2) / C.f, (C.H / 2 - v) / C.f)
        # a bending lens sees a little more than a straight one: rendered larger, bent and cut by over
        s.more = max(1.0, float(np.abs(x).max() * C.f / (C.W / 2)),
            float(np.abs(y).max() * C.f / (C.H / 2))) * 1.004 if (C.k1 or C.k2) else 1.0
        r = scene.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = math.ceil(s.W * s.more / 2) * 2, math.ceil(
            s.H * s.more / 2) * 2, 100
        s.w, s.h = r.resolution_x, r.resolution_y
        r.fps = round(C.fps)
        r.fps_base = r.fps / C.fps
        r.film_transparent = True
        r.use_motion_blur = shutter > 0
        r.motion_blur_shutter = shutter
        d = bpy.data.cameras.new('Filmed')
        s.cam = o = bpy.data.objects.new('Filmed', d)
        scene.collection.objects.link(o)
        scene.camera = o
        d.sensor_fit = 'HORIZONTAL'
        d.sensor_width = 36
        d.lens = C.f * k / s.w * 36
        d.clip_start = .01
        d.clip_end = 5000
        o.rotation_mode = 'QUATERNION'
        was = None
        for i, m in zip(C.frames, C.M):
            q = Matrix(m[:3, :3].tolist()).to_quaternion()
            q = -q if was and q.dot(was) < 0 else q
            was = q
            o.location = m[:3, 3]
            o.rotation_quaternion = q
            o.keyframe_insert('location', frame=int(i) + 1)
            o.keyframe_insert('rotation_quaternion', frame=int(i) + 1)
        for c in s._curves(o):
            for p in c.keyframe_points:
                p.interpolation = 'LINEAR'
        scene.frame_start, scene.frame_end = 1, C.n
        s.catch, s.hide, s.box = [], [], None

    @staticmethod
    def _curves(o):
        a = o.animation_data.action
        try:
            return list(a.fcurves)
        except AttributeError:
            return [c for l in a.layers for t in l.strips for b in t.channelbags for c in b.fcurves]

    def _mesh(s, name, v, f, grey=.5):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(map(float, q)) for q in v], [], f)
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*(grey if hasattr(grey, '__len__') else (grey,) * 3), 1)
        b.inputs['Roughness'].default_value = .9
        me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        s.sc.collection.objects.link(o)
        return o

    def floor(s, name, box, z=0.0, grey=.5):
        """grey: how light the real surface is (0 to 1 or r,g,b): it throws light back onto the 3D things"""
        x0, y0, x1, y1 = box
        o = s._mesh(name, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], grey)
        o.is_shadow_catcher = True
        s.catch.append(o)
        return o

    def wall(s, name, a, b, z0, z1, grey=.6):
        o = s._mesh(name, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], [(0, 1, 2, 3)], grey)
        o.is_shadow_catcher = True
        s.catch.append(o)
        return o

    def block(s, name, lo, hi):
        v = [(x, y, z) for z in (lo[2], hi[2]) for x, y in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]),
                (lo[0], hi[1]))]
        o = s._mesh(name, v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
        o.is_holdout = True
        s.hide.append(o)
        return o

    def light(s, env, elevation=None, azimuth=None, size=.545):
        """env: the file of over env, or r,g,b. Azimuth as in real_light: 0 = the sun stands at +y, 90 at +x. size:
        degrees; real sun .545, behind thin cloud 2 to 5"""
        w = s.sc.world or bpy.data.worlds.new('Film')
        s.sc.world = w
        w.use_nodes = True
        N, K = w.node_tree.nodes, w.node_tree.links
        N.clear()
        s.bg = b = N.new('ShaderNodeBackground')
        o = N.new('ShaderNodeOutputWorld')
        K.new(b.outputs[0], o.inputs[0])
        s.sun = None
        # colour of the soft light, when over learn --neutral has found it
        s.tint = t = N.new('ShaderNodeMix')
        t.data_type = 'RGBA'
        t.blend_type = 'MULTIPLY'
        t.inputs[0].default_value = 1
        t.inputs[7].default_value = (1, 1, 1, 1)
        K.new(t.outputs[2], b.inputs[0])
        if isinstance(env, str):
            e = N.new('ShaderNodeTexEnvironment')
            e.image = bpy.data.images.load(os.path.abspath(env))
            K.new(e.outputs[0], t.inputs[6])
        else:
            t.inputs[6].default_value = (*env, 1)
        if elevation is not None:
            a, e = math.radians(azimuth), math.radians(elevation)
            d = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
            l = bpy.data.lights.new('Sun', 'SUN')
            l.energy = 1
            l.angle = math.radians(size)
            s.sun = bpy.data.objects.new('Sun', l)
            s.sc.collection.objects.link(s.sun)
            s.sun.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()

    def sunlit(s, patches, frame, z=0.0, plane=None, far=1.5):
        """The film shows where the sun comes in: outlines of the sunny patches on a floor or table (z) or wall (plane
        = nx, ny, nz, d as place wall prints it), in pixels of picture `frame` (1 = first).
        A card with these openings stands in the way of the sun, so 3D things get dark where the real light ends. It
        stands farther away than the real window and the sun is made smaller by the same share:
        so the edges are as soft as in the film, and the soft light of the place is hardly blocked"""
        from mathutils.geometry import tessellate_polygon
        n, d = (plane[:3], plane[3]) if plane else ((0, 0, 1), z)
        S = s.sun.rotation_euler.to_matrix() @ Vector((0, 0, 1))
        D = max(far, 5.0)
        P = [[Vector(s.C.on(np.array(float(u)), np.array(float(v)), frame - 1, n, d).tolist()) for u, v in o]
            for o in patches]
        m = sum((p for o in P for p in o), Vector()) / sum(map(len, P))
        x = S.orthogonal().normalized()
        y = S.cross(x)
        c = m + S * D
        flat = lambda p: Vector(((p - m).dot(x), (p - m).dot(y), 0))
        H = [[flat(p) for p in o] for o in P]
        r = 1.6
        F = [[Vector((-r, -r, 0)), Vector((r, -r, 0)), Vector((r, r, 0)), Vector((-r, r, 0))]] + H
        v = [p for o in F for p in o]
        t = tessellate_polygon(F)
        me = bpy.data.meshes.new('Sun_card')
        me.from_pydata([c + x * p.x + y * p.y for p in v], [], t)
        o = bpy.data.objects.new('Sun_card', me)
        s.sc.collection.objects.link(o)
        for k in ('visible_camera', 'visible_diffuse', 'visible_glossy', 'visible_transmission',
            'visible_volume_scatter'):
            setattr(o, k, False)
        o.is_shadow_catcher = True  # belongs to the real place: its own shadow is in the film already
        s.sun.data.angle *= far / D
        s.card = o
        return o

    def use(s, path):
        J = json.load(open(path))
        Y = (.2126, .7152, .0722)
        s.tint.inputs[7].default_value = (*J.get('tint', (1, 1, 1)), 1)
        for i, (e, c) in enumerate(zip(J['env'], J['sun'])):
            s.bg.inputs[1].default_value = e
            s.bg.inputs[1].keyframe_insert('default_value', frame=i + 1)
            if s.sun:
                k = max(1e-9, sum(q * y for q, y in zip(c, Y)))
                s.sun.data.energy = k
                s.sun.data.color = [q / k for q in c] if k > 1e-6 else (1, 1, 1)
                s.sun.data.keyframe_insert('energy', frame=i + 1)
                s.sun.data.keyframe_insert('color', frame=i + 1)

    def _note(s, folder, stamp=None):
        json.dump(dict(more=s.more, W=s.W, H=s.H, w=s.w, h=s.h, box=getattr(s, 'box', None), stamp=stamp),
            open(os.path.join(folder, 'stage.json'), 'w'))

    def _stamp(s, samples):
        """a number that changes when anything changes that the pictures show: things, places, surfaces, light (as they
        are in picture 1)"""
        import hashlib
        s.sc.frame_set(1)
        h = hashlib.md5()
        put = lambda *a: h.update(repr(a).encode())
        num = lambda v: round(v, 4) if isinstance(v, (int, float)) else [round(float(q), 4) for q in v] if hasattr(v,
            '__len__') and not isinstance(v, str) else None
        put(s.w, s.h, s.box, samples)
        for o in sorted(s.sc.objects, key=lambda o: o.name):
            if o.hide_render:
                continue
            put(o.name, [round(v, 4) for r in o.matrix_world for v in r])
            d = o.data
            if hasattr(d, 'vertices'):
                a = np.empty(3 * len(d.vertices), np.float32)
                d.vertices.foreach_get('co', a)
                put(len(a), len(d.polygons), round(float(np.abs(a).sum()), 2))
            if o.type == 'LIGHT':
                put(num(d.energy), num(d.color))
        for t in [m.node_tree for m in bpy.data.materials if m.users and m.use_nodes] + [s.sc.world.node_tree]:
            for n in t.nodes:
                put(n.bl_idname, [num(i.default_value) for i in n.inputs if hasattr(i, 'default_value')])
        return h.hexdigest()[:12]

    def _cycles(s, samples, gpu):
        c = s.sc.cycles
        s.sc.render.engine = 'CYCLES'
        c.samples = samples
        c.use_denoising = True
        c.denoiser = 'OPENIMAGEDENOISE'
        c.use_adaptive_sampling = True
        c.adaptive_threshold = .02
        c.sample_clamp_indirect = 10
        c.device = 'CPU'
        if gpu:
            # noise cleaning too: on a busy processor it took longer than the picture
            p = bpy.context.preferences.addons['cycles'].preferences
            p.compute_device_type = 'OPTIX'
            p.get_devices()
            [setattr(d, 'use', d.type == 'OPTIX') for d in p.devices]
            c.device = 'GPU'
            c.denoising_use_gpu = True
        s.sc.render.use_persistent_data = True
        i = s.sc.render.image_settings
        i.file_format = 'OPEN_EXR_MULTILAYER'
        i.color_depth = '16'
        i.exr_codec = 'ZIP'

    def render(s, folder, frames=None, samples=64, gpu=False, box=None, minutes=None, mixed=False):
        """minutes: stops by itself after the present picture (set it below the time limit of whatever runs it: a
        program that is cut off while it works on the card can hurt other programs there); start again and it goes
        on. An empty file FOLDER/stop does the same
        pictures that are there already are skipped; when the scene has changed since, it stops and says so: a new
        folder after every change
        box: only this piece of the picture (x0, y0, x1, y1 in the pixels of follow), wide enough for the shadow and
        the whole way of the camera: many times faster"""
        folder = os.path.abspath(folder)  # Blender would look for a relative one on the system drive
        r = s.sc.render
        r.use_border = bool(box)
        s.box = box
        if box:
            k = s.W / s.C.W
            X = lambda v: (s.w / 2 + (v - s.C.W / 2) * k) / s.w
            V = lambda v: (s.h / 2 + (v - s.C.H / 2) * k) / s.h
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = max(0, X(box[0])), min(1,
                X(box[2])), max(0, 1 - V(box[3])), min(1, 1 - V(box[1]))
            r.use_crop_to_border = False
        os.makedirs(folder, exist_ok=True)
        s._cycles(samples, gpu)
        v = s.sc.view_layers[0]
        v.cycles.use_pass_shadow_catcher = True
        st = s._stamp(samples)
        q = os.path.join(folder, 'stage.json')
        old = json.load(open(q)).get('stamp') if os.path.exists(q) else None
        if old and old != st and not mixed and any(n[:1] == 'c' and n.endswith('.exr') for n in os.listdir(folder)):
            print(
                'THE SCENE HAS CHANGED since the pictures in %s were made: take a new folder, or delete them '
                '(mixed=True: go on all the same)' % folder,
                flush=True)
            raise SystemExit(3)
        s._note(folder, st)
        t0 = time.time()
        for f in frames or range(1, s.C.n + 1):
            p = os.path.join(folder, 'c%04d.exr' % f)
            if os.path.exists(p):
                continue
            if (minutes and time.time() - t0 > minutes * 60) or os.path.exists(os.path.join(folder, 'stop')):
                print('STOPPED before picture', f, flush=True)
                break
            s.sc.frame_set(f)
            s.sc.render.filepath = p[:-4] + '_part.exr'
            bpy.ops.render.render(write_still=True)
            os.replace(s.sc.render.filepath, p)
            print('PICTURE', f, flush=True)

    def grey(s, folder, frame=1, samples=64, gpu=False):
        """only the real surfaces, really drawn in their `grey`, once under the soft light alone and once under the sun
        alone: over learn compares the film with them"""
        # hidden: the 3D things, and the sun card too (the lit patch is lit either way)
        folder = os.path.abspath(folder)
        os.makedirs(folder, exist_ok=True)
        hide = [o for o in s.sc.objects if o.type not in ('LIGHT', 'CAMERA',
                'EMPTY') and o not in s.catch and not o.hide_render]
        s._cycles(samples, gpu)
        s.sc.view_layers[0].cycles.use_pass_shadow_catcher = False
        b = s.bg.inputs[1].default_value
        for o in hide:
            o.hide_render = True
        for o in s.catch:
            o.is_shadow_catcher = False
        # a light meter needs no fine picture
        s.sc.frame_set(frame)
        s._note(folder)
        s.sc.render.resolution_percentage = 25
        for n in ('env', 'sun') if s.sun else ('env',):
            s.bg.inputs[1].default_value = 1.0 if n == 'env' else 0.0
            if s.sun:
                s.sun.hide_render = n == 'env'
                s.sun.data.energy = 1
                s.sun.data.color = (1, 1, 1)
            s.sc.render.filepath = os.path.join(folder, 'grey_%s.exr' % n)
            bpy.ops.render.render(write_still=True)
        s.bg.inputs[1].default_value = b
        s.sc.render.resolution_percentage = 100
        if s.sun:
            s.sun.hide_render = False
        for o in hide:
            o.hide_render = False
        for o in s.catch:
            o.is_shadow_catcher = True
        print('GREY', folder)


def stage(scene, path, **k):
    return Shot(scene, path, **k)
