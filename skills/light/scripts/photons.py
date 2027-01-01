"""Shoots the sun's rays through glass and water onto a flat thing and counts them there. Called by caustics.py.

    python kit.py run photons JOB.json [--cpu]

    JOB.json: parts [{file (.ply), inside, outside (refractive index: one number or three for red, green, blue), tint}],
              sun (direction TO the sun), size (how large the sun looks, degrees: .545), box (x0, y0, x1, y1), z,
              cell (metres), rays (millions), out (.npy)

Result: light on the flat thing for red, green, blue; 1 = as bright as without the glass, 0 = shadow, 5 = five times as
bright. Mitsuba 3, about 100 million rays a second on an RTX 3090. --cpu needs LLVM on the computer.
"""

# kit: runs=optics card=yes test=test_photons from=mitsuba

import sys, json, math, time, os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, mitsuba as mi


def run(J, cpu=False):
    try:
        mi.set_variant('llvm_ad_rgb' if cpu else 'cuda_ad_rgb')
        mi.Float(0) + 1
    except Exception as e:
        print('no card:', e)
        mi.set_variant('llvm_ad_rgb')
    import drjit as dr
    t0 = time.time()
    S = np.array(J['sun'], float)
    S /= np.linalg.norm(S)
    x0, y0, x1, y1 = J['box']
    z, cell = J['z'], J['cell']
    W, H = int(round((x1 - x0) / cell)), int(round((y1 - y0) / cell))
    up = abs(float(S[2]))
    out = np.zeros((H, W, 3))
    pick = lambda v, c: float(v[c]) if isinstance(v, list) else float(v)
    colours = 3 if any(isinstance(p[k], list) for p in J['parts'] for k in ('inside', 'outside')) else 1
    a = np.cross(S, [0, 0, 1.0])
    a = a / np.linalg.norm(a) if np.linalg.norm(a) > 1e-6 else np.array([1.0, 0, 0])
    b = np.cross(S, a)
    for c in range(colours):
        d = dict(type='scene')
        lo, hi = np.full(3, 1e9), np.full(3, -1e9)
        for i, p in enumerate(J['parts']):
            d['p%d' % i] = dict(type='ply', filename=p['file'],
                bsdf=dict(type='dielectric', int_ior=pick(p['inside'], c), ext_ior=pick(p['outside'], c)))
        sc = mi.load_dict(d)
        q = sc.bbox()
        C = np.array([[(q.min if i & 1 else q.max)[0], (q.min if i & 2 else q.max)[1],
                    (q.min if i & 4 else q.max)[2]] for i in range(8)], float).reshape(8, 3)
        m = C.mean(0)
        u, v = (C - m) @ a, (C - m) @ b
        mar = .004
        u0, u1, v0, v1 = u.min() - mar, u.max() + mar, v.min() - mar, v.max() + mar
        area = (u1 - u0) * (v1 - v0)
        far = float(np.abs((C - m) @ S).max()) + .05
        n = int(min(J['rays'], 60) * 1e6) if not cpu else int(min(J['rays'], 8) * 1e6)
        times = max(1, int(round(J['rays'] * 1e6 / n)))
        acc = dr.zeros(mi.Float, W * H * 3)
        tint = [mi.Color3f(p.get('tint', [1, 1, 1])) for p in J['parts']]
        shapes = sc.shapes()
        ctx = mi.BSDFContext(mi.TransportMode.Importance)
        r = math.radians(J.get('size', .545) / 2)
        for k in range(times):
            s = mi.load_dict(dict(type='independent'))
            s.seed(1000 * c + k, n)
            p2 = s.next_2d()
            e = mi.warp.square_to_uniform_disk(s.next_2d()) * math.tan(r)
            V = lambda w: mi.Vector3f(*[float(q) for q in w])
            D = dr.normalize(-V(S) + e.x * V(a) + e.y * V(b))
            O = mi.Point3f(*[float(q) for q in m]) + V(S) * far + (p2.x * (u1 - u0) + u0) * V(a) + (p2.y * (v1 - v0)
                + v0) * V(b)
            ray = mi.Ray3f(O, D)
            T = mi.Color3f(1.0)
            on = mi.Bool(True)
            hit_any = mi.Bool(False)
            for _ in range(14):  # so many surfaces at most
                si = sc.ray_intersect(ray, on)
                h = on & si.is_valid()
                lower = h & (si.p.z < z)
                h &= ~lower
                bs, w = si.bsdf().sample(ctx, si, s.next_1d(h), s.next_2d(h), h)
                t = mi.Color3f(1.0)
                for sh, tt in zip(shapes, tint):
                    t = dr.select(h & (si.shape == mi.ShapePtr(sh)), tt, t)
                T = dr.select(h, T * w * t, T)
                hit_any |= h
                new = si.spawn_ray(si.to_world(bs.wo))
                ray = dr.select(h, new, ray)
                on = h
                dr.eval(ray, T, on, hit_any, s.state if hasattr(s, 'state') else on)
                if dr.none(on):
                    break
            go = ~on & (ray.d.z < -1e-5)
            dist = (z - ray.o.z) / ray.d.z
            P = ray.o + ray.d * dist
            ix, iy = dr.floor((P.x - x0) / cell), dr.floor((P.y - y0) / cell)
            ok = go & (dist > 0) & (ix >= 0) & (iy >= 0) & (ix < W) & (iy < H)
            idx = mi.UInt32(iy) * W + mi.UInt32(ix)
            f = area / (n * times * cell * cell * up)
            for g in range(3):
                dr.scatter_add(acc, T[g] * f, idx * 3 + g, ok)
            # what the beam of this rectangle would have given without glass: taken away from the even light, so that
            # the borders of the rectangle leave no seam
            free = mi.Ray3f(O, D)
            dist = (z - free.o.z) / free.d.z
            P = free.o + free.d * dist
            ix, iy = dr.floor((P.x - x0) / cell), dr.floor((P.y - y0) / cell)
            ok = (ix >= 0) & (iy >= 0) & (ix < W) & (iy < H)
            idx = mi.UInt32(iy) * W + mi.UInt32(ix)
            [dr.scatter_add(acc, mi.Float(-f), idx * 3 + g, ok) for g in range(3)]
            dr.eval(acc)
        M = 1 + np.array(acc).reshape(H, W, 3)
        if colours == 1:
            out = M
        else:
            out[..., c] = M[..., c]
    np.save(J['out'], np.clip(out, 0, None).astype(np.float32))
    print(
        'PHOTONS %d million rays in %.1f s, %d x %d cells of %.2f mm, brightest %.1f, darkest %.2f, mean %.3f' % (
            J['rays'] * colours, time.time() - t0, W, H, 1000 * cell, out.max(), out.min(), out.mean()))
    return out


if __name__ == '__main__':
    run(json.load(open(sys.argv[1])), '--cpu' in sys.argv)
