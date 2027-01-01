"""One photo becomes a place with the distance of everything in metres, the lens, the floor and the camera height.

    python kit.py run photo3d read PHOTO [PHOTO ...] --out FOLDER [--lens 26] [--known x1,y1,x2,y2,METRES]
          FOLDER/<name>/ photo.png, depth.npy (metres straight ahead, inf = sky), camera.json (lens, camera matrix for
          Blender with the floor at z = 0), page.jpg: the photo with a grid of one metre on the floor and a person of
          1.75 m. LOOK AT IT
          --lens   if it is known, as on a picture 36 mm wide (main camera of a phone 24 to 28, stands in the photo's
                   data): better than letting it guess, it guesses 9 to 25 % too wide
          --known  one length in the photo, in pixels from the top left (door 2.03 high, letter sheet .279, stove .76
                   wide): makes the metres right. Without it the SHAPE is right to 1 to 3 %, the SIZE may be off by a
                   quarter. Take a long one, a quarter of the picture or more
          --check depth.npy      a true depth picture: prints how wrong it is
    python kit.py run photo3d place CAMERA.json PLACE.json --t 5 [--known ...]
          a clip that solve has solved gets up, ground and metres from ONE of its pictures, without reading pixels by
          hand (instead of place set)
    python kit.py run photo3d layers FOLDER/<name> --move .06 [--width 3840]
          gets a photo ready for a small camera move: cuts it where near things stand before far ones and paints the few
          pixels that the move will uncover
          --move   how far the camera will travel in metres. It prints how wide the uncovered strips get: below 40
                   pixels in 4K they stay clean, above 80 the paint shows

Afterwards in Blender: photo_in_blender.
`read` and `place` need an NVIDIA card (3 GB): 20 to 30 s to start, the very first time 90, then 1 to 4 s a photo: give
several photos to one start. `layers` runs on the processor.
MoGe-3 (Microsoft Research and University of Science and Technology of China): code MIT; trained file CC BY-NC-SA 4.0,
so only for films that earn nothing, and name it in the description.
"""

# kit: runs=torch needs=moge card=yes test=test_photo3d from=moge

import sys, os, json, math, time, argparse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

os.environ.setdefault('OPENCV_IO_ENABLE_OPENEXR', '1')
import builtins, functools
import numpy as np, cv2

print = functools.partial(builtins.print, flush=True)


def net():
    """the code of MoGe and its trained file out of the store; what it computes on the way stays there too"""
    root = moviekit.store('moge')
    for p in (root + '/src', root):
        if os.path.isdir(p + '/moge') and p not in sys.path:
            sys.path.insert(0, p)
            break
    cache = moviekit.temp('moge')
    for k, v in (('HF_HUB_OFFLINE', '1'), ('TRITON_HOME', cache), ('TORCH_HOME', cache),
        ('FLEX_GEMM_AUTOTUNE_CACHE_PATH', cache + '/autotune_cache.json')):
        os.environ.setdefault(k, v)
    return moviekit.store('moge', 'moge-3-vitl.pt')


def imread(p):
    a = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR)
    assert a is not None, 'cannot read ' + p
    return a


def imwrite(p, a):
    cv2.imencode(os.path.splitext(p)[1], a, [cv2.IMWRITE_JPEG_QUALITY, 93] if p.endswith('jpg') else [])[1].tofile(p)


class Eye:
    def __init__(s):
        weights = net()
        import torch
        s.t = torch
        try:
            import flex_gemm
            flex_gemm.config.AUTOTUNE_MODE = 'never'
        except Exception as e:
            print('without fine detail (flex_gemm missing: %s)' % e)
        from moge.model.v3 import MoGeModel
        s.m = MoGeModel.from_pretrained(weights).to('cuda').eval()

    def look(s, bgr, lens=None, most=2600):
        h, w = bgr.shape[:2]
        k = min(1.0, most / max(h, w))
        im = cv2.resize(bgr, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA) if k < 1 else bgr
        t = s.t.tensor(im[..., ::-1].copy() / 255.0, dtype=s.t.float32, device='cuda').permute(2, 0, 1)
        o = s.m.infer(t, fov_x=None, refine_steps=3, use_fp16=True)
        # K counts in picture widths
        d = o['depth'].float().cpu().numpy()
        K = o['intrinsics'].float().cpu().numpy()
        d[~o['mask'].cpu().numpy()] = np.inf
        g = float(K[0, 0]) * 36
        # a known lens: keep the shape it sees and stretch it. Telling the net the lens (fov_x) made the shape three
        # times worse (kitchen: half within 4.2 instead of 1.35 %)
        return im, d * (lens / g if lens else 1), lens or g, g


