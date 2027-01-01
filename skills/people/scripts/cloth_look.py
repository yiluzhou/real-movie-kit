"""Finds what is wrong with computed clothes when the last line of cloth_solve.py says LOOK.

First compute with --keep 6 (keeps every sixth picture, also those before the film). Then:

    python kit.py run cloth_look caught TOM.npz              which garment goes into which part of the body, picture by
                                                             picture (lap and hollow of the knee: harmless, not seen)
    python kit.py run cloth_look pull TOM.npz 60,84,90       which threads are stretched and which springs pull (numbers
                                                             of kept pictures, counted from the first before the film)
    python kit.py run cloth_look jumps TOM.npz               which visible points jump, when, at which height; a trouser
                                                             leg that follows a fast foot is no fault
    python kit.py run cloth_look way TOM.npz                 does the chair cut through the body on its way?
    python kit.py run cloth_look see TOM.npz 0,66,90 OUT [35,215] [3.9]       draws cloth and hidden body as the solver
                                                             has them, with Blender: pictures, directions in degrees,
                                                             distance in metres; OUT_0.png, OUT_1.png ...

What was found this way: the table "What stopped it" in references/clothes.md.
"""

# kit: runs=python needs=physika card=no test=test_cloth from=physika

import importlib.util, json, os, subprocess, sys, numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]


def load(f):
    z = np.load(f)
    I = json.loads(str(z['info']))
    K = {0: z['start']}
    g = os.path.splitext(f)[0] + '_all.npz'
    if os.path.exists(g):
        q = np.load(g)
        K.update(zip(q['at'].tolist(), q['x']))
    return z, I, K


def parts(z):
    """rough names for the parts of the body, from the pose of the suit; what travels far is a chair"""
    B = z['body']
    b = B[0]
    H = b[:, 2]
    top = H.max()
    ax = b[H > top - .1][:, :2].mean(0)
    d = np.linalg.norm(b[:, :2] - ax, axis=1)
    n = np.where(H < .075 * top, 'shoe',
        np.where(H < .32 * top, 'lower leg',
            np.where((H < .55 * top) & (d < .24), 'thigh',
                np.where((H > .52 * top) & (d < .19), 'torso', 'arm')))).astype(object)
    k = json.loads(str(z['info']))['skip']
    j = max(0, k - 34)
    near = np.linalg.norm(B[k] - B[j], axis=1) > 1.0 if k > 34 and np.linalg.norm(B[k] - B[j],
        axis=1).min() < .9 else np.zeros(len(b), bool)
    n[near] = 'chair'
    return n


def caught(f):
    import cloth_solve as S
    lib = S.library()
    z, I, K = load(f)
    t, of, bt, p = z['tri'], z['fabric_of'], z['body_tri'], parts(z)
    for k in sorted(K):
        x = K[k].astype(float)
        y = np.ascontiguousarray(np.concatenate([x, z['body'][k]]).astype(float))
        b = bt + len(x)
        n = lib.crossed(y, t, b)
        own = lib.crossed(y, t, t) // 2
        if n or own:
            print('picture %4d: %d pairs into the body%s: %s' % (k - I['skip'] + I['first'], n,
                    ', %d through itself' % own if own else '',
                    ', '.join('%s in %s %d' % (I['parts'][i]['name'], q,
                            c) for q in sorted(set(p)) for i in range(len(I['parts']))
                        for c in [lib.crossed(y, t[of == i], b[(p[bt] == q).any(1)])] if c)))


def pull(f, which):
    z, I, K = load(f)
    t = z['tri']
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    of = np.tile(z['fabric_of'], 3)
    r = np.linalg.norm(z['rest'][e[:, 0]] - z['rest'][e[:, 1]], axis=1) * np.tile(z['shrink'], 3)
    h, held = z['hold'], z['held']
    s0 = z['start']
    for k in which:
        if k not in K:
            print('picture', k, 'was not kept; there are', sorted(K))
            continue
        x = K[k].astype(float)
        l = np.linalg.norm(x[e[:, 0]] - x[e[:, 1]], axis=1) / np.maximum(r, 1e-6)
        print('picture %d of the film' % (k - I['skip'] + I['first']))
        for i, p in enumerate(I['parts']):
            w = np.where(of == i)[0]
            w = w[np.argsort(-l[w])[:60]]
            print(
                '   %s: longest 60 sides %.2f to %.2f times their length, on the standing person at height %s; %d of them on springs' % (
                    p['name'], l[w].min(), l[w].max(),
                    np.round(np.percentile(s0[e[w]].mean(1)[:, 2], [5, 50, 95]), 2).tolist(),
                    (h[e[w]] != 0).any(1).sum()))
        d = np.linalg.norm(x[held] - z['target'][k], axis=1)
        j = np.argsort(-d * np.abs(h[held]))[:5]
        print('   springs that pull most: %s mm at %s N/m, height %s' % (np.round(1000 * d[j]).astype(int).tolist(),
                h[held][j].round().astype(int).tolist(), np.round(s0[held][j][:, 2], 2).tolist()))


