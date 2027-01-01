"""Window glass that somebody has touched, half wiped and rained on. Its dirt lights up against the sun.

And the sun still comes through into the room: one thin sheet per pane, no thickness, no refraction; a mirror with the
strength of both faces of real glass, over a clear sheet, over dirt that shines through and is denser at a flat angle.
Shadow rays see only a slightly grey sheet, so the patch of sun on the floor stays, sharp and cheap. Every pane bulges
and leans a little, so the mirrored room breaks from pane to pane.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, pane
    pane.sash("Panes", "x", -2.05, .62, 1.62, 1.0, 2.12, inside=+1, dirt="usual", seed=4)
                                                   # an American double-hung window: two sashes with 3 x 2 panes
    pane.panes("Door_glass", [(-.28, .28, .35, 1.95, 0)], "y", at=2.0, inside=-1, dirt="dirty", touch=[(.22, 1.02)])

    panes     [(from, to, bottom, top, offset), ...] in metres in the plane of the window; axis "x" = the glass stands
              at x, "y" = at y; at = where; offset = further along the axis
    inside    +1 or -1: on which side of the axis the room lies
    touch     places (across, height) that hands reach for: finger marks sit there
    dirt      "clean" (washed last week), "usual" (a year of life), "dirty" (nobody has cared for years), or a dict with
              the numbers of LEVELS
    sunlight  how much of the sun passes (default .91; real single glass .88 to .92)

It sets scene.cycles.transparent_max_bounces to 12 or more. Measured: .906 of the sun passes when clean, .90 "usual";
mirrors .075 square on, .32 at 72 degrees (real glass .08 and .31). Looked at in 4K from 0.8 m and in 1920x1080 from
4.4 m ("dirty" not yet). 128 triangles a pane, one picture of 20 to 35 MB a window, 12 to 25 s the first time, then
0.2 s.
"""

# kit: runs=module card=no test=test_rooms from=backyard-pov,ambientcg

import math, time
import bpy
import numpy as np
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import rooms_base as R

# film, lower edge, corners, wiped, fingers, specks, dried drops a m2, runs a m2, how strongly drops show
LEVELS = {'clean': dict(film=.003, edge=.05, corner=.04, wipe=.018, fingers=.05, specks=.03, drops=60, runs=0, rain=.10),
          'usual': dict(film=.008, edge=.13, corner=.10, wipe=.055, fingers=.16, specks=.08, drops=420, runs=3, rain=.22),
          'dirty': dict(film=.030, edge=.26, corner=.22, wipe=.110, fingers=.30, specks=.16, drops=1500, runs=16, rain=.42)}


