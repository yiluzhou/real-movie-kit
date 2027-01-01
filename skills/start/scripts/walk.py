"""Turns a Blender set into one HTML file in which the user walks around and chooses camera positions.

No program to install, no internet, works on a phone too. It shows the real shapes, surface photos, the direction and
strength of sun and lamps, and the exposure of the film camera. Light that bounces is only an even estimate, so it is a
set to walk in, not a picture of the film.

    python kit.py run walk SCENE.blend -- SET.html [--name "Old laboratory"] [--tex 1024] [--tris 1200000] [--frame 1]
        [--hide "Name|Name"]
    python kit.py run walk -P build.py -- SET.html ...           a scene that is built by a script

    --tex, --tris   largest surface photo and most triangles: smaller makes the file lighter (512 and 400000 for a
                    phone; it says so above 28 MB)

The user drags to look, walks with W A S D, takes lenses with 1 to 6, sees the planned shot, puts a person of 1.75 m
into the set, saves views with notes and copies them as text. Such a line goes straight back into the scene:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, walk
    walk.use_view(scene, "view 1: camera at (0.23, -0.24, 1.23) looks to (-0.60, 1.16, 0.93) lens 35 mm")

Processor only; nothing is saved into the scene. The viewer is src/walk.js of the skill browser; it is packed once with
Node (1 s) and then kept in the store.
"""

# kit: runs=blender needs=node-modules card=no test=test_walk from=three,afterlight

import base64
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import real_light as rl  # noqa: E402
import tells  # noqa: E402


def viewer():
    """the packed viewer; made once, and again after its source has changed"""
    src = moviekit.skill('browser', 'scripts', 'src', 'walk.js')
    out = moviekit.made('browser') + '/walk.bundle.js'
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(src):
        r = subprocess.run([moviekit.tool('node'), moviekit.skill('browser', 'scripts', 'build.mjs'), src, out],
            capture_output=True, text=True, encoding='utf-8', errors='replace', env=moviekit.child_env())
        if r.returncode or not os.path.exists(out):
            raise RuntimeError('the viewer could not be packed:\n' + (r.stdout + r.stderr)[-1500:])
    return open(out, encoding='utf8').read()


def use_view(scene, text, cam=None):
    """Sets the camera to a view that was copied out of the browser."""
    n = r'\(\s*(-?[\d.]+),\s*(-?[\d.]+),\s*(-?[\d.]+)\s*\)'
    at, to = re.search('camera at ' + n, text), re.search('looks to ' + n, text)
    if not at or not to:
        raise ValueError('no "camera at (x, y, z) looks to (x, y, z)" in: ' + text[:80])
    cam = cam or scene.camera
    a, b = Vector([float(v) for v in at.groups()]), Vector([float(v) for v in to.groups()])
    cam.matrix_world = Matrix.LocRotScale(a, (b - a).to_track_quat('-Z', 'Y'), None)
    lens = re.search(r'lens ([\d.]+)', text)
    if lens:
        cam.data.lens, cam.data.sensor_width = float(lens.group(1)), 36
    return cam


# ------------------------------------------------------------------ light
def _daylight(scene):
    """(direction to the sun or None, thousand lux across it, its colour, thousand lux of the sky on flat ground, its colour), measured without the set."""
    w = scene.world
    sky = next((n for n in w.node_tree.nodes if n.type == 'TEX_SKY'), None) if w and w.use_nodes else None
    t = bpy.data.scenes.new('walk_light')
    try:
        t.world, d, k, c = w, None, 0.0, np.ones(3)
        if sky and getattr(sky, 'sun_disc', False):
            a, e = sky.sun_rotation, sky.sun_elevation
            d = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
            both = rl.lux(t, (0, 0, 0), d, 128)[1]
            sky.sun_disc = False
            rest, flat = rl.lux(t, (0, 0, 0), d, 64)[1], rl.lux(t, (0, 0, 0), spp=64)[1]
            sky.sun_disc = True
            c = np.maximum(both - rest, 0)
            k = float(c @ rl.Y)
        else:
            flat = rl.lux(t, (0, 0, 0), spp=64)[1] if w else np.zeros(3)
        lamps = [o for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render]
        if lamps and not k:
            o = max(lamps, key=lambda o: o.data.energy)
            d, c = o.matrix_world.to_quaternion() @ Vector((0, 0, 1)), np.array(o.data.color) * o.data.energy
            k = float(c @ rl.Y)
    finally:
        bpy.data.scenes.remove(t)
    return d, k, (c / max(c.max(), 1e-9)).tolist(), flat


