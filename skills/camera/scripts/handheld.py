"""Puts a camera into the hands of a real person, standing, walking or as in a filmed clip, in any Blender scene.

Everything ends as plain keyframes on top of the camera's own move.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, handheld
    print(handheld.recorded(cam, "closeup", strength=.4, frames=240)["say"])       # a shake recorded with a real camera
    w = handheld.walk(cam, [(0, -3), (.4, -1), (.2, 1.5)], looks=[(0, (0, 4, 1.4)), (3.5, (1.5, 3, 1.0))], speed=.8)
    print(w["say"], w["steps"])                                                    # somebody walks and looks at places
    handheld.like_clip(cam, "CAMERA.json", frames=240)           # the hand of a filmed clip (skill footage, tool solve)

recorded   nine shakes: "closeup" calm hand that wanders (best first choice), "wedding" calm, "zeek" somebody who stands
           very still, "store" walking, "investigation" searching around, "car" out of a car window, "spaceship" rumble;
           "run" and "bike" are too wild for calm films. strength .4 can hardly be told from a tripod, 1 = a calm
           person, just felt, 1.5 to 2 = one feels that somebody films. Call it after real_light.camera, it measures
           with the lens. They last 3 to 18 s: begin at another place (start_at=seconds) or mirror=True in the next
           shot, otherwise viewers recognise it. tremble.py of the NVlabs kit (download nanolize) computes new ones
walk       path = places (x, y) on the floor, with steps in it (x, y, floor z). looks = (second, (x, y, z)): what the
           eyes go to and when. The camera aims at that PLACE from its moving position, so it stays in the picture while
           the body goes up and down, as with a real person. Steps come from length and speed, no two alike. height =
           eye or chest height in metres, careful=1 a person who films (soft knees), 0 plain walking, seed = another
           walk. Returns steps = [(second, x, y, "L" or "R")]: where and when the feet land, for the sound
like_clip  still=True takes only the trembling of the hand, False the whole movement of the filmed camera

`say` gives the speed in picture widths a second: below 0.14 while something is to be seen in peace; a look round may be
faster for a moment. Measured with 28 mm in 4K: closeup at strength 1 wanders 28 x 33 pixels, at .4 11 x 13.
Numbers of the walk (own calculation after human gait): rise and fall twice a stride = a share of step^2 / (8 x leg),
sideways once a stride 17 mm, a knock of 1 to 2 mm at every step.
"""

# kit: runs=module card=no test=test_handheld from=camera-shakify,backyard-pov

import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, Quaternion, Euler

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# keys per picture: motion blur sees the movement in between
SUB = 4
NAMES = dict(zeek='THE_ZEEK_2D', closeup='THE_CLOSEUP', wedding='THE_WEDDING', store='WALK_TO_THE_STORE',
    investigation='INVESTIGATION', car='OUT_CAR_WINDOW', spaceship='SPACESHIP_SHAKE_2D', run='HANDYCAM_RUN',
    bike='BIKE_ON_GRAVEL_2D')


def _keys(o, path, F, V, linear=True):
    """many keys at once; F pictures (may be fractions), V (n, k)"""
    ad = o.animation_data or o.animation_data_create()
    ad.action = ad.action or bpy.data.actions.new(o.name + '_hand')
    if hasattr(ad, 'action_slot') and ad.action_slot is None:
        ad.action_slot = ad.action.slots[0] if len(ad.action.slots) else ad.action.slots.new(o.id_type, o.name)
    for i in range(V.shape[1]):
        old = ad.action.fcurves.find(path, index=i)
        if old:
            ad.action.fcurves.remove(old)
        c = ad.action.fcurves.new(path, index=i)
        c.keyframe_points.add(len(F))
        c.keyframe_points.foreach_set('co', np.stack([F, V[:, i]], 1).ravel())
        c.keyframe_points.foreach_set('interpolation', [1 if linear else 2] * len(F))
        c.update()


def _smooth(a, s, trend=False):
    """trend: a steady way stays steady at both ends"""
    if s <= 0:
        return a
    r = max(1, int(4 * s))
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    w = [(r, r)] + [(0, 0)] * (a.ndim - 1)
    p = np.pad(a, w, mode='reflect', reflect_type='odd') if trend else np.pad(a, w, mode='edge')
    return np.apply_along_axis(lambda q: np.convolve(q, k, 'valid'), 0, p)


