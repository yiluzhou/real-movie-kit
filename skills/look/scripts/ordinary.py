"""Turns a sunny, rich-coloured scene into an everyday day, with greens as dull as they really are and a grey sky, and
draws it before and after.

Ordinary beats pretty: outdoors the weather and the strength of colour decide whether a picture looks filmed, not its
sharpness.

    python kit.py run ordinary SCENE.blend -- OUT.jpg [--keep-sun]
            a finished scene
    python kit.py run ordinary -P build.py -- OUT.jpg [...]    a scene that is built by a script

    --greens .72                       only the green hues of every material keep this share of their colour; walls,
                                       skin, clothes stay
    --keep-sun                         only the greens change; without it every sun lamp goes out and a grey sky of
                                       --lux 12000 takes over
    --frame 94 --spp 64 --size 1280    which picture, samples, width
    --card                             on the NVIDIA card instead of the processor

It writes OUT_pretty.png, OUT_ordinary.png and both side by side in OUT.jpg, and prints how strong the greens of each
are; the scene file stays as it is. In a build script of your own:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, ordinary         # KIT = folder of this kit
    ordinary.greens(.72); ordinary.grey(scene)

Example: a garden gate in the evening sun had middle greens of .64, as in an advertisement; .47 after --greens .68, as
in real photos. Page: references/ordinary-not-pretty.md
"""

# "Realism comes from ordinary, not from pretty": Muse Realism Studio (MIT),
# https://github.com/masonmosen/muse-realism-studio, judged there on AI films, measured here on own scenes. Own code.

# kit: runs=blender card=optional test=test_ordinary from=muse-realism-studio

import sys, os, math, time
import bpy, colorsys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

from greens import measure


def _group(k):
    n = 'Dull_greens_%.2f' % k
    g = bpy.data.node_groups.get(n)
    if g:
        return g
    g = bpy.data.node_groups.new(n, 'ShaderNodeTree')
    g.interface.new_socket('Color', in_out='INPUT', socket_type='NodeSocketColor')
    g.interface.new_socket('Color', in_out='OUTPUT', socket_type='NodeSocketColor')
    N, K = g.nodes, g.links
    i, o, s, c, up, dn, m, mr = [N.new(t) for t in ('NodeGroupInput', 'NodeGroupOutput', 'ShaderNodeSeparateColor',
            'ShaderNodeCombineColor', 'ShaderNodeMapRange', 'ShaderNodeMapRange', 'ShaderNodeMath',
            'ShaderNodeMapRange')]
    s.mode = c.mode = 'HSV'
    K.new(i.outputs[0], s.inputs[0])
    for q, a, b in ((up, .13, .19), (dn, .47, .41)):
        q.interpolation_type = 'SMOOTHSTEP'
        q.inputs['From Min'].default_value, q.inputs['From Max'].default_value = min(a, b), max(a, b)
        q.inputs['To Min'].default_value, q.inputs['To Max'].default_value = (0, 1) if a < b else (1, 0)
        K.new(s.outputs[0], q.inputs['Value'])
    m.operation = 'MULTIPLY'
    K.new(up.outputs[0], m.inputs[0])
    K.new(dn.outputs[0], m.inputs[1])
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 1, k
    K.new(m.outputs[0], mr.inputs['Value'])
    x = N.new('ShaderNodeMath')
    x.operation = 'MULTIPLY'
    K.new(s.outputs[1], x.inputs[0])
    K.new(mr.outputs[0], x.inputs[1])
    K.new(s.outputs[0], c.inputs[0])
    K.new(x.outputs[0], c.inputs[1])
    K.new(s.outputs[2], c.inputs[2])
    K.new(c.outputs[0], o.inputs[0])
    return g


def greens(k=.72):
    g = _group(k)
    n = 0
    for m in bpy.data.materials:
        if not (m.use_nodes and m.users):
            continue
        for t in [m.node_tree] + [x.node_tree for x in m.node_tree.nodes if x.type == 'GROUP' and x.node_tree
            and not x.node_tree.name.startswith('Dull_')]:
            for b in [x for x in t.nodes if x.type in ('BSDF_PRINCIPLED', 'BSDF_DIFFUSE', 'BSDF_TRANSLUCENT')]:
                s = b.inputs.get('Base Color') or b.inputs.get('Color')
                if s.links:
                    f = s.links[0].from_socket
                    if f.node.type == 'GROUP' and f.node.node_tree and f.node.node_tree.name.startswith('Dull_'):
                        continue
                    q = t.nodes.new('ShaderNodeGroup')
                    q.node_tree = g
                    t.links.new(f, q.inputs[0])
                    t.links.new(q.outputs[0], s)
                    n += 1
                else:
                    r = list(s.default_value)
                    h, sa, v = colorsys.rgb_to_hsv(*r[:3])
                    if .16 < h < .44 and sa > .05:
                        s.default_value = (*colorsys.hsv_to_rgb(h, sa * k, v), r[3])
                        n += 1
    print('ORDINARY greens x %.2f in %d places' % (k, n))
    return n


def grey(scene, lux=12000):
    import real_light as rl
    for o in scene.objects:
        if o.type == 'LIGHT' and o.data.type == 'SUN':
            o.hide_render = True
    rl.overcast(scene, lux=lux)
    c = scene.camera.data
    print('ORDINARY',
        rl.camera(scene, scene.camera, lens=c.lens, f=c.dof.aperture_fstop if c.dof.use_dof else 8, ev='meter',
            kelvin=6200,
            focus=c.dof.focus_distance if c.dof.use_dof and c.dof.focus_distance > 0 else 6)['say'][:120])


def main(A):
    opt = lambda n, d: type(d)(A[A.index(n) + 1]) if n in A else d
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    sc.frame_set(opt('--frame', sc.frame_current))
    r.engine = 'CYCLES'
    w = opt('--size', 1280)
    r.resolution_y = round(r.resolution_y * w / r.resolution_x)
    r.resolution_x = w
    r.resolution_percentage = 100
    c.samples = opt('--spp', 64)
    c.use_denoising = True
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    if '--card' in A:
        q = bpy.context.preferences.addons['cycles'].preferences
        q.compute_device_type = 'OPTIX'
        q.get_devices()
        [setattr(d, 'use', d.type == 'OPTIX') for d in q.devices]
        c.device = 'GPU'
        c.denoising_use_gpu = True
    P = []
    for n in ('pretty', 'ordinary'):
        if n == 'ordinary':
            greens(opt('--greens', .72))
            if '--keep-sun' not in A:
                grey(sc, opt('--lux', 12000.0))
        t = time.time()
        r.filepath = os.path.splitext(os.path.abspath(A[0]))[0] + '_%s.png' % n
        bpy.ops.render.render(write_still=True)
        P.append(r.filepath)
        print('ORDINARY %s drawn in %.0f s' % (n, time.time() - t), flush=True)
    import numpy as np, OpenImageIO as oiio
    I = [oiio.ImageBuf(p).get_pixels(oiio.UINT8)[..., :3] for p in P]
    [print('ORDINARY', os.path.basename(p), measure(i / 255.)[3]) for p, i in zip(P, I)]
    x = np.concatenate(I, 1)
    o = oiio.ImageOutput.create(A[0])
    o.open(A[0], oiio.ImageSpec(x.shape[1], x.shape[0], 3, 'uint8'))
    o.write_image(np.ascontiguousarray(x))
    o.close()
    print('ORDINARY', A[0])


if __name__ == '__main__' and '--' in sys.argv:
    main(sys.argv[sys.argv.index('--') + 1:])
    sys.stdout.flush()
    os._exit(0)