# ------------------------------------------------------------------ surfaces
def _colour(mat):
    """Mean colour of a procedural surface: a small plate gets it baked."""
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, -500))
    p = bpy.context.object
    p.data.materials.append(mat)
    im = bpy.data.images.new('walk_c', 8, 8, float_buffer=True)
    n = mat.node_tree.nodes.new('ShaderNodeTexImage')
    n.image, was = im, mat.node_tree.nodes.active
    mat.node_tree.nodes.active = n
    k, s = rl._Keep(), tells._surface(mat)
    # metal has no colour of its own in this kind of bake: it would come out black
    metal = s.inputs['Metallic'] if s is not None and s.type == 'BSDF_PRINCIPLED' else None
    source = metal.links[0].from_socket if metal is not None and metal.is_linked else None
    if source:
        mat.node_tree.links.remove(metal.links[0])
    if metal is not None:
        k.set((metal, 'default_value', 0.0))
    k.set((sc.render, 'engine', 'CYCLES'), (sc.cycles, 'device', 'CPU'), (sc.cycles, 'samples', 1),
        (sc.cycles, 'use_denoising', False))
    try:
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'})
        c = np.array(im.pixels[:]).reshape(-1, 4)[:, :3].mean(0)
    except RuntimeError:
        c = np.array((.5, .5, .5))
    finally:
        k.back()
        if source:
            mat.node_tree.links.new(source, metal)
        mat.node_tree.nodes.remove(n)
        mat.node_tree.nodes.active = was
        bpy.data.images.remove(im)
        bpy.data.objects.remove(p)
    return c


def _simple(mat, tex, memo):
    """(plain copy for the browser, does its photo need a map of its own?)"""
    if mat is None:
        return None, False
    if mat.name_full in memo:
        return memo[mat.name_full]
    q = bpy.data.materials.new('W_' + mat.name[:40])
    q.use_nodes = True
    b, nt, own = q.node_tree.nodes['Principled BSDF'], q.node_tree, False
    s = tells._surface(mat)
    if tells.clear(mat):
        b.inputs['Transmission Weight'].default_value, b.inputs['Roughness'].default_value = 1, .05
    elif s is not None:
        col = s.inputs.get('Base Color') or s.inputs.get('Color')
        ims = [n for n in tells._upstream(col) if n.type == 'TEX_IMAGE' and n.image and n.image.size[0] > 1
            and n.image.colorspace_settings.name != 'Non-Color'] if col is not None else []
        if ims:
            n = max(ims, key=lambda n: n.image.size[0])
            im = n.image.copy()
            z = tex / max(im.size)
            if z < 1:
                im.scale(max(1, int(im.size[0] * z)), max(1, int(im.size[1] * z)))
            t = nt.nodes.new('ShaderNodeTexImage')
            t.image = im
            nt.links.new(t.outputs[0], b.inputs['Base Color'])
            v = n.inputs['Vector']
            own = v.is_linked and not any(x.type == 'UVMAP' or x.type == 'TEX_COORD' and x.outputs['UV'].is_linked
                for x in tells._upstream(v))
            al = s.inputs.get('Alpha')
            if al is not None and al.is_linked:  # leaves
                nt.links.new(t.outputs[1], b.inputs['Alpha'])
        elif col is not None:
            c = _colour(mat) if col.is_linked else np.array(col.default_value[:3])
            b.inputs['Base Color'].default_value = (*[min(max(float(x), 0), 1) for x in c], 1)
        b.inputs['Roughness'].default_value = tells._num(s, 'Roughness', .6) or .6
        b.inputs['Metallic'].default_value = tells._num(s, 'Metallic')
        if s.type == 'EMISSION' or (s.type == 'BSDF_PRINCIPLED' and tells._num(s,
                'Emission Strength') > 0 and max(s.inputs['Emission Color'].default_value[:3]) > .01):
            c = s.inputs['Emission Color' if s.type == 'BSDF_PRINCIPLED' else 'Color'].default_value[:3]
            b.inputs['Emission Color'].default_value, b.inputs['Emission Strength'].default_value = (*c, 1), 1
    memo[mat.name_full] = (q, own)
    return memo[mat.name_full]


