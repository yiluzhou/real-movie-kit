"""The camera of a filmed clip as solve, scan and place write it, with lens, bending and its place in every picture.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, camfile        # KIT = folder of this kit
    C = camfile.Cam("PLACE.json")
    C.at(12.5)                     camera -> world (4 x 4), also between two solved pictures
    C.project(points, 12)          world -> pixels (n, 2), and the distance along the view (n)
    C.ray(u, v, 12)                pixel -> place of the camera, direction of length 1
    C.on(u, v, 12, d=.76)          where the line of sight through a pixel meets a plane (standard: height d)
    C.picture(5.2)                 second of the clip -> number of the picture

Pixels: x to the right, y DOWN, from the top left corner, at the width that follow used. Pictures: 0 = the first one.
World after place: metres, z up, ground z = 0. The camera looks along its -z with y up, as in Blender.
The file is JSON: width, height, focal_px, k1, k2 (straight -> bent: r times 1 + k1 r^2 + k2 r^4, r in focal lengths),
fps, first (number of picture 0 in the clip), n, frames, matrix (camera -> world, one for each of frames), points, clip,
crop, kind ("raw" = no up and no metres yet, "placed" = after place).

Needs numpy only, so it runs inside Blender too.
"""

# kit: runs=module card=no test=test_footage

import json
import numpy as np
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


class Cam:
    def __init__(s, path):
        s.J = J = json.load(open(path)) if isinstance(path, str) else path
        s.W, s.H, s.f, s.k1, s.k2, s.fps, s.n = J['width'], J['height'], J['focal_px'], J['k1'], J['k2'], J['fps'], J[
            'n']
        s.frames = np.array(J['frames'])
        s.M = np.array(J['matrix'], float)
        s.P = np.array([p['xyz'] for p in J['points']], float).reshape(-1, 3)
        s.level = J.get('kind') == 'placed'
        # clean turning matrices
        for m in s.M:
            m[:3, :3] = np.linalg.qr(m[:3, :3])[0] * np.sign(np.diag(np.linalg.qr(m[:3, :3])[1]))

    def at(s, k):
        """camera -> world (4 x 4) at picture k, also between two solved pictures"""
        i = int(np.clip(np.searchsorted(s.frames, k), 0, len(s.frames) - 1))
        if s.frames[i] == k or i == 0:
            return s.M[i]
        a, b = s.M[i - 1], s.M[i]
        t = min(1.0, (k - s.frames[i - 1]) / (s.frames[i] - s.frames[i - 1]))
        m = np.eye(4)
        m[:3, 3] = a[:3, 3] * (1 - t) + b[:3, 3] * t
        r = a[:3, :3] * (1 - t) + b[:3, :3] * t
        u, _, v = np.linalg.svd(r)
        m[:3, :3] = u @ v
        return m

    def bend(s, x, y):
        """straight picture (in units of the focal length) -> bent picture of the real lens"""
        r = x * x + y * y
        q = 1 + s.k1 * r + s.k2 * r * r
        return x * q, y * q

    def straight(s, x, y):
        a, b = np.array(x, float), np.array(y, float)
        x0, y0 = a.copy(), b.copy()
        for _ in range(12):
            r = a * a + b * b
            q = 1 + s.k1 * r + s.k2 * r * r
            a, b = x0 / q, y0 / q
        return a, b

    def project(s, X, k):
        """world -> pixels (n, 2) and distance along the view (n)"""
        m = s.at(k)
        q = (np.atleast_2d(np.asarray(X, float)) - m[:3, 3]) @ m[:3, :3]
        z = -q[:, 2]
        x, y = s.bend(q[:, 0] / np.where(np.abs(z) < 1e-9, 1e-9, z), q[:, 1] / np.where(np.abs(z) < 1e-9, 1e-9, z))
        return np.stack([s.W / 2 + s.f * x, s.H / 2 - s.f * y], 1), z

    def ray(s, u, v, k):
        """pixel -> (place of the camera, direction of length 1)"""
        x, y = s.straight((np.asarray(u, float) - s.W / 2) / s.f, (s.H / 2 - np.asarray(v, float)) / s.f)
        m = s.at(k)
        d = np.stack([x, y, -np.ones_like(x)], -1) @ m[:3, :3].T
        return m[:3, 3], d / np.linalg.norm(d, axis=-1, keepdims=True)

    def on(s, u, v, k, n=(0, 0, 1), d=0.0):
        """where the line of sight through a pixel meets the plane n . x = d (standard: the ground)"""
        c, r = s.ray(u, v, k)
        n = np.asarray(n, float)
        return c + r * ((d - c @ n) / (r @ n))[..., None]

    def picture(s, t):
        """second of the CLIP -> number of the picture"""
        return int(round(t * s.fps - s.J['first']))
