"""A photo stands in Blender as a relief in true size and the camera really moves in it, where the photographer stood.

A film without writing anything:

    python kit.py run photo_in_blender -- FOLDER OUT_FOLDER --go 0.02,0.10,0 [--seconds 8] [--fps 24] [--width 3840]
          FOLDER = one photo of photo3d, after `read` and `layers`. --go: metres to the right, forward, up
          --look .5,.6       this spot of the photo (shares from the top left) stays where it is while the camera
                             travels (an arc round the subject); left out: the camera looks straight ahead
          --hand             held in the hand instead of on a rail (needs the download nanolize)
          --frames 1,96,192  only these pictures

In your own script:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, photo_in_blender as pb
    p = pb.load(FOLDER)                        p.cam, p.near, p.behind (what a camera move uncovers), p.J (camera.json)
    pb.move(p, seconds=8, go=(0, .06, 0))      slow start and end; cuts the picture just so much that the photo's border
                                               never shows
    pb.film(p, "OUT_FOLDER", width=3840)       pictures 0001.png ...; no light is computed, about 2 s for one in 4K
    pb.grey(p)                                 instead of film: the relief as a grey thing, to look at it from the side,
                                               for light tests, for a first set after a photo

A photo has no back side: a move of more than about a twentieth of the distance to the nearest thing uncovers too much;
photo3d layers says how much. People and water in the photo stand still: 2 to 4 s are enough.
Uses the NVIDIA card if there is one; --cpu before the tool's name keeps it on the processor.
"""

# kit: runs=blender card=optional test=test_photo_in_blender

