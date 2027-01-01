"""Any scene as a moving grey model with its true sun: where the patch of sun lies, where shadows fall, who stands in light.

Before anything is lit or rendered. 0.1 to 0.3 s a picture, no graphics memory. Nothing is saved into the scene.

    python kit.py run sunplan SCENE.blend -- OUT [--frames 1-240] [--step 2] [--w 640]
    python kit.py run sunplan -P build.py -- OUT ...         a scene that is built by a script and does not quit Blender

        OUT.mp4 (with --step 2 every second picture, right speed) and OUT.jpg = first, middle and last picture

    --sun 14,272       another sun: height and compass direction in degrees (0 = +Y, 90 = +X): "where is it at four?"
                       left out: read from the scene (sky texture of real_light.daylight, or the strongest sun lamp)
    --keep "Dog*|Ann*" things one shall find at once: first pattern orange, second blue, then green, red
    --dark .55         how dark the shadow is, 0 to 1

Walls, ceiling and roof must be there, or the sun is everywhere. Hair is left out. A trap inside Blender that this tool
takes care of: the viewport's light direction counts its axes in another order than everything else; with the wrong
order there is no patch of sun and no warning.
"""

# kit: runs=blender card=no test=test_sunplan

import fnmatch, math, os, subprocess, sys, time
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")


# colours for --keep: first pattern orange, second blue ...
SIGNAL = ((.95, .60, .25), (.35, .52, .72), (.45, .68, .38), (.80, .35, .32))


