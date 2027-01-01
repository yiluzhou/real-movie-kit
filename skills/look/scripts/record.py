"""Renders a film inside Blender as pure light instead of finished pictures, with all that `develop` needs to finish
it later in seconds.

Air and light beams, calmer walls, another exposure or look, grain: all of it afterwards, without rendering again.

    # film.py, a file of its own, started after the build script:  python kit.py run film.py -P build.py
    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, record, bpy      # KIT = folder of this kit
    scene = bpy.context.scene
    record.start(scene, "FOLDER", sun=(26, 250), around=((0, 0, 1.2), 9), moving=["Door"])
    record.film(scene, "FOLDER", frames=[f for k in (8, 4, 2, 1) for f in range(1, 241, k)], samples=64, gpu=True)

Not in build.py itself: every checker runs build.py too and would start the film.

    sun                      height and compass direction as in `real_light` (0 = the sun stands at +Y, 90 at +X);
                             None: no sun, no beams
    around                   middle and width in metres of everything that throws a shadow into the picture, window
                             and tree outside included
    moving                   names (or their beginnings) of things that move: they do not stop the sun. Clear glass
                             never does
    frames                   every 8th first, then the ones between: something to look at after an eighth of the time
    samples, gpu, minutes    minutes=8: stops by itself after the present picture; so does an empty file FOLDER/stop

What is there is skipped: stop it and start it again, it goes on. FOLDER then holds f0001.exr ... (light and distance,
half precision), look.npy (this scene's own view transform, exposure and look as a table, so `develop` shows exactly
what Blender would), camera.json (where the camera is in every picture), sun.npz (the scene as the sun sees it),
light.json (how strong sun and soft light are, measured in the scene; 1 = 1000 lux).

About 4 MB a picture at 1080p, 15 MB in 4K. Cycles, with OpenImageDenoise. Next step: `develop FOLDER OUT.mp4`.
"""

# The idea of air and calming as separate steps after the render: "Backyard POV" by RezAIT00 (no licence: idea only,
# own code).

# kit: runs=module card=optional test=test_develop from=backyard-pov

import bpy, os, sys, json, math, tempfile, time
import numpy as np
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

LO, HI, NUM = -14.0, 10.0, 65  # stops around 1 that the table covers


def _exr_layers(scene, on=True):
    v = scene.view_layers[0]
    v.use_pass_z = on
    v.use_pass_mist = on
    w = scene.world.mist_settings
    w.start, w.falloff = 0, 'LINEAR'
    e = scene.camera.matrix_world.translation
    far = [max((o.matrix_world @ Vector(b) - e).length for b in o.bound_box) for o in scene.objects
        if o.type == 'MESH' and not o.hide_render and max(o.dimensions) < 20000]
    # covers every thing, so that edges against the sky stay smooth
    w.depth = min(scene.camera.data.clip_end, 1.15 * max(far + [10]))


def look(scene, path):
    """the way from light to picture values as a table: 65 x 65 x 65 colours sent through Blender's own colour
    management"""
    g = 2.0 ** np.linspace(LO, HI, NUM)
    r, gg, b = np.meshgrid(g, g, g, indexing='ij')
    px = np.ones((NUM * NUM, NUM, 4), np.float32)
    px[..., 0], px[..., 1], px[..., 2] = (q.reshape(NUM * NUM, NUM) for q in (r, gg, b))
    im = bpy.data.images.new('look', NUM, NUM * NUM, float_buffer=True, alpha=False)
    im.colorspace_settings.name = 'Linear Rec.709'
    im.pixels.foreach_set(px.ravel())
    im.update()
    s = scene.render.image_settings
    keep = [(k, getattr(s, k)) for k in ('file_format', 'color_mode', 'color_depth')]
    dither = scene.render.dither_intensity
    s.file_format, s.color_mode, s.color_depth = 'PNG', 'RGB', '16'
    scene.render.dither_intensity = 0
    p = os.path.join(tempfile.gettempdir(), 'look_%d.png' % os.getpid())
    im.save_render(p, scene=scene)
    q = bpy.data.images.load(p)
    q.colorspace_settings.name = 'Non-Color'
    a = np.empty(NUM ** 3 * 4, np.float32)
    q.pixels.foreach_get(a)
    np.save(path, a.reshape(NUM, NUM, NUM, 4)[..., :3].astype(np.float32))
    bpy.data.images.remove(q)
    bpy.data.images.remove(im)
    os.remove(p)
    scene.render.dither_intensity = dither
    for k, v in keep:
        setattr(s, k, v)