def _draw(rects, touch, L, seed, ppm, box):
    """Red = on the inner face, green = on the outer face (both: how much light the dirt stops), blue = what blurs the
    mirror. Row 0 = top."""
    a0, a1, z0, z1 = box
    W, H = int(math.ceil((a1 - a0) * ppm)), int(math.ceil((z1 - z0) * ppm))
    g = R.rng('pane', seed, rects, ppm)
    S = (H, W)
    yy = z1 - (np.arange(H, dtype=np.float32) + .5) / ppm
    xx = a0 + (np.arange(W, dtype=np.float32) + .5) / ppm
    X, Z = np.broadcast_to(xx[None], S), np.broadcast_to(yy[:, None], S)
    slow, mid, fine = R.noise(S, .11 * ppm, g, 4), R.noise(S, .012 * ppm, g, 3), R.noise(S, max(.0011 * ppm, 1.3), g,
        2)
    inn, out, dull = np.zeros(S, np.float32), np.zeros(S, np.float32), np.zeros(S, np.float32)
    # dust: gathers at the lower edge and in the corners of every single pane, where no cloth gets
    for x0, x1, b, t, *_ in rects:
        j0, j1, i0, i1 = max(0, int((x0 - a0) * ppm)), min(W, int((x1 - a0) * ppm) + 1), max(0,
            int((z1 - t) * ppm)), min(H, int((z1 - b) * ppm) + 1)
        s = (slice(i0, i1), slice(j0, j1))
        x, z = X[s], Z[s]
        w = x1 - x0
        m = mid[s]
        low = np.exp(-np.maximum(z - b + (m - .5) * .012, 0) / .013) * (.5 + .9 * slow[s])
        side = np.minimum(x - x0, x1 - x) + (m - .5) * .006
        frame = np.exp(-np.maximum(np.minimum(side, t - z), 0) / .0045)
        c = np.hypot(np.minimum(x - x0, x1 - x), np.minimum(z - b, t - z))
        corner = np.exp(-np.maximum(c + (m - .5) * .02, 0) / .016)
        inn[s] += .55 * L['edge'] * low + .5 * L['corner'] * np.maximum(corner, .45 * frame) * (.35 + .9 * m)
        out[s] += L['edge'] * low * (.6 + .5 * fine[s]) + L['corner'] * np.maximum(corner, .4 * frame) * (.3 + m)
        # a wipe with half a heart: a few arcs of a hand that turns round its elbow, each made of the lines of the
        # cloth
        # nobody wipes every pane: most show next to nothing, one or two the whole arm
        much = float(g.choice((0, .12, .35, 1), p=(.38, .30, .20, .12)))
        n = 2 if w < .4 else 5
        hw, hh = max(4, int(w * ppm)), max(4, int((t - b) * ppm))
        acc = np.zeros((hh, hw), np.float32)
        for _ in range(n + int(g.integers(0, 3))):
            rad = g.uniform(.10, .30)
            cx, cz = g.uniform(-.2, w + .2), g.uniform(-.25, .1 * (t - b))
            f0 = g.uniform(.2, 1.3)
            f1 = f0 + g.uniform(.5, 1.4)
            wid = g.uniform(.025, .06)
            k = 46
            q = np.linspace(f0, f1, int((f1 - f0) * (rad + .05) * ppm / .8) + 2)
            r = rad + np.sort(g.uniform(0, wid, k))
            wob = .0016 * np.sin(q[None] * g.uniform(5, 11) + g.uniform(0,
                    6)) + .0008 * np.sin(q[None] * 23 + g.uniform(0, 6))
            px = (cx + (r[:, None] + wob) * np.cos(q)[None]) * ppm
            py = hh - (cz + (r[:, None] + wob) * np.sin(q)[None]) * ppm
            fade = np.sin(np.pi * np.linspace(0, 1, len(q))) ** .5
            acc += R.splat((hh, hw), px, py, g.uniform(.1, 1, (k, 1)) ** 2 * fade[None] * .8)
        acc = R.blur(acc, .0007 * ppm)
        acc = acc / max(float(np.percentile(acc, 99.5)), 1e-3)
        hh, hw = min(hh, i1 - i0), min(hw, j1 - j0)
        s2 = (slice(i0, i0 + hh), slice(j0, j0 + hw))
        acc = acc[:hh, :hw] * (.25 + 1.1 * slow[s2]) * (.55 + .7 * fine[s2])
        inn[s2] += L['wipe'] * much * np.clip(acc, 0, 1.2)
        dull[s2] += .5 * much * np.clip(acc, 0, 1)
    # outside the rain has washed it into faint upright streaks
    streak = R.noise(S, (.09 * ppm, .0035 * ppm), g, 3, .6)
    inn += L['film'] * (.2 + 1.6 * R.smooth(slow, .25, .75))
    out += L['film'] * (.2 + 2.0 * R.noise(S, .06 * ppm, g, 4) * streak + .9 * fine * mid)
    # fingers: photographed marks (ambientCG), but only where a hand has a reason to be
    if L['fingers'] > 0:
        try:
            F = R.level(R.photo('acg_fingerprints009', 'disp', True), 35, 99.3)
        except FileNotFoundError:
            F = R.level(R.noise((2048, 2048), 90, g, 4), 55, 99)
        k = F.shape[0] / .15
        u, v = int(g.integers(F.shape[0])), int(g.integers(F.shape[1]))
        iy, ix = ((np.arange(H) + .5) / ppm * k + u).astype(int) % F.shape[0], ((np.arange(W) + .5) / ppm * k
            + v).astype(int) % F.shape[1]
        if ppm < k * .7:
            F = R.blur(F, .45 * k / ppm, True)
        prints = F[np.ix_(iy, ix)]
        hand = np.zeros(S, np.float32)
        for tx, tz in touch:
            for _ in range(int(g.integers(3, 6))):
                cx, cz = g.normal(tx, .035), g.normal(tz, .045)
                hand = np.maximum(hand,
                    float(g.uniform(.5,
                            1)) * np.exp(-(((X - cx) / g.uniform(.022, .05)) ** 2
                            + ((Z - cz) / g.uniform(.018, .045)) ** 2) ** 1.5))
        for _ in range(int(2 + 3 * len(rects) ** .5)):  # single dabs anywhere: somebody pointed at something
            cx, cz = g.uniform(a0, a1), g.uniform(z0, z1)
            hand = np.maximum(hand,
                float(g.uniform(.25, .8)) * np.exp(-(((X - cx) / .016) ** 2 + ((Z - cz) / .019) ** 2) ** 2))
        hand *= .55 + .9 * mid
        inn += L['fingers'] * prints * hand
        dull += .9 * prints * hand
    # rain that dried outside: a broken bright rim, a weak film within, the dirt lower down; and runs with a clear
    # middle
    area = sum((r[1] - r[0]) * (r[3] - r[2]) for r in rects)
    wet = np.zeros(S, np.float32)
    n = int(L['drops'] * area)
    cx, cz, rr = g.uniform(0, W, n), g.uniform(0, H, n), np.clip(np.exp(g.normal(math.log(.00125), .50, n)), .0004,
        .0048) * ppm
    amp = g.uniform(.25, 1, n) ** 1.3
    e = g.uniform(0, 6.283, (n, 3))
    sq = g.uniform(.82, 1.05, n)
    for i in range(n):
        r = rr[i]
        k = int(r * 1.35 + 3)
        y0, y1, x0, x1 = max(0, int(cz[i]) - k), min(H, int(cz[i]) + k + 1), max(0, int(cx[i]) - k), min(W,
            int(cx[i]) + k + 1)
        if y1 - y0 < 2 or x1 - x0 < 2:
            continue
        dy, dx = np.arange(y0, y1, dtype=np.float32)[:,
            None] + .5 - cz[i], (np.arange(x0, x1, dtype=np.float32)[None] + .5 - cx[i]) / sq[i]
        q = np.sqrt(dx * dx + dy * dy)
        th = np.arctan2(dy, dx)
        q = q / (r * (1 + .07 * np.sin(2 * th + e[i, 0]) + .05 * np.sin(3 * th + e[i, 1])))
        rim = np.exp(-((q - 1) / max(.10, .75 / r)) ** 2) * (.45 + .55 * np.sin(th * 1.0 + 0) * .8
            + .35 * np.sin(4 * th + e[i, 2]))
        wet[y0:y1, x0:x1] = np.maximum(wet[y0:y1, x0:x1],
            amp[i] * np.clip(rim + (.16 + .14 * np.clip(dy / r, -1, 1)) * (q < 1), 0, 1))
    for _ in range(int(L['runs'] * area)):
        x, w = g.uniform(0, W), g.uniform(.0010, .0026) * ppm
        top = g.uniform(0, .7) * H
        l = g.uniform(.08, .45) * ppm
        t = np.arange(int(l / .7)) * .7
        px = x + np.cumsum(g.normal(0, .05, len(t))) + 1.2 * np.sin(t / ppm * 40)
        f = np.sin(np.pi * t / l) ** .3
        for sgn in (-1, 1):
            wet += R.splat(S, px + sgn * w, top + t, f * .42 * g.uniform(.4, 1)) * 1
    out += L['rain'] * wet * (.55 + .8 * mid)
    dull += .35 * wet
    spk = np.zeros(S, np.float32)
    n = int(1500 * area)
    if n:
        spk = R.blur(R.splat(S, g.uniform(0, W, n), g.uniform(0, H, n), g.uniform(.4, 3.0, n)), max(.00022 * ppm, .5))
    inn += L['specks'] * np.clip(spk, 0, 1.5)
    # no mark keeps the clean outline it was drawn with: everything is pushed about by soft noise and broken by fine
    # noise
    dx, dy = (R.noise(S, .030 * ppm, g, 3) - .5) * .005 * ppm, (R.noise(S, .030 * ppm, g, 3) - .5) * .005 * ppm
    iy, ix = np.clip(np.arange(H)[:, None] + dy, 0, H - 1).astype(np.int32), np.clip(np.arange(W)[None] + dx, 0,
        W - 1).astype(np.int32)
    q = .72 + .56 * fine
    return np.stack([np.clip(inn[iy, ix] * q, 0, .95), np.clip(out[iy, ix] * q, 0, .95),
            np.clip(dull[iy, ix] * (.6 + .7 * fine), 0, 1)], 2)


