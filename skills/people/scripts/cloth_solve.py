"""Computes how the clothes and cloths prepared by cloth.py fall, outside of Blender, with the cloth library of Physika.

    python kit.py run cloth_solve TOM.npz               on the graphics card if there is one, else on the processor;
                                                        writes TOM_shirt.pc2, TOM_trousers.pc2 and TOM.json
    python kit.py run cloth_solve TOM.npz --device cpu --threads 6 --only 20      processor, the first 20 pictures only
    python kit.py run cloth_solve TOM.npz --keep 6      keeps every sixth picture for cloth_look.py

    --max 1500     seconds after which it stops by itself       --card_gb 4     how much of the card it may take

Read the last line: ALL RIGHT, or what to look at: pictures that were not solved, triangles that go through each other
or into the body, cloth stretched too far, points that jump. "Not solved exactly" in a few pictures and up to 100
pairs "into the body" sit in the creases of the lap and are not seen. Everything else: cloth_look.py finds the place.

On the card one run at a time, and NEVER kill it from outside while it works there: it ends by itself (time limit, and
a guard that looks at the memory of the card four times a second). Real fabrics in real units, contact that lets
nothing through: Physika 0.4.2 (MIT or Apache 2.0, github.com/voyager-so/physika). Its points of 12 mm are not what
one sees: the fine clothes ride on them.
"""

# kit: runs=python needs=physika card=optional test=test_cloth from=physika

import argparse, ctypes, glob, json, os, struct, sys, threading, time
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


class PC2:
    """positions of points over time in the format that Blender's Mesh Cache reads; grows picture by picture"""
    def __init__(s, file, points, first):
        s.f = open(file, 'wb')
        s.n = 0
        s.f.write(struct.pack('<12siiffi', b'POINTCACHE2\0', 1, points, float(first), 1.0, 0))
    def add(s, x):
        s.f.write(np.asarray(x, '<f4').tobytes())
        s.n += 1
    def close(s):
        s.f.seek(28)
        s.f.write(struct.pack('<i', s.n))
        s.f.close()


def read_pc2(file):
    b = open(file, 'rb').read()
    _, _, n, first, _, k = struct.unpack('<12siiffi', b[:32])
    return np.frombuffer(b, '<f4', offset=32).reshape(k, n, 3), first


# metres: how thick cloth and skin count at least. Together they keep 2.5 mm between them (real cotton: .3), which
# nobody sees and which makes the work far easier
AIR = (.002, .003)


class Guard(threading.Thread):
    """watches the memory of the graphics card four times a second. Once a run that got stuck filled the whole
    card for two and a half minutes, and two renders beside it stood still. `why` is '' as long as all is well"""
    def __init__(s, most, leave):
        super().__init__(daemon=True)
        s.why = ''
        s.end = False
        s.most, s.leave = most, leave
        s.peak = 0.0
        n = ctypes.WinDLL('nvml.dll') if os.name == 'nt' else ctypes.CDLL('libnvidia-ml.so.1')
        n.nvmlInit_v2()
        h = ctypes.c_void_p()
        n.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(h))
        class M(ctypes.Structure):
            _fields_ = [(k, ctypes.c_ulonglong) for k in ('total', 'free', 'used')]
        def ask():
            m = M()
            return (m.used / 2 ** 30, m.free / 2 ** 30) if n.nvmlDeviceGetMemoryInfo(h,
                ctypes.byref(m)) == 0 else (0.0, 99.0)
        s.ask = ask
        s.first = ask()[0]
    def run(s):
        while not s.end:
            used, free = s.ask()
            s.peak = max(s.peak, used - s.first)
            if used - s.first > s.most:
                s.why = 'the card holds %.1f GB more than at the start (allowed %.1f)' % (used - s.first, s.most)
            elif free < s.leave:
                s.why = 'only %.1f GB free on the card' % free
            time.sleep(.25)


def ride(X, T, I, B, up, soft=.7):
    """points that ride on the computed cloth X, T: on triangle I at the place B, `up` above it. The surface
    between the computed points is round, not flat (Phong tessellation). Returns places and outward directions"""
    n = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])
    N = np.zeros_like(X)
    [np.add.at(N, T[:, i], n) for i in range(3)]
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]
    C = T[I]
    P, M = X[C], N[C]
    flat = np.einsum('ij,ijk->ik', B, P)
    d = np.einsum('ijk,ijk->ij', flat[:, None] - P, M)
    y = flat - soft * np.einsum('ij,ijk->ik', B * d, M)
    m = np.einsum('ij,ijk->ik', B, M)
    m /= np.maximum(np.linalg.norm(m, axis=1), 1e-12)[:, None]
    return y + m * up[:, None], m


