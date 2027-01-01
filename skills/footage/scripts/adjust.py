"""Puts cameras right that are nearly right: all cameras, the lens and the marks in the photos at once, held gently by
where the cameras were said to be (the work behind `cameras_in --refine`).

COLMAP's own adjuster knows nothing of the start: where a room gives few marks, one wrong mark pulled cameras 5 degrees
away from the truth (measured). Here a mark that does not fit loses its weight, and a picture with few marks stays near
the place it came with.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, adjust          # KIT = folder of this kit
    marks = adjust.Marks("database.db", names)        what COLMAP matched and checked in pairs; names: of the n photos
    R = adjust.put_right(marks, M, f, k1, (w, h))     None: too few marks
    R["M"], R["f"], R["k1"], R["X"], R["marks"], R["error"]

M: camera -> world, n x 4 x 4, looking along -z with y up. Three rounds: a match that the cameras of the moment cannot
explain (30, then 8, then 3 pixels) is left out, and what is left is joined into things seen in many photos. numpy and scipy only, processor; 40 pictures with 10,000 marks: 5 s; 112: 15 to 30 s.
"""

# Own code: bundle adjustment as in the textbooks (Triggs and others 2000), robust weights after Cauchy.

# kit: runs=module-python card=no test=test_cameras_in

import sqlite3

import numpy as np
from scipy import sparse
import scipy.sparse.csgraph


class Marks:
    def __init__(s, db, names, least=12):
        c = sqlite3.connect(db)
        number = {i: names.index(n) for i, n in c.execute("select image_id, name from images") if n in names}
        K = {number[i]: np.frombuffer(b, np.float32).reshape(r, w)[:, :2] for i, r, w, b in c.execute(
                "select image_id, rows, cols, data from keypoints") if r and i in number}
        start = np.zeros(len(names) + 1, int)
        for i in range(len(names)):
            start[i + 1] = start[i] + len(K.get(i, ()))
        s.cam = np.repeat(np.arange(len(names)), np.diff(start))
        s.px = np.concatenate([K[i] for i in sorted(K)]).astype(float) if K else np.zeros((0, 2))
        A = [np.zeros((0, 2), int)]
        for p, r, b in c.execute("select pair_id, rows, data from two_view_geometries where rows >= ?", (least,)):
            i, j = (p - p % 2147483647) // 2147483647, p % 2147483647
            if i in number and j in number:
                A.append(np.frombuffer(b, np.uint32).reshape(r, 2).astype(int) + (start[number[i]], start[number[j]]))
        c.close()
        s.pairs = np.concatenate(A)

    def things(s, M, f, k1, size, within, most=250):
        """marks joined into things: camera, thing, pixels. Only pairs that fit the cameras; a thing that would sit
        twice in one photo is a mistake and goes"""
        a, b = s.pairs.T
        V = sight(M, f, k1, size, s.cam, s.px)
        way = M[s.cam[b], :3, 3] - M[s.cam[a], :3, 3]
        N = np.cross(way, V[a])
        N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
        a, b = s.pairs[np.abs((N * V[b]).sum(1)) * f < within].T
        n = len(s.cam)
        thing = sparse.csgraph.connected_components(sparse.coo_matrix((np.ones(len(a)), (a, b)), (n, n)), False)[1]
        use = np.zeros(n, bool)
        use[a] = use[b] = True
        key = thing * (s.cam.max() + 1) + s.cam
        _, back, often = np.unique(key[use], return_inverse=True, return_counts=True)
        use &= ~np.isin(thing, thing[use][often[back] > 1])
        cam, thing, px = s.cam[use], np.unique(thing[use], return_inverse=True)[1], s.px[use]
        # enough is enough: things seen most often first, until every photo has `most` marks
        order = np.argsort(thing, kind="stable")
        ends = np.r_[0, np.cumsum(np.bincount(thing))]
        have, keep = np.zeros(len(M), int), np.zeros(len(ends) - 1, bool)
        for t in np.argsort(-np.diff(ends), kind="stable"):
            c = cam[order[ends[t]:ends[t + 1]]]
            if have[c].min() < most:
                have[c] += 1
                keep[t] = True
        k = keep[thing]
        return cam[k], np.unique(thing[k], return_inverse=True)[1], px[k]