def camera(scene, path, frames):
    out = {}
    r = scene.render
    now = scene.frame_current
    for f in range(min(frames) - 1, max(frames) + 2):
        scene.frame_set(f)
        c = scene.camera
        d = c.data
        # f: focal length as a share of the picture width
        out[f] = dict(m=[[round(v, 7) for v in q] for q in c.matrix_world], f=d.lens / d.sensor_width, sx=d.shift_x,
            sy=d.shift_y)
    scene.frame_set(now)
    json.dump(dict(w=r.resolution_x, h=r.resolution_y, fps=r.fps / r.fps_base, mist=scene.world.mist_settings.depth,
            frames=out), open(path, 'w'))


def _clear(o):
    """clear glass, water and pure light shapes do not stop the sun"""
    ms = [s.material for s in o.material_slots if s.material and s.material.use_nodes]
    for m in ms:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED' and (n.inputs['Transmission Weight'].default_value > .5
                or (n.inputs['Alpha'].default_value < .5 and not n.inputs['Alpha'].is_linked)):
                return True
            if n.type in ('BSDF_GLASS', 'BSDF_REFRACTION'):
                return True
    return False


def to_sun(elevation, azimuth):
    a, e = math.radians(azimuth), math.radians(elevation)
    return Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))


def sun_view(scene, path, direction, middle, width, res=2048, moving=()):
    """distance of the first thing the sun meets, seen from the sun in parallel lines"""
    r = scene.render
    c = scene.cycles
    cam = bpy.data.cameras.new('SunEye')
    o = bpy.data.objects.new('SunEye', cam)
    scene.collection.objects.link(o)
    far = max(200.0, width * 6)
    cam.type = 'ORTHO'
    cam.ortho_scale = width
    cam.clip_start, cam.clip_end = .01, far * 2
    o.matrix_world = Matrix.Translation(Vector(middle) + direction * far) @ direction.to_track_quat('Z',
        'Y').to_matrix().to_4x4()
    keep = dict(cam=scene.camera, x=r.resolution_x, y=r.resolution_y, p=r.resolution_percentage, s=c.samples,
        b=c.max_bounces, d=c.use_denoising, a=c.use_adaptive_sampling, m=r.use_motion_blur,
        i=(r.image_settings.file_format, r.image_settings.color_depth), t=r.filepath, u=r.use_border,
        ov=scene.view_layers[0].material_override, fp=c.pixel_filter_type)
    hid = [q for q in scene.objects if not q.hide_render
        and (q.name in moving or any(q.name.startswith(n) for n in moving)
            or (q.type == 'MESH' and (_clear(q) or not q.visible_shadow)))]
    for q in hid:
        q.hide_render = True
    scene.camera = o
    r.resolution_x = r.resolution_y = res
    r.resolution_percentage = 100
    r.use_border = False
    c.samples = 1
    c.max_bounces = 0
    c.use_denoising = False
    c.use_adaptive_sampling = False
    r.use_motion_blur = False
    c.pixel_filter_type = 'BOX'
    r.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    r.image_settings.color_depth = '32'
    scene.view_layers[0].use_pass_z = True
    p = os.path.join(tempfile.gettempdir(), 'sun_%d.exr' % os.getpid())
    r.filepath = p
    bpy.ops.render.render(write_still=True)
    for q in hid:
        q.hide_render = False
    scene.camera = keep['cam']
    (r.resolution_x, r.resolution_y, r.resolution_percentage, c.samples, c.max_bounces, c.use_denoising,
        c.use_adaptive_sampling, r.use_motion_blur, r.filepath, r.use_border, scene.view_layers[0].material_override,
        c.pixel_filter_type) = (keep[k] for k in 'x y p s b d a m t u ov fp'.split())
    r.image_settings.file_format, r.image_settings.color_depth = keep['i']
    m = np.array(o.matrix_world)
    bpy.data.objects.remove(o)
    z = _depth(p)
    os.remove(p)
    np.savez_compressed(path, z=np.minimum(z, far * 2).astype(np.float32), m=m, width=width,
        to_sun=np.array(direction))
    return [q.name for q in hid]