def _box_uv(me, m, scale=1.0):
    """A map for photos that are laid on by the shape: one copy a metre, along the three directions."""
    n = len(me.loops)
    vi, co = np.empty(n, np.int32), np.empty(len(me.vertices) * 3, np.float32)
    me.loops.foreach_get('vertex_index', vi)
    me.vertices.foreach_get('co', co)
    s = np.array(m.to_scale())
    P = (co.reshape(-1, 3) * s)[vi] / scale
    no, tot = np.empty(len(me.polygons) * 3, np.float32), np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('normal', no)
    me.polygons.foreach_get('loop_total', tot)
    ax = np.repeat(np.abs(no.reshape(-1, 3)).argmax(1), tot)
    uv = np.where((ax == 0)[:, None], P[:, [1, 2]], np.where((ax == 1)[:, None], P[:, [0, 2]], P[:, [0, 1]]))
    (me.uv_layers.active or me.uv_layers.new()).data.foreach_set('uv', uv.astype(np.float32).ravel())


# ------------------------------------------------------------------ the set
def collect(scene, tex, most, hide=None):
    """Copies everything that is rendered into plain objects with shared meshes. Returns (objects, triangles)."""
    dg, kinds, memo = bpy.context.evaluated_depsgraph_get(), {}, {}
    o0 = scene.camera.matrix_world.translation if scene.camera else Vector()
    for i in dg.object_instances:
        ob = i.object
        if ob.type not in ('MESH', 'CURVE', 'FONT',
            'SURFACE') or ob.original.hide_render or not i.show_self or hide and re.search(hide, ob.name):
            continue
        M = i.matrix_world.copy()
        kinds.setdefault((ob.data.name_full if ob.data else ob.name_full,
                tuple(s.material.name_full if s.material else '' for s in ob.material_slots)),
            [ob.original, []])[1].append(M)
    size = lambda ob, M: max(ob.dimensions) / max((M.translation - o0).length, .5)
    every = sorted(((size(ob, M), k, M) for k, (ob, Ms) in kinds.items() for M in Ms), key=lambda x: -x[0])[:4000]
    out, made, tris = [], {}, 0
    for _, k, M in every:
        if k not in made:
            ob = kinds[k][0]
            e = ob.evaluated_get(dg)
            try:
                me = bpy.data.meshes.new_from_object(e, preserve_all_data_layers=True, depsgraph=dg)
            except RuntimeError:
                me = None
            if me is None or not me.polygons:
                made[k] = None
                continue
            slots = [s.material and s.material.original for s in e.material_slots]
            own = False
            for j, m in enumerate(slots):
                q, o = _simple(m, tex, memo)
                own |= o
                if j < len(me.materials):
                    me.materials[j] = q
                elif q:
                    me.materials.append(q)
            if own or not me.uv_layers:
                _box_uv(me, M)
            n = sum(p.loop_total - 2 for p in me.polygons)
            if n > 60000:  # heavy things get lighter
                t = bpy.data.objects.new('W_tmp', me)
                scene.collection.objects.link(t)
                d = t.modifiers.new('d', 'DECIMATE')
                d.ratio = 60000 / n
                bpy.context.view_layer.update()
                me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
                bpy.data.objects.remove(t)
                n = 60000
            made[k] = (me, n)
        if made[k] is None or tris + made[k][1] > most:
            continue
        o = bpy.data.objects.new('W_%d' % len(out), made[k][0])
        scene.collection.objects.link(o)
        o.matrix_world = M
        out.append(o)
        tris += made[k][1]
    return out, tris