def surface(name, picture, box, sunlight=.91, mist=1.0):
    a = bpy.data.materials.new(name)
    a.use_nodes = True
    t = a.node_tree
    t.nodes.clear()
    s = R.Net(t)
    out = s.new('ShaderNodeOutputMaterial')
    lw = s.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = .5
    f = lw.outputs['Facing']
    cos = s.sub(1.0, f)
    # seen flat, one looks through more dirt
    i, o, d = s.rgb(s.img(picture, s.uv('glass'), extend='EXTEND'))
    i, o = s.mul(i, mist), s.mul(o, mist)
    thick = s.m('MAXIMUM', cos, .20)
    cover = s.m('MINIMUM', s.m('DIVIDE', s.add(i, o), thick), .72)
    clear = s.new('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value = (.957, .972, .962, 1)
    through, matt = s.new('ShaderNodeBsdfTranslucent'), s.new('ShaderNodeBsdfDiffuse')
    c = s.mix(s.m('DIVIDE', o, s.add(i, o, 1e-4)), R.rgba((226, 221, 211)), R.rgba((212, 203, 186)))
    s.put(through.inputs[0], c)
    s.put(matt.inputs[0], c)
    dust = s.new('ShaderNodeMixShader')
    dust.inputs[0].default_value = .36
    t.links.new(through.outputs[0], dust.inputs[1])
    t.links.new(matt.outputs[0], dust.inputs[2])
    body = s.new('ShaderNodeMixShader')
    s.put(body.inputs[0], cover)
    t.links.new(clear.outputs[0], body.inputs[1])
    t.links.new(dust.outputs[0], body.inputs[2])
    r = s.add(.042, s.mul(.958, s.m('POWER', f, 5.0)))
    mirror = s.m('DIVIDE', s.mul(2.0, r), s.add(1.0, r))
    g = s.new('ShaderNodeBsdfAnisotropic' if not hasattr(bpy.types,
            'ShaderNodeBsdfGlossy') else 'ShaderNodeBsdfGlossy')
    s.put(g.inputs['Color'], (1, 1, 1, 1))
    s.put(g.inputs['Roughness'], s.mul(d, .20))
    glass = s.new('ShaderNodeMixShader')
    s.put(glass.inputs[0], mirror)
    t.links.new(body.outputs[0], glass.inputs[1])
    t.links.new(g.outputs[0], glass.inputs[2])
    # what the sun sees
    sheet = s.new('ShaderNodeBsdfTransparent')
    q = s.mul(sunlight, s.sub(1.0, s.mul(.8, s.m('MINIMUM', s.add(i, o), 1.0))))
    s.put(sheet.inputs[0], s.vec(s.mul(q, .992), q, s.mul(q, .994)))
    pick = s.new('ShaderNodeMixShader')
    s.put(pick.inputs[0], s.new('ShaderNodeLightPath').outputs['Is Shadow Ray'])
    t.links.new(glass.outputs[0], pick.inputs[1])
    t.links.new(sheet.outputs[0], pick.inputs[2])
    t.links.new(pick.outputs[0], out.inputs[0])
    a.use_backface_culling = False
    return a


def panes(name, rects, axis='y', at=0.0, inside=1, dirt='usual', touch=(), sunlight=.91, bulge=.0007, lean=.0009,
    sharp=None, seed=0):
    """The panes of one window as one object with one picture; returns the object. See the head of this file."""
    t0 = time.time()
    rects = [tuple(float(v) for v in r) + (0.0,) * (5 - len(r)) for r in rects]
    L = dict(LEVELS[dirt]) if isinstance(dirt, str) else {**LEVELS['usual'], **dirt}
    box = (min(r[0] for r in rects), max(r[1] for r in rects), min(r[2] for r in rects), max(r[3] for r in rects))
    big = max(box[1] - box[0], box[3] - box[2])
    ppm = sharp or min(2400.0, 3072 / big)
    what = dict(rects=rects, touch=[tuple(map(float, q)) for q in touch], L=L, seed=seed, ppm=ppm, drawing=2)
    picture = R.store('pane', what, lambda: _draw(rects, touch, L, seed, ppm, box))
    g = R.rng('bulge', seed)
    V, N, U, F = [], [], [], []
    n = 8
    W, H = math.ceil((box[1] - box[0]) * ppm) / ppm, math.ceil((box[3] - box[2]) * ppm) / ppm
    for x0, x1, b, t, d in rects:
        u, v = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, n + 1))
        h = g.normal(0, bulge * min(1, (x1 - x0) * (t - b) / .12))
        la, lb = g.normal(0, lean, 2)
        w = h * 16 * u * (1 - u) * v * (1 - v) + la * (u - .5) * (x1 - x0) + lb * (v - .5) * (t - b)
        wx = h * 16 * (1 - 2 * u) * v * (1 - v) / (x1 - x0) + la
        wz = h * 16 * u * (1 - u) * (1 - 2 * v) / (t - b) + lb
        A, Z = x0 + u * (x1 - x0), b + v * (t - b)
        P, Q = np.stack([A, at + d + w, Z], 2), np.stack([-wx, np.ones_like(u), -wz],
            2) / np.sqrt(1 + wx ** 2 + wz ** 2)[..., None]
        if axis == 'x':
            P, Q = P[..., [1, 0, 2]], Q[..., [1, 0, 2]]
        # faces look along +axis
        k = sum(len(q) for q in V)
        i = (np.arange(n)[:, None] * (n + 1) + np.arange(n)[None]).ravel() + k
        f = np.stack([i, i + 1, i + n + 2, i + n + 1], 1)
        f = f if (axis == 'x') else f[:, ::-1]
        if inside < 0:
            f, Q = f[:, ::-1], -Q
        V.append(P.reshape(-1, 3))
        N.append(Q.reshape(-1, 3))
        F.append(f)
        U.append(np.stack([(A - box[0]) / W, 1 - (box[3] - Z) / H], 2).reshape(-1, 2))
    m = surface(name, picture, box, sunlight)
    o = R.mesh(name, np.concatenate(V), [np.concatenate(F)], m, np.concatenate(N))
    R.uv_map(o, 'glass', np.concatenate(U))
    s = bpy.context.scene
    s.cycles.transparent_max_bounces = max(s.cycles.transparent_max_bounces, 12)
    R.cost(name, [o], t0,
        '%d panes, %s, %.2f mm a pixel' % (len(rects), dirt if isinstance(dirt, str) else 'own numbers', 1000 / ppm))
    return o