def box():
    """the folder of Physika; at the END of the search path, because its add-on has a cloth.py, too"""
    p = moviekit.store('physika')
    if p not in sys.path:
        sys.path.append(p)
    return p


def library():
    """the cloth library itself. Its name carries a check number that is another one in every version"""
    end = '.dll' if os.name == 'nt' else '.dylib' if sys.platform == 'darwin' else '.so'
    hits = [p for p in sorted(glob.glob(box() + '/bin/*/*physika_cloth-*')) if p.endswith(end)]
    if not hits:
        raise moviekit.Missing('the fetched Physika has no cloth library for this system (%s): %s' % (end, box()))
    from physika_cloth import Library
    return Library(hits[0])


# two fabrics that the measured list of Physika does not have; nobody measured them, they are set between its values
# chino: trousers, skirts; between its cotton (a thin shirt, 81 g/m2) and its denim (354 g/m2)
# shirt: shirts, blouses; a little heavier than its cotton
OURS = dict(
    chino=dict(density=.25, warp=4500, weft=4500, shear=95, linearity=.8, bend_warp=14e-6, bend_weft=14e-6,
        friction=.3, thickness=.55e-3),
    shirt=dict(density=.12, warp=3700, weft=2000, shear=38, linearity=.9, bend_warp=7e-6, bend_weft=4e-6, friction=.4,
        thickness=.35e-3))


def fabric(name, more=None):
    """the numbers of a fabric, by its name; more: some of them changed"""
    box()
    from physika_fabrics import FABRICS
    f = dict({**FABRICS, **OURS}[name], drag=1.0)
    f.update(more or {})
    return f


def stretched(rest, x, t, big=1):
    """how long the edges are compared with the cloth at rest: middle and the longest hundredth"""
    a = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    r = np.linalg.norm(rest[a[:, 0]] - rest[a[:, 1]], axis=1) * np.tile(np.broadcast_to(big, len(t)), 3)
    l = np.linalg.norm(x[a[:, 0]] - x[a[:, 1]], axis=1) / np.maximum(r, 1e-6)
    return float(np.median(l)), float(np.percentile(l, 99))


