"""Flies the camera from one place to the next without losing the viewer, drawing back until both are in the picture.

Then it closes in on the next one. As slow as asked (no point of the picture moves faster than .14 picture widths a
second), as quick as that allows. For "I don't know where this is": from the head to the joint, from one cell to its
neighbour, from the table to the window.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, between              # in a Blender script
    r = between.fly(cam, [((0, 0, 1.5), 3.0), ((0.4, 0, 1.55), 0.25)], frame=1, hold=1.0)
    print(r["say"])            # 1.0 to 14.2 s: 1.6 picture widths ...; and what stands in the way

    stations        (place, how many metres wide the picture shall be there[, direction from which the camera looks at
                    it]); two or more. Without a direction it keeps looking the way it looks now
    hold=1.0        seconds of rest at every station            limit=.14     picture widths a second
    straight=True   a plain glide without drawing back, to compare

    python kit.py run between -- 1 2 4 10       table: how long does it take over so many picture widths?
    python kit.py run between -- test           5 s, must end with ALL RIGHT

Writes one key a picture (place and direction); the lens stays. Measured at .14 widths a second with a 50 mm lens: one
picture width 10 s, two 18 s, four 26 s, ten 36 s. A plain glide needs 9, 18, 36 and 89 s, so from two widths on drawing
back costs nothing. For moves that shall make one FEEL something (push in, orbit) see references/shots.md.

The path is the one of J. J. van Wijk and W. A. A. Nuij, "Smooth and efficient zooming and panning" (2003), with
rho^2 = 2: half way the view is sqrt(1 + D^2) times as wide (D = distance in picture widths), so both are inside.
"""

# kit: runs=module card=no test=self:test from=van-wijk-nuij,video-shotcraft

import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

RHO = math.sqrt(2)


def way(w0, w1, D, n=600):
    """share of the way (0 to 1) and width of the view, n moments. w0, w1, D in the same unit"""
    if D < 1e-6 * max(w0, w1):
        return np.linspace(0, 1, n), w0 * (w1 / w0) ** np.linspace(0, 1, n)
    b = [(w1 * w1 - w0 * w0 + s * RHO ** 4 * D * D) / (2 * w * RHO * RHO * D) for s, w in ((1, w0), (-1, w1))]
    r0, r1 = (-math.asinh(x) for x in b)
    r = np.linspace(r0, r1, n)
    return w0 / RHO ** 2 * (math.cosh(r0) * np.tanh(r) - math.sinh(r0)) / D, w0 * math.cosh(r0) / np.cosh(r)


def cruise(t, a=.2):
    """0 to 1: starts softly for a fifth of the time, runs evenly, stops softly"""
    t = np.clip(t, 0, 1)
    v = 1 / (1 - a)
    return np.where(t < a, v * t * t / (2 * a), np.where(t > 1 - a, 1 - v * (1 - t) ** 2 / (2 * a), v * (t - a / 2)))


def _look(at, d, up=(0, 0, 1)):
    """camera axes (right, up, back) for a camera that looks along -d"""
    z = np.asarray(d, float) / np.linalg.norm(d)
    x = np.cross(up, z)
    x = x / np.linalg.norm(x) if np.linalg.norm(x) > 1e-6 else np.array([1., 0, 0])
    return np.stack([x, np.cross(z, x), z], 1)


def _slerp(a, b, u):
    a, b = (np.asarray(q, float) / np.linalg.norm(q) for q in (a, b))
    w = math.acos(np.clip(a @ b, -1, 1))
    return a[None] * np.ones((len(u), 1)) if w < 1e-6 else (np.sin((1 - u) * w)[:, None] * a + np.sin(u * w)[:,
            None] * b) / math.sin(w)


