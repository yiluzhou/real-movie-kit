"""Shows a scene as a grey model with a grown-up of 1.75 m in it, as three pictures of the shot and as a small film.

Sizes, framing and empty places show at once, before a single surface or lamp is made. Processor only, a few seconds a
picture. Glass, water and other clear things show only their rim, leaves keep their outline. The grey needs no lamps, so closed
rooms work. Nothing is saved into the scene.

    python kit.py run clay SCENE.blend -- OUT [--person auto|none|x,y[,z]] [--frames 1,60,120] [--move] [--w 960]
        [--hide "Name|Name"]
    python kit.py run clay -P build.py -- OUT --move         a scene that is built by a script and does not quit Blender
    python kit.py run clay SCENE.blend -- OUT --light --person none --frames 60 [--spp 48]

    OUT_clay.jpg   the pictures in one row, with camera height, lens and the size of the person
    OUT_move.mp4   with --move: the whole camera move, 6 pictures a second
    --light        "it looks like plastic": shape or surface? Everything in one matt grey under the film's OWN lamps and
                   exposure. Grey looks real, the finished picture does not = the surfaces. Both look wrong = shape (no
                   thickness, all edges alike, too smooth) or light

Look at every picture and write one line for each: what does a viewer notice first? If it is not the subject, move the
camera or the things, never repair it with light. What is boring in grey stays boring in colour. Then show the user the
page and the small film, and wait for the answer before surfaces and light are made.

The person is the MakeHuman body (CC0) out of the download nanolize; without it a plain figure of the same height stands
there. With the true patch of sun instead of even grey: sunplan (skill light).
"""

# kit: runs=blender card=no test=test_clay from=zero-crew-studio,mpfb,nanolize,astra-3d-studio

import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

BODY = 'nano-code2video/harness/kit/people/hm08/body.npz'  # MakeHuman, CC0; part of the download nanolize


def _plain_body():
    """corners and faces of a figure out of turned parts, 1.75 m high: for a computer without the download"""
    V, F = [], []
    parts = [([(0, .0), (.11, .01), (.10, .05), (.055, .09), (.075, .45), (.095, .80), (0, .84)], s * .09, 1)
        for s in (-1, 1)]
    parts += [([(0, .68), (.035, .72), (.035, 1.02), (.045, 1.36), (.04, 1.42), (0, 1.43)], s * .215, 1) for s in (-1, 1)]
    parts += [([(0, .78), (.17, .82), (.14, 1.08), (.17, 1.32), (.15, 1.44), (.055, 1.49), (.05, 1.54), (0, 1.55)], 0, .62),
        ([(0, 1.50), (.06, 1.53), (.085, 1.62), (.08, 1.70), (.045, 1.742), (0, 1.75)], 0, 1.15)]
    for profile, x, deep in parts:
        k, n = len(V), 20
        V += [(x + r * math.cos(6.2832 * i / n), deep * r * math.sin(6.2832 * i / n), z)
            for r, z in profile for i in range(n)]
        F += [(k + j * n + i, k + j * n + (i + 1) % n, k + (j + 1) * n + (i + 1) % n, k + (j + 1) * n + i)
            for j in range(len(profile) - 1) for i in range(n)]
    return V, F


def person(scene, at, height=1.75, face=None, name='Ruler_person'):
    """A dressed grown-up in grey, arms hanging down, standing at (x, y, z). Returns the object."""
    import bpy
    import numpy as np
    body = moviekit.store('nanolize', BODY, must=False)
    if os.path.isfile(body):
        V, F = _makehuman(body)
    else:
        print('CLAY the person is a plain figure; a real body comes with: python kit.py get nanolize')
        V, F = _plain_body()
    V = np.array(V, float)
    V[:, 2] -= V[:, 2].min()
    V *= height / V[:, 2].max()
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], [tuple(dict.fromkeys(q)) for q in F])
    me.validate()
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    ob.location = at
    if face is not None:
        ob.rotation_euler[2] = math.atan2(face[0] - at[0], -(face[1] - at[1]))  # the body looks along -Y
    return ob