def main(a):
    t0, sc = time.time(), bpy.context.scene
    opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
    out = os.path.abspath(a[0])
    if opt('--frame'):
        sc.frame_set(int(opt('--frame')))
    bpy.context.view_layer.update()
    say = lambda *x: print('WALK %4.0f s' % (time.time() - t0), *x, flush=True)
    cam, was = sc.camera, sc.frame_current
    eye = tells.Eye(sc, was)
    dist = eye.cast(eye.o, (cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))))
    to = lambda M, d: [round(v, 3) for v in (M.translation + M.to_quaternion() @ Vector((0, 0, -d)))]
    far = dist[5] if dist else 3.0
    d, k, tint, sky = _daylight(sc)
    subject = Vector(to(cam.matrix_world, max(far - .25, .3)))
    b = rl.ball(sc, tuple(subject + Vector((0, 0, .1))), spp=160)
    shade = min(b['lux'] / 2 ** b['stops'], 1e9) / 1000  # what the shaded side gets, in thousands of lux
    say('sun %.0f thousand lux, shade at the subject %.0f lux' % (k, shade * 1000))
    move, step = [], 2
    if sc.frame_end - sc.frame_start > 5:
        for f in range(sc.frame_start, sc.frame_end + 1, step):
            sc.frame_set(f)
            M = cam.matrix_world
            move.append([[round(v, 4) for v in M.translation], to(M, far), round(cam.data.lens, 1)])
        sc.frame_set(was)
    lamps = []
    for o in sc.objects:
        if o.type == 'LIGHT' and o.data.type != 'SUN' and not o.hide_render and not getattr(o.data.cycles,
            'is_portal', False):
            c = np.array(o.data.color)
            lamps.append(dict(at=[round(v, 3) for v in o.matrix_world.translation], rgb=c.tolist(),
                    cd=float(o.data.energy) / (4 * math.pi if o.data.type != 'AREA' else 2 * math.pi)))
    lamps = sorted(lamps, key=lambda l: -l['cd'])[:6]
    import clay
    spot = clay._spot(eye)
    obs, tris = collect(sc, int(opt('--tex', 1024)), int(opt('--tris', 1200000)), opt('--hide'))
    say('%d things, %s triangles' % (len(obs), format(tris, ',')))
    if spot:
        p = clay.person(sc, spot, face=eye.o, name='RULER_person')
        g = bpy.data.materials.new('W_ruler')
        g.use_nodes = True
        g.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.55, .57, .6, 1)
        p.data.materials.append(g)
        obs.append(p)
    # the shadow picture covers the place around the subject only: the smaller, the finer its shadows
    B = [np.array([o.matrix_world @ Vector(c) for c in o.bound_box]) for o in obs]
    P = np.concatenate([b_ for b_ in B if np.ptp(b_, axis=0).max() < 15] or B)
    P = P[np.linalg.norm(P - np.array(eye.o), axis=1) < 25]
    centre, radius = (P.min(0) + P.max(0)) / 2, float(np.linalg.norm(P.max(0) - P.min(0)) / 2)
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    glb = os.path.join(tempfile.gettempdir(), 'walk_%d.glb' % os.getpid())
    bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_image_format='JPEG', export_jpeg_quality=80, export_yup=True, export_animations=False, export_lights=False, export_cameras=False,
                              export_tangents=False)
    data = base64.b64encode(open(glb, 'rb').read()).decode()
    os.remove(glb)
    ground = eye.cast(eye.o, Vector((0, 0, -1)))
    name = opt('--name', os.path.splitext(os.path.basename(out))[0])
    S = dict(name=name, glb=data, sun=list(d) if d else [0, 0, 1], sunK=round(k, 3), sunTint=[float(x) for x in tint], skyTint=[1, 1, 1], groundTint=[.8, .77, .72], shade=shade, sky=[float(x) / math.pi for x in sky],
             exposure=sc.view_settings.exposure, center=centre.tolist(), radius=radius, lamps=lamps, cam=dict(at=[round(v, 4) for v in eye.o], to=to(cam.matrix_world, far), lens=round(cam.data.lens, 1)), move=move, step=step,
             fps=sc.render.fps / sc.render.fps_base, floor=float(ground[0].z) if ground else 0.0)
    html = open(moviekit.skill('browser', 'scripts', 'src', 'walk.html'), encoding='utf8').read()
    js = viewer().replace('</script', '<\\/script')
    for a_, b_ in (('__TITLE__', name.replace('<', '')), ('__SET__', json.dumps(S)), ('__BUNDLE__', js)):
        html = html.replace(a_, b_)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf8', newline='\n').write(html)
    mb = os.path.getsize(out) / 1e6
    say('%s  %.1f MB%s' % (out, mb, '' if mb < 28 else ': too large for the phone, take --tex 512 or --tris 400000'))


if __name__ == '__main__' and '--' in sys.argv:
    main(sys.argv[sys.argv.index('--') + 1:])