def leg(P0, w0, d0, P1, w1, d1, k, aspect, straight=False, n=600):
    """one way between two stations: places of the camera and its axes at n moments, and how far the picture moves (widths) up to each. k = lens / sensor width"""
    P0, P1 = np.asarray(P0, float), np.asarray(P1, float)
    R = _look(P0,
        np.asarray(d0, float) + np.asarray(d1, float) if np.linalg.norm(np.asarray(d0) + np.asarray(d1)) > .2 else d0)
    v = (P1 - P0) @ R
    D = math.hypot(v[0], v[1] * aspect, v[2] * .5)
    if straight:
        s = np.linspace(0, 1, n)
        w = w0 * (w1 / w0) ** s
    else:
        s, w = way(w0, w1, D, n)
    T = P0 + s[:, None] * (P1 - P0)
    turn = (3 * s ** 2 - 2 * s ** 3)
    d = _slerp(d0, d1, turn)
    d = d / np.linalg.norm(d, axis=1, keepdims=True)
    C = T + d * (w * k)[:, None]
    A = np.stack([_look(None, q) for q in d])
    # nine points of the picture, in the depth of what one looks at
    g = np.array([(x, y) for x in (-.5, 0, .5) for y in (-.5, 0, .5)])
    move = np.zeros(n)
    for i in range(n - 1):
        p = T[i] + (g[:, :1] * A[i][:, 0] + g[:, 1:] / aspect * A[i][:, 1]) * w[i]
        q = (p - C[i + 1]) @ A[i + 1]
        move[i + 1] = np.hypot(q[:, 0] / -q[:, 2] * k - g[:, 0], q[:, 1] / -q[:, 2] * k - g[:, 1] / aspect).max()
    return dict(T=T, C=C, A=A, w=w, d=d, far=np.cumsum(move), D=D)


def plan(stations, view, k, aspect, fps, hold=1.0, limit=.14, straight=False):
    """all ways one after the other: camera place and axes for every picture"""
    S = [(np.asarray(s[0], float), float(s[1]),
            np.asarray(s[2], float) / np.linalg.norm(s[2]) if len(s) > 2 and s[2] is not None else np.asarray(view,
                float)) for s in stations]
    C, A, W, T, legs = [], [], [], [], []
    h = int(round(hold * fps))
    rest = lambda s, m: (C.extend([s[0] + s[2] * s[1] * k] * m), A.extend([_look(None, s[2])] * m),
        W.extend([s[1]] * m), T.extend([s[0]] * m))
    rest(S[0], max(h, 1))
    for a, b in zip(S, S[1:]):
        L = leg(a[0], a[1], a[2], b[0], b[1], b[2], k, aspect, straight)
        sec = L['far'][-1] / limit * 1.25
        m = max(2, int(math.ceil(sec * fps)))
        e = cruise(np.arange(1, m + 1) / m) * L['far'][-1]
        f = lambda X: np.stack([np.interp(e, L['far'], X[:, i]) for i in range(X.shape[1])], 1)
        c, d, t = f(L['C']), f(L['d']), f(L['T'])
        t0 = len(C)
        C.extend(c)
        A.extend([_look(None, q) for q in d])
        T.extend(t)
        W.extend(np.interp(e, L['far'], L['w']))
        legs.append(dict(start=t0 / fps, seconds=m / fps, widths=L['D'] / min(a[1], b[1]), widest=float(L['w'].max()),
                half=t0 + int(np.argmax(W[t0:]))))
        rest(b, h)
    return np.array(C), np.array(A), np.array(W), np.array(T), legs


def seen(p, C, A, k, aspect):
    """place of a point in the picture: 0 = middle, +-.5 = edge; None behind the camera"""
    q = (np.asarray(p, float) - C) @ A
    return None if q[2] >= 0 else (q[0] / -q[2] * k, q[1] / -q[2] * k * aspect)