def jumps(f):
    import cloth_solve as S
    z, I, _ = load(f)
    for p in I['parts']:
        X, first = S.read_pc2(os.path.join(os.path.dirname(os.path.abspath(f)), p['file']))
        X = X.astype(float)
        a = np.linalg.norm(X[2:] - 2 * X[1:-1] + X[:-2], axis=2)
        bad = a > .015 + 4 * np.median(a, 1)[:, None]
        n = bad.sum(1)
        if not n.any():
            print(p['name'], 'nothing jumps')
            continue
        w = np.argsort(-n)[:5]
        c = X[:, bad.any(0)].mean(0)[:, 2]
        print('%s: %d of %d points jump somewhere; pictures %s; heights %.2f to %.2f m; at most %.0f mm' % (p['name'],
                bad.any(0).sum(), X.shape[1], [(int(q + 1 + first), int(n[q])) for q in w if n[q]], c.min(), c.max(),
                1000 * a.max()))


def way(f):
    import cloth_solve as S
    lib = S.library()
    z, I, _ = load(f)
    p = parts(z)
    t = z['body_tri']
    C, D = t[(p[t] == 'chair').all(1)], t[(p[t] != 'chair').all(1)]
    n = [(j - I['skip'],
            lib.crossed(np.ascontiguousarray(z['body'][j].astype(float)), D, C))
        for j in range(max(0, I['skip'] - 34), len(z['body']))]
    print('%d triangles of a chair; cuts through the body in pictures (0 = first of the film): %s' % (len(C),
            [q for q in n if q[1]] or 'never'))


def see(f, which, out, views=(35., 215.), far=3.9):
    import bpy
    from mathutils import Vector
    z, I, K = load(f)
    [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
    sc = bpy.context.scene
    n = 0
    def flat(name, c):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        q = m.node_tree.nodes['Principled BSDF']
        q.inputs[0].default_value = (*c, 1)
        q.inputs['Roughness'].default_value = .8
        return m
    M = [flat('a', (.25, .45, .75)), flat('b', (.45, .36, .22)), flat('body', (.75, .5, .4))]
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (.7, .8, .9, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = .5
    R, C = sc.render, sc.cycles
    R.engine = 'CYCLES'
    C.device = 'CPU'
    C.samples = 12
    C.use_denoising = True
    R.resolution_x, R.resolution_y = 460, 700
    cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
    cam.data.lens = 70
    sc.collection.objects.link(cam)
    sc.camera = cam
    s = bpy.data.objects.new('s', bpy.data.lights.new('s', 'SUN'))
    s.data.energy = 3
    s.data.angle = .1
    sc.collection.objects.link(s)
    def mesh(name, x, t, m):
        q = bpy.data.meshes.new(name)
        q.from_pydata(x.tolist(), [], t.tolist())
        q.materials.append(m)
        q.shade_smooth()
        o = bpy.data.objects.new(name, q)
        sc.collection.objects.link(o)
        return o
    for j in which:
        k = min(K, key=lambda i: abs(i - j))
        x = K[k]
        O = [mesh(p['name'], x[p['from']:p['to']], z['tri'][z['fabric_of'] == i] - p['from'],
                M[min(i, 1)]) for i, p in enumerate(I['parts'])] + ([mesh('body', z['body'][k], z['body_tri'], M[2])]
            if len(z['body_tri']) else [])
        m = Vector((x.min(0) + x.max(0)) / 2)
        for v in views:
            r = np.radians(v)
            d = Vector((np.sin(r), -np.cos(r), .18)).normalized()
            cam.location = m + d * far
            cam.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
            s.rotation_euler = (d + d.cross(Vector((0, 0, 1))) * .9 + Vector((0, 0, .7))).to_track_quat('Z',
                'Y').to_euler()
            R.filepath = os.path.abspath('%s_%d.png' % (out, n))
            bpy.ops.render.render(write_still=True)
            print('DRAWN %s: picture %d of the film, from %g degrees' % (R.filepath, k - I['skip'] + I['first'], v))
            n += 1
        [bpy.data.objects.remove(o) for o in O]


if __name__ == '__main__' and A:
    num = lambda q, t=int: [t(v) for v in q.split(',')]
    if A[0] == 'see' and 'bpy' not in sys.modules and importlib.util.find_spec('bpy') is None:
        b = [moviekit.tool('blender'), '-b', '--factory-startup', '-t', '4', '-P', os.path.abspath(__file__), '--', *A]
        sys.exit(subprocess.run(b, env=moviekit.child_env()).returncode)
    if A[0] == 'pull':
        pull(A[1], num(A[2]))
    elif A[0] == 'see':
        see(A[1], num(A[2]), A[3], num(A[4], float) if len(A) > 4 else (35., 215.),
            float(A[5]) if len(A) > 5 else 3.9)
    else:
        dict(caught=caught, jumps=jumps, way=way)[A[0]](A[1])