def _depth(p):
    import OpenImageIO as oiio
    i = oiio.ImageInput.open(p)
    k = 0
    while i.seek_subimage(k, 0):
        s = i.spec()
        n = [q.split('.')[-1] for q in s.channelnames]
        l = s.getattribute('name') or ''
        for j, q in enumerate(s.channelnames):
            if ('Depth' in q or 'Depth' in l) and 'Denoising' not in q + l:
                a = i.read_image(k, 0, 0, s.nchannels, oiio.FLOAT)
                i.close()
                return a[..., j].copy()
        k += 1
    raise RuntimeError('no distance in ' + p)


def _read(p):
    import OpenImageIO as oiio
    i = oiio.ImageInput.open(p)
    q = i.spec()
    a = i.read_image(0, 0, 0, q.nchannels, oiio.FLOAT)
    i.close()
    return a[..., :3].copy()


def measure(scene, direction, middle, width):
    """(sunlight r, g, b on a surface that faces the sun; mean light from all sides at the camera), 1 = 1000 lux. The
    first with a small white card outside on the way to the sun, the second with a tiny picture of all around"""
    r = scene.render
    c = scene.cycles
    v = scene.view_layers[0]
    keep = dict(cam=scene.camera, x=r.resolution_x, y=r.resolution_y, p=r.resolution_percentage, s=c.samples,
        b=c.max_bounces, d=c.use_denoising, a=c.use_adaptive_sampling, m=r.use_motion_blur, u=r.use_border,
        t=r.filepath, ft=r.film_transparent)
    im = r.image_settings
    fmt = (im.file_format, im.color_depth, im.color_mode)
    p = os.path.join(tempfile.gettempdir(), 'light_%d.exr' % os.getpid())
    eye = scene.camera.matrix_world.translation.copy()
    cam = bpy.data.cameras.new('Meter')
    o = bpy.data.objects.new('Meter', cam)
    scene.collection.objects.link(o)
    scene.camera = o
    r.resolution_percentage = 100
    c.use_denoising = False
    c.use_adaptive_sampling = False
    r.use_motion_blur = False
    r.use_border = False
    r.film_transparent = False
    im.file_format = 'OPEN_EXR'
    im.color_depth = '32'
    im.color_mode = 'RGB'
    r.filepath = p
    cam.type = 'PANO'
    cam.panorama_type = 'EQUIRECTANGULAR'
    cam.clip_start = .01
    cam.clip_end = 1e6
    o.location = eye
    o.rotation_euler = (math.pi / 2, 0, 0)
    r.resolution_x, r.resolution_y = 96, 48
    c.samples = 48
    bpy.ops.render.render(write_still=True)
    a = _read(p)
    w = np.cos((np.arange(48) + .5) / 48 * math.pi - math.pi / 2)[:, None]
    l = a @ [.2126, .7152, .0722]
    top = np.percentile(l, 97) * 4 + 1e-9
    a = a * np.minimum(1, top / np.maximum(l, 1e-9))[..., None]
    soft = (a * w[..., None]).sum((0, 1)) / (w.sum() * 96)
    sun = None
    if direction is not None:
        q = Vector(middle) + direction * width
        me = bpy.data.meshes.new('Card')
        me.from_pydata([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], [], [(0, 1, 2, 3)])
        m = bpy.data.materials.new('Card')
        m.use_nodes = True
        N = m.node_tree.nodes
        N.clear()
        f = N.new('ShaderNodeBsdfDiffuse')
        f.inputs[0].default_value = (.8, .8, .8, 1)
        g = N.new('ShaderNodeOutputMaterial')
        m.node_tree.links.new(f.outputs[0], g.inputs[0])
        me.materials.append(m)
        k = bpy.data.objects.new('Card', me)
        scene.collection.objects.link(k)
        k.location = q
        k.rotation_euler = direction.to_track_quat('Z', 'Y').to_euler()
        cam.type = 'ORTHO'
        cam.ortho_scale = .2
        o.location = q + direction * .5
        o.rotation_euler = k.rotation_euler
        r.resolution_x = r.resolution_y = 8
        c.samples = 1024
        c.max_bounces = 0
        bpy.ops.render.render(write_still=True)
        E = _read(p).mean((0, 1)) * math.pi / .8
        o.location = q
        cam.type = 'PANO'
        o.rotation_euler = (math.pi / 2, 0, 0)
        k.hide_render = True
        r.resolution_x, r.resolution_y = 96, 48
        c.samples = 16
        bpy.ops.render.render(write_still=True)
        a = _read(p)
        l = a @ [.2126, .7152, .0722]
        a = a * np.minimum(1, (np.percentile(l, 97) * 4 + 1e-9) / np.maximum(l, 1e-9))[..., None]
        x = (np.arange(96) + .5) / 96 * 2 * math.pi - math.pi
        y = math.pi / 2 - (np.arange(48) + .5) / 48 * math.pi
        X, Y_ = np.meshgrid(x, y)
        D = np.stack([np.sin(X) * np.cos(Y_), np.cos(X) * np.cos(Y_), np.sin(Y_)], -1)
        cs = np.maximum(D @ np.array(direction), 0)
        sky = (a * (cs * np.cos(Y_))[..., None]).sum((0, 1)) * (2 * math.pi / 96) * (math.pi / 48)
        sun = np.maximum(E - sky, 0)
        bpy.data.objects.remove(k)
    scene.camera = keep['cam']
    (r.resolution_x, r.resolution_y, r.resolution_percentage, c.samples, c.max_bounces, c.use_denoising,
        c.use_adaptive_sampling, r.use_motion_blur, r.use_border, r.filepath, r.film_transparent) = (
        keep[k] for k in 'x y p s b d a m u t ft'.split())
    im.file_format = fmt[0]
    im.color_mode = fmt[2]
    im.color_depth = fmt[1]
    bpy.data.objects.remove(o)
    os.path.exists(p) and os.remove(p)
    return None if sun is None else [round(float(v), 3) for v in sun], [round(float(v), 5) for v in soft]