def _measure(cam, frames, first=1):
    """how fast the picture moves: picture widths a second"""
    sc = bpy.context.scene
    now = sc.frame_current
    W = 36 / cam.data.lens if cam.data.sensor_width == 36 else cam.data.sensor_width / cam.data.lens
    q, p = [], []
    for f in range(first, first + frames):
        sc.frame_set(f)
        q.append(cam.matrix_world.to_quaternion())
        p.append(cam.matrix_world.translation.copy())
    sc.frame_set(now)
    fps = sc.render.fps / sc.render.fps_base
    a = np.array([2 * math.asin(min(1.0, Vector((x.inverted() @ y)[1:]).length)) for x, y in zip(q,
                q[1:])]) * fps / (2 * math.atan(W / 2))
    v = np.array([(y - x).length for x, y in zip(p, p[1:])]) * fps
    return a, v


def _delta(cam, F, X, base):
    """X (n, 6): metres and radians in the camera's own axes -> delta keys, so the camera's own move stays untouched. The axes turn with the camera"""
    sc = bpy.context.scene
    now = sc.frame_current
    loc, rot = [], []
    e0 = Euler((0, 0, 0))
    cam.delta_location = (0, 0, 0)
    cam.delta_rotation_euler = (0, 0, 0)
    cam.delta_rotation_quaternion = (1, 0, 0, 0)
    quat = cam.rotation_mode == 'QUATERNION'
    order = cam.rotation_mode if not quat else 'XYZ'
    for f, x in zip(F, X):
        # the same shake, written before the camera's own turn
        sc.frame_set(int(math.floor(f)), subframe=float(f - math.floor(f)))
        q = cam.rotation_quaternion.copy() if quat else cam.rotation_euler.to_quaternion()
        R = q.to_matrix()
        loc.append(R @ Vector(x[:3]))
        w = R @ Euler(x[3:], 'XYZ').to_matrix() @ R.transposed()
        if quat:
            rot.append(tuple(w.to_quaternion()))
        else:
            want = (w @ R).to_euler(order, cam.rotation_euler)
            rot.append(tuple(a - b for a, b in zip(want, cam.rotation_euler)))
    sc.frame_set(now)
    _keys(cam, 'delta_location', F, np.array(loc))
    _keys(cam, 'delta_rotation_quaternion' if quat else 'delta_rotation_euler', F, np.array(rot))


def recorded(cam, name='closeup', strength=.4, frames=None, first=1, start_at=0.0, mirror=False):
    """start_at: seconds into the recording"""
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    n = frames or sc.frame_end - first + 1
    D = np.load(moviekit.skill('camera', 'data', 'shakes.npz'))[NAMES.get(name, name)].astype(float)
    N = len(D)
    F = first + np.arange(-SUB, (n + 1) * SUB) / SUB
    t = ((F - first) / fps + start_at) * 24 % N
    i = t.astype(int)
    u = (t - i)[:, None]
    g = lambda k: D[(i + k) % N]
    # smooth between the recorded pictures, no drift away from the framing
    X = .5 * (2 * g(0) + (g(1) - g(-1)) * u + (2 * g(-1) - 5 * g(0) + 4 * g(1) - g(2)) * u ** 2
        + (3 * g(0) - g(-1) - 3 * g(1) + g(2)) * u ** 3)
    X = (X - X.mean(0)) * strength
    if mirror:
        X[:, [0, 4, 5]] *= -1
    _delta(cam, F, X, None)
    a, v = _measure(cam, n, first)
    return dict(
        say='recorded hand "%s" at %.2f: the picture moves %.3f widths a second on average, %.3f at most; the camera wanders %.1f mm; the recording repeats after %.0f s' % (
            name, strength, a.mean(), a.max(), 1000 * np.ptp(X[:, :3], 0).max(), N / 24), widths=a, speed=v)


