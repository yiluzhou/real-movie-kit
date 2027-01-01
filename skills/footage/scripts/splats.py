"""A real place out of photos, as a scene in which our camera can move. Trains and draws on the processor.

Hundreds of thousands of soft coloured spots ("Gaussian splats") are placed, turned and coloured until they look like
every one of the photos; from places between the photos they look like a photo that nobody took.

    python kit.py run splats train SCAN PLACE.ply [--minutes 20] [--most 120000] [--width 480] [--threads 6]
          SCAN = the folder that `scan cams` has made out of a clip or of photos. Processor, 1.5 GB of memory; --card
          [--gb 6]: on the NVIDIA card. Every 8th photo is kept aside and never shown to it: with these it examines
          itself. PLACE_exam.jpg: above photos it never saw, below its own. --light evens out a phone that changed its
          exposure. An empty file PLACE.ply.stop ends it in order
    python kit.py run splats metres PLACE.ply SCAN PLACE.json OUT.ply
          from the units of scan into metres, z up, after place has set PLACE.json
    python kit.py run splats world WORLD.ply OUT.ply [--floor auto|1.5] [--size 1] [--turn 0]
          a world that a program invented out of words, photos or a panorama (Mundus and others: x right, y down, z
          ahead, the start at 0) -> ours: z up, floor at 0, the start at eye height, looking along +y. --floor: how deep
          the floor lies below the start; auto looks for it. --size: made larger. OUT_start.json: a camera at the start
    python kit.py run splats shoot PLACE.ply CAMERA.json OUT [--frames 1-120] [--width 3840] [--exr] [--blur 8]
          pictures for our camera (the format of camfile: scan, place and `camera` below write it). Processor only, some
          seconds a picture in 4K. --exr: light instead of screen colours, with depth and cover, for laying our things
          in. --blur: open shutter out of so many looks
    python kit.py run splats cut PLACE.ply OUT.ply --box x0,y0,z0,x1,y1,z1 [--not]
          keeps what lies in the box (--not: outside it)
    python kit.py run splats page PLACE.ply OUT.html --at x,y,z --to x,y,z ["Title"]
          a page in which one walks through the place (also on a phone; one file, no internet)
    In Blender: import moviekit, splats; splats.camera(scene, "CAMERA.json")
          writes the way of Blender's camera for `shoot`

What it can and what not:
- Good near the way of the filming camera, with the light, the colours and the noise of the real day. A metre beside it
  holes and spikes appear; behind things nobody saw there is nothing.
- The light is baked in: no lamp of ours changes it, our things must be lit like the place. It takes no shadow: lay one
  in with the points or the mesh of `scan dense` as shadow catcher (footage, over).
- Nothing moves in it. People, leaves, water, cars in the photos smear. Mirrors and glass become holes with something
  behind.
- No more detail than the photos have: what is nearer to our camera than to theirs becomes soft.

Measured, processor only: 18 minutes of learning at 640 x 360 from 80 pictures of a calm clip: photos it never saw are
met with 34.1 dB; 4K pictures of 94,000 spots in 12 s each, no flicker. Repeat after every change: splat_exam.
Ideas: 3D Gaussian Splatting (Kerbl and others 2023), 3DGS as Markov Chain Monte Carlo (Kheradmand and others 2024),
Mip-Splatting (Yu and others 2023); settings and step sizes after `splatfacto` of Nerfstudio (Apache 2.0). The code is
our own. The PLY files fit the usual viewers and three.js (there: antialiased true).
"""

# kit: runs=torch card=optional test=test_splats from=3dgs,3dgs-mcmc,mip-splatting,nerfstudio

import sys, os, json, math, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# threads that wait do not keep the processor busy (a tenth faster, a quarter less load)
os.environ.setdefault('KMP_BLOCKTIME', '0')
import numpy as np

C0, C1, C2 = .28209479177387814, .4886025119029199, (1.0925484305920792, -1.0925484305920792, .31539156525252005,
    -1.0925484305920792, .5462742152960396)
SPOT = .10  # softness that one pixel adds, in pixels squared
_JIT = {}
# place, turning (w x y z), logarithm of the three half widths, opacity before the sigmoid, colour, change of the
# colour with the direction
KEYS = ('x', 'q', 's', 'o', 'c', 'h')


# ---- files
def save(path, S):
    n, k = len(S['x']), S['h'].shape[1]
    names = ['x', 'y', 'z', 'nx', 'ny',
        'nz'] + ['f_dc_%d' % i for i in range(3)] + ['f_rest_%d' % i
        for i in range(3 * k)] + ['opacity'] + ['scale_%d' % i for i in range(3)] + ['rot_%d' % i for i in range(4)]
    a = np.concatenate([S['x'], np.zeros((n, 3)), S['c'], S['h'].transpose(0, 2, 1).reshape(n, 3 * k),
            S['o'].reshape(n, 1), S['s'], S['q'] / np.linalg.norm(S['q'], axis=1, keepdims=True)], 1).astype('<f4')
    with open(path, 'wb') as f:
        f.write(('ply\nformat binary_little_endian 1.0\nelement vertex %d\n%send_header\n' % (n,
                    ''.join('property float %s\n' % q for q in names))).encode())
        f.write(a.tobytes())


def load(path):
    with open(path, 'rb') as f:
        names, n = [], 0
        while True:
            l = f.readline().decode('ascii').split()
            if l[0] == 'element':
                n = int(l[2])
            elif l[0] == 'property':
                names.append((l[2], {'float': '<f4', 'double': '<f8', 'uchar': 'u1'}[l[1]]))
            elif l[0] == 'end_header':
                break
        v = np.frombuffer(f.read(n * np.dtype(names).itemsize), names)
    g = lambda *k: np.stack([v[q].astype(np.float32) for q in k], 1)
    r = sorted((q for q, _ in names if q.startswith('f_rest_')), key=lambda q: int(q[7:]))
    k = len(r) // 3
    return dict(x=g('x', 'y', 'z'), q=g('rot_0', 'rot_1', 'rot_2', 'rot_3'), s=g('scale_0', 'scale_1', 'scale_2'),
        o=v['opacity'].astype(np.float32), c=g('f_dc_0', 'f_dc_1', 'f_dc_2'),
        h=g(*r).reshape(n, 3, k).transpose(0, 2, 1) if k else np.zeros((n, 0, 3), np.float32))


# ---- shapes
def turning(q):
    """quaternions -> matrices, numpy or torch"""
    w, x, y, z = (q / ((q * q).sum(-1, keepdims=True) ** .5)).T if isinstance(q,
        np.ndarray) else (q / q.norm(dim=-1, keepdim=True)).unbind(-1)
    st = np.stack if isinstance(q, np.ndarray) else __import__('torch').stack
    return st([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y), 2 * (x * y + w * z),
            1 - 2 * (x * x + z * z), 2 * (y * z - w * x), 2 * (x * z - w * y), 2 * (y * z + w * x),
            1 - 2 * (x * x + y * y)], -1).reshape(-1, 3, 3)


def waves(d, k):
    """the functions behind `h`: how a colour may change with the direction d of the look (k = 3: a little, 8: more)"""
    x, y, z = d.T if isinstance(d, np.ndarray) else d.unbind(-1)
    st = np.stack if isinstance(d, np.ndarray) else __import__('torch').stack
    L = [-C1 * y, C1 * z, -C1 * x]
    if k > 3:
        L += [C2[0] * x * y, C2[1] * y * z, C2[2] * (2 * z * z - x * x - y * y), C2[3] * x * z,
            C2[4] * (x * x - y * y)]
    return st(L[:k], -1)