def start(scene, folder, sun=None, around=((0, 0, 1.2), 10), frames=None, moving=(), sunlight=None, soft=None):
    """sunlight: (r, g, b) in 1000 lux on a surface that faces the sun, soft: (r, g, b) brightness of the soft light in
    the air; left out: measured here in a few seconds"""
    os.makedirs(folder, exist_ok=True)
    fr = list(frames) if frames else list(range(scene.frame_start, scene.frame_end + 1))
    _exr_layers(scene)
    look(scene, os.path.join(folder, 'look.npy'))
    camera(scene, os.path.join(folder, 'camera.json'), fr)
    d = to_sun(*sun) if sun else None
    m = measure(scene, d, *around) if sunlight is None or soft is None else (None, None)
    J = dict(sunlight=sunlight or m[0], soft=soft or m[1])
    print('RECORD light in the air: sun %s, soft %s (1 = 1000 lux)' % (J['sunlight'], J['soft']))
    if sun:
        J['to_sun'] = list(d)
        gone = sun_view(scene, os.path.join(folder, 'sun.npz'), d, around[0], around[1], moving=moving)
        print('RECORD sun sees %g m around %s; not in its way: %s' % (around[1], tuple(around[0]),
                ', '.join(gone[:8]) or 'nothing left out'))
    json.dump(J, open(os.path.join(folder, 'light.json'), 'w'))
    print('RECORD ready:', folder)


def film(scene, folder, frames, samples=64, gpu=False, seed=None, minutes=None):
    """minutes: stops by itself after the present picture, so the queue never has to cut it off while it works on the
    card; start again and it goes on. An empty file FOLDER/stop does the same"""
    r = scene.render
    c = scene.cycles
    c.samples = samples
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    r.use_persistent_data = False  # quicker when on, but copies made by geometry nodes then vanish at random in single pictures
    _exr_layers(scene)
    if gpu:
        p = bpy.context.preferences.addons['cycles'].preferences
        p.compute_device_type = 'OPTIX'
        p.get_devices()
        [setattr(d, 'use', d.type == 'OPTIX') for d in p.devices]
        c.device = 'GPU'
        c.denoising_use_gpu = True
    i = r.image_settings
    i.file_format = 'OPEN_EXR_MULTILAYER'
    i.color_depth = '16'
    i.exr_codec = 'DWAA'
    i.quality = 95
    t0 = time.time()
    for f in frames:
        p = os.path.join(folder, 'f%04d.exr' % f)
        if os.path.exists(p):
            continue
        if (minutes and time.time() - t0 > minutes * 60) or os.path.exists(os.path.join(folder, 'stop')):
            print('STOPPED before picture', f, flush=True)
            break
        scene.frame_set(f)
        c.seed = f if seed is None else seed
        r.filepath = p[:-4] + '_part.exr'
        bpy.ops.render.render(write_still=True)
        os.replace(r.filepath, p)
        print('PICTURE', f, flush=True)