def like_clip(cam, path, frames=None, first=1, strength=1.0, still=True):
    """path: CAMERA.json or PLACE.json of the tools solve and place (skill footage). still=True: only the hand (the slow way of the filmed camera is taken away), False: the whole movement. Turning is exact; the way in metres only if the clip has a size (PLACE.json)"""
    J = json.load(open(path))
    M = np.array(J['matrix'], float)
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    n = frames or min(len(M), sc.frame_end - first + 1)
    R0 = M[0, :3, :3]
    E = np.array([Matrix((R0.T @ m[:3, :3]).tolist()).to_euler('XYZ') for m in M])
    P = (M[:, :3, 3] - M[0, :3, 3]) @ R0 * (1 if J.get('kind') == 'placed' else 0)
    X = np.concatenate([P, np.unwrap(E, axis=0)], 1)
    if still:
        X = X - _smooth(X, J['fps'] * .8, True)
    F = first + np.arange(0, n * SUB) / SUB
    t = np.clip((F - first) / fps * J['fps'], 0, len(X) - 1.001)
    i = t.astype(int)
    u = (t - i)[:, None]
    X = (X[i] * (1 - u) + X[i + 1] * u) * strength
    _delta(cam, F, X, None)
    a, v = _measure(cam, n, first)
    return dict(say='hand of the filmed clip: %.3f picture widths a second on average, %.3f at most' % (a.mean(),
            a.max()), widths=a, speed=v)