def move(S, scale=1., R=np.eye(3), t=(0, 0, 0)):
    """the whole place made larger, turned, shifted; also the colours that depend on the direction"""
    R = np.asarray(R, float)
    w = .5 * np.sqrt(np.maximum(0, 1 + np.trace(R)))
    T = dict(S)
    T['x'] = (S['x'] @ R.T * scale + np.asarray(t)).astype(np.float32)
    T['s'] = S['s'] + np.float32(math.log(scale))
    M = R @ turning(S['q'].astype(float))
    T['q'] = quats(M).astype(np.float32)
    k = S['h'].shape[1]
    if k:
        d = np.random.default_rng(0).normal(size=(400, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        T['h'] = S['h'].copy()
        for a, b in ((0, 3), (3, 8)):
            if k >= b:
                W = np.linalg.lstsq(waves(d @ R.T, 8)[:, a:b], waves(d, 8)[:, a:b], rcond=None)[0]
                T['h'][:, a:b] = np.einsum('ij,njc->nic', W, S['h'][:, a:b]).astype(np.float32)
    return T


def quats(M):
    """matrices -> quaternions, all cases"""
    m = M.reshape(-1, 9)
    xx, xy, xz, yx, yy, yz, zx, zy, zz = m.T
    Q = np.stack([np.stack([1 + xx + yy + zz, zy - yz, xz - zx, yx - xy], 1),
            np.stack([zy - yz, 1 + xx - yy - zz, xy + yx, xz + zx], 1),
            np.stack([xz - zx, xy + yx, 1 - xx + yy - zz, yz + zy], 1),
            np.stack([yx - xy, xz + zx, yz + zy, 1 - xx - yy + zz], 1)], 1)
    i = np.argmax(np.stack([xx + yy + zz, xx - yy - zz, yy - xx - zz, zz - xx - yy], 1), 1)
    q = Q[np.arange(len(m)), i]
    return q / np.linalg.norm(q, axis=1, keepdims=True)


def onto_picture(S, M, f, cx, cy, near=.02, lib=np):
    """each spot as a soft ellipse on the picture. M: camera -> world as in Blender (looks along -z, y up); f, cx, cy
    in pixels. -> u, v, distance, three numbers of its shape, opacity, colour"""
    # what stands beside the camera would otherwise be drawn out over the whole picture
    R, t = M[:3, :3], M[:3, 3]
    d = S['x'] - t
    p = d @ R
    z = -p[:, 2]
    z_ = lib.where(z > near, z, lib.ones_like(z))
    X, Y = p[:, 0] / z_, -p[:, 1] / z_
    ax, ay = cx / f, cy / f
    z = lib.where((abs(X) < 2.5 * ax) & (abs(Y) < 2.5 * ay), z, -lib.ones_like(z))
    Xj, Yj = lib.clip(X, -1.3 * ax, 1.3 * ax), lib.clip(Y, -1.3 * ay, 1.3 * ay)
    e = lib.exp(S['s'])
    T = R.T if lib is np else R.transpose(0, 1)
    A = (T @ turning(S['q'])) * e[:, None, :]
    a0, a1, a2 = A[:, 0], -A[:, 1], -A[:, 2]
    k = (f / z_)[:, None]
    b0, b1 = k * (a0 - Xj[:, None] * a2), k * (a1 - Yj[:, None] * a2)
    xx, yy, xy = (b0 * b0).sum(1), (b1 * b1).sum(1), (b0 * b1).sum(1)
    small = xx * yy - xy * xy
    small = lib.maximum(small, 1e-9 * lib.ones_like(small))
    xx, yy = xx + SPOT, yy + SPOT
    full = xx * yy - xy * xy
    o = 1 / (1 + lib.exp(-S['o'])) * lib.sqrt(small / full)
    n = S['h'].shape[1]
    c = C0 * S['c'] + .5
    if n:
        l = (d * d).sum(1)[:, None] ** .5
        c = c + (waves(d / l, n)[:, :, None] * S['h']).sum(1)
    return f * X + cx, f * Y + cy, z, (yy / full, -xy / full, xx / full), (xx, yy), o, c


# ---- torch: pictures that can be learned from
def pieces(u, v, z, ia, ib, ic, xx, yy, o, W, H, near, room, faint):
    """which spot touches which pixel without being hidden or too faint: (number of the spot, number of the pixel),
    sorted by pixel, nearest first. Works through the spots from near to far in portions and forgets what lies
    behind opaque things at once"""
    import torch as T
    dev = u.device
    rx, ry = 3 * xx.sqrt(), 3 * yy.sqrt()
    x0, x1, y0, y1 = (u - rx).floor().clamp(0, W), (u + rx).ceil().clamp(0, W), (v - ry).floor().clamp(0,
        H), (v + ry).ceil().clamp(0, H)
    ok = T.nonzero((z > near) & (x1 > x0) & (y1 > y0) & (o > 2 * faint) & T.isfinite(u + v + xx + yy))[:, 0]
    ok = ok[T.argsort(z[ok])]
    w, h = (x1 - x0)[ok].int(), (y1 - y0)[ok].int()
    n = w.long() * h
    ends = T.cumsum(n, 0).cpu().numpy()
    G, P = [], []
    a = 0
    left = T.ones(H * W, device=dev)
    X0, Y0 = x0[ok].int(), y0[ok].int()
    while a < len(ok):
        done = int(ends[a - 1]) if a else 0
        b = max(a + 1, int(np.searchsorted(ends, done + room, side='right')))
        m = int(ends[b - 1]) - done
        g = T.repeat_interleave(T.arange(a, b, device=dev, dtype=T.int32), n[a:b], output_size=m).long()
        s = T.cumsum(n[a:b], 0) - n[a:b]
        off = (T.arange(m, device=dev) - s[g - a]).int()
        i = ok[g]
        wg = w[g]
        px, py = X0[g] + off % wg, Y0[g] + T.div(off, wg, rounding_mode='floor')
        del off, wg, g
        dx, dy = px + .5 - u[i], py + .5 - v[i]
        al = o[i] * T.exp(-.5 * (ia[i] * dx * dx + 2 * ib[i] * dx * dy + ic[i] * dy * dy))
        al = T.where(al < o[i] * .0111, T.zeros_like(al), al)
        q = py * W + px
        k = T.nonzero((al > faint) & (left[q.long()] > 1.5 * faint))[:, 0]
        q = q[k]
        G.append(i[k].int())
        P.append(q)
        left = left * T.exp(T.zeros(H * W, device=dev).index_add_(0, q, T.log1p(-al[k].clamp(max=.9999))))
        a = b
        del dx, dy, al, i, px, py
    if not G:
        return None
    g, p = T.cat(G), T.cat(P)
    p, k = T.sort(p, stable=True)
    return g[k], p


def _blend():
    """near over far, and its gradient by hand: a quarter of the memory and half of the time of letting torch remember
    every step"""
    import torch as T
    class Blend(T.autograd.Function):
        @staticmethod
        def forward(c, u, v, ia, ib, ic, o, col, g, p, W, H, back):
            g_, p_ = g.long(), p.long()
            dx, dy = (p_ % W) + .5 - u[g_], T.div(p_, W, rounding_mode='floor') + .5 - v[g_]
            al = (o[g_] * T.exp(-.5 * (ia[g_] * dx * dx + 2 * ib[g_] * dx * dy + ic[g_] * dy * dy))).clamp(max=.9999)
            del dx, dy
            l = T.log1p(-al).double()
            E = T.cumsum(l, 0) - l
            del l
            first = T.ones(len(p), dtype=T.bool, device=p.device)
            first[1:] = p[1:] != p[:-1]
            seg = T.cumsum(first, 0) - 1
            start = T.nonzero(first)[:, 0]
            w = al * T.exp((E - E[start][seg]).float())
            del E
            cov = T.zeros(H * W, device=u.device).index_add_(0, p_, w)
            img = T.stack([T.zeros(H * W, device=u.device).index_add_(0, p_, w * col[g_, j]) for j in range(3)],
                1) + (1 - cov)[:, None] * back
            c.save_for_backward(u, v, ia, ib, ic, o, col, g, p, al, w, cov, back, seg.int(), start)
            c.W = W
            return img, cov
        @staticmethod
        def backward(c, D, _):
            # what the pixel would lose behind this piece if it became denser
            u, v, ia, ib, ic, o, col, g, p, al, w, cov, back, seg, start = c.saved_tensors
            g_, p_, W, N = g.long(), p.long(), c.W, len(u)
            dc = T.stack([T.zeros(N, device=u.device).index_add_(0, g_, w * D[p_, j]) for j in range(3)], 1)
            s = sum(D[p_, j] * col[g_, j] for j in range(3))
            ws = (w * s).double()
            R = T.cumsum(ws, 0)
            seg = seg.long()
            ends = T.cat([start[1:] - 1, T.tensor([len(p) - 1], device=p.device)])
            behind = (R[ends][seg] - R).float() + ((1 - cov) * (D * back).sum(1))[p_]
            del R, ws
            da = w / al * s - behind / (1 - al)
            de = -.5 * al * da
            dx, dy = (p_ % W) + .5 - u[g_], T.div(p_, W, rounding_mode='floor') + .5 - v[g_]
            add = lambda q: T.zeros(N, device=u.device).index_add_(0, g_, q)
            return add(-de * 2 * (ia[g_] * dx + ib[g_] * dy)), add(-de * 2 * (ib[g_] * dx + ic[g_] * dy)), add(
                de * dx * dx), add(de * 2 * dx * dy), add(de * dy * dy), add(
                da * al / o[g_]), dc, None, None, None, None, None
    return Blend


def _learn():
    """the same on the processor, tile by tile: forward = picture, backward = how every number of every spot should
    change. As fast as a graphics card that one has to share"""
    import numba as nb
    @nb.njit(fastmath=True, cache=True)
    def span(u, a, b, c, dy, lim, X0, X1):
        """from which to which pixel of this row the spot reaches"""
        m = b * dy / a
        q = (lim - dy * dy * (c - b * b / a)) / a
        if q <= 0:
            return 0, 0
        q = np.sqrt(q)
        return max(X0, int(np.ceil(u - m - q - np.float32(.5)))), min(X1,
            int(np.floor(u - m + q - np.float32(.5))) + 1)

    @nb.njit(parallel=True, fastmath=True, cache=True)
    def adam(p, g, m, v, age, who, rate):
        """one step of learning (Adam) in place, for those who were seen"""
        k = p.size // len(age)
        for c in nb.prange(64):
            for i in range(len(who) * c // 64, len(who) * (c + 1) // 64):
                w = who[i]
                a, b = 1 - np.float32(.9) ** age[w], 1 - np.float32(.999) ** age[w]
                for j in range(k):
                    d, q = g[i * k + j], w * k + j
                    if not np.isfinite(d):
                        d = np.float32(0)
                    m[q] = np.float32(.9) * m[q] + np.float32(.1) * d
                    v[q] = np.float32(.999) * v[q] + np.float32(.001) * d * d
                    p[q] -= rate * (m[q] / a) / (np.sqrt(v[q] / b) + np.float32(1e-15))
    _JIT['adam'] = adam

    @nb.njit(parallel=True, fastmath=True, cache=True)
    def forward(u, v, ia, ib, ic, rx, ry, o, c, W, H, tile, back, lim, faint):
        nx, ny = (W + tile - 1) // tile, (H + tile - 1) // tile
        n = len(u)
        count = np.zeros(nx * ny + 1, np.int64)
        for i in range(n):
            for ty in range(max(0, int((v[i] - ry[i]) // tile)), min(ny - 1, int((v[i] + ry[i]) // tile)) + 1):
                for tx in range(max(0, int((u[i] - rx[i]) // tile)), min(nx - 1, int((u[i] + rx[i]) // tile)) + 1):
                    count[ty * nx + tx + 1] += 1
        for i in range(nx * ny):
            count[i + 1] += count[i]
        lst = np.empty(count[-1], np.int32)
        at = count.copy()
        for i in range(n):
            for ty in range(max(0, int((v[i] - ry[i]) // tile)), min(ny - 1, int((v[i] + ry[i]) // tile)) + 1):
                for tx in range(max(0, int((u[i] - rx[i]) // tile)), min(nx - 1, int((u[i] + rx[i]) // tile)) + 1):
                    lst[at[ty * nx + tx]] = i
                    at[ty * nx + tx] += 1
        img, thr, sat = np.zeros((H * W, 3), np.float32), np.ones(H * W, np.float32), np.full(H * W, 2 ** 31 - 1,
            np.int32)
        for q in nb.prange(nx * ny):
            X0, Y0 = (q % nx) * tile, (q // nx) * tile
            X1, Y1 = min(W, X0 + tile), min(H, Y0 + tile)
            open_ = (X1 - X0) * (Y1 - Y0)
            for j in range(count[q], count[q + 1]):
                if open_ <= 0:
                    break
                i = lst[j]
                for y in range(max(Y0, int(np.floor(v[i] - ry[i]))), min(Y1, int(np.ceil(v[i] + ry[i])))):
                    dy = y + np.float32(.5) - v[i]
                    xa, xb = span(u[i], ia[i], ib[i], ic[i], dy, lim[i], X0, X1)
                    for x in range(xa, xb):
                        k = y * W + x
                        if sat[k] != 2 ** 31 - 1:
                            continue
                        dx = x + np.float32(.5) - u[i]
                        a = min(
                            o[i] * np.exp(np.float32(-.5) * (ia[i] * dx * dx + 2 * ib[i] * dx * dy
                                    + ic[i] * dy * dy)), np.float32(.9999))
                        w = a * thr[k]
                        img[k, 0] += w * c[i, 0]
                        img[k, 1] += w * c[i, 1]
                        img[k, 2] += w * c[i, 2]
                        thr[k] *= 1 - a
                        if thr[k] < 1.5 * faint:
                            sat[k] = j
                            open_ -= 1
            for y in range(Y0, Y1):
                for x in range(X0, X1):
                    k = y * W + x
                    for m in range(3):
                        img[k, m] += thr[k] * back[m]
        return img, thr, sat, count, lst

    @nb.njit(parallel=True, fastmath=True, cache=True)
    def backward(u, v, ia, ib, ic, rx, ry, o, c, W, H, tile, back, lim, D, thr, sat, count, lst):
        nx, ny = (W + tile - 1) // tile, (H + tile - 1) // tile
        E = np.zeros((len(lst), 9), np.float32)
        for q in nb.prange(nx * ny):
            X0, Y0 = (q % nx) * tile, (q // nx) * tile
            X1, Y1 = min(W, X0 + tile), min(H, Y0 + tile)
            now, hind = np.empty((tile, tile)), np.empty((tile, tile))
            for y in range(Y0, Y1):
                for x in range(X0, X1):
                    k = y * W + x
                    now[y - Y0, x - X0] = thr[k]
                    hind[y - Y0, x - X0] = thr[k] * (D[k, 0] * back[0] + D[k, 1] * back[1] + D[k, 2] * back[2])
            for j in range(count[q + 1] - 1, count[q] - 1, -1):
                i = lst[j]
                g = E[j]
                for y in range(max(Y0, int(np.floor(v[i] - ry[i]))), min(Y1, int(np.ceil(v[i] + ry[i])))):
                    dy = y + np.float32(.5) - v[i]
                    xa, xb = span(u[i], ia[i], ib[i], ic[i], dy, lim[i], X0, X1)
                    for x in range(xa, xb):
                        k = y * W + x
                        if j > sat[k]:
                            continue
                        dx = x + np.float32(.5) - u[i]
                        a = min(
                            o[i] * np.exp(np.float32(-.5) * (ia[i] * dx * dx + 2 * ib[i] * dx * dy
                                    + ic[i] * dy * dy)), np.float32(.9999))
                        t = now[y - Y0, x - X0] / (1. - a)
                        now[y - Y0, x - X0] = t
                        s = D[k, 0] * c[i, 0] + D[k, 1] * c[i, 1] + D[k, 2] * c[i, 2]
                        w = a * t
                        da = t * s - hind[y - Y0, x - X0] / (1. - a)
                        hind[y - Y0, x - X0] += w * s
                        de = -.5 * a * da
                        g[0] -= de * 2 * (ia[i] * dx + ib[i] * dy)
                        g[1] -= de * 2 * (ib[i] * dx + ic[i] * dy)
                        g[2] += de * dx * dx
                        g[3] += de * 2 * dx * dy
                        g[4] += de * dy * dy
                        g[5] += da * a / o[i]
                        g[6] += w * D[k, 0]
                        g[7] += w * D[k, 1]
                        g[8] += w * D[k, 2]
        R = np.zeros((len(u), 9), np.float32)
        for j in range(len(lst)):
            for m in range(9):
                R[lst[j], m] += E[j, m]
        return R
    import torch as T
    class Learn(T.autograd.Function):
        @staticmethod
        def forward(ctx, u, v, ia, ib, ic, o, c, rx, ry, lim, W, H, back, faint):
            A = [q.numpy() for q in (u, v, ia, ib, ic, rx, ry, o, c)]
            b = back.numpy().astype(np.float32)
            lim = lim.numpy()
            R = forward(*A, W, H, 32, b, lim, np.float32(faint))
            ctx.keep = (A, W, H, b, lim, R)
            return T.from_numpy(R[0]), T.from_numpy(1 - R[1])
        @staticmethod
        def backward(ctx, D, _):
            A, W, H, b, lim, R = ctx.keep
            g = T.from_numpy(backward(*A, W, H, 32, b, lim, np.ascontiguousarray(D.numpy(), np.float32), *R[1:]))
            return (*[g[:, j].contiguous() for j in range(6)], g[:, 6:].contiguous(), *[None] * 7)
    return Learn


def look(S, M, f, W, H, cx=None, cy=None, back=None, near=.02, room=12_000_000, faint=.002, slow=False):
    """the picture (H x W x 3) and its cover, with everything the learning needs"""
    import torch as T
    if 'blend' not in _JIT:
        _JIT['blend'] = _blend()
    u, v, z, (ia, ib, ic), (xx, yy), o, c = onto_picture(S, M, f, W / 2 if cx is None else cx,
        H / 2 if cy is None else cy, near, T)
    back = T.zeros(3, device=u.device) if back is None else back.to(u.dtype)
    if u.device.type == 'cpu' and not slow:
        if 'learn' not in _JIT:
            _JIT['learn'] = _learn()
        with T.no_grad():
            lim = (2 * (o / faint).clamp(min=1).log()).clamp(max=9)
            rx, ry = (lim * xx).sqrt(), (lim * yy).sqrt()
            ok = T.nonzero((z > near) & (u + rx > 0) & (u - rx < W) & (v
                    + ry > 0) & (v - ry < H) & (o > 2 * faint) & T.isfinite(u + v + xx + yy))[:, 0]
            ok = ok[T.argsort(z[ok])]
        img, cov = _JIT['learn'].apply(*[q[ok] for q in (u, v, ia, ib, ic, o, c)], rx[ok], ry[ok], lim[ok], W, H,
            back, faint)
        return img.view(H, W, 3), cov.view(H, W)
    with T.no_grad():
        q = pieces(u, v, z, ia, ib, ic, xx, yy, o, W, H, near, room, faint)
    if q is None or not len(q[0]):
        return back.expand(H, W, 3).clone(), T.zeros(H, W, device=u.device)
    img, cov = _JIT['blend'].apply(u, v, ia, ib, ic, o, c, *q, W, H, back)
    return img.view(H, W, 3), cov.view(H, W)


def likeness(a, b):
    """SSIM of two pictures (H x W x 3), 1 = the same structure"""
    import torch as T, torch.nn.functional as F
    k = T.arange(11, device=a.device) - 5.
    k = T.exp(-k * k / (2 * 1.5 ** 2))
    k = k / k.sum()
    m = lambda q: F.conv2d(F.conv2d(q, k.view(1, 1, 11, 1).expand(3, 1, 11, 1), groups=3),
        k.view(1, 1, 1, 11).expand(3, 1, 1, 11), groups=3)
    x, y = a.permute(2, 0, 1)[None], b.permute(2, 0, 1)[None]
    p, q = m(x), m(y)
    xx, yy, xy = m(x * x) - p * p, m(y * y) - q * q, m(x * y) - p * q
    return (((2 * p * q + 1e-4) * (2 * xy + 9e-4)) / ((p * p + q * q + 1e-4) * (xx + yy + 9e-4))).mean()


class Learner:
    """places, turns, colours spots until every photo looks right. photos: list of dict(M, f, im = uint8 tensor H x W x
    3 [, mask = H x W, 1 where nothing may be learned])"""
    def __init__(s, pts, col, photos, most=300_000, steps=7000, dev='cuda', waves_=8, seed=1, light=False, back=None):
        # back: colour of the emptiness; None = another one each time, so that nothing stays see-through
        import torch as T
        s.back = None if back is None else T.as_tensor(back, device=dev, dtype=T.float32)
        s.T, s.photos, s.most, s.steps, s.dev, s.n = T, photos, most, steps, dev, 0
        T.manual_seed(seed)
        pts = T.as_tensor(np.asarray(pts, np.float32), device=dev)
        col = T.as_tensor(np.asarray(col, np.float32), device=dev)
        cams = T.stack([p['M'][:3, 3] for p in photos])
        mid = cams.mean(0)
        s.size = float((cams - mid).norm(dim=1).max()) * 1.1 + 1e-6
        far = float((pts - mid).norm(dim=1).median())
        s.size = max(s.size, .2 * far)
        N = len(pts)
        near = T.cat([T.cdist(pts[i:i + 2000], pts).topk(4, largest=False).values[:, 1:].mean(1) for i in range(0, N,
                    2000)]).clamp(1e-4 * far, .1 * far)
        s.P = dict(x=pts.clone(), q=T.nn.functional.normalize(T.randn(N, 4, device=dev), dim=1),
            s=(near * .2).log()[:, None].repeat(1, 3), o=T.full((N,), math.log(.5 / .5), device=dev),
            c=(col - .5) / C0, h=T.zeros(N, waves_, 3, device=dev))
        s.rate = dict(x=1.6e-4 * s.size, q=1e-3, s=5e-3, o=5e-2, c=2.5e-3, h=2.5e-3 / 20)
        # clock: share of the time that is over, if time is short (train sets it)
        s.m = {k: T.zeros_like(v) for k, v in s.P.items()}
        s.v = {k: T.zeros_like(v) for k, v in s.P.items()}
        s.age = T.zeros(N, device=dev)
        s.light = T.zeros(len(photos), 3, device=dev) if light else None
        s.lm, s.lv = (T.zeros_like(s.light), T.zeros_like(s.light)) if light else (None, None)
        s.finest = None
        s.order = []
        s.clock = s.t = 0.

    def eff(s, P, which=None):
        """no spot finer than what the nearest photo could see (Mip-Splatting): otherwise spikes appear as soon as our
        camera comes nearer"""
        if s.finest is None:
            return P
        T = s.T
        a = T.exp(2 * P['s'])
        b = a + (s.finest if which is None else s.finest[which])[:, None] ** 2
        o = T.sigmoid(P['o']) * (a / b).prod(1).sqrt()
        o = o.clamp(1e-6, 1 - 1e-6)
        return dict(P, s=.5 * T.log(b), o=T.log(o / (1 - o)))

    def seen(s, M, f, W, H, cx, cy):
        """the spots that can touch this photo: only they learn from it (half of the time saved)"""
        T = s.T
        with T.no_grad():
            q = (s.P['x'] - M[:3, 3]) @ M[:3, :3]
            z = -q[:, 2]
            w = z.clamp(min=.02)
            u, v = cx + f * q[:, 0] / w, cy - f * q[:, 1] / w
            r = 5 * f * (T.exp(2 * s.P['s'].max(1).values) + s.finest ** 2).sqrt() / w + 2
            return T.nonzero((z > .02) & (u + r > 0) & (u - r < W) & (v + r > 0) & (v - r < H))[:, 0]

    def reach(s):
        T = s.T
        with T.no_grad():
            best = T.full((len(s.P['x']),), 1e9, device=s.dev)
            for p in s.photos:
                q = (s.P['x'] - p['M'][:3, 3]) @ p['M'][:3, :3]
                z = -q[:, 2]
                H, W = p['im'].shape[:2]
                inside = (z > .02) & ((q[:, 0] / z * p['f']).abs() < .55 * W) & ((q[:,
                            1] / z * p['f']).abs() < .55 * H)
                best = T.where(inside, T.minimum(best, z / p['f']), best)
            s.finest = T.where(best < 1e8, best,
                T.full_like(best, float(best[best < 1e8].median()) if (best < 1e8).any() else 1e-3)) * .35

    def photo(s, i, part):
        p = s.photos[i]
        im = p['im'].to(s.dev).float() / 255
        f, m = p['f'], p.get('mask')
        if part > 1:
            im = s.T.nn.functional.avg_pool2d(im.permute(2, 0, 1)[None], part)[0].permute(1, 2, 0)
            f = f / part
            m = None if m is None else s.T.nn.functional.max_pool2d(m.to(s.dev).float()[None, None], part)[0, 0]
        return p['M'], f, im, p.get('cx', p['im'].shape[1] / 2) / part, p.get('cy', p['im'].shape[0] / 2) / part, m

    def step(s):
        T = s.T
        t = s.t = max(s.n / s.steps, s.clock)
        part = 2 if t < .2 else 1
        if not s.order:
            s.order = T.randperm(len(s.photos)).tolist()
        if s.n % 250 == 0:
            s.reach()
        i = s.order.pop()
        M, f, im, cx, cy, m = s.photo(i, part)
        H, W = im.shape[:2]
        a = s.seen(M, f, W, H, cx, cy)
        s.n += 1
        if not len(a):
            return 0.
        P = {k: v[a].requires_grad_() for k, v in s.P.items()}
        g = s.light[i].detach().requires_grad_() if s.light is not None else None
        out, _ = look(s.eff(P, a), M, f, W, H, cx, cy, back=T.rand(3, device=s.dev) if s.back is None else s.back,
            faint=.004)
        out = out * T.exp(g) if g is not None else out
        if m is not None:
            k = (1 - m.to(s.dev).float())[:, :, None]
            out, im = out * k, im * k
        loss = .8 * (out - im).abs().mean() + .2 * (1 - likeness(out,
                im)) + .01 * T.sigmoid(P['o']).mean() + .01 * T.exp(P['s']).mean() / s.size
        loss.backward()
        s.age[a] += 1
        with T.no_grad():
            rate = dict(s.rate)
            rate['x'] = s.rate['x'] * math.exp(math.log(.01) * t)
            free = None if s.n > 1000 else 0
            for k, p in P.items():
                if p.grad is None or k == 'h' and free == 0:
                    continue
                if 'adam' in _JIT and p.device.type == 'cpu':
                    s.P[k] = s.P[k].contiguous()
                    _JIT['adam'](*[q.contiguous().view(-1).numpy() for q in (s.P[k], p.grad, s.m[k], s.v[k])],
                        s.age.numpy(), a.numpy(), np.float32(rate[k]))
                    continue
                d = T.nan_to_num(p.grad)
                m1, v1 = s.m[k][a] * .9 + d * .1, s.v[k][a] * .999 + d * d * .001
                s.m[k][a], s.v[k][a] = m1, v1
                n = s.age[a].view(-1, *[1] * (d.dim() - 1))
                s.P[k][a] -= rate[k] * (m1 / (1 - .9 ** n)) / ((v1 / (1 - .999 ** n)).sqrt() + 1e-15)
            if g is not None:
                d = T.zeros_like(s.light)
                d[i] = g.grad
                s.lm.mul_(.9).add_(d, alpha=.1)
                s.lv.mul_(.99).addcmul_(d, d, value=.01)
                s.light = s.light - 2e-3 * s.lm / (s.lv.sqrt() + 1e-10)
                s.light = s.light - s.light.mean(0)
            if t < .85:  # nearly invisible spots wander about until they are needed somewhere
                w = T.nonzero(s.P['o'] < -2.75)[:, 0]
                if len(w):
                    e = T.randn(len(w), 3,
                        device=s.dev) * T.exp(2 * s.P['s'][w]) * T.sigmoid(-100 * (T.sigmoid(s.P['o'][w]) - .005))[:,
                        None] * 5e5 * rate['x']
                    s.P['x'][w] += (turning(s.P['q'][w]) @ e[:, :, None])[:, :, 0].clamp(-.05 * s.size, .05 * s.size)
            if s.n % 100 == 0 and s.n >= 300 and t < .8:
                s.renew()
        return float(loss.detach())

    def renew(s):
        """spots that nobody sees are put where much is seen; and new ones, so many each time that the limit is reached
        when 45 % of the way is done"""
        T = s.T
        o = T.sigmoid(s.P['o'])
        dead = T.nonzero(o < .005)[:, 0]
        live = o.clone()
        live[dead] = 0
        N = len(o)
        rounds = max(1., (.45 - s.t) * s.n / max(s.t, 1e-3) / 100)
        new = min(s.most, int(N * min(1.3, max(1.02, (s.most / N) ** (1 / rounds)))) + 1) - N
        many = len(dead) + max(new, 0)
        if not many or not float(live.sum()) > 0:
            return
        src = T.multinomial(live / live.sum(), many, replacement=True)
        times = T.bincount(src, minlength=N)
        k = T.nonzero(times)[:, 0]
        r = times[k] + 1
        a = o[k].clamp(max=1 - 1e-5)
        b = 1 - (1 - a) ** (1 / r)
        den = T.zeros_like(b)
        top = int(r.max().clamp(max=12))
        c = T.ones_like(b)
        # so that several thin spots in one place look like the one that stood there
        for i in range(1, top + 1):
            c = c * (r - i + 1).clamp(min=0) / i
            den = den + c * (-1) ** (i + 1) * b ** i / math.sqrt(i)
        grow = (a / den.clamp(min=1e-6)).clamp(.5, 1.5)
        s.P['o'][k] = T.log(b.clamp(1e-6, 1 - 1e-6) / (1 - b.clamp(1e-6, 1 - 1e-6)))
        s.P['s'][k] += T.log(grow)[:, None]
        for q in s.P:
            s.P[q][dead] = s.P[q][src[:len(dead)]]
        for q in (s.m, s.v):
            for j in q:
                q[j][dead] = 0
                q[j][k] = 0
        s.age[dead] = 0
        s.age[k] = 0
        s.finest[dead] = s.finest[src[:len(dead)]]
        if new > 0:
            e = src[len(dead):]
            for q in s.P:
                s.P[q] = T.cat([s.P[q], s.P[q][e]])
                s.m[q] = T.cat([s.m[q], T.zeros_like(s.m[q][e])])
                s.v[q] = T.cat([s.v[q], T.zeros_like(s.v[q][e])])
            s.age = T.cat([s.age, T.zeros(new, device=s.dev)])
            s.finest = T.cat([s.finest, s.finest[e]])

    def result(s):
        """what is worth keeping, as numpy"""
        T = s.T
        with T.no_grad():
            P = s.eff(s.P)
            k = T.sigmoid(P['o']) > .006
            return {q: v[k].cpu().numpy().astype(np.float32) for q, v in P.items()}


def mark(a, b, mask=None):
    """(PSNR in dB, SSIM) of two pictures 0..1"""
    import torch as T
    e = (a - b) ** 2
    e = e.mean() if mask is None else (e * (1 - mask)[:, :, None]).sum() / (3 * (1 - mask).sum().clamp(min=1))
    return float(-10 * T.log10(e + 1e-12)), float(likeness(a, b))


# ---- processor: pictures for the film


def jit():
    if 'paint' in _JIT:
        return _JIT['paint']
    import numba as nb
    @nb.njit(parallel=True, fastmath=True, cache=True)
    def paint(u, v, z, ia, ib, ic, rx, ry, o, c, W, H, tile):
        nx, ny = (W + tile - 1) // tile, (H + tile - 1) // tile
        n = len(u)
        count = np.zeros(nx * ny + 1, np.int64)
        for i in range(n):
            for ty in range(max(0, int((v[i] - ry[i]) // tile)), min(ny - 1, int((v[i] + ry[i]) // tile)) + 1):
                for tx in range(max(0, int((u[i] - rx[i]) // tile)), min(nx - 1, int((u[i] + rx[i]) // tile)) + 1):
                    count[ty * nx + tx + 1] += 1
        for i in range(nx * ny):
            count[i + 1] += count[i]
        lst = np.empty(count[-1], np.int32)
        at = count.copy()
        for i in range(n):
            for ty in range(max(0, int((v[i] - ry[i]) // tile)), min(ny - 1, int((v[i] + ry[i]) // tile)) + 1):
                for tx in range(max(0, int((u[i] - rx[i]) // tile)), min(nx - 1, int((u[i] + rx[i]) // tile)) + 1):
                    lst[at[ty * nx + tx]] = i
                    at[ty * nx + tx] += 1
        img, thr, dep = np.zeros((H, W, 3), np.float32), np.ones((H, W), np.float32), np.zeros((H, W), np.float32)
        for q in nb.prange(nx * ny):
            X0, Y0 = (q % nx) * tile, (q // nx) * tile
            X1, Y1 = min(W, X0 + tile), min(H, Y0 + tile)
            left = (X1 - X0) * (Y1 - Y0)
            for j in range(count[q], count[q + 1]):
                if left <= 0:
                    break
                i = lst[j]
                x0, x1, y0, y1 = max(X0, int(np.floor(u[i] - rx[i]))), min(X1, int(np.ceil(u[i] + rx[i]))), max(Y0,
                    int(np.floor(v[i] - ry[i]))), min(Y1, int(np.ceil(v[i] + ry[i])))
                for y in range(y0, y1):
                    dy = y + np.float32(.5) - v[i]
                    for x in range(x0, x1):
                        t = thr[y, x]
                        if t < .001:
                            continue
                        dx = x + np.float32(.5) - u[i]
                        e = ia[i] * dx * dx + 2 * ib[i] * dx * dy + ic[i] * dy * dy
                        if e >= 9:
                            continue
                        a = o[i] * np.exp(np.float32(-.5) * e)
                        if a < .002:
                            continue
                        a = min(a, np.float32(.9999))
                        w = a * t
                        img[y, x, 0] += w * c[i, 0]
                        img[y, x, 1] += w * c[i, 1]
                        img[y, x, 2] += w * c[i, 2]
                        thr[y, x] = t * (1 - a)
                        if t >= .5 and thr[y, x] < .5:
                            dep[y, x] = z[i]
                        if thr[y, x] < .001:
                            left -= 1
        return img, thr, dep
    _JIT['paint'] = paint
    return paint


def picture(S, M, f, W, H, cx=None, cy=None, near=None, tile=48):
    """(screen colours H x W x 3, cover, distance at which half is covered), numpy, all threads that numba may use"""
    near = .003 * float(np.median(np.linalg.norm(S['x'][::101] - np.asarray(M)[:3, 3],
                axis=1))) if near is None else near
    u, v, z, (ia, ib, ic), (xx, yy), o, c = onto_picture(S, np.asarray(M, np.float32), np.float32(f),
        np.float32(W / 2 if cx is None else cx), np.float32(H / 2 if cy is None else cy), near)
    rx, ry = 3 * np.sqrt(xx), 3 * np.sqrt(yy)
    ok = np.flatnonzero((z > near) & (u + rx > 0) & (u - rx < W) & (v
            + ry > 0) & (v - ry < H) & (o > .004) & np.isfinite(u + v + xx + yy))
    ok = ok[np.argsort(z[ok], kind='stable')]
    g = lambda a: np.ascontiguousarray(a[ok], np.float32)
    img, thr, dep = jit()(g(u), g(v), g(z), g(ia), g(ib), g(ic), g(rx), g(ry), g(o), g(np.maximum(c, 0)), W, H, tile)
    return img, 1 - thr, dep


# ---- commands
def straight(J, folder, width):
    """the photos without the bending of the lens, at most `width` wide: [(number, M, f, picture, mask of what the lens
    did not show)]"""
    import cv2
    from camfile import Cam
    c = Cam(J)
    k = min(1., width / c.W)
    W, H = int(round(c.W * k / 2)) * 2, int(round(c.H * k / 2)) * 2
    f = c.f * W / c.W
    x, y = np.meshgrid((np.arange(W) + .5 - W / 2) / f, -(np.arange(H) + .5 - H / 2) / f)
    a, b = c.bend(x, y)
    mx, my = (c.W / 2 + c.f * a - .5).astype(np.float32), (c.H / 2 - c.f * b - .5).astype(np.float32)
    out = []
    lost = ((mx < 0) | (my < 0) | (mx > c.W - 1) | (my > c.H - 1)).astype(np.float32)
    for q, M in zip(c.frames, c.M):
        p = '%s/pictures/%06d.jpg' % (folder, q)
        im = cv2.imread(p)
        if im is None:
            continue
        s = c.W / W
        im = cv2.GaussianBlur(im, (0, 0), .45 * s) if s > 1.3 else im
        out.append((int(q), M, f,
                cv2.cvtColor(cv2.remap(im, mx, my, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE),
                    cv2.COLOR_BGR2RGB), lost))
    return out


def sprinkle(X, C, A, n, seed=2):
    """plain walls give no points to begin with: spots at random along the looks of the photos, in the colour that the
    photo has there, at .25 to 1.3 times the usual distance. Wrong ones fade, right ones stay"""
    if n <= 0:
        return X, C
    r = np.random.default_rng(seed)
    P, K = [X], [C]
    m = n // len(A) + 1
    for _, M, f, im, lost in A:
        z = -((X - M[:3, 3]) @ M[:3, :3])[:, 2]
        z = z[z > 0]
        far = float(np.median(z)) if len(z) > 20 else 3.
        H, W = im.shape[:2]
        u, v = r.uniform(0, W, m), r.uniform(0, H, m)
        d = far * r.uniform(.25, 1.3, m)
        q = np.stack([(u - W / 2) / f * d, -(v - H / 2) / f * d, -d], 1)
        P.append(q @ M[:3, :3].T + M[:3, 3])
        K.append(im[v.astype(int), u.astype(int)] / 255.)
    return np.concatenate(P), np.concatenate(K)


def train(folder, out, minutes=20., most=120_000, width=480, gb=6., steps=15000, light=False, card=False, threads=6,
    say=print):
    import torch as T, cv2
    if card:
        T.cuda.set_per_process_memory_fraction(min(1., gb / (T.cuda.get_device_properties(0).total_memory / 2 ** 30)))
    else:
        import numba
        T.set_num_threads(threads)
        numba.set_num_threads(min(threads, numba.config.NUMBA_NUM_THREADS))
    dev = 'cuda' if card else 'cpu'
    J = json.load(open(folder + '/camera.json'))
    if J.get('jumps'):
        sys.exit(
            'scan says that these cameras are WRONG (the way jumps at picture %s): nothing good can come out of it. '
            'More pictures, smaller steps, more things with patterns in view' % J[
                'jumps'][:5])
    A = straight(J, folder, width)
    import scan
    v, _ = scan.read_ply(folder + '/points.ply')
    X = np.stack([v['x'], v['y'], v['z']], 1)
    C = np.stack([v['red'], v['green'], v['blue']], 1) / 255.
    far = np.linalg.norm(X - np.median(X, 0), axis=1)
    k = far < np.percentile(far, 99.5)
    unit = 3 / float(np.median([np.median(np.linalg.norm(X[k] - q[1][:3, 3], axis=1)) for q in A]))
    X = X * unit
    A = [(q[0], np.block([[q[1][:3, :3], q[1][:3, 3:] * unit], [np.array([[0, 0, 0, 1.]])]]), *q[2:]) for q in A]
    X, C = X[k], C[k]
    if len(X) > most // 2:  # a network gives millions: they would fill the memory, and spots multiply by themselves
        i = np.random.default_rng(3).permutation(len(X))[:most // 2]
        X, C = X[i], C[i]
    X, C = sprinkle(X, C, [q for i, q in enumerate(A) if i % 8 != 4], min(30000, most // 4) - len(X))
    mk = lambda q: dict(M=T.as_tensor(np.float32(q[1]), device=dev), f=float(q[2]), im=T.as_tensor(q[3]),
        **(dict(mask=T.as_tensor(q[4])) if q[4].any() else {}))
    photos, kept = [mk(q) for i, q in enumerate(A) if i % 8 != 4], [mk(q) for i, q in enumerate(A) if i % 8 == 4]
    L = Learner(X, C, photos, most, steps, dev, light=light)
    t0 = time.time()
    say('%d photos to learn from, %d kept aside, %d x %d, %d points to begin with, %s' % (len(photos), len(kept),
            A[0][3].shape[1], A[0][3].shape[0], len(X), dev), flush=True)
    last = []

    def exam():
        R = []
        P = L.eff(L.P)
        with T.no_grad():
            for p in kept:
                H, W = p['im'].shape[:2]
                o, _ = look(P, p['M'], p['f'], W, H)
                a, b = o.clamp(0, 1), p['im'].to(dev).float() / 255
                g = ((a * b).mean((0, 1)) / (a * a).mean((0, 1)).clamp(min=1e-6)) if light else 1.
                R.append((*mark((a * g).clamp(0, 1), b, p['mask'].to(dev) if 'mask' in p else None), a, b))
        return R
    # an empty file OUT.ply.stop ends it in order, with the result so far
    while L.n < steps and time.time() - t0 < minutes * 60 and not os.path.exists(out + '.stop'):
        L.clock = (time.time() - t0) / (minutes * 60)
        last.append(L.step())
        if L.n in (200, 1000) or L.n % 2000 == 0:
            R = exam()
            say('  step %5d  %5.1f min  %6d spots  loss %.4f  kept photos: %.2f dB, likeness %.3f%s' % (L.n,
                    (time.time() - t0) / 60, len(L.P['x']), np.mean(last[-200:]), np.mean([r[0] for r in R]),
                    np.mean([r[1] for r in R]),
                    '  card %.1f GB' % (T.cuda.max_memory_allocated() / 2 ** 30) if dev == 'cuda' else ''),
                flush=True)
    R = exam()
    S = L.result()
    S['x'] = S['x'] / np.float32(unit)
    S['s'] = S['s'] - np.float32(math.log(unit))
    save(out, S)
    d, l = np.mean([r[0] for r in R]), np.mean([r[1] for r in R])
    k = np.argsort([r[0] for r in R])
    pick = [int(k[0]), int(k[len(k) // 2]), int(k[-1])] if len(k) > 2 else list(range(len(k)))
    cell = lambda q: (q.cpu().numpy() * 255 + .5).astype(np.uint8)[:, :, ::-1]
    cv2.imwrite(os.path.splitext(out)[0] + '_exam.jpg',
        np.vstack([np.hstack([cell(R[i][3]) for i in pick]), np.hstack([cell(R[i][2]) for i in pick])]), [1, 92])
    json.dump(dict(db=float(d), likeness=float(l), each=[[float(r[0]), float(r[1])] for r in R], spots=len(S['x']),
            steps=L.n, minutes=(time.time() - t0) / 60, width=width), open(os.path.splitext(out)[0] + '.json', 'w'))
    word = 'VERY GOOD' if d > 29 else 'GOOD' if d > 25.5 else 'USABLE near the way of the camera' if d > 22 else 'WEAK'
    say(
        '%s: photos it never saw are met with %.2f dB, likeness %.3f (worst %.2f dB). %d spots, %d steps, %.1f '
        'minutes, %.0f MB: %s' % (
            word, d, l, min(r[0] for r in R), len(S['x']), L.n, (time.time() - t0) / 60, os.path.getsize(out) / 1e6,
            out), flush=True)
    return d, l


def camera(scene, path, first=None, last=None):
    """inside Blender: the way of the active camera, picture by picture"""
    c = scene.camera
    r = scene.render
    W, H = r.resolution_x, r.resolution_y
    a, b = first or scene.frame_start, last or scene.frame_end
    F, M, f = [], [], None
    for k in range(a, b + 1):
        scene.frame_set(k)
        F.append(k)
        M.append([list(q) for q in c.matrix_world.normalized()])
        d = c.data
        wide = d.sensor_fit == 'VERTICAL' or d.sensor_fit == 'AUTO' and H > W
        f = d.lens / (d.sensor_height if d.sensor_fit == 'VERTICAL' else d.sensor_width) * (H if wide else W)
        assert abs(d.shift_x) + abs(d.shift_y) < 1e-6, 'a shifted lens is not supported'
    json.dump(dict(kind='placed', width=W, height=H, fps=r.fps / r.fps_base, first=0, n=b - a + 1, focal_px=f,
            lens_mm=f / W * 36, k1=0., k2=0., points=[], frames=F, matrix=M), open(path, 'w'))
    return path


def shoot(ply, cam, out, frames=None, width=None, exr=False, blur=0, shutter=.5):
    import cv2
    from camfile import Cam
    c = Cam(cam)
    S = load(ply)
    W = int(width or c.W)
    H = int(round(c.H * W / c.W / 2)) * 2
    f = c.f * W / c.W
    os.makedirs(out, exist_ok=True)
    K = [k for k in c.frames if frames is None or frames[0] <= k <= frames[1]]
    t0 = time.time()
    lin = lambda x: np.where(x <= .04045, x / 12.92, ((np.maximum(x, 0) + .055) / 1.055) ** 2.4)
    for k in K:
        sub = [k + shutter * ((j + .5) / blur - .5) for j in range(blur)] if blur > 1 else [k]
        A = 0
        for q in sub:
            im, co, de = picture(S, c.at(q), f, W, H)
            A = A + np.dstack([lin(im), co])
        A = (A / len(sub)).astype(np.float32)
        if exr:
            import OpenEXR
            OpenEXR.File({'compression': OpenEXR.ZIP_COMPRESSION, 'type': OpenEXR.scanlineimage},
                {'RGBA': A.astype(np.float16).copy(order='C'),
                    'Z': np.where(de > 0, de, 1e10).astype(np.float32)}).write('%s/%04d.exr' % (out, k))
        else:
            x = A[:, :, :3]
            x = np.where(x <= .0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)
            cv2.imwrite('%s/%04d.png' % (out, k), (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)[:, :, ::-1])
    print('%d pictures of %d x %d, %.1f s each, %d spots, covered %.1f %% of the last one: %s' % (len(K), W, H,
            (time.time() - t0) / max(len(K), 1), len(S['x']), 100 * co.mean(), out))


def metres(ply, folder, place, out):
    import scan
    A, B = json.load(open(folder + '/camera.json')), json.load(open(place))
    both = sorted(set(A['frames']) & set(B['frames']))
    q = lambda J: np.array([J['matrix'][J['frames'].index(k)] for k in both], float)
    s, R, t = scan.align(q(A), q(B))
    save(out, move(load(ply), s, R, t))
    print('1 unit = %.4f m, %s' % (s, out))


def floor_below(S, near=6.):
    """how deep the floor lies below the start (place z up, start at 0), and how sure: the level, .4 to 3.5 m below, on
    which most of what one sees from above lies flat"""
    x, a = S['x'], 1 / (1 + np.exp(-S['o']))
    r = np.linalg.norm(x[:, :2], axis=1)
    k = (r > .5) & (r < near) & (x[:, 2] < -.4) & (x[:, 2] > -3.5) & (a > .3)
    if k.sum() < 50:
        return None, 0.
    e = np.sort(np.exp(S['s'][k]), 1)
    # its area as seen from above, every square of 20 cm counts once: ten spots on one leaf are not a floor
    lie = np.abs(np.take_along_axis(turning(S['q'][k])[:, 2], np.argmin(S['s'][k], 1)[:, None], 1))[:, 0]
    w = lie * np.minimum(e[:, 1] * e[:, 2], .02) + 1e-6
    z = x[k, 2]
    cell = np.floor(x[k, :2] / .2).astype(int) @ (1, 1000)
    best = (0., None)
    for h in np.arange(-3.5, -.4, .02):
        m = np.abs(z - h) < .06
        n = len(np.unique(cell[m & (w > 1e-5)]))
        if n > best[0]:
            best = (n, h)
    m = np.abs(z - best[1]) < .06
    return -float(np.average(z[m], weights=w[m])), float(best[0] * .04 / (math.pi * (near ** 2 - .25)))


def world(ply, out, floor='auto', size=1., turn=0.):
    S = move(load(ply), size, [[1, 0, 0], [0, 0, 1], [0, -1, 0]])
    if floor == 'auto':
        deep, share = floor_below(S)
        if deep is None or share < .05:
            sys.exit('NO FLOOR found below the start: say it with --floor METRES (a person looks from about 1.5)')
        print('floor %.2f m below the start, seen on %.0f %% of the ground around it%s' % (deep, 100 * share,
                '' if 1 < deep < 2 else '. A person looks from about 1.5 m: does --size %.2f make the doors right?' % (
                    1.5 / deep)))
    else:
        deep = float(floor)
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    save(out, move(S, 1., [[c, -s, 0], [s, c, 0], [0, 0, 1]], (0, 0, deep)))
    M = np.eye(4)
    M[:3, :3] = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ [[1, 0, 0], [0, 0, -1], [0, 1, 0]]
    M[2, 3] = deep
    q = out.rsplit('.', 1)[0] + '_start.json'
    json.dump(dict(kind='placed', width=1920, height=1080, fps=24, first=0, n=1, focal_px=1280., lens_mm=24., k1=0.,
            k2=0., points=[], frames=[1], matrix=[M.tolist()]), open(q, 'w'))
    print('%d spots: %s. Look: splats shoot %s %s FOLDER. Such worlds hold within .5 to 1.5 m of the start' % (
            len(S['x']), out, out, q))


def cut(ply, out, box, keep=True):
    S = load(ply)
    b = np.array(box, float).reshape(2, 3)
    k = ((S['x'] > b.min(0)) & (S['x'] < b.max(0))).all(1) == keep
    save(out, {q: v[k] for q, v in S.items()})
    print('%d of %d spots: %s' % (k.sum(), len(k), out))


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
    if not A or A[0] not in ('train', 'shoot', 'metres', 'world', 'cut', 'page'):
        sys.exit(__doc__)
    if A[0] == 'train':
        train(A[1].rstrip('/'), A[2], float(opt('--minutes', 20)), int(opt('--most', 120000)),
            int(opt('--width', 480)), float(opt('--gb', 6)), int(opt('--steps', 15000)), '--light' in A,
            '--card' in A, int(opt('--threads', 6)))
    elif A[0] == 'shoot':
        fr = opt('--frames')
        fr = None if not fr else [int(q) for q in (fr.split('-') if '-' in fr else (fr, fr))]
        shoot(A[1], A[2], A[3], fr, opt('--width'), '--exr' in A, int(opt('--blur', 0)))
    elif A[0] == 'metres':
        metres(*A[1:5])
    elif A[0] == 'world':
        world(A[1], A[2], opt('--floor', 'auto'), float(opt('--size', 1)), float(opt('--turn', 0)))
    elif A[0] == 'cut':
        cut(A[1], A[2], [float(q) for q in opt('--box').split(',')], '--not' not in A)
    else:
        import splat_page
        v = lambda n: [float(q) for q in opt(n).split(',')]
        free = [a for i, a in enumerate(A) if i and not a.startswith('--') and A[i - 1] not in ('--at', '--to',
                '--most')]
        splat_page.page(free[0], free[1], v('--at'), v('--to'), free[2] if len(free) > 2 else 'The place',
            int(opt('--most', 0)))