def points(d, lens):
    """camera space as in Blender: x right, y up, z towards the one who looks"""
    h, w = d.shape
    f = lens / 36 * w
    x, y = np.meshgrid((np.arange(w) + .5 - w / 2) / f, (np.arange(h) + .5 - h / 2) / f)
    return np.stack([x * d, -y * d, -d], -1)


def level(d, lens):
    """finds what is up and where the floor lies: flat things look up, walls stand upright. Returns up (camera space),
    flats [(height below the camera, square metres)], share of the picture that agrees"""
    h, w = d.shape
    k = max(1, round(w / 640))
    q = d[k // 2::k, k // 2::k].astype(np.float32)
    q[~np.isfinite(q)] = np.nan
    hh, ww = q.shape
    f = lens / 36 * ww
    y, x = np.mgrid[0:hh, 0:ww]
    P = np.stack([(x + .5 - ww / 2) / f * q, -(y + .5 - hh / 2) / f * q, -q], -1)
    r = 2
    a, b = P[r:-r, 2 * r:] - P[r:-r, :-2 * r], P[:-2 * r, r:-r] - P[2 * r:, r:-r]
    n = np.cross(a, b)
    area = np.linalg.norm(n, axis=-1) / (2 * r) ** 2
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)
    p = P[r:-r, r:-r]
    z = -p[..., 2]
    jump = np.maximum(np.linalg.norm(a, axis=-1), np.linalg.norm(b, axis=-1)) > .12 * z
    ok = np.isfinite(n).all(-1) & np.isfinite(area) & np.isfinite(p).all(-1) & ~jump
    N, W, Q = n[ok], np.minimum(area[ok], np.nanpercentile(area[ok], 99)), p[ok]
    W = np.sqrt(W)
    best = None
    for tilt in (-50, -30, -15, 0, 15, 30):  # tilt = how far the camera looks down (minus) or up
        u = np.array([0, math.cos(math.radians(tilt)), -math.sin(math.radians(tilt))])
        for c in (30, 20, 12, 8, 6, 5):
            co = N @ u
            F, V = co > math.cos(math.radians(c)), np.abs(co) < math.sin(math.radians(c))
            m = np.einsum('i,ij,ik->jk', W * V, N, N) - np.einsum('i,ij,ik->jk', W * F, N, N)
            e, v = np.linalg.eigh(m)
            g = v[:, 0]
            g = g if g @ u > 0 else -g
            if g @ u < .8:
                break
            u = g
        s = float((W * F).sum() * 1.5 + (W * V).sum()) / float(W.sum())
        if (W * F).sum() > .01 * W.sum() and (best is None or s > best[0]):
            best = (s, u)
    if best is None:
        return np.array([0., 1, 0]), [], 0.0
    s, u = best
    F = N @ u > math.cos(math.radians(9))
    H = Q[F] @ u
    A = area[ok][F]
    zz = -Q[F][:, 2]
    bins = {}
    lo, hi = np.percentile(H, [.5, 99.5])
    st = max(.01, .006 * float(np.median(zz)))
    hist, ed = np.histogram(H, np.arange(lo - 5 * st, hi + 6 * st, st), weights=A)
    sm = np.convolve(hist, [.25, .5, 1, .5, .25], 'same')
    flats = []
    while len(flats) < 6 and sm.max() > .02 * max(hist.sum(), 1e-9):
        i = int(sm.argmax())
        near = np.abs(H - (ed[i] + st / 2)) < 2.5 * st
        flats.append((float(-np.average(H[near], weights=A[near])), float(A[near].sum()), float(near.sum() / F.size)))
        sm[max(0, i - 4):i + 5] = 0
    return u, sorted(flats, key=lambda t: -t[0]), min(1.0, s / 1.3)