def put_right(marks, M, f, k1, size, hold=False, say=None):
    R, off = dict(M=M, f=f, k1=k1), (3., .1)
    for within, scales in ((30, (16., 8., 4.)), (8, (6., 3., 1.5)), (3, (3., 1.5, 1.))):
        T = marks.things(R["M"], R["f"], R["k1"], size, within)
        if len(T[0]) < 50:
            return None
        R = adjust(M, f, k1, size, *T, hold, *off, say, scales, R)
        if R is None:
            return None
        off = R["turn_off"], R["way_off"]
    return R


def gather(where, v, n):
    """adds up the rows of v that belong to the same thing (np.add.at takes many times as long)"""
    S = sparse.csr_matrix((np.ones(len(where)), (where, np.arange(len(where)))), (n, len(where)))
    return (S @ v.reshape(len(v), -1)).reshape(n, *v.shape[1:])


def cross(v):
    o = np.zeros((len(v), 3, 3))
    o[:, 0, 1], o[:, 0, 2], o[:, 1, 2] = -v[:, 2], v[:, 1], -v[:, 0]
    return o - o.transpose(0, 2, 1)


def turn(w):
    """vectors -> turnings"""
    a = np.linalg.norm(w, axis=1)[:, None, None]
    k = cross(w / np.maximum(a[:, :, 0], 1e-12))
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def vector(R):
    """small turnings -> vectors"""
    v = np.stack([R[:, 2, 1] - R[:, 1, 2], R[:, 0, 2] - R[:, 2, 0], R[:, 1, 0] - R[:, 0, 1]], 1) / 2
    s = np.linalg.norm(v, axis=1)
    a = np.arctan2(s, (np.trace(R, axis1=1, axis2=2) - 1) / 2)
    return v * np.where(s > 1e-9, a / np.maximum(s, 1e-9), 1)[:, None]


def sight(M, f, k1, size, cam, px):
    """directions of the marks in the world, the bending taken out"""
    d = np.stack([(px[:, 0] - size[0] / 2) / f, -(px[:, 1] - size[1] / 2) / f], 1)
    s = d.copy()
    for _ in range(6):
        s = d / (1 + k1 * (s * s).sum(1))[:, None]
    v = np.concatenate([s, -np.ones((len(s), 1))], 1)
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    return np.einsum("nij,nj->ni", M[cam, :3, :3], v)


def meet(M, cam, t, n, V, w):
    """the places where the lines of sight come closest together, weight w"""
    Q = (np.eye(3) - V[:, :, None] * V[:, None]) * w[:, None, None]
    A = gather(t, Q, n)
    b = gather(t, np.einsum("nij,nj->ni", Q, M[cam, :3, 3]), n)
    return np.linalg.solve(A + 1e-9 * np.eye(3), b[:, :, None])[:, :, 0]