def main():
    a = argparse.ArgumentParser()
    a.add_argument('file')
    a.add_argument('--device')
    a.add_argument('--threads', type=int, default=6)
    a.add_argument('--only', type=int, default=0)
    a.add_argument('--max', type=float, default=1500)
    a.add_argument('--say', type=int, default=12)
    a.add_argument('--card_gb', type=float, default=4,
        help='stops when the card holds so much more than at the start')
    a.add_argument('--keep', type=int, default=0,
        help='keep every n-th picture, also those before the film, in NAME_all.npz: for cloth_look.py')
    q = a.parse_args()
    z = np.load(q.file, allow_pickle=False)
    I = json.loads(str(z['info']))
    lib = library()
    dev = q.device or ('cuda' if 'cuda' in lib.devices else 'cpu')
    rest, start, tri = z['rest'], z['start'], z['tri']
    body, target, held = z['body'], z['target'], z['held']
    n = len(rest)
    F = len(body)
    skip = I['skip']
    fps = I['fps']
    if dev not in lib.devices:
        sys.exit('no %s here: %s %s' % (dev, lib.devices, lib.trouble))
    guard = Guard(q.card_gb, 1.0) if dev == 'cuda' else None
    guard and guard.start()
    alarm = lambda: guard.why if guard else ''
    goal = start.copy()
    hold = z['hold']
    big = z['shrink']
    t0 = time.time()
    fabrics = [fabric(p['fabric'], p.get('more')) for p in I['parts']]
    [f.update(thickness=max(f['thickness'], AIR[0])) for f in fabrics]
    from physika_cloth import Stopped
    from scipy.spatial import cKDTree
    c = lib.cloth(fabric=fabrics, device=dev, threads=q.threads, count=True, rest=rest, start=start, triangle=tri,
        fabric_of=z['fabric_of'], shrink=z['shrink'], hold=hold, body=body[0], body_triangle=z['body_tri'],
        body_friction=z['body_friction'], body_thickness=AIR[1],
        go_on=lambda: time.time() - t0 < q.max and not alarm())
    cuts = lib.cuts(fabrics, rest=rest, triangle=tri, fabric_of=z['fabric_of'])
    wind = I.get('wind')
    print(
        'CLOTH %s: %d points, %d triangles, body %d points, %d pictures (%d before the film), %s; ready after %.1f s%s' % (
            os.path.basename(q.file), n, len(tri), body.shape[1], F, skip, lib.devices[dev], time.time() - t0,
            '. TOO COARSE for this fabric: cut every face %d times more (fine=...)' % cuts if cuts > 0 else ''),
        flush=True)
    rides = 'ride_tri' in z.files
    a, b = ('see_from', 'see_to') if rides else ('from', 'to')
    R = (z['ride_tri'], z['ride_at'], z['ride_up']) if rides else None
    seen = (lambda X: ride(X, tri, *R)[0]) if rides else (lambda X: X)
    out = [PC2(os.path.join(os.path.dirname(os.path.abspath(q.file)), p['file']), p[b] - p[a],
            I['first']) for p in I['parts']]
    put = lambda X: [o.add(Y[p[a]:p[b]]) for Y in [seen(X)] for o, p in zip(out, I['parts'])]
    bad = []
    thr = []
    last = None
    jolt = (0, 0)
    X = V = None
    stop = False
    E = []
    keep = {0: start.astype(np.float32)}
    if not skip:
        put(start)
    for k in range(1, F):
        goal[held] = target[k]
        try:
            r = c.step(seconds=I['seconds'][k], gravity=(0, 0, -9.81), target=goal, body=body[k],
                **(dict(wind=wind[k], air=1.2) if wind else {}))
        except Stopped:
            # the program ends by itself; never kill it while it works on the card
            stop = True
            print('  STOPPED in picture %d of %d: %s' % (k, F - 1, alarm() or 'time limit'))
            k -= 1
            break
        X, V = c.read()
        if r['unsolved']:
            bad.append(k - skip + I['first'])
        if k >= skip:
            put(X)
            thr.append((r['crossed'], r['through']))
            E.append(stretched(rest, X, tri, big))
            # a point that suddenly goes elsewhere than it was going, apart from what the skin below it does
            if last is not None and last[1] is not None:
                j = X - 2 * last[0] + last[1]
                if body.shape[1]:
                    w = cKDTree(body[k]).query(X)[1]
                    j = j - (body[k][w].astype(float) - 2 * body[k - 1][w] + body[k - 2][w])
                j = np.linalg.norm(j, axis=1)
                jolt = max(jolt, (float(np.sort(j)[-6:].min()), k - skip + I['first']))
            last = (X, last[0] if last else None)
        if q.keep and (k % q.keep == 0 or k == F - 1):
            keep[k] = X.astype(np.float32)
        if k % q.say == 0 or k == F - 1:
            print(
                '  picture %4d of %d  %.1f s  steps %d unsolved %d  through itself %d  into the body %d  highest speed %.1f m/s' % (
                    k, F - 1, time.time() - t0, r['steps'], r['unsolved'], r['crossed'], r['through'],
                    np.linalg.norm(V, axis=1).max()), flush=True)
        if (q.only and k >= q.only) or time.time() - t0 > q.max:
            stop = True
            print('  STOPPED after %d of %d pictures' % (k, F - 1))
            break
    X = start if X is None else X
    k = max(k, 1)
    if stop and not thr:
        put(X)
    if q.keep:
        np.savez(os.path.splitext(q.file)[0] + '_all.npz', at=np.array(list(keep)), x=np.array(list(keep.values())))
    [o.close() for o in out]
    sec = time.time() - t0
    e = np.array(E) if E else np.array([stretched(rest, X, tri, big)])
    th = np.array(thr) if thr else np.zeros((1, 2))
    w = []
    if bad:
        w.append('%d pictures not solved exactly (first %s)' % (len(bad), bad[:6]))
    if th[:, 0].max() > 0:
        w.append('goes through itself: at most %d pairs' % th[:, 0].max())
    if th[:, 1].max() > 0:
        w.append('into the body: at most %d pairs' % th[:, 1].max())
    if e[:, 1].max() > 1.2:
        w.append('stretched: the longest hundredth of the edges is %.0f %% too long' % (100 * e[:, 1].max() - 100))
    if guard:
        guard.end = True
    if jolt[0] > I.get('jolt', .06):
        w.append('snaps by %.0f mm at picture %d, look at it' % (jolt[0] * 1000, jolt[1]))
    json.dump(dict(seconds=round(sec, 1), device=c.device(), pictures=k, points=n, unsolved=bad,
            crossed=int(th[:, 0].max()), through=int(th[:, 1].max()), longest=round(float(e[:, 1].max()), 3),
            jolt_mm=round(jolt[0] * 1000, 1), jolt_at=jolt[1], stopped=stop),
        open(os.path.splitext(q.file)[0] + '.json', 'w'))
    print(
        '%s  %.1f s, %.2f s a picture, longest hundredth of the edges %.0f %%, largest change of speed %.0f mm at picture %d%s' % (
            'ALL RIGHT' if not w and not stop else 'LOOK: ' + '; '.join(w + ['not finished'] * stop), sec, sec / k,
            100 * e[:, 1].max(), jolt[0] * 1000, jolt[1],
            ', card at most %.1f GB more than at the start' % guard.peak if guard else ''))


if __name__ == '__main__':
    main()