def matrix(u, high):
    """Blender's camera matrix: floor at z = 0, camera above 0, 0, looks along +y"""
    f = np.array([0, 0, -1.])
    y = f - (f @ u) * u
    y /= np.linalg.norm(y)
    x = np.cross(y, u)
    R = np.stack([x, y, u])
    M = np.eye(4)
    M[:3, :3] = R
    M[2, 3] = high
    return M


def colours(d):
    v = 1 / np.where(np.isfinite(d), d, 1e9)
    a, b = np.percentile(v[np.isfinite(d)], [1, 99]) if np.isfinite(d).any() else (0, 1)
    c = cv2.applyColorMap((np.clip((v - a) / max(b - a, 1e-9), 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_TURBO)
    c[~np.isfinite(d)] = 40
    return c


def put(im, t, p, s=.6):
    cv2.putText(im, t, p, 0, s, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(im, t, p, 0, s, (255, 255, 255), 1, cv2.LINE_AA)


def page(im, d, J, out):
    """the photo with a grid of one metre on the floor and a person of 1.75 m, beside it the distances as colours"""
    w = 960
    h = round(im.shape[0] * w / im.shape[1])
    a = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    c = cv2.resize(colours(d), (w, h), interpolation=cv2.INTER_AREA)
    dd = cv2.resize(d.astype(np.float32), (w, h), interpolation=cv2.INTER_NEAREST)
    f = J['lens'] / 36 * w
    M = np.array(J['matrix'])
    I = np.linalg.inv(M)
    def px(X):
        q = I[:3, :3] @ np.array(X, float) + I[:3, 3]
        return (None if q[2] > -.05 else (w / 2 + f * q[0] / -q[2], h / 2 - f * q[1] / -q[2], -q[2]))
    def line(A, B, col, hide=True, n=160):
        for t in np.linspace(0, 1, n):
            p = px(np.array(A, float) * (1 - t) + np.array(B, float) * t)
            if p and 0 <= p[0] < w and 0 <= p[1] < h and (not hide or p[2] < dd[int(p[1]), int(p[0])] * 1.06):
                cv2.circle(a, (int(p[0]), int(p[1])), 1, col, -1, cv2.LINE_AA)
    if J['floor']:
        for i in range(-12, 13):
            line((i, .3, 0), (i, 16, 0), (0, 230, 255))
            line((-12, i + 12, 0), (12, i + 12, 0), (0, 230, 255), n=900)
        fin = d[np.isfinite(d)]
        y = float(np.clip(np.median(fin), 1.5, 12))
        [line(p, q, (255, 90, 255), False) for p, q in (((0, y, 0), (0, y, 1.75)), ((-.25, y, 1.45), (.25, y, 1.45)))]
        put(a, '1.75 m, %.1f m away' % y, (10, h - 14))
    for x, y in ((.12, .5), (.35, .75), (.5, .5), (.65, .75), (.88, .5), (.5, .2)):
        u, v = int(x * w), int(y * h)
        z = dd[v, u]
        cv2.circle(c, (u, v), 3, (255, 255, 255), -1)
        put(c, 'sky' if not np.isfinite(z) else '%.2f m' % z, (min(u + 6, w - 90), v + 5), .5)
    put(a,
        'lens %.0f mm, camera %.2f m high, looks %s %.0f degrees' % (J['lens'], J['height'],
            'down' if J['down'] > 0 else 'up',
            abs(J['down'])) if J['floor'] else 'lens %.0f mm, NO FLOOR FOUND' % J['lens'], (10, 24))
    imwrite(out, np.hstack([a, c]))


def read(A):
    t0 = time.time()
    E = Eye()
    print('model ready after %.0f s' % (time.time() - t0))
    done = []
    for p in A.photo:
        t0 = time.time()
        im0 = imread(p)
        im, d, lens, g = E.look(im0, A.lens)
        o = os.path.join(A.out, os.path.splitext(os.path.basename(p))[0])
        os.makedirs(o, exist_ok=True)
        k = size(d, lens, im0.shape, A.known) if getattr(A, 'known', None) else 1
        d = d * k
        u, flats, sure = level(d, lens)
        fin = d[np.isfinite(d)]
        large = max((f[1] for f in flats), default=0)
        big = [f for f in flats if f[0] > .15 and f[2] > .003 and f[1] > .1 * large]
        high = big[0][0] if big else (flats[0][0] if flats and flats[0][0] > 0 else 1.5)
        M = matrix(u, high)
        down = math.degrees(math.asin(np.clip(-(M[:3, :3] @ [0, 0, -1])[2], -1, 1)))
        right = M[:3, :3] @ [1., 0, 0]
        roll = math.degrees(math.asin(np.clip(right[2], -1, 1)))
        J = dict(photo=os.path.abspath(p).replace(os.sep, '/'), W=im0.shape[1], H=im0.shape[0], lens=round(lens, 2),
            lens_given=bool(A.lens), lens_guessed=round(g, 2), height=round(high, 3), down=round(down, 1),
            roll=round(roll, 1), floor=bool(big), sure=round(sure, 2),
            flats=[dict(above_floor=round(high - f[0], 2), square_metres=round(f[1], 2)) for f in flats],
            near=round(float(np.percentile(fin, .5)), 2), far=round(float(np.percentile(fin, 99.5)), 2),
            sky=round(float(1 - fin.size / d.size), 3), matrix=[[round(float(v), 6) for v in r] for r in M])
        imwrite(o + '/photo.png', im0)
        np.save(o + '/depth.npy', d.astype(np.float32))
        json.dump(J, open(o + '/camera.json', 'w'), indent=1)
        page(im, d, J, o + '/page.jpg')
        done.append(o)
        print(
            '%s: lens %.1f mm%s, camera %.2f m above the floor, looks %.1f degrees down, turned %.1f; from %.2f to '
            '%.1f m; %.0f %% sky; flat things at %s; %.1f s' % (
                os.path.basename(p), lens, ' (given; it would have guessed %.1f)' % g if A.lens else ' (guessed)',
                high, down, roll, J['near'], J['far'], 100 * J['sky'],
                ', '.join('%.2f m' % f['above_floor'] for f in J['flats']) or 'none', time.time() - t0))
        if A.check:
            compare(d, np.load(A.check))
    return done


def size(d, lens, shape, known):
    """how much larger everything has to be so that the known lengths come out right (several: the middle one)"""
    h, w = d.shape
    f = lens / 36 * w
    q = []
    for k in known:
        x1, y1, x2, y2, m = [float(v) for v in k.split(',')]
        P = []
        for x, y in ((x1, y1), (x2, y2)):
            x, y = x * w / shape[1], y * h / shape[0]
            z = float(np.median(d[max(0, int(y) - 2):int(y) + 3, max(0, int(x) - 2):int(x) + 3]))
            P.append(np.array([(x - w / 2) / f * z, (h / 2 - y) / f * z, -z]))
        q.append(m / float(np.linalg.norm(P[0] - P[1])))
    if len(q) > 1:
        print('  known lengths want everything %s times as large' % ', '.join('%.3f' % v for v in q)
            + ('' if max(q) / min(q) < 1.08
                else '   <- they do not agree: is one end on something else (a spot beside the edge)?'))
    return float(np.median(q))


def place(A):
    """up, ground and metres for a solved clip from one of its pictures; the solved points say whether both agree"""
    from camfile import Cam
    import place as P
    C = Cam(A.camera)
    k = C.picture(A.t)
    im = P.picture(C, A.t)
    lens = C.f / C.W * 36
    E = Eye()
    im2, d, lens, g = E.look(im, lens)
    d = d * (size(d, lens, im.shape, A.known) if A.known else 1)
    uv, z = C.project(C.P, k)
    h, w = d.shape
    x, y = (uv[:, 0] * w / C.W).astype(int), (uv[:, 1] * h / C.H).astype(int)
    ok = (z > 0) & (x > 2) & (y > 2) & (x < w - 3) & (y < h - 3)
    m = np.array([float(np.median(d[b - 1:b + 2, a - 1:a + 2])) for a, b in zip(x[ok], y[ok])])
    r = m / z[ok]
    f = np.isfinite(r)
    r = r[f]
    s = float(np.median(r))
    off = np.abs(r / s - 1)
    print(
        '%d solved points and the depth picture: one size fits half of them within %.1f %%, nine tenths within %.1f '
        '%%%s' % (
            len(r), 100 * np.median(off), 100 * np.percentile(off, 90),
            '' if np.median(off) < .05
            else '   THEY DO NOT AGREE: wrong lens in the solve, or a scene the net misreads'))
    u, flats, sure = level(d, lens)
    large = max((q[1] for q in flats), default=0)
    big = [q for q in flats if q[0] > .15 and q[2] > .003 and q[1] > .1 * large]
    if not big:
        raise SystemExit('no ground found in this picture: take one that shows more of it (--t)')
    M = C.at(k)
    B = matrix(u, big[0][0])
    J = dict(C.J, kind='placed', matrix=[], scale=s, t=A.t)
    R = B[:3, :3] @ M[:3, :3].T
    c0 = M[:3, 3]
    o = B[:3, 3]
    for q in C.M:
        n = np.eye(4)
        n[:3, :3] = R @ q[:3, :3]
        n[:3, 3] = s * (R @ (q[:3, 3] - c0)) + o
        J['matrix'].append(n.tolist())
    J['points'] = [dict(q, xyz=(s * (R @ (np.array(q['xyz']) - c0)) + o).tolist()) for q in C.J['points']]
    json.dump(J, open(A.out, 'w'))
    print('camera %.2f m above the ground, looks %.1f degrees down; flat things at %s -> %s' % (big[0][0],
            math.degrees(math.asin(np.clip(-(B[:3, :3] @ [0, 0, -1])[2], -1, 1))),
            ', '.join('%.2f m' % (big[0][0] - q[0]) for q in flats), A.out))
    print('size %s. Check it: kit.py run place boxes %s OUT.jpg --box ...' % ('from your known length' if A.known
            else 'ONLY GUESSED (may be off by a quarter): give one --known length', A.out))
    return J


def compare(d, t):
    if d.shape != t.shape:
        t = cv2.resize(t.astype(np.float32), d.shape[::-1], interpolation=cv2.INTER_NEAREST)
    ok = np.isfinite(d) & np.isfinite(t) & (t > .05) & (t < 100)
    r = d[ok] / t[ok]
    k = float(np.median(r))
    e = np.abs(r / k - 1)
    print(
        '  against the truth: everything %.2f times as far as it is; after correcting that one number half of the '
        'picture is within %.1f %%, nine tenths within %.1f %%' % (
            k, 100 * np.median(e), 100 * np.percentile(e, 90)))
    return k, float(np.median(e))


def main():
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    S = P.add_subparsers(dest='do', required=True)
    a = S.add_parser('read')
    a.add_argument('photo', nargs='+')
    a.add_argument('--out', required=True)
    a.add_argument('--lens', type=float)
    a.add_argument('--check')
    a.add_argument('--known', action='append')
    a = S.add_parser('place')
    a.add_argument('camera')
    a.add_argument('out')
    a.add_argument('--t', type=float, required=True)
    a.add_argument('--known', action='append')
    a = S.add_parser('layers')
    a.add_argument('folder')
    a.add_argument('--move', type=float, required=True)
    a.add_argument('--width', type=int)
    A = P.parse_args()
    if A.do == 'read':
        read(A)
    elif A.do == 'place':
        place(A)
    else:
        import photo_layers
        photo_layers.make(A.folder, A.move, A.width)


if __name__ == '__main__':
    main()
