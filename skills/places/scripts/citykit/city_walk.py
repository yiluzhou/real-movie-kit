"""People who walk along any paths or cross any place without bumping into each other (citykit; steering, manners and the
quality gate follow the film's people.py).

Numbers only: simulate() gives place, heading and pose of everybody at every frame; people.table_cloud() turns the
table into one object. The pose is picked by the distance walked, not by the clock, so feet do not slide.
"""

# Adapted from "Cinematic City Blender", source/assets/people.py (MIT, Copyright (c) 2026 the Cinematic City Blender
# contributors):
# https://github.com/Prithvi-Web/cinematic-city-blender, commit e507bb4. The licence text lies beside this file.

# kit: runs=module needs=citykit card=no test=test_city from=cinematic-city

import math, numpy as np
from citykit.lib.core import rng
from citykit.assets import people as P
from citykit.city_drive import Path
TAU = 2 * math.pi
RAD = np.array([.27] * 12 + [.22, .52, .50, .38])  # shoulder circle per character
STAND = np.array([10, 7, 10, 9, 9, 8, 9, 8, 5, 8, 8, 4, 0, 0, 0, 0], float)  # who stands about, who walks (weights)
WALK = np.array([11, 8, 11, 8, 9, 8, 9, 8, 5, 8, 7, 3, 2, 1.6, 1.6, 3], float)
# characters left out: coats and puffers in summer, T-shirt and summer dress in winter
SEASON = {None: (), 'summer': (1, 4, 6, 9, 15), 'winter': (3, 8)}
face = lambda dx, dy: math.degrees(math.atan2(dy, dx)) - 90  # the figures look along +Y


def weights(w, season, only=None):
    w = w.copy()
    w[list(SEASON[season])] = 0
    if only is not None:
        w = np.array([w[i] if w[i] and i in only else (1. if i in only else 0.) for i in range(len(w))])
    return w / w.sum()


