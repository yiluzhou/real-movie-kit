"""Shows a movement of the dog before it goes into a film, as a quick clip without fur on a floor with 10 cm squares.

In a Blender script (processor only, .6 to 1 s a picture of 480 x 270):

    import moviekit, bpy, dog, see_move
    bpy.ops.wm.read_factory_settings(use_empty=True)         # an EMPTY scene: Blender's start cube gives white pictures
    bpy.context.scene.render.fps = 24
    d = dog.make("Rex", hairs=.05); r = dog.chain(d, ...); see_move.film(d, "OUT_FOLDER", side=90, far=2.2)

    side     from where one looks, degrees: 90 = from its left when it runs to -Y, 0 = from the front, 180 = from behind
    every    1 = each picture, 2 = each second one;  frames=range(1, 145)[k::3] shares the work among three programs

Afterwards, outside of Blender, the film and a row of pictures (from, to = numbers of pictures):

    python kit.py run see_move OUT_FOLDER OUT.mp4 24 [ROW.jpg from to]

The camera goes along with the dog, the squares stay on the ground: a paw that slides shows at once. Checked by eye
only.
"""

# kit: runs=python card=no

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def film(d, out, side=90, far=2.2, height=.45, frames=None, every=1, width=480, samples=6, threads=None, follow=.6,
    at=None):
    import bpy, numpy as np
    from mathutils import Vector
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    r.engine = 'CYCLES'
    c.device = 'CPU'
    c.samples = samples
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_use_gpu = False
    c.max_bounces = 2
    c.use_adaptive_sampling = False
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, width * 9 // 16, 100
    r.image_settings.file_format = 'JPEG'
    r.image_settings.quality = 90
    r.use_persistent_data = True
    sc.view_settings.view_transform = 'Standard'
    if threads:
        r.threads_mode = 'FIXED'
        r.threads = threads
    for o in d.collection.objects:
        if o.type == 'CURVES':
            o.hide_render = o.hide_viewport = True
    def mat(n, col, grid=False):
        m = bpy.data.materials.new(n)
        m.use_nodes = True
        t = m.node_tree
        b = t.nodes['Principled BSDF']
        b.inputs['Roughness'].default_value = .8
        b.inputs['Base Color'].default_value = (*col, 1)
        if grid:
            k = t.nodes.new('ShaderNodeTexChecker')
            k.inputs['Scale'].default_value = 10
            k.inputs[1].default_value = (*col, 1)
            k.inputs[2].default_value = (*[x * .72 for x in col], 1)
            g = t.nodes.new('ShaderNodeNewGeometry')
            t.links.new(g.outputs['Position'], k.inputs[0])
            t.links.new(k.outputs[0], b.inputs['Base Color'])
        return m
    if not bpy.data.objects.get('see_floor'):
        me = bpy.data.meshes.new('see_floor')
        me.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(mat('see_floor', (.50, .50, .48), True))
        o = bpy.data.objects.new('see_floor', me)
        sc.collection.objects.link(o)
        l = bpy.data.lights.new('see_sun', 'SUN')
        l.energy = 3
        l.angle = .06
        o = bpy.data.objects.new('see_sun', l)
        o.rotation_euler = (.7, .35, .6)
        sc.collection.objects.link(o)
        w = bpy.data.worlds.new('see')
        w.use_nodes = True
        w.node_tree.nodes['Background'].inputs[0].default_value = (.75, .82, .9, 1)
        w.node_tree.nodes['Background'].inputs[1].default_value = .8
        sc.world = w
        skin = mat('see_skin', (.62, .30, .12))
        d.skin.data.materials.clear()
        d.skin.data.materials.append(skin)
    cam = bpy.data.objects.new('see_cam', bpy.data.cameras.new('see_cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = 50
    F = list(frames if frames is not None else d.frames)[::every]
    p = (d.pose['pelvis'][:, :3, 3] + d.pose['chest'][:, :3, 3]) / 2
    M = np.array(d.rig.matrix_world)
    p = p @ M[:3, :3].T + M[:3, 3]
    f0 = int(d.frames[0])
    w = int(follow * sc.render.fps) | 1
    import dog
    way = dog._smooth(p[:, :2], max(3, w))
    os.makedirs(out, exist_ok=True)
    v = way[-1] - way[0]
    head = np.arctan2(v[1],
        v[0]) if np.linalg.norm(v) > .3 else np.arctan2(*(d.pose['chest'][0][:2, 3] - d.pose['pelvis'][0][:2,
                3])[::-1])
    a = head + np.radians(side)
    for f in F:
        q = Vector((*(way[int(f) - f0] if at is None else at), .27))
        cam.location = q + Vector((np.cos(a) * far, np.sin(a) * far, height - .27))
        cam.rotation_euler = (q - cam.location).to_track_quat('-Z', 'Y').to_euler()
        sc.frame_set(int(f))
        r.filepath = '%s/%04d.jpg' % (out, f)
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)


if __name__ == '__main__' and 'bpy' not in sys.modules and len(sys.argv) > 2:
    import subprocess, glob
    A = sys.argv[1:]
    P = sorted(glob.glob(A[0] + '/*.jpg'))
    n = [int(os.path.basename(p)[:-4]) for p in P]
    step = n[1] - n[0]
    lst = A[0] + '/list.txt'
    open(lst,
        'w').write(''.join("file '%s'\nduration %.5f\n" % (os.path.abspath(p).replace('\\', '/'),
                step / float(A[2])) for p in P))
    subprocess.run([moviekit.tool("ffmpeg"), '-y', '-v', 'error', '-f', 'concat',
            '-safe', '0', '-i', lst, '-r', A[2], '-pix_fmt', 'yuv420p', '-crf', '20', A[1]], check=True)
    os.remove(lst)
    if len(A) > 3:
        from PIL import Image, ImageDraw
        a, b = int(A[4]), int(A[5])
        Q = [p for p, k in zip(P, n) if a <= k <= b]
        Q = Q[::max(1, round(len(Q) / 24))][:24]
        im = [Image.open(p) for p in Q]
        w, h = im[0].size
        cut = (int(w * .14), int(h * .02), int(w * .86), int(h * .92))
        w2, h2 = cut[2] - cut[0], cut[3] - cut[1]
        S = Image.new('RGB', (w2 * 6, h2 * ((len(im) + 5) // 6)))
        for k, (i, p) in enumerate(zip(im, Q)):
            c = i.crop(cut)
            ImageDraw.Draw(c).text((6, 4),
                '%s   %.2f s' % (os.path.basename(p)[:-4], (int(os.path.basename(p)[:-4]) - 1) / float(A[2])),
                fill=(0, 0, 0))
            S.paste(c, (w2 * (k % 6), h2 * (k // 6)))
        S.save(A[3], quality=88)