def sash(name, axis, x, a0, a1, z0, z1, inside=1, dirt='usual', lites=(3, 2), stile=.045, rail=(.05, .045), bar=.022,
    touch=None, seed=0, **more):
    """The panes for an American double-hung window: lower sash inside, upper one 45 mm further out; window() in the
    example kitchen_after (skill start) builds the frame for the same numbers. a0, a1 = from, to across; z0, z1 =
    bottom,
    top; lites = panes across and up in each sash. Hands reach for the lower rail of the lower sash and for the lock."""
    mid, R_, out = (z0 + z1) / 2, [], -1 if inside > 0 else 1
    k, m = lites
    for c, d, e in ((z0, mid + .02, 0.0), (mid - .02, z1, .045 * out)):
        A = np.linspace(a0, a1, k + 1)
        Zm = [c] + [c + (d - c) * i / m for i in range(1, m)] + [d]
        for i in range(k):
            for j in range(m):
                R_.append((A[i] + (stile if i == 0 else bar / 2) - .003,
                        A[i + 1] - (stile if i == k - 1 else bar / 2) + .003,
                        Zm[j] + (rail[0] if j == 0 else bar / 2) - .003,
                        Zm[j + 1] - (rail[1] if j == m - 1 else bar / 2) + .003, e))
    c = (a0 + a1) / 2
    touch = touch if touch is not None else [(c - .18, z0 + .11), (c + .16, z0 + .12), (c + .03, mid - .09)]
    return panes(name, R_, axis, x, inside, dirt, touch, seed=seed, **more)