def walk(cam, path, looks, start=1, speed=.8, height=1.55, careful=.6, seed=3, leg=.90, settle=1.0):
    """returns where the feet land (for footsteps in the sound): steps = [(second, x, y, 'L' or 'R')]"""
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    g = np.random.default_rng(seed)
    P = np.array([(*p, 0.0)[:3] if len(p) == 2 else p for p in path], float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1))]
    long = d[-1]
    step = min(.75, .30 + .38 * speed)
    n = max(2, round(long / step))
    step = long / n
    def at(s):  # smooth way through the places (Catmull-Rom over the length)
        s = np.clip(s, 0, long)
        k = np.clip(np.searchsorted(d, s, side='right') - 1, 0, len(d) - 2)
        u = ((s - d[k]) / (d[k + 1] - d[k]))[:, None]
        q = lambda j: P[np.clip(k + j, 0, len(P) - 1)]
        return .5 * (2 * q(0) + (q(1) - q(-1)) * u + (2 * q(-1) - 5 * q(0) + 4 * q(1) - q(2)) * u ** 2
            + (3 * q(0) - q(-1) - 3 * q(1) + q(2)) * u ** 3)
    dt = step / speed * np.clip(g.normal(1, .035, n), .9, 1.1)
    dt[0] *= 1.35
    dt[-1] *= 1.3
    T0 = .35
    land = T0 + np.cumsum(dt)
    end = land[-1] + settle
    F = start + np.arange(0, int(math.ceil(end * fps)) * SUB + 1) / SUB
    t = (F - start) / fps
    s = np.interp(t, np.r_[0, T0, land], np.r_[0, 0, np.arange(1, n + 1) * step])
    s = _smooth(s, .16 * fps * SUB)
    X = at(s)
    H = np.arctan2(*np.gradient(_smooth(X[:, :2], .3 * fps * SUB), axis=0).T[::-1]) if long > 0 else np.zeros(len(t))
    side = np.stack([-np.sin(H), np.cos(H)], 1)
    soft = 1 - .55 * careful
    bob = np.zeros(len(t))
    sway = np.zeros(len(t))
    knock = np.zeros(len(t))
    roll = np.zeros(len(t))
    full = .64 * step ** 2 / (8 * leg)
    for i, (a, b) in enumerate(zip(np.r_[T0, land[:-1]], land)):
        k = g.uniform(.85, 1.15)
        u = np.clip((t - a) / (b - a), 0, 1)
        inside = (u > 0) & (u < 1)
        bob += np.where(inside, full * k * soft * (np.sin(math.pi * u) ** 2), 0)
        lr = 1 if i % 2 else -1
        w = np.sin(math.pi * u) ** 2 * inside
        sway += lr * .017 * soft * g.uniform(.8, 1.2) * w
        roll += lr * math.radians(.40) * soft * g.uniform(.7, 1.3) * w
        e = t - b - .02
        knock += np.where(e > 0, -.0016 * soft * k * np.sin(2 * math.pi * 6 * e) * np.exp(-np.maximum(e, 0) / .07), 0)
    q = np.arange(len(t)) / (fps * SUB)
    drift = lambda rms, lo, hi, z: rms * math.sqrt(2 / 9) * sum(np.sin(2 * math.pi * f * q + p)
        for f, p in zip(np.geomspace(lo, hi, 9) * g.uniform(.93, 1.07, 9), g.uniform(0, 6.28, 9)))
    breath = .0021 * np.sin(2 * math.pi * np.cumsum(np.full(len(t), .27)) / (fps * SUB))
    C = np.zeros((len(t), 3))
    C[:, :2] = X[:, :2] + side * (sway + drift(.0035, .06, .9, 1))[:, None]
    C[:, 2] = _smooth(X[:, 2], .12 * fps * SUB) + height + bob - .5 * full * soft + knock + breath + drift(.002, .06,
        .8, 2)
    # where it looks: from place to place; quick start, long settling, tilt a little after the pan
    Y, Z = [], []
    for _, p in looks:
        v = np.array(p, float) - C
        Y.append(np.unwrap(np.arctan2(-v[:, 0], v[:, 1])))
        Z.append(np.arctan2(v[:, 2], np.hypot(v[:, 0], v[:, 1])))
    yaw, pit = Y[0].copy(), Z[0].copy()
    for i in range(1, len(looks)):
        k = np.searchsorted(t, looks[i][0])
        k = min(k, len(t) - 1)
        y = Y[i] + 2 * math.pi * np.round((yaw[k] - Y[i][k]) / (2 * math.pi))
        a = math.degrees(math.hypot((y[k] - yaw[k]) * math.cos(pit[k]), Z[i][k] - pit[k]))
        D = (.55 + .016 * a) * (1 + .5 * careful)
        m = lambda u: (lambda v: v ** 3 * (10 - 15 * v + 6 * v * v))(np.clip(u, 0, 1) ** .8)
        w1, w2 = m((t - looks[i][0]) / D), m((t - looks[i][0] - .05) / (D * 1.08))
        yaw = yaw + w1 * (y - yaw)
        pit = pit + w2 * (Z[i] - pit)
    lag = .10 * fps * SUB
    yaw, pit = _smooth(yaw, lag), _smooth(pit, lag)
    yaw += np.radians(drift(.22, .07, 1.0, 3))
    pit += np.radians(drift(.18, .07, 1.0, 4))
    roll += np.radians(drift(.30, .05, .6, 5)) + .010 * np.gradient(yaw) * fps * SUB
    cam.rotation_mode = 'QUATERNION'
    Q = []
    for a, b, c in zip(yaw, pit, roll):
        z = Quaternion((0, 0, 1), a) @ Quaternion((1, 0, 0), math.pi / 2 + b) @ Quaternion((0, 0, 1), c)
        Q.append(tuple(-z if Q and z.dot(Quaternion(Q[-1])) < 0 else z))
    cam.animation_data_clear()
    cam.delta_location = (0, 0, 0)
    cam.delta_rotation_euler = (0, 0, 0)
    cam.delta_rotation_quaternion = (1, 0, 0, 0)
    _keys(cam, 'location', F, C)
    _keys(cam, 'rotation_quaternion', F, np.array(Q))
    nf = int(F[-1]) - start
    a, v = _measure(cam, nf, start)
    L = at(np.arange(1, n + 1) * step)
    return dict(
        say='%d steps of %.2f m in %.1f s (%d pictures); rises and falls %.1f cm; %.2f m a second at most; the picture moves %.3f widths a second on average, %.3f at the fastest moment (second %.1f)' % (
            n, step, end, nf, 100 * np.ptp(bob), v.max(), a.mean(), a.max(), a.argmax() / fps),
        steps=[(round(float(x), 3), round(float(p[0]), 3), round(float(p[1]), 3), 'R' if i % 2 else 'L') for i, (x,
                p) in enumerate(zip(land, L))], frames=nf, widths=a, speed=v)