import sys, os, json, math, time, types
import bpy, numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def _skin(name, z, f, cut=None, step=1):
    H, W = z.shape
    ys, xs = np.arange(0, H, step), np.arange(0, W, step)
    q = z[np.ix_(ys, xs)]
    h, w = q.shape
    ok = np.isfinite(q)
    X, Y = np.meshgrid((xs + .5 - W / 2) / f, (H / 2 - ys - .5) / f)
    V = np.stack([X * q, Y * q, -q], -1).astype(np.float32).reshape(-1, 3)
    i = np.arange(h * w).reshape(h, w)
    face = np.stack([i[1:, :-1], i[1:, 1:], i[:-1, 1:], i[:-1, :-1]], -1)
    keep = ok[1:, :-1] & ok[1:, 1:] & ok[:-1, 1:] & ok[:-1, :-1]
    if cut is not None:
        cx, cy = cut
        if step > 1:
            cx = np.maximum.reduceat(cx, np.arange(0, cx.shape[1], step), axis=1)
            cx = cx[ys]
            cy = np.maximum.reduceat(cy, np.arange(0, cy.shape[0], step), axis=0)
            cy = cy[:, xs]
        cx, cy = cx[:, :w - 1], cy[:h - 1]
        keep &= ~(cx[1:] | cx[:-1] | cy[:, 1:] | cy[:, :-1])
    face = face[keep].astype(np.int32)
    used = np.zeros(h * w, bool)
    used[face.ravel()] = True
    new = np.cumsum(used) - 1
    V, face = V[used], new[face].astype(np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V))
    me.vertices.foreach_set('co', V.ravel())
    me.loops.add(face.size)
    me.loops.foreach_set('vertex_index', face.ravel())
    me.polygons.add(len(face))
    me.polygons.foreach_set('loop_start', np.arange(0, face.size, 4, dtype=np.int32))
    me.update(calc_edges=False)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _paint(name, file, f, W, H):
    """the photo thrown from the photographer's place onto the relief: sharp at every size of the mesh"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, K = m.node_tree.nodes, m.node_tree.links
    N.clear()
    o = N.new('ShaderNodeOutputMaterial')
    e = N.new('ShaderNodeEmission')
    t = N.new('ShaderNodeTexImage')
    t.image = bpy.data.images.load(os.path.abspath(file))
    t.interpolation = 'Cubic'
    t.extension = 'EXTEND'
    c = N.new('ShaderNodeTexCoord')
    s = N.new('ShaderNodeSeparateXYZ')
    K.new(c.outputs['Object'], s.inputs[0])
    q = []
    for a, k in (('X', f / W), ('Y', f / H)):
        d = N.new('ShaderNodeMath')
        d.operation = 'DIVIDE'
        K.new(s.outputs[a], d.inputs[0])
        K.new(s.outputs['Z'], d.inputs[1])
        u = N.new('ShaderNodeMath')
        u.operation = 'MULTIPLY_ADD'
        K.new(d.outputs[0], u.inputs[0])
        u.inputs[1].default_value = -k
        u.inputs[2].default_value = .5
        q.append(u)
    j = N.new('ShaderNodeCombineXYZ')
    K.new(q[0].outputs[0], j.inputs[0])
    K.new(q[1].outputs[0], j.inputs[1])
    K.new(j.outputs[0], t.inputs[0])
    K.new(t.outputs[0], e.inputs[0])
    K.new(e.outputs[0], o.inputs[0])
    return m


def load(folder, step=1):
    J = json.load(open(folder + '/camera.json'))
    L = json.load(open(folder + '/layers.json'))
    W, H = L['W'], L['H']
    f = J['lens'] / 36 * W
    M = Matrix(J['matrix'])
    p = types.SimpleNamespace(J=J, L=L, W=W, H=H, f=f, M=M, folder=folder)
    z = np.load(folder + '/near.npy')
    p.border = [(x, y, float(z[y, x])) for x in range(0, W, max(1, W // 48)) for y in (0, H - 1)] + [(x, y,
            float(z[y, x])) for y in range(0, H, max(1, H // 32)) for x in (0, W - 1)]
    p.z = z
    p.near = _skin('Photo_near', z, f, (np.load(folder + '/cut_x.npy'), np.load(folder + '/cut_y.npy')), step)
    p.near.data.materials.append(_paint('Photo_near', folder + '/near.png', f, W, H))
    p.near.matrix_world = M
    b = np.load(folder + '/behind.npy')
    p.behind = _skin('Photo_behind', b, f, None, 1)
    p.behind.data.materials.append(_paint('Photo_behind', folder + '/behind.png', f, W, H))
    p.behind.matrix_world = M
    d = bpy.data.cameras.new('Photographer')
    p.cam = bpy.data.objects.new('Photographer', d)
    sc = bpy.context.scene
    sc.collection.objects.link(p.cam)
    sc.camera = p.cam
    d.sensor_fit = 'HORIZONTAL'
    d.sensor_width = 36
    d.lens = J['lens']
    d.clip_start, d.clip_end = .01, 1e5
    p.cam.matrix_world = M
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = 0
    sc.view_settings.gamma = 1
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    print('PHOTO %s stands: %d + %d points' % (os.path.basename(folder), len(p.near.data.vertices),
            len(p.behind.data.vertices)))
    return p


def _covers(p, M, zoom):
    """does the photo still fill the picture when the camera stands at M (camera space of the photo) with a lens `zoom`
    times longer?"""
    I = np.array(M.inverted())
    out = [1e9] * 4
    for x, y, z in p.border:
        q = I[:3, :3] @ np.array([(x + .5 - p.W / 2) / p.f * z, (p.H / 2 - y - .5) / p.f * z, -z]) + I[:3, 3]
        u, v = p.W / 2 + p.f * zoom * q[0] / -q[2], p.H / 2 - p.f * zoom * q[1] / -q[2]
        for i, (at,
            room) in enumerate(((x == 0, -u), (x == p.W - 1, u - p.W), (y == 0, -v), (y == p.H - 1, v - p.H))):
            if at:
                out[i] = min(out[i], room)
    return min(out) >= 0


def move(p, seconds=8, go=(0, .05, 0), look=None, fps=24, hand=False, ease=True, seed=3):
    sc = bpy.context.scene
    n = round(seconds * fps)
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = 1, n
    g = Vector((go[0], go[2], -go[1]))
    T = None
    cam = p.cam
    cam.rotation_mode = 'QUATERNION'
    if look:
        x, y = int(look[0] * p.W), int(look[1] * p.H)
        z = float(np.median(p.z[max(0, y - 9):y + 10, max(0, x - 9):x + 10]))
        T = Vector(((x + .5 - p.W / 2) / p.f * z, (p.H / 2 - y - .5) / p.f * z, -z))
    def at(t):
        u = t * t * t * (10 - 15 * t + 6 * t * t) if ease else t
        c = g * (u - .5 if abs(go[1]) < 1e-9 and not ease else u)
        R = Matrix.Identity(4)
        if T:
            R = (T.rotation_difference(T - c)).to_matrix().to_4x4()
        return Matrix.Translation(c) @ R
    zoom = 1.0
    while not all(_covers(p, at(t), zoom * (1.006 if hand else 1.0)) for t in (0, .25, .5, .75, 1)):
        zoom += .0025
        if zoom > 1.5:
            raise SystemExit('the photo is too small for this move')
    cam.data.lens = p.J['lens'] * zoom * (1.006 if hand else 1)
    was = None
    for k in range(1, n + 1):
        m = p.M @ at((k - 1) / max(n - 1, 1))
        q = m.to_quaternion()
        q = -q if was and q.dot(was) < 0 else q
        was = q
        cam.location = m.translation
        cam.rotation_quaternion = q
        cam.keyframe_insert('location', frame=k)
        cam.keyframe_insert('rotation_quaternion', frame=k)
    if hand:
        import objects
        moviekit.store('nanolize', 'nano-code2video/harness/kit')
        import tremble
        cam.rotation_mode = 'QUATERNION'
        print(tremble.bake(cam, frames=n, seed=seed, preset='handheld', strength=.35)['say'][:160])
    a, b = at(0), at(1)
    w = [abs((p.f * zoom * (m.inverted() @ Vector((0, 0, -float(np.percentile(p.z, 5)))))).x) for m in (a, b)]
    print('MOVE %s m in %.1f s, the picture is cut to %.1f %% of the photo' % (tuple(go), seconds, 100 / zoom))
    p.zoom = zoom
    return p


def film(p, out, width=None, frames=None, samples=12, minutes=None):
    """skips pictures that are there; minutes: stops by itself after the present picture, start again and it goes on"""
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    r.engine = 'CYCLES'
    W = width or p.W
    r.resolution_x, r.resolution_y = W, round(p.H * W / p.W / 2) * 2
    r.use_persistent_data = True
    r.use_motion_blur = False
    c.samples = samples
    c.use_adaptive_sampling = False
    c.use_denoising = False
    c.max_bounces = 0
    c.filter_width = 1.1
    q = bpy.context.preferences.addons['cycles'].preferences
    if not os.environ.get('CUDA_VISIBLE_DEVICES') == '-1':
        try:
            q.compute_device_type = 'OPTIX'
            q.get_devices()
            [setattr(d, 'use', d.type == 'OPTIX') for d in q.devices]
            c.device = 'GPU'
        except TypeError:  # a computer without an NVIDIA card: the processor draws
            pass
    s = r.image_settings
    s.file_format, s.color_mode, s.color_depth, s.compression = 'PNG', 'RGB', '8', 30
    r.dither_intensity = 1
    out = os.path.abspath(out).replace('\\', '/')  # Blender would look for a relative one on the system drive
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    k = 0
    for f in frames or range(sc.frame_start, sc.frame_end + 1):
        q = '%s/%04d.png' % (out, f)
        if os.path.exists(q):
            continue
        if minutes and time.time() - t0 > 60 * minutes:
            print('STOPPED before', f)
            break
        sc.frame_set(f)
        r.filepath = q[:-4] + '.part.png'
        bpy.ops.render.render(write_still=True)
        os.replace(r.filepath, q)
        k += 1
    print('FILM %d pictures in %.0f s -> %s' % (k, time.time() - t0, out), flush=True)


def grey(p, tone=.5):
    m = bpy.data.materials.new('Grey_place')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (tone,) * 3 + (1,)
    b.inputs['Roughness'].default_value = .8
    p.near.data.materials.clear()
    p.near.data.materials.append(m)
    p.behind.hide_render = True
    return p


if __name__ == '__main__' and '--' in sys.argv:
    A = sys.argv[sys.argv.index('--') + 1:]
    opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
    num = lambda s: tuple(float(v) for v in s.split(','))
    [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
    p = load(A[0].replace('\\', '/'))
    move(p, float(opt('--seconds', 8)), num(opt('--go', '0,.05,0')), num(opt('--look')) if opt('--look') else None,
        int(opt('--fps', 24)), '--hand' in A)
    film(p, A[1].replace('\\', '/'), int(opt('--width', p.W)),
        [int(v) for v in opt('--frames').split(',')] if opt('--frames') else None,
        minutes=float(opt('--minutes', 0)) or None)
    sys.stdout.flush()
    os._exit(0)
