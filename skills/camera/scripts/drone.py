"""A camera on a real drone: give the places it passes and the seconds, the lean follows from physics.

A drone can only push along its own axis. So it leans forward to go fast, leans into every curve, lifts its nose to brake.
A camera on a computer path does not do that, and everybody feels it. Here the thrust has to carry the weight, beat the
drag of the air and make the turn; its direction is the axis of the drone.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, drone
    print(drone.fly(cam, [(0, 0, -30, 12), (4, 3, -12, 8), (7, 10, 0, 7), (11, 24, 6, 15)])["say"])      # (second, x, y, z)
    drone.fly(cam, P, looks=[(0, (0, 0, 2)), (6, (12, 4, 3))])        # photo drone with a gimbal: looks at these places
    drone.fly(cam, P, fpv=25)                                         # racing drone: camera fixed to the frame, 25 degrees up

    looks      (second, (x, y, z)), softly connected; left out: along the path, a little downwards (down=8 degrees)
    fpv        None = gimbal: the horizon stays level but for a small late error, as with real ones; a number = the
               camera leans with the drone, tilted up by so many degrees (10 slow, 25 to 35 fast)
    wind .5    metres a second of gusts that push it about; 0 = a hall
    start      first picture;  seed: other gusts

What it says: speed, sharpest curve in g, how fast the picture moves (picture widths a second: below .14 one can look at
things). Real limits: photo drones 15 m/s, .5 g in curves; racing drones 30 m/s, 4 g. Above them it warns. Film it in the
look of such a camera: small_camera --kind drone or action (skill look), lens from real_cameras ("Mavic 3 Pro").
"""

# kit: runs=module card=no test=test_drone from=night-train

# The idea to get the lean out of the thrust comes from work/path.py of "night train"
# (https://github.com/lennystepn-hue/night-train, MIT License, Copyright (c) 2026 Lenny Enderle); own code.

import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

G = 9.81
SUB = 2                                                  # keys for each picture, so that motion blur sees the movement


def spline(t, tk, V):
    """natural cubic curve through the places V at the seconds tk"""
    tk, V = np.asarray(tk, float), np.asarray(V, float)
    n = len(tk)
    if n == 2:
        u = np.clip((t - tk[0]) / (tk[1] - tk[0]), 0, 1)[:, None]
        return V[0] + (V[1] - V[0]) * u
    h = np.diff(tk)
    A = np.eye(n)
    B = np.zeros_like(V)
    for i in range(1, n - 1):
        A[i, i - 1:i + 2] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        B[i] = 6 * ((V[i + 1] - V[i]) / h[i] - (V[i] - V[i - 1]) / h[i - 1])
    M = np.linalg.solve(A, B)
    i = np.clip(np.searchsorted(tk, t, side="right") - 1, 0, n - 2)
    a, b = (tk[i + 1] - t)[:, None], (t - tk[i])[:, None]
    H = h[i][:, None]
    return (M[i] * a ** 3 + M[i + 1] * b ** 3) / (6 * H) + (V[i] / H - M[i] * H / 6) * a + (V[i + 1] / H - M[i + 1] * H / 6) * b


def soft(a, s):
    """smooths over s samples, a steady way stays steady at both ends"""
    if s <= 0:
        return a
    r = max(1, int(4 * s))
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    p = np.pad(a, [(r, r)] + [(0, 0)] * (a.ndim - 1), mode="reflect", reflect_type="odd")
    return np.apply_along_axis(lambda q: np.convolve(q, k, "valid"), 0, p)


def gusts(n, rate, seed, seconds=1.2):
    g = soft(np.random.default_rng(seed).standard_normal((n + 1, 3)), seconds * rate / 2)[:n]
    return (g - g.mean(0)) / max(g.std(), 1e-9)


def flight(points, rate, wind=.5, drag=.28, seed=3):
    """second by second: place, speed, axis of the drone (unit vectors along the thrust)"""
    P = np.array([q if len(q) == 4 else (None, *q) for q in points], float)
    t = np.arange(P[0, 0], P[-1, 0] + .5 / rate, 1 / rate)
    X = soft(spline(t, P[:, 0], P[:, 1:]), .12 * rate)
    W = gusts(len(t), rate, seed) * wind
    X = X + soft(np.cumsum(W, 0) / rate * .25, .2 * rate)                     # it is pushed away and comes back
    X -= np.linspace(0, 1, len(t))[:, None] * (X[-1] - P[-1, 1:]) + np.linspace(1, 0, len(t))[:, None] * (X[0] - P[0, 1:])
    V = np.gradient(X, 1 / rate, axis=0)
    A = soft(np.gradient(V, 1 / rate, axis=0), .07 * rate)
    T = A + np.array([0, 0, G]) + drag * (V - W)
    return t, X, V, A, T / np.linalg.norm(T, axis=1)[:, None]