def inside(poly, x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    q = np.zeros(np.broadcast(x, y).shape, bool)
    for (ax, ay), (bx, by) in zip(poly, np.roll(poly, -1, 0)):
        if ay != by:
            q ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    return q


def standing(r, poly, n, w, gap=.9, avoid=()):
    """n people inside a polygon: about half in talking circles of 2 to 4, the others alone -> [(x, y, yaw, pose,
    character)]"""
    out = []
    lo, hi = poly.min(0), poly.max(0)
    free = lambda x, y, g: inside(poly, x,
        y) and all((x - o[0])**2 + (y - o[1])**2 > g * g for o in out) and all((x - a)**2 + (y - b)**2 > (c + .3)**2
        for a, b, c in avoid)
    for _ in range(n * 60):
        if len(out) >= n:
            break
        x, y = r.uniform(lo, hi)
        m = int(r.choice([1, 1, 1, 2, 2, 3, 4]))
        m = min(m, n - len(out))
        ra = {1: 0, 2: .40, 3: .50, 4: .60}[m]
        if not free(x, y, ra + gap):
            continue
        a0 = r.uniform(0, TAU)
        for q in range(m):
            a = a0 + q * TAU / m + r.normal(0, .16)
            s = ra * r.uniform(.94, 1.12)
            px, py = x + s * math.cos(a), y + s * math.sin(a)
            if inside(poly, px, py):
                out.append((px, py,
                        face(-math.cos(a), -math.sin(a)) + r.normal(0, 13) if m > 1 else r.uniform(0, 360),
                        str(r.choice(['idle', 'alt'])), int(r.choice(len(w), p=w))))
    return out


def simulate(ways, n, N, fps, seed=1, still=(), avoid=(), poses=20, season=None, only=None, pairs=.24, ground=None):
    """ways: [(points, width)] people walk both ways on each and keep right; n = walkers to be seen in the first
    picture; still: rows of standing(); avoid: circles (x, y, r).
    -> dict(pos [n, N, 3], yaw degrees, idx mesh number, var, scl, walkers, ...); hidden people (before their entry)
    use the mesh number EMPTY = last"""
    r = rng(('walk', seed))
    dt = 1 / fps
    warm = int(2.5 * fps)
    T_ = (N + warm) * dt
    w = weights(WALK, season, only)
    PER = poses + 2 * P.NI
    H_ = np.array([c['H'] for c in P.CAST])
    path = [Path(p, 1.5, 1.75 * T_ + 6) for p, _ in ways]
    half = np.array([q[1] / 2 for q in ways], float)
    lens = np.array([p.len for p in path])
    share = lens * half
    share /= share.sum() if len(ways) else 1
    way, s0, lat0, sgn, var, mate = [], [], [], [], [], []
    for k, p in enumerate(path):  # the same density before and behind the path, so the stream does not end
        reach = 1.4 * T_
        m = int(round(n * share[k] * (p.len + 2 * reach) / p.len * 1.25))
        for _ in range(m * 12):
            if sum(q == k for q in way) >= m:
                break
            s = r.uniform(-reach, p.len + reach)
            g = int(r.choice([-1, 1]))
            lo = min(.35, half[k] * .5)
            l = r.uniform(.1, 1) * (half[k] - lo) * (1 if r.random() < .8 else -1)
            # already past the end
            if (g > 0 and s > p.len) or (g < 0 and s < 0):
                continue
            if any(q == k and abs(s - a) < 1.1 and abs(-g * l - b) < .8 for q, a, b in zip(way, s0, lat0)):
                continue
            v = int(r.choice(len(w), p=w))
            way.append(k)
            s0.append(s)
            lat0.append(-g * l)
            sgn.append(g)
            var.append(v)
            mate.append(-1)
            if r.random() < pairs and v not in (13, 14, 15) and half[k] > .9:
                b = -g * l + (.66 if -g * l < 0 else -.66)
                u = int(r.choice(12, p=w[:12] / w[:12].sum())) if w[:12].sum() else v
                if not any(q == k and abs(s - a) < .5 and abs(b - c) < .5 and i != len(way) - 1 for i, (q, a,
                        c) in enumerate(zip(way, s0, lat0))):
                    i = len(way) - 1
                    mate[i] = i + 1
                    way.append(k)
                    s0.append(s + r.normal(0, .08))
                    lat0.append(b)
                    sgn.append(g)
                    var.append(u)
                    mate.append(i)
    way, s, lat, sgn, var, mate = np.array(way, int), np.array(s0, float), np.array(lat0, float), np.array(sgn,
        float), np.array(var, int), np.array(mate, int)
    M = len(way)
    sx = np.array([[o[0], o[1]] for o in still], float).reshape(-1, 2)
    ox = np.array([[a[0], a[1]] for a in avoid], float).reshape(-1, 2)
    fix = np.vstack([sx, ox])
    frad = np.r_[np.full(len(sx), .27), [a[2] for a in avoid]]
    rad = np.r_[RAD[var], frad] if M else frad
    if M:
        def frame(s):
            x, y, a, b = (np.zeros(M) for _ in range(4))
            for k, p in enumerate(path):
                m = way == k
                x[m], y[m] = p.at(s[m])
                u = p.at(s[m] + .3)
                q = p.at(s[m] - .3)
                a[m], b[m] = u[0] - q[0], u[1] - q[1]
            l = np.hypot(a, b) + 1e-9
            return x, y, a / l, b / l
        x, y, tx, ty = frame(s)
        p = np.stack([x - ty * lat, y + tx * lat], 1)
        H = H_[var]
        vp = np.clip(r.normal(1.36, .14, M), 1.02, 1.75) * np.where(var == 11, .68, 1) * np.where(var == 13, .9, 1)
        pr = np.flatnonzero(mate >= 0)
        vp[pr] = np.minimum(vp[pr], vp[mate[pr]]) * np.where((var[pr] == 12) | (var[mate[pr]] == 12), .9, 1)
        want = lat.copy()
        v = np.stack([tx, ty], 1) * (sgn * vp)[:, None]
        rec, dirs, smem = np.zeros((M, N, 2)), np.zeros((M, N, 2)), np.zeros((M, N))
        wob = r.uniform(0, TAU, (M, 2))
        A = np.vstack([p, fix])
        hw = half[way]
        for t in range(-warm, N):
            if (t + warm) % 6 == 0:
                A[:M] = p
                D = ((p[:, None] - A[None])**2).sum(-1)
                I, J = np.nonzero(D < 36)
                k = I != J
                I2, J2 = I[k], J[k]
                k &= np.r_[mate, np.full(len(fix), -2)][J] != I
                I, J = I[k], J[k]
            A[:M] = p
            VA = np.vstack([v, np.zeros((len(fix), 2))])
            x, y, tx, ty = frame(s)
            off = (p[:, 0] - x) * -ty + (p[:, 1] - y) * tx
            wb = .10 * np.sin(wob[:, 0] + t * dt * .8) + .05 * np.sin(wob[:, 1] + t * dt * 2.1)
            c = np.clip((want - off) * .35, -.5, .5) + wb
            d = np.stack([tx * sgn - ty * c, ty * sgn + tx * c], 1)
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            F = (d * vp[:, None] - v) / .5
            x_ = p[I] - A[J]
            q = v[I] - VA[J]
            R_ = rad[I] + rad[J]
            dd = np.linalg.norm(x_, axis=1) + 1e-6
            a = (q * q).sum(1) + 1e-9
            b = -(x_ * q).sum(1)
            Rr = np.minimum(R_, dd * .98)
            disc = b * b - a * (dd * dd - Rr * Rr)
            hit = (disc > 1e-9) & (b > 0)
            tt = np.maximum(np.where(hit, (b - np.sqrt(np.maximum(disc, 1e-9))) / a, 99), .12)
            mag = np.where(hit & (tt < 6),
                np.where(J < M, 2.2, 3.4) * np.exp(-tt / 2.6) / (a * tt * tt) * (2 / tt + 1 / 2.6), 0)[:, None]
            f = -mag * (q - (q * b[:, None] - x_ * a[:, None]) / np.sqrt(np.maximum(disc, 1e-9))[:, None])
            fn = np.linalg.norm(f, axis=1, keepdims=True) + 1e-9
            f *= np.minimum(1, 7 / fn)
            near = np.maximum(0, R_ + .16 - dd)
            f += x_ / dd[:, None] * (near * 26 + (J < M) * 1.1 * np.maximum(0, 1.6 - dd))[:, None]
            # facing somebody: step to the right
            op = (J < M) & hit & ((v[I] * VA[J]).sum(1) < 0)
            f += np.where(op, 1.6 * np.exp(-dd / 1.6), 0)[:, None] * np.stack([d[I, 1], -d[I, 0]], 1)
            for k in (0, 1):
                F[:, k] += np.bincount(I, f[:, k], M)
            if len(pr):
                o = p[mate[pr]] - p[pr]
                h = d[pr]
                sg = np.where(h[:, 0] * o[:, 1] - h[:, 1] * o[:, 0] >= 0, 1, -1)
                F[pr] += (o - np.stack([-h[:, 1], h[:, 0]], 1) * (.64 * sg)[:, None]) * 2.6
            # people sidestep, they seldom brake hard
            over = np.abs(off) - (hw - .30)
            F += np.stack([-ty, tx], 1) * (-np.sign(off) * np.maximum(over, 0) * 14)[:, None]
            al = (F * d).sum(1)
            F += d * (np.maximum(al, np.where((v * d).sum(1) < .62 * vp, 1.2, -2.2)) - al)[:, None]
            fn = np.linalg.norm(F, axis=1, keepdims=True) + 1e-9
            F *= np.minimum(1, 6 / fn)
            v = v + F * dt
            sp = np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
            v *= np.minimum(1, vp[:, None] * 1.08 / sp)
            p = p + v * dt
            p0 = p
            for _ in range(3):
                A[:M] = p
                x_ = p[I2] - A[J2]
                dd = np.linalg.norm(x_, axis=1) + 1e-6
                push = x_ / dd[:,
                    None] * np.clip((np.minimum(rad[I2] + rad[J2], .9) - .03 - dd) * np.where(J2 < M, .5, 1), 0,
                    .05)[:, None]
                p = p + np.stack([np.bincount(I2, push[:, k], M) for k in (0, 1)], 1)
            v = v + (p - p0) / dt * .12
            s = s + (v[:, 0] * tx + v[:, 1] * ty) * dt
            if t >= 0:
                rec[:, t] = p
                dirs[:, t] = d
                smem[:, t] = s
        # ---- quality gate: whoever got stuck or brushed through somebody is taken out
        L = lens[way][:, None]
        vis = (smem > 0) & (smem < L)
        keep = vis.any(1)
        step1 = int(fps)
        run = np.linalg.norm(rec[:, step1:] - rec[:, :-step1], axis=2) if N > step1 else np.ones((M, 1))
        keep &= run.min(1) > .34 * min(1, N / step1)
        clash = np.zeros((M, len(A)), int)
        for t in range(0, N, 4):
            e = np.vstack([rec[:, t], fix])
            vv = np.r_[vis[:, t], np.ones(len(fix), bool)]
            D = np.linalg.norm(rec[:, None, t] - e[None], axis=2)
            clash += (D < np.maximum(.40, (rad[:M, None] + rad[None]) * .78)) & vis[:, t][:, None] & vv[None]
        clash[np.arange(M), np.arange(M)] = 0
        clash[pr, mate[pr]] = 0
        clash[:, :M][:, ~keep] = 0
        while M:
            k = np.where(keep, (clash > 0).sum(1) + 3 * (clash[:, M:] > 0).sum(1), 0)
            i = int(k.argmax())
            if k[i] == 0:
                break
            keep[i] = False
            clash[:, i] = 0
        # too many in the first picture: single walkers go first
        now = np.flatnonzero(keep & vis[:, 0])
        extra = len(now) - n
        if extra > 0:
            one = [i for i in now if mate[i] < 0] + [i for i in now if mate[i] >= 0]
            keep[one[:extra]] = False
        rec, dirs, var, H, vis, sgn = rec[keep], dirs[keep], var[keep], H[keep], vis[keep], sgn[keep]
        M = len(rec)
    if M:
        hs = max(2, round(.23 * fps))
        ker = np.hanning(2 * hs + 1)[1:-1]
        ker /= ker.sum()
        m = len(ker) // 2
        def smooth(q):
            e = np.concatenate([2 * q[:, :1] - q[:, m:0:-1], q, 2 * q[:, -1:] - q[:, -2:-m - 2:-1]],
                1) if N > m + 1 else np.pad(q, ((0, 0), (m, m)), 'edge')
            return np.apply_along_axis(lambda z: np.convolve(z, ker, 'valid'), 1, e)
        xy = np.stack([smooth(rec[..., 0]), smooth(rec[..., 1])], -1)
        vel = np.gradient(xy, axis=1)
        sp = np.linalg.norm(vel, axis=2)
        slow = smooth(smooth(sp)) * fps < .26
        h = vel[..., 0] * fps * .8 + dirs[..., 0] + 1j * (vel[..., 1] * fps * .8 + dirs[..., 1])
        hk = max(3, round(fps * .5))
        k2 = np.hanning(2 * hk + 1)[1:-1]
        k2 /= k2.sum()
        h = np.apply_along_axis(lambda q: np.convolve(np.pad(q, len(k2) // 2, 'edge'), k2, 'valid'), 1, h)
        yaw = np.degrees(np.unwrap(np.angle(h), axis=1)) - 90
        # nobody spins on the spot
        for t in range(1, N):
            yaw[:, t] = yaw[:, t - 1] + np.clip(yaw[:, t] - yaw[:, t - 1], -120 / fps, 120 / fps)
        scl = np.clip(r.normal(1, .035, M), .92, 1.08)
        stride = P.STRIDE * H / 1.75 * scl
        gone = np.concatenate([np.zeros((M, 1)), np.cumsum(np.linalg.norm(np.diff(xy, axis=1), axis=2), 1)], 1)
        ph = (gone / stride[:, None] + r.random(M)[:, None]) * poses
        idx = var[:, None] * PER + np.floor(ph).astype(int) % poses
        idx = np.where(slow, var[:, None] * PER + poses + 1, idx)
        idx = np.where(vis, idx, len(P.CAST) * PER)
    else:
        xy, yaw, idx, scl, var, ph, vis = np.zeros((0, N, 2)), np.zeros((0, N)), np.zeros((0, N),
            int), np.zeros(0), np.zeros(0, int), np.zeros((0, N)), np.zeros((0, N), bool)
    # standing people: slow weight shifts, quicker gestures
    f = np.arange(N) / fps
    SP, SY, SI, SV, SS = [], [], [], [], []
    for x, y, yw, ps, v_ in still:
        g = P.CAST[v_].get('alt_arms' if ps == 'alt' else 'idle_arms', {}).get('gesture')
        q = np.sin(TAU * f / (r.uniform(1.3, 2.2) if g else r.uniform(5, 9)) + r.uniform(0,
                TAU)) * (.7 + .3 * np.sin(f * 1.1 + r.uniform(0, TAU)))
        SP.append(np.tile([x, y], (N, 1)))
        SY.append(yw + r.uniform(1, 4) * np.sin(f * TAU / r.uniform(6, 12) + r.uniform(0, TAU)))
        SV.append(v_)
        SS.append(np.clip(r.normal(1, .035), .93, 1.07))
        SI.append(v_ * PER + poses + (P.NI if ps == 'alt' else 0) + np.clip(np.round((q + 1) / 2 * (P.NI - 1)), 0,
                P.NI - 1).astype(int))
    if SP:
        xy, yaw, idx, scl, var = np.concatenate([xy, SP]), np.concatenate([yaw, SY]), np.concatenate([idx,
                SI]).astype(int), np.r_[scl, SS], np.r_[var, SV].astype(int)
    z = np.zeros(xy.shape[:2]) if ground is None else np.array([[ground(*q) for q in row] for row in xy]).reshape(
        xy.shape[:2]) if callable(ground) else np.full(xy.shape[:2], float(ground))
    girth = np.clip(r.normal(1.0, .045, len(scl)), .92, 1.13)
    return dict(pos=np.concatenate([xy, z[..., None]], 2), yaw=yaw, idx=idx, var=var,
        scl=np.stack([scl * girth, scl, scl], 1) if len(scl) else np.ones((0, 3)), walkers=M, phase=ph, seen=vis,
        poses=poses, fps=fps)


def slide(D):
    """how far a planted foot moves on the ground between two pictures, in metres: (worst, average, one pose step of
    the tallest walker)"""
    q = D['poses']
    duty = .60
    worst = []
    for i in range(D['walkers']):
        k = P.CAST[D['var'][i]]['H'] / 1.75 * D['scl'][i, 1]
        a = np.radians(D['yaw'][i])
        d = np.stack([-np.sin(a), np.cos(a)], 1)
        per = q + 2 * P.NI
        pose = D['idx'][i] - D['var'][i] * per
        for foot in (0, .5):
            # flat on the ground: after the heel has landed, before it lifts
            ph = (pose / q + foot) % 1
            on = (ph > .09) & (ph < .30) & (pose < q) & (pose >= 0)
            y = np.array([P._foot(z)[0][0] for z in ph]) * k
            w = D['pos'][i, :, :2] + d * y[:, None]
            m = on[1:] & on[:-1]
            worst += list(np.linalg.norm(np.diff(w, axis=0), axis=1)[m])
    worst = np.array(worst or [0.])
    return float(worst.max()), float(worst.mean()), P.STRIDE / q * 1.82 / 1.75 * 1.08