def fly(cam, stations, frame=1, hold=1.0, limit=.14, straight=False, scene=None, check=True):
    import bpy
    from mathutils import Matrix, Vector
    sc = scene or bpy.context.scene
    r = sc.render
    fps = r.fps / r.fps_base
    aspect = r.resolution_x * r.pixel_aspect_x / (r.resolution_y * r.pixel_aspect_y)
    k = cam.data.lens / cam.data.sensor_width if cam.data.sensor_fit != 'VERTICAL' else cam.data.lens / (
        cam.data.sensor_height * aspect)
    bpy.context.view_layer.update()
    view = np.array(cam.matrix_world)[:3, 2]
    C, A, W, T, legs = plan(stations, view, k, aspect, fps, hold, limit, straight)
    cam.rotation_mode = 'QUATERNION'
    old = None
    par = cam.parent.matrix_world.inverted() if cam.parent else Matrix()
    for i in range(len(C)):
        M = Matrix([[*A[i][0], C[i][0]], [*A[i][1], C[i][1]], [*A[i][2], C[i][2]], [0, 0, 0, 1]])
        M = par @ M
        q = M.to_quaternion()
        q = -q if old and q.dot(old) < 0 else q
        old = q
        cam.location, cam.rotation_quaternion = M.translation, q
        cam.keyframe_insert('location', frame=frame + i)
        cam.keyframe_insert('rotation_quaternion', frame=frame + i)
    act = cam.animation_data.action
    for c in act.fcurves if hasattr(act, 'fcurves') else []:
        [setattr(p, 'interpolation', 'LINEAR') for p in c.keyframe_points if frame <= p.co.x <= frame + len(C)]
    warn = []
    if check:  # does something stand in the way, or right in front of the lens?
        dg = bpy.context.evaluated_depsgraph_get()
        was = sc.frame_current
        for i in range(0, len(C), max(1, int(fps / 4))):
            v = Vector(T[i] - C[i])
            ok, p, _, _, ob, _ = sc.ray_cast(dg, Vector(C[i]), v.normalized(),
                distance=v.length * .97 - .4 * W[i] if v.length > W[i] else v.length * .6)
            if ok:
                warn.append((round(i / fps, 2), 'in front of it stands', ob.name))
            near = min(((h[1] - Vector(C[i])).length,
                    h[4].name)
                for h in [sc.ray_cast(dg, Vector(C[i]), Vector(x), distance=.12) for x in ((1, 0, 0), (-1, 0, 0),
                        (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))] if h[0]) if any(sc.ray_cast(dg, Vector(C[i]),
                    Vector(x), distance=.12)[0] for x in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1),
                    (0, 0, -1))) else None
            if near:
                warn.append((round(i / fps, 2), 'the camera is %.0f cm beside' % (100 * near[0]), near[1]))
        sc.frame_set(was)
    say = '; '.join('%.1f to %.1f s: %.1f picture widths, view up to %.2f m wide' % (q['start'],
            q['start'] + q['seconds'], q['widths'], q['widest']) for q in legs) + '; %.1f s in all' % (len(C) / fps)
    if warn:
        say += '. LOOK: ' + ', '.join('%.1f s %s %s' % w for w in warn[:6])
    return dict(say=say, legs=legs, last=frame + len(C) - 1, seconds=len(C) / fps, warn=warn, C=C, A=A, W=W, k=k,
        aspect=aspect)


def fastest(C, A, W, T, k, aspect, fps):
    """the quickest point of the picture, widths a second, measured from the finished keys"""
    g = np.array([(x, y) for x in (-.5, 0, .5) for y in (-.5, 0, .5)])
    out = 0
    for i in range(len(C) - 1):
        p = T[i] + (g[:, :1] * A[i][:, 0] + g[:, 1:] / aspect * A[i][:, 1]) * W[i]
        q = (p - C[i + 1]) @ A[i + 1]
        out = max(out,
            np.hypot(q[:, 0] / -q[:, 2] * k - g[:, 0], q[:, 1] / -q[:, 2] * k - g[:, 1] / aspect).max() * fps)
    return out