def _makehuman(path):
    import numpy as np
    d = np.load(path)
    V, F, k = [], [], 0
    names = list(d['bones'])
    for part in ('skin', 'shirt', 'shoes', 'hair'):
        v, f = d[part + '_v'][0].astype(float).copy(), d[part + '_faces']
        for s, sign in (('.L', 1), ('.R', -1)):  # arms down: turn everything that hangs on the arm bones
            bones = [names.index(b + s) for b in ('upper_arm', 'forearm', 'hand')]
            w = np.where(np.isin(d[part + '_groups'], bones), d[part + '_weights'], 0).sum(1)
            a = names.index('upper_arm' + s)
            p, t = d['head'][a], d['tail'][a]
            now = math.atan2(t[2] - p[2], abs(t[0] - p[0]))
            r = w * (math.radians(-80) - now) * sign
            x, z = v[:, 0] - p[0], v[:, 2] - p[2]
            c, q = np.cos(r), np.sin(r)
            m = w > 0
            v[m, 0], v[m, 2] = (p[0] + x * c - z * q)[m], (p[2] + x * q + z * c)[m]
        V.append(v)
        F += (f + k).tolist()
        k += len(v)
    return np.concatenate(V), F


def _grey(mat, key):
    """Turns a material into light grey clay whose brightness comes from its shape alone; cut-out leaves stay cut out."""
    import tells
    n = tells._surface(mat)
    mat.use_nodes = True
    nt = mat.node_tree
    N, L = nt.nodes.new, nt.links.new
    out = next((x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL' and x.is_active_output),
        None) or N('ShaderNodeOutputMaterial')
    for l in list(out.inputs['Volume'].links):  # what colours the inside of glass would stain the grey
        nt.links.remove(l)
    if tells.clear(mat):  # see-through, with a rim: so a mug is there and a window does not hide the view
        rim, mix, tr, em = N('ShaderNodeLayerWeight'), N('ShaderNodeMixShader'), N('ShaderNodeBsdfTransparent'), N('ShaderNodeEmission')
        rim.inputs['Blend'].default_value = .5
        em.inputs['Color'].default_value = (.5, .5, .5, 1)
        L(rim.outputs['Facing'], mix.inputs[0])
        L(tr.outputs[0], mix.inputs[1])
        L(em.outputs[0], mix.inputs[2])
        L(mix.outputs[0], out.inputs['Surface'])
        return
    geo, dot, half, ao, mul, em = [N('ShaderNode' + t) for t in ('NewGeometry', 'VectorMath', 'MapRange',
            'AmbientOcclusion', 'Math', 'Emission')]
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = key
    L(geo.outputs['Normal'], dot.inputs[0])
    half.inputs['From Min'].default_value, half.inputs['From Max'].default_value = -1, 1
    half.inputs['To Min'].default_value, half.inputs['To Max'].default_value = .16, .74
    L(dot.outputs['Value'], half.inputs['Value'])
    ao.samples = 3
    ao.inputs['Distance'].default_value = .7
    mul.operation = 'MULTIPLY'
    L(half.outputs[0], mul.inputs[0])
    L(ao.outputs['AO'], mul.inputs[1])
    L(mul.outputs[0], em.inputs['Color'])
    last = em
    if n is not None and n.type == 'BSDF_PRINCIPLED' and n.id_data == nt and n.inputs['Alpha'].is_linked:
        mix, tr = N('ShaderNodeMixShader'), N('ShaderNodeBsdfTransparent')
        L(n.inputs['Alpha'].links[0].from_socket, mix.inputs[0])
        L(tr.outputs[0], mix.inputs[1])
        L(em.outputs[0], mix.inputs[2])
        last = mix
    L(last.outputs[0], out.inputs['Surface'])


def _matt(mat):
    """One matt grey for everything, lit by the film's own lamps; clear things stay clear, leaves keep their outline, lamps and screens keep glowing."""
    import tells
    n = tells._surface(mat)
    if tells.clear(mat) or (n is not None
        and (n.type == 'EMISSION'
            or (n.type == 'BSDF_PRINCIPLED'
                and (n.inputs['Emission Strength'].is_linked or n.inputs['Emission Strength'].default_value > 0)
                and max(n.inputs['Emission Color'].default_value[:3]) > 0))):
        return
    if n is None or n.type != 'BSDF_PRINCIPLED':
        mat.use_nodes = True
        nt = mat.node_tree
        out = next((x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL' and x.is_active_output),
            None) or nt.nodes.new('ShaderNodeOutputMaterial')
        n = nt.nodes.new('ShaderNodeBsdfPrincipled')
        nt.links.new(n.outputs[0], out.inputs['Surface'])
    for k, v in (('Base Color', (.36, .333, .30, 1)), ('Roughness', .71), ('Metallic', 0),
        ('Specular IOR Level', .35), ('Coat Weight', 0), ('Sheen Weight', 0), ('Transmission Weight', 0),
        ('Subsurface Weight', 0)):
        for l in list(n.inputs[k].links):
            n.id_data.links.remove(l)
        n.inputs[k].default_value = v


def _spot(eye):
    """A free place on the ground where the person is a good part of the picture high, not in front of the middle."""
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view as see
    best = None
    for i, (o, d) in enumerate(eye.rays):
        x, y = (i % eye.w + .5) / eye.w, (i // eye.w + .5) / eye.h
        if i % 7 or not .08 < x < .92 or y < .35:
            continue
        h = eye.cast(o, d, through=False)
        if not h or h[1].z < .9:
            continue
        p, tall = h[0], 1.75 / (eye.pixel(h[5]) * 3840 * eye.h / eye.w)
        head = eye.cast(p + Vector((0, 0, .05)), Vector((0, 0, 1)), 1.9, through=False)
        side = any(eye.cast(p + Vector((0, 0, z)), Vector((math.cos(a), math.sin(a), 0)), .35,
                through=False) for z in (.3, 1.1) for a in (0, 1.57, 3.14, 4.71))
        seen = eye.cast(eye.o, (p + Vector((0, 0, 1.6)) - eye.o).normalized(),
            (p + Vector((0, 0, 1.6)) - eye.o).length, through=False) if not eye.ortho else None
        if head or side or seen or tall > .95:
            continue
        # better with the head in the picture
        s = -abs(tall - .45) - .6 * abs(abs(x - .5) - .22) - .2 * abs(y - .8) - (see(eye.sc, eye.sc.camera,
                p + Vector((0, 0, 1.78))).y > .98)
        if best is None or s > best[0]:
            best = (s, tuple(p))
    return best and best[1]


def main(a):
    import bpy
    import numpy as np
    from mathutils import Vector
    import tells
    opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
    out, sc, own = os.path.abspath(a[0]), bpy.context.scene, '--light' in a
    fa, fb = sc.frame_start, sc.frame_end
    frames = [int(f) for f in opt('--frames').split(',')] if opt('--frames') else sorted({fa, (fa + fb) // 2, fb})
    if opt('--hide'):
        import re
        for o in sc.objects:
            if re.search(opt('--hide'), o.name):
                o.hide_render = True
    who, body = opt('--person', 'auto'), None
    eye = tells.Eye(sc, frames[len(frames) // 2])
    if who != 'none':
        at = _spot(eye) if who == 'auto' else tuple(float(v) for v in who.split(','))
        if at is None:
            print('CLAY the view is too close or too full for a person of 1.75 m, so nobody stands in it. To check sizes: step the camera back 2 m for this test only, or give a place yourself, --person x,y'
                  ' (metres; beside the thing, not behind it)')
        else:
            if len(at) == 2:
                # from the height of the camera: not onto the roof
                h = eye.cast(Vector((*at, eye.o.z)), Vector((0, 0, -1)), 100) or eye.cast(Vector((*at, 500)),
                    Vector((0, 0, -1)), 1000)
                at = (*at, h[0].z if h else 0)
            body = person(sc, at, face=eye.o)
            print('CLAY person of 1.75 m at %.2f, %.2f, %.2f' % tuple(at))
    M = sc.camera.matrix_world
    key = (M.to_quaternion() @ Vector((-.55, .62, .56))).normalized()  # light from the upper left behind the camera
    used = {s.material for o in sc.objects for s in o.material_slots if s.material} | {m for c in (bpy.data.meshes,
            bpy.data.curves) for d in c for m in d.materials if m}
    for m in used:
        try:
            _matt(m) if own else _grey(m, key)
        except Exception as e:
            print('CLAY could not turn %s grey: %s' % (m.name, e))
    bare = bpy.data.materials.new('clay')
    _matt(bare) if own else _grey(bare, key)
    for o in sc.objects:
        if o.type in ('MESH', 'CURVE', 'SURFACE',
            'FONT') and o.data and not any(s.material for s in o.material_slots):
            if o.material_slots:
                o.material_slots[0].material = bare
            else:
                o.data.materials.append(bare)
    for o in sc.objects:
        if o.type == 'LIGHT' and not own:
            o.hide_render = True
    if not own:
        w = bpy.data.worlds.new('clay')
        sc.world = w
        w.use_nodes = True
        w.node_tree.nodes['Background'].inputs[0].default_value = (.82, .85, .9, 1)
    r, c = sc.render, sc.cycles
    r.engine, c.device, r.threads_mode, r.threads = 'CYCLES', 'CPU', 'FIXED', int(os.environ.get('CLAY_CPU', 6))
    c.samples, c.use_denoising, c.use_adaptive_sampling = int(opt('--spp', 48)) if own else 20, own, False
    if not own:
        c.max_bounces, c.transparent_max_bounces = 0, 16
    sc.use_nodes, r.use_motion_blur, r.use_border, r.film_transparent, r.use_sequencer, r.use_compositing = False, False, False, False, False, False
    sc.camera.data.dof.use_dof = False
    v = sc.view_settings
    if not own:
        v.view_transform, v.look, v.exposure, v.gamma = 'Standard', 'None', 0, 1
        if hasattr(v, 'use_white_balance'):
            v.use_white_balance = False
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.quality = 'JPEG', 'RGB', 92
    W = int(opt('--w', 960))
    ratio = r.resolution_y / r.resolution_x
    r.resolution_percentage, r.resolution_x, r.resolution_y = 100, W, int(round(W * ratio / 2) * 2)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    pics = []
    for f in frames:
        sc.frame_set(f)
        r.filepath = '%s_clay_%04d.jpg' % (out, f)
        bpy.ops.render.render(write_still=True)
        dg = bpy.context.evaluated_depsgraph_get()
        M = sc.camera.evaluated_get(dg).matrix_world
        hit = sc.ray_cast(dg, M.translation, Vector((0, 0, -1)))
        text = 'picture %d: %.0f mm, camera %s' % (f, sc.camera.data.lens,
            '%.2f m above the ground' % (M.translation - hit[1]).length if hit[0] else 'in the air')
        if body:
            from bpy_extras.object_utils import world_to_camera_view as see
            p, q = see(sc, sc.camera, body.location), see(sc, sc.camera, body.location + Vector((0, 0, 1.75)))
            text += ', person %.1f m away, %.0f %% of the height' % ((body.location - M.translation).length,
                100 * abs(q.y - p.y)) if p.z > 0 else ', person not in view'
        pics += [r.filepath, text]
    subprocess.run([moviekit.python(), os.path.abspath(__file__), 'sheet', out + '_clay.jpg'] + pics, check=True)
    for p in pics[::2]:
        os.remove(p)
    print('CLAY %s_clay.jpg   Write one line under each picture: what does a viewer notice first?' % out)
    if '--move' in a and fb > fa:
        fps = r.fps / r.fps_base
        step = max(1, int(round(fps / 6)))
        c.samples, r.resolution_x, r.resolution_y = 5, W // 2 // 2 * 2, int(round(W / 2 * ratio / 2) * 2)
        r.use_persistent_data = True  # nothing but the camera and moving things is sent again
        many = list(range(fa, fb + 1, step))
        for i, f in enumerate(many):
            sc.frame_set(f)
            r.filepath = '%s_m%04d.jpg' % (out, i)
            bpy.ops.render.render(write_still=True)
        subprocess.run([moviekit.tool('ffmpeg'), '-v', 'error', '-y', '-framerate', '%.4f' % (fps / step), '-i', out + '_m%04d.jpg',
                '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-r', '24', out + '_move.mp4'], check=True)
        for i in range(len(many)):
            os.remove('%s_m%04d.jpg' % (out, i))
        print('CLAY %s_move.mp4   %d pictures, %.1f s' % (out, len(many), (fb - fa + 1) / fps))


def sheet(out, rest):
    from PIL import Image, ImageDraw, ImageFont
    ims, texts = [Image.open(p).convert('RGB') for p in rest[::2]], rest[1::2]
    w, h = ims[0].size
    k = min(1, 2520 / (len(ims) * w))
    w, h = int(w * k), int(h * k)
    page = Image.new('RGB', (len(ims) * (w + 8) - 8, h + 34), (24, 24, 24))
    font = ImageFont.truetype(moviekit.font(), 17)
    for i, (im, t) in enumerate(zip(ims, texts)):
        page.paste(im.resize((w, h), Image.LANCZOS), (i * (w + 8), 0))
        ImageDraw.Draw(page).text((i * (w + 8) + 6, h + 6), t, font=font, fill=(235, 235, 235))
    page.save(out, quality=92)


if __name__ == '__main__':
    if '--' in sys.argv:
        main(sys.argv[sys.argv.index('--') + 1:])
    elif len(sys.argv) > 2 and sys.argv[1] == 'sheet':
        sheet(sys.argv[2], sys.argv[3:])
    else:
        print(__doc__)