def sun_of(scene):
    """direction TOWARDS the sun of the scene, or None"""
    w = scene.world
    for n in (w.node_tree.nodes if w and w.use_nodes and w.node_tree else []):
        if n.type == 'TEX_SKY' and getattr(n, 'sun_disc', True):
            e, a = n.sun_elevation, n.sun_rotation
            return Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    L = [o for o in scene.objects if o.type == 'LIGHT' and o.data.type == 'SUN' and not o.hide_render]
    return (max(L, key=lambda o: o.data.energy).matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized() if L else None


def _colour(o):
    for s in o.material_slots:
        m = s.material
        if m and m.use_nodes:
            for n in m.node_tree.nodes:
                if n.type == 'BSDF_PRINCIPLED':
                    i = n.inputs['Base Color']
                    return tuple(m.diffuse_color[:3]) if i.is_linked else tuple(i.default_value[:3])
        if m:
            return tuple(m.diffuse_color[:3])
    return (.6, .6, .6)


def setup(scene, sun, width=640, keep=(), dark=.55):
    r, D = scene.render, scene.display
    s = D.shading
    a = r.resolution_y / r.resolution_x
    r.engine = 'BLENDER_WORKBENCH'
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, round(width * a / 2) * 2, 100
    r.use_motion_blur = False
    r.image_settings.file_format = 'JPEG'
    r.image_settings.quality = 92
    r.film_transparent = False
    v = scene.view_settings
    v.view_transform, v.look, v.exposure, v.gamma = 'Standard', 'None', 0, 1
    v.use_curve_mapping = False
    setattr(v, 'use_white_balance', False) if hasattr(v, 'use_white_balance') else None
    s.light, s.color_type, s.show_shadows, s.shadow_intensity, s.show_cavity, s.cavity_type = 'FLAT', 'OBJECT', True, dark, True, 'BOTH'
    D.shadow_focus = 0
    D.shadow_shift = 0
    # Blender's own order for this one value; every other order gives no patch, without a warning
    D.light_direction = (sun.x, sun.z, -sun.y)
    low = sun.z < math.sin(math.radians(16))
    s.background_type = 'WORLD'
    w = bpy.data.worlds.new('sunplan sky')
    w.color = (1, .80, .50) if low else (.78, .86, .95)
    scene.world = w
    tint = (1, .88, .66) if low else (1, .98, .94)
    for o in scene.objects:
        if o.type == 'CURVES' or any(m.type == 'PARTICLE_SYSTEM' for m in o.modifiers):
            o.hide_render = True
        elif o.type in ('MESH', 'CURVE', 'FONT', 'SURFACE'):
            mine = next((i for i, k in enumerate(keep) if k and fnmatch.fnmatch(o.name, k)), None)
            c = _colour(o)
            g = .45 + .5 * min(1, sum(c) / 3 / .8)
            c = (g, g, g) if mine is None else SIGNAL[mine % len(SIGNAL)]
            o.color = (*[x * t for x, t in zip(c, tint)], 1)
            # glass would shut the sun out
            if any(s_.material and _clear(s_.material) for s_ in o.material_slots):
                o.hide_render = True


def _clear(m):
    if not m.use_nodes:
        return False
    for n in m.node_tree.nodes:
        if n.type in ('BSDF_GLASS', 'BSDF_REFRACTION',
            'BSDF_TRANSPARENT') and any(l.to_node.type in ('OUTPUT_MATERIAL',
                'MIX_SHADER') for k in n.outputs for l in k.links):
            return True
        if n.type == 'BSDF_PRINCIPLED' and (n.inputs['Transmission Weight'].default_value > .5
            or n.inputs['Alpha'].default_value < .3):
            return True
    return False


def film(scene, out, frames, step=1, width=640, sun=None, keep=(), dark=.55):
    sun = sun or sun_of(scene)
    if sun is None:
        raise SystemExit('SUNPLAN the scene has no sun: --sun HEIGHT,DIRECTION')
    if sun.z <= 0:
        raise SystemExit('SUNPLAN the sun is below the horizon')
    fps = scene.render.fps / scene.render.fps_base
    setup(scene, sun, width, keep, dark)
    d = out + '_grey'
    os.makedirs(d, exist_ok=True)
    F = list(range(frames[0], frames[1] + 1, step))
    t = time.time()
    for i, f in enumerate(F):
        scene.frame_set(f)
        scene.render.filepath = '%s/%05d.jpg' % (d, i)
        bpy.ops.render.render(write_still=True)
    if len(F) > 1:
        subprocess.run([FF, '-y', '-loglevel', 'error', '-framerate', '%g' % (fps / step), '-i', d + '/%05d.jpg',
                '-r', '%g' % fps, '-c:v', 'libx264', '-crf', '20', '-pix_fmt', 'yuv420p', out + '.mp4'], check=True)
    P = [d + '/%05d.jpg' % i for i in sorted({0, len(F) // 2, len(F) - 1})]
    subprocess.run([FF, '-y', '-loglevel',
            'error'] + [q for p in P for q in ('-i', p)]
        + (['-filter_complex', 'hstack=inputs=%d' % len(P)] if len(P) > 1 else []) + ['-frames:v', '1', '-update',
            '1', out + '.jpg'], check=True)
    for p in os.listdir(d):
        os.remove(d + '/' + p)
    os.rmdir(d)
    e = math.degrees(math.asin(sun.z))
    a = math.degrees(math.atan2(sun.x, sun.y)) % 360
    print('SUNPLAN %d pictures, sun %.1f degrees high in direction %.0f, %.2f s a picture: %s' % (len(F), e, a,
            (time.time() - t) / len(F), out + ('.mp4' if len(F) > 1 else '.jpg')))
    return sun


if __name__ == '__main__' and '--' in sys.argv:
    v = sys.argv[sys.argv.index('--') + 1:]
    opt = lambda n, d=None: v[v.index(n) + 1] if n in v else d
    sc = bpy.context.scene
    if not v or v[0].startswith('--'):
        sys.exit(__doc__)
    a, b = (opt('--frames', '%d-%d' % (sc.frame_start, sc.frame_end)).split('-') + [None])[:2]
    S = None
    if opt('--sun'):
        e, z = (math.radians(float(q)) for q in opt('--sun').split(','))
        S = Vector((math.sin(z) * math.cos(e), math.cos(z) * math.cos(e), math.sin(e)))
    film(sc, v[0], (int(a), int(b or a)), int(opt('--step', 1)), int(opt('--w', 640)), S,
        tuple(opt('--keep', '').split('|')), float(opt('--dark', .55)))
    sys.stdout.flush()