def test():
    import bpy
    bad = []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.render.resolution_x, sc.render.resolution_y = 3840, 2160
    def ok(what, q, more=''):
        print('TEST %-4s %s  %s' % ('ok' if q else 'BAD', what, more))
        q or bad.append(what)
    cam = bpy.data.objects.new('C', bpy.data.cameras.new('C'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens = 50
    cam.location = (0, -5, 1)
    cam.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.view_layer.update()
    for name, S in (('side by side, equally large', [((0, 0, 1), .5), ((2, 0, 1), .5)]),
        ('one above the other', [((0, 0, 0), .5), ((0, 0, 1.5), .5)]),
        ('from a head to a small joint in it', [((0, 0, 1.5), 1.2), ((.10, -.02, 1.52), .04)]),
        ('three stations, another side',
            [((0, 0, 1), 1.0), ((1.5, .4, 1.3), .3, (.6, -1, .3)), ((-1, 0, .6), .8, (-.5, -1, .1))])):
        cam.animation_data_clear()
        cam.rotation_mode = 'XYZ'
        cam.location = (0, -5, 1)
        cam.rotation_euler = (math.radians(90), 0, 0)
        bpy.context.view_layer.update()
        r = between_ = fly(cam, S, hold=.5, check=False)
        P = plan(S, (0, -1, 0), r['k'], r['aspect'], 24, .5)
        v = fastest(P[0], P[1], P[2], P[3], r['k'], r['aspect'], 24)
        ends = []
        for q, (p, w, *_) in ((0, S[0]), (-1, S[-1])):
            a = seen(p, r['C'][q], r['A'][q], r['k'], r['aspect'])
            ends.append(max(abs(a[0]), abs(a[1])) < 1e-6 and abs(r['W'][q] / w - 1) < 1e-6)
        both = []
        for g, a, b in zip(r['legs'], S, S[1:]):
            h = g['half']
            both.append(all(s and abs(s[0]) < .5 and abs(s[1]) < .5
                    for s in (seen(a[0], r['C'][h], r['A'][h], r['k'], r['aspect']),
                        seen(b[0], r['C'][h], r['A'][h], r['k'], r['aspect']))))
        sc.frame_set(r['last'] // 2)
        bpy.context.view_layer.update()
        same = np.allclose(np.array(cam.matrix_world)[:3, 3], r['C'][r['last'] // 2 - 1],
            atol=1e-4) and np.allclose(np.array(cam.matrix_world)[:3, :3], r['A'][r['last'] // 2 - 1], atol=1e-4)
        ok(name + ': both places in the picture on the way', all(both))
        ok(name + ': no point too fast', .10 < v < .1425, '%.3f widths a second' % v)
        ok(name + ': begins and ends exactly there', all(ends))
        ok(name + ': the keys do what was planned', same, r['say'])
    S = [((0, 0, 1), .5), ((2, 0, 1), .5)]
    a, b = fly(cam, S, hold=0, check=False)['seconds'], fly(cam, S, hold=0, straight=True, check=False)['seconds']
    ok('over four widths drawing back is quicker than gliding', a < .85 * b, '%.0f s against %.0f' % (a, b))
    bpy.ops.mesh.primitive_cube_add(size=.6, location=(1, -1.5, 1))
    bpy.context.object.name = 'Post'
    r = fly(cam, S, hold=.5)
    ok('what stands in the way is named', any('Post' in w[2] for w in r['warn']), r['say'][-60:])
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    sys.stdout.flush()
    os._exit(0 if not bad else 1)


if __name__ == '__main__' and ('--' in sys.argv or 'bpy' not in sys.modules):
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    if 'test' in words:
        test()
    for D in [float(x) for x in words] or (.5, 1, 2, 4, 10):
        f = lambda s: plan([((0, 0, 0), 1.0), ((D, 0, 0), 1.0)], (0, -1, 0), 50 / 36, 16 / 9, 24, 0, straight=s)
        print('%5.1f picture widths apart: %5.1f s drawing back (view %.1f times as wide at half way), %5.1f s as a plain glide'
            % (D, len(f(False)[0]) / 24, f(False)[2].max(), len(f(True)[0]) / 24))