def adjust(M, f, k1, size, cam, thing, px, hold=False, turn_off=3., way_off=.1, say=None,
        scales=(16., 8., 4., 2., 1.5, 1.5), begin=None):
    """turn_off (degrees), way_off (share of the size of the way): how wrong the cameras may be; it finds the true
    amount by itself. hold: the lens is known. begin: an earlier answer to go on from"""
    M0 = M = np.array(M, float)
    n, W, H = len(M), *size
    c = np.median(M[:, :3, 3], 0)
    unit = np.median(np.linalg.norm(M[:, :3, 3] - c, axis=1)) + 1e-9
    f0, sr, sp, sf = f, np.radians(turn_off), way_off * unit, 1e-6 if hold else .06
    k0 = k1
    if begin:
        M, f, k1 = begin["M"], begin["f"], begin["k1"]
    every = np.arange(len(cam))
    P = thing.max() + 1
    X = meet(M, cam, thing, P, sight(M, f, k1, size, cam, px), np.ones(len(cam)))

    def see(M, f, k1, X, i):
        p = np.einsum("nji,nj->ni", M[cam[i], :3, :3], X[thing[i]] - M[cam[i], :3, 3])
        z = -p[:, 2]
        ok = z > 1e-3 * unit
        q = p[:, :2] / np.where(ok, z, 1)[:, None]
        r = (q * q).sum(1)
        g = 1 + k1 * r
        u = np.stack([W / 2 + f * g * q[:, 0], H / 2 - f * g * q[:, 1]], 1)
        return p, q, r, g, u - px[i], ok

    def cost(M, f, k1, X, i, scale):
        e, ok = see(M, f, k1, X, i)[4:]
        e2 = np.where(ok, (e * e).sum(1), 1e4 * scale ** 2)
        a = vector(np.einsum("nji,njk->nik", M0[:, :3, :3], M[:, :3, :3])) / sr
        b = (M[:, :3, 3] - M0[:, :3, 3]) / sp
        return scale ** 2 * np.log1p(e2 / scale ** 2).sum() + hold_on * ((a * a).sum() + (b * b).sum() + (
                np.log(f / f0) / sf) ** 2 + ((k1 - k0) / .05) ** 2)

    for scale in scales:
        # marks that were thrown out may come back; places of things anew from where the cameras are now
        V = sight(M, f, k1, size, cam, px)
        w = np.ones(len(cam))
        for _ in range(8):
            Y = meet(M, cam, thing, P, V, w)
            e, ok = see(M, f, k1, Y, every)[4:]
            w = np.where(ok, 1 / (1 + (e * e).sum(1) / scale ** 2), 1e-3)
        e2 = (e * e).sum(1)
        good = ok & (e2 < (4 * scale) ** 2)
        # a thing counts when two photos see it from clearly different places
        D = gather(thing[good], V[good], P)
        m = np.bincount(thing[good], minlength=P)
        wide = 1 - np.linalg.norm(D, axis=1) / np.maximum(m, 1)
        alive = (m >= 2) & (wide > 1e-4)
        use = np.flatnonzero(good & alive[thing])
        if len(use) < 50:
            return None
        X = Y
        # the better the marks fit one another, the less the start has to say
        hold_on = min(1., 4 * float(np.median(e2[use])))
        lam, old = 1e-4, cost(M, f, k1, X, use, scale)
        for _ in range(25):
            p, q, r, g, e, ok = see(M, f, k1, X, use)
            w = np.where(ok, 1 / (1 + (e * e).sum(1) / scale ** 2), 0)
            z = np.where(ok, -p[:, 2], 1.)
            J = np.zeros((len(use), 2, 3))  # pixels by the place in front of the camera
            dq = np.zeros((len(use), 2, 3))
            dq[:, 0, 0] = dq[:, 1, 1] = 1 / z
            dq[:, :, 2] = q / z[:, None]
            G = f * (g[:, None, None] * np.eye(2) + 2 * k1 * q[:, :, None] * q[:, None])
            G[:, 1] *= -1
            J = G @ dq
            Rt = M[cam[use], :3, :3].transpose(0, 2, 1)
            Jx = J @ Rt
            Jc = np.concatenate([J @ cross(p), -Jx], 2)
            flip = np.array([1, -1])
            Jl = np.stack([f * g[:, None] * q * flip, f * r[:, None] * q * flip], 2)
            k = len(use)
            rows = np.arange(2 * k).reshape(k, 2)
            at = lambda first, m: np.repeat((first[:, None] + np.arange(m))[:, None], 2, 1).ravel()
            row = lambda m: np.repeat(rows[:, :, None], m, 2).ravel()
            s = np.sqrt(w)[:, None, None]
            A = sparse.csr_matrix((np.concatenate([(Jc * s).ravel(), (Jl * s).ravel()]),
                    (np.concatenate([row(6), row(2)]), np.concatenate([at(6 * cam[use], 6), at(np.full(k, 6 * n), 2)]))),
                (2 * k, 6 * n + 2))
            B = sparse.csr_matrix(((Jx * s).ravel(), (row(3), at(3 * thing[use], 3))), (2 * k, 3 * P))
            b = (e * s[:, :, 0]).ravel()
            a = vector(np.einsum("nji,njk->nik", M0[:, :3, :3], M[:, :3, :3]))
            o = M[:, :3, 3] - M0[:, :3, 3]
            firm = hold_on * np.r_[np.tile([1 / sr ** 2] * 3 + [1 / sp ** 2] * 3, n), 1 / sf ** 2, 1 / .05 ** 2]
            pull = hold_on * np.r_[np.concatenate([a / sr ** 2, o / sp ** 2], 1).ravel(), np.log(f / f0) / sf ** 2,
                (k1 - k0) / .05 ** 2]
            U, gc, gx = (A.T @ A).toarray(), A.T @ b + pull, B.T @ b
            E = (A.T @ B).toarray()
            Vx = gather(thing[use], np.einsum("nki,nkj,n->nij", Jx, Jx, w), P)
            done = False
            for _ in range(6):
                I = np.linalg.inv(Vx + (lam * np.maximum(np.trace(Vx, axis1=1, axis2=2), 1e-9) / 3 + 1e-9)[:, None,
                        None] * np.eye(3))
                Vi = lambda v: np.einsum("mpi,pij->mpj", v.reshape(-1, P, 3), I, optimize=True).reshape(v.shape)
                S = U + np.diag(firm + lam * (np.diag(U) + firm)) - Vi(E) @ E.T
                x = np.linalg.solve(S, -(gc - E @ Vi(gx)))
                y = -Vi(gx + E.T @ x).reshape(-1, 3)
                N = M.copy()
                N[:, :3, :3] = M[:, :3, :3] @ turn(x[:-2].reshape(n, 6)[:, :3])
                N[:, :3, 3] += x[:-2].reshape(n, 6)[:, 3:]
                f2, k2 = f * np.exp(np.clip(x[-2], -.2, .2)), k1 + x[-1]
                new = cost(N, f2, k2, X + y, use, scale)
                if new < old:
                    done = True
                    break
                lam *= 8
            if not done:
                break
            M, f, k1, X, lam = N, f2, k2, X + y, max(lam / 5, 1e-8)
            if old - new < (1e-3 if scale > 2 else 1e-5) * old:
                break
            old = new
        marks = np.bincount(cam[use], minlength=n)
        good = marks >= 15
        if good.sum() > 5:  # how wrong the cameras really were: the next round holds them just as firmly
            a = vector(np.einsum("nji,njk->nik", M0[good, :3, :3], M[good, :3, :3]))
            o = M[good, :3, 3] - M0[good, :3, 3]
            sr = float(np.clip(1.5 * np.median(np.abs(a)) / .67, np.radians(.1), np.radians(10)))
            sp = float(np.clip(1.5 * np.median(np.abs(o)) / .67, .002 * unit, .5 * unit))
        if say:
            say("  marks within %4.1f px: %6d of %d; the cameras were %.2f degrees, %.1f %% of the way off" % (4 * scale,
                    len(use), len(cam), np.degrees(sr) / 1.5, 100 * sp / unit / 1.5))
    e = np.linalg.norm(see(M, f, k1, X, use)[4], axis=1)
    m = np.bincount(thing[use], minlength=P)
    err = np.bincount(thing[use], e, P) / np.maximum(m, 1)
    # where each thing is seen first: camera and pixel, for its colour
    where = np.zeros((P, 3))
    where[thing[use][::-1]] = np.c_[cam[use], px[use]][::-1]
    return dict(M=M, f=float(f), k1=float(k1), X=X, seen=m, off=err, where=where, marks=marks, error=float(e.mean()),
        turn_off=np.degrees(sr), way_off=sp / unit)