def frames(f, up):
    """camera axes (right, up, back) for looking along f with the head towards up"""
    f = f / np.linalg.norm(f, axis=1)[:, None]
    r = np.cross(f, up)
    r /= np.linalg.norm(r, axis=1)[:, None]
    return np.stack([r, np.cross(r, f), -f], 2)


def fly(cam, points, looks=None, fpv=None, start=1, wind=.5, drag=.28, down=8., seed=3):
    import bpy
    from mathutils import Matrix

    S = bpy.context.scene
    fps = S.render.fps / S.render.fps_base
    rate = fps * SUB
    t, X, V, A, up = flight(points, rate, wind, drag, seed)
    flat = V * (1, 1, 0) + 1e-9
    fast = np.linalg.norm(flat, axis=1)
    ahead = flat / fast[:, None]
    slow = fast < .3                                                          # hovering: keep the last heading
    if slow.any() and not slow.all():
        k = np.where(slow, 0, np.arange(len(t)))
        ahead = ahead[np.maximum.accumulate(k)] if not slow[0] else ahead[np.where(slow, np.argmax(~slow), np.arange(len(t)))]
    ahead = soft(ahead, .35 * rate)
    if looks:
        at = spline(t, [q[0] for q in looks], [q[1] for q in looks]) if len(looks) > 1 else np.repeat(np.array([looks[0][1]], float), len(t), 0)
        aim = np.where((t < looks[0][0])[:, None], looks[0][1], np.where((t > looks[-1][0])[:, None], looks[-1][1], at)) - X
        aim = soft(aim / np.linalg.norm(aim, axis=1)[:, None], .15 * rate)
    else:
        aim = ahead / np.linalg.norm(ahead, axis=1)[:, None] - np.array([0, 0, math.tan(math.radians(down))])
    if fpv is None:
        level = np.repeat([[0., 0., 1.]], len(t), 0)
        late = np.vstack([np.repeat(up[:1], int(.1 * rate), 0), up])[:len(t)]
        M = frames(aim, level + .06 * (up - late) + .004 * gusts(len(t), rate, seed + 1, .5))
    else:
        f = ahead - (ahead * up).sum(1)[:, None] * up                         # the nose, square to the thrust
        f /= np.linalg.norm(f, axis=1)[:, None]
        a = math.radians(fpv)
        M = frames(f * math.cos(a) + up * math.sin(a) + .004 * gusts(len(t), rate, seed + 1, .12), up)
    cam.rotation_mode = "QUATERNION"
    F = start + (t - t[0]) * fps
    Q = []
    for m in M:
        q = Matrix(m.tolist()).to_quaternion()
        if Q and q.dot(Q[-1]) < 0:
            q.negate()
        Q.append(q)
    if cam.animation_data:
        cam.animation_data_clear()
    edit = bpy.context.preferences.edit
    was, edit.keyframe_new_interpolation_type = edit.keyframe_new_interpolation_type, "LINEAR"
    for f, x, q in zip(F, X, Q):                                              # plain keys: the same in every version of Blender
        cam.location, cam.rotation_quaternion = x, q
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
    edit.keyframe_new_interpolation_type = was
    speed, g = np.linalg.norm(V, axis=1), np.linalg.norm(A, axis=1) / G
    wide = 2 * math.atan(cam.data.sensor_width / 2 / cam.data.lens)
    turn = np.degrees(np.arccos(np.clip((M[1:, :, 2] * M[:-1, :, 2]).sum(1), -1, 1))) * rate / math.degrees(wide)
    lean = np.degrees(np.arccos(np.clip(up[:, 2], -1, 1)))
    lim = (16, .8) if fpv is None else (35, 4.5)
    warn = ("  TOO FAST for such a drone" if speed.max() > lim[0] else "") + ("  CURVES TOO SHARP for such a drone" if g.max() > lim[1] else "")
    return dict(first=start, last=int(round(F[-1])), speed=speed, lean=lean, up=up, say="flight of %.1f s, pictures %d to %d: at most %.1f m/s, %.2f g, leans up to %.0f degrees; the picture turns by %.2f widths a second in the middle, %.2f at most%s" % (t[-1] - t[0], start, round(F[-1]), speed.max(), g.max(), lean.max(), np.median(turn), turn.max(), warn))
