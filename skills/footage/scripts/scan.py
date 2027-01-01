"""A walk through a place, or a handful of photos, becomes cameras, points and a model (COLMAP behind four commands).

    python kit.py run scan cams CLIP.mp4 OUT [--from 2 --to 14] [--most 160] [--width 1600] [--lens 26 [--hold]]
    python kit.py run scan cams PHOTO_FOLDER OUT [--ordered]              --ordered: taken one after the other, walking
          takes the sharpest pictures out of the clip, finds where the camera stood in each, the lens, and some thousand
          points -> OUT/camera.json (the format of solve: place and footage go on from there), OUT/points.ply
    python kit.py run scan look OUT [PICTURE.jpg]
          the way of the camera and the points, from above and from the side. LOOK AT IT before going on
    python kit.py run scan dense OUT [--size 800] [--mesh] [--fine]          NVIDIA card
          the surface of the place as coloured points -> OUT/dense/fused.ply; --mesh: also a closed surface, mesh.ply;
          --fine: about eight times slower
    python kit.py run scan like OUT PLACE.json
          points and mesh in metres, z up, after place has set PLACE.json -> OUT/place_points.ply, place_dense.ply,
          place_mesh.ply

In Blender: import moviekit, scan; scan.points("OUT/place_dense.ply", size=.004)         the place as coloured points
With --cpu before the tool's name everything but `dense` runs on the processor.

It checks itself, because COLMAP's own error is blind to this: if the way of the camera jumps, it compares only
neighbouring pictures (--near: at once), then works more carefully; with single photos two methods have to agree. `cams`
ends with 2 when the result is WRONG, so that no chain of commands goes on with it.
This or follow + solve? A calm shot of some seconds from nearly one place: solve. Walking through a room, round a house
or a table, single photos, a place that shall be rebuilt: this one.
How to film for it: walk, never turn on the spot; every thing in at least three pictures from different places; good
light, slowly; end where you began. Nothing to hold on to: plain walls, mirrors, glass, water, people who move.
Photos know no metres: one known length in the picture (place set) gives them.

Measured: a walk of 16.7 m through a furnished lounge, 96 pictures: lens 26.00 mm (true 26.00), way 1.3 mm off,
direction .01 degrees. cams takes 1 to 3 minutes, dense 4 to 5 s a picture and pass (two passes). A nearly empty room
with plain walls: only 34 of 64 photos found their place.
"""

# kit: runs=python needs=colmap card=optional test=test_scan from=colmap

import sys, os, json, subprocess, shutil, time
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FLIP = np.diag([1., -1., -1.])  # COLMAP looks along +z with y down, Blender along -z with y up
# kit.py run scan --cpu: everything but `dense` also runs on the processor, with six threads
CPU = os.environ.get('CUDA_VISIBLE_DEVICES') == '-1'
SLOW = dict(feature_extractor=dict(FeatureExtraction__use_gpu=0, FeatureExtraction__num_threads=6),
    matches_importer=dict(FeatureMatching__use_gpu=0, FeatureMatching__num_threads=6),
    global_mapper=dict(GlobalMapper__gp_use_gpu=0, GlobalMapper__ba_ceres_use_gpu=0, GlobalMapper__num_threads=6),
    mapper=dict(Mapper__num_threads=6))


def run(cmd, log, **opt):
    """one step of COLMAP; its words go into a file, only a failure is shown"""
    if CPU and cmd == 'patch_match_stereo':
        sys.exit('dense needs the graphics card')
    opt = {**opt, **(SLOW.get(cmd, {}) if CPU else {})}
    a = [moviekit.tool('colmap'), cmd] + [q for k, v in opt.items() for q in ('--' + k.replace('__', '.'), str(v))]
    t = time.time()
    with open(log, 'a', encoding='utf-8') as f:
        f.write('\n===== ' + ' '.join(a) + '\n')
        f.flush()
        r = subprocess.run(a, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        sys.exit('%s failed (%d). Last words:\n%s' % (cmd, r.returncode,
                ''.join(open(log, encoding='utf-8', errors='replace').readlines()[-12:])))
    print('  %-20s %5.1f s' % (cmd, time.time() - t))
    sys.stdout.flush()


def sharp(im):
    import cv2
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    g = cv2.resize(g, (640, round(640 * g.shape[0] / g.shape[1])), interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(g, cv2.CV_64F).var())


def pairs(n, how):
    """which pictures are compared. all; loop = neighbours, neighbours further and further away, and every fifth with
    every fifth (finds the place again when the walk comes back); near = neighbours only (nothing can be mistaken
    for its twin at the other end of the room)"""
    if how == 'all' or how == 'loop' and n <= 60:
        return [(i, j) for i in range(n) for j in range(i + 1, n)]
    if how == 'near':
        return [(i, j) for i in range(n) for j in range(i + 1, min(i + 13, n))]
    s = 5 if n < 400 else 8
    far = {1 << k for k in range(4, 9)}
    return [(i, j) for i in range(n) for j in range(i + 1,
            n) if j - i <= 10 or (j - i) in far or (i % s == 0 and j % s == 0)]


def jumps(K, M):
    """pictures at which the way of the camera breaks: a step many times longer than the steps around it, or a sudden
    turn. COLMAP's own error does not see this (measured: .59 pixels, "all pictures placed", and the camera metres
    away)"""
    K, M = np.asarray(K, float), np.asarray(M, float)
    if len(K) < 8:
        return []
    s = np.linalg.norm(np.diff(M[:, :3, 3], axis=0), axis=1) / np.diff(K)
    w = np.degrees(np.arccos(np.clip((np.einsum('nij,nij->n', M[:-1, :3, :3], M[1:, :3, :3]) - 1) / 2, -1,
                1))) / np.diff(K)
    size = np.ptp(M[:, :3, 3], 0).max() + 1e-12
    out = []
    for i in range(len(s)):
        q = np.r_[max(0, i - 6):i, i + 1:min(len(s), i + 7)]
        a, b = np.median(s[q]), np.median(w[q])
        if s[i] * (K[i + 1] - K[i]) > .04 * size and s[i] > 4 * a or w[i] * (K[i + 1] - K[i]) > 20 and w[i] > 5 * b:
            out.append(int(K[i + 1]))
    return out


def model(folder):
    """cameras, turning, places, points of a finished model (text files of COLMAP)"""
    cam = next(l.split() for l in open(folder + '/cameras.txt') if l[0] != '#')
    L = [l for l in open(folder + '/images.txt', encoding='utf-8') if l[0] != '#'][::2]
    I = {}
    for l in L:
        t = l.split()
        w, x, y, z = map(float, t[1:5])
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        m = np.eye(4)
        m[:3, :3] = R.T @ FLIP
        m[:3, 3] = -R.T @ np.array(list(map(float, t[5:8])))
        I[int(t[0])] = (t[9], m)
    P = [l.split() for l in open(folder + '/points3D.txt') if l[0] != '#']
    return dict(model=cam[1], width=int(cam[2]), height=int(cam[3]), params=list(map(float, cam[4:]))), I, P


def ply(path, X, C, N=None):
    """coloured points, binary"""
    d = [('x', '<f4'), ('y', '<f4'),
        ('z', '<f4')] + ([('nx', '<f4'), ('ny', '<f4'), ('nz', '<f4')] if N is not None else []) + [('red', 'u1'),
        ('green', 'u1'), ('blue', 'u1')]
    a = np.zeros(len(X), d)
    for i, k in enumerate('xyz'):
        a[k] = X[:, i]
    if N is not None:
        for i, k in enumerate(('nx', 'ny', 'nz')):
            a[k] = N[:, i]
    for i, k in enumerate(('red', 'green', 'blue')):
        a[k] = C[:, i]
    with open(path, 'wb') as f:
        f.write(('ply\nformat binary_little_endian 1.0\nelement vertex %d\n%send_header\n' % (len(X),
                    ''.join('property %s %s\n' % ('uchar' if t == 'u1' else 'float', k) for k, t in d))).encode())
        f.write(a.tobytes())


def read_ply(path):
    """(vertices as a table with names, faces or None) of a binary ply"""
    f = open(path, 'rb')
    T = {'float': '<f4', 'float32': '<f4', 'double': '<f8', 'uchar': 'u1', 'uint8': 'u1', 'int': '<i4',
        'int32': '<i4', 'uint': '<u4'}
    what, V, nv, nf, idx = None, [], 0, 0, '<i4'
    while True:
        l = f.readline().decode('ascii').split()
        if l[0] == 'format' and l[1] != 'binary_little_endian':
            raise SystemExit(path + ': only binary ply')
        if l[0] == 'element':
            what = l[1]
            nv, nf = (int(l[2]), nf) if what == 'vertex' else (nv, int(l[2]))
        elif l[0] == 'property' and what == 'vertex':
            V.append((l[2], T[l[1]]))
        elif l[0] == 'property' and what == 'face':
            idx = T[l[3]]
        elif l[0] == 'end_header':
            break
    v = np.frombuffer(f.read(nv * np.dtype(V).itemsize), V)
    q = np.frombuffer(f.read(nf * (1 + 3 * int(idx[-1]))), [('n', 'u1'), ('i', idx, 3)]) if nf else None
    return v, None if q is None else q['i']


def cams(src, out, a=0.0, b=None, most=160, width=1600, lens=None, hold=False, near=False, ordered=False, spots=2500):
    import cv2
    from follow import pictures, fps_of
    t0 = time.time()
    out = out.rstrip('/')
    im_dir = out + '/pictures'
    if os.path.isdir(out + '/sparse') or os.path.isdir(im_dir):
        sys.exit(out + ' holds an older result: take a new folder')
    os.makedirs(im_dir)
    log = out + '/colmap.txt'
    clip = os.path.isfile(src)
    num = []
    if clip:
        fps = fps_of(src)
        v = cv2.VideoCapture(src)
        total = int(v.get(cv2.CAP_PROP_FRAME_COUNT))
        v.release()
        total = min(total, int(((b if b is not None else 1e9)) * fps) + 1) - int(a * fps)
        step = max(1, int(np.ceil(total / most)))
        best = None
        first = None
        n = 0
        for k, im in pictures(src, a, b, None, width):  # of every `step` pictures the sharpest one
            first = k if first is None else first
            n = k - first + 1
            s = sharp(im) if step > 1 else 0
            if best is None or s > best[0]:
                best = (s, k, im)
            if (k - first) % step == step - 1:
                cv2.imwrite('%s/%06d.jpg' % (im_dir, best[1] - first), best[2], [1, 97])
                num.append(best[1] - first)
                best = None
        if best is not None:
            cv2.imwrite('%s/%06d.jpg' % (im_dir, best[1] - first), best[2], [1, 97])
            num.append(best[1] - first)
        h, w = im.shape[:2]
    else:
        F = sorted(f for f in os.listdir(src)
            if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff')))
        fps, first, n = 1.0, 0, len(F)
        size = set()
        for i, f in enumerate(F):
            im = cv2.imread(src + '/' + f)
            if im.shape[1] > width:
                im = cv2.resize(im, (width, round(im.shape[0] * width / im.shape[1] / 2) * 2),
                    interpolation=cv2.INTER_AREA)
            size.add(im.shape[:2])
            cv2.imwrite('%s/%06d.jpg' % (im_dir, i), im, [1, 97])
            num.append(i)
        if len(size) > 1:
            sys.exit('the photos have different sizes %s: one phone, one way of holding it' % size)
        h, w = im.shape[:2]
    print('%d pictures of %d x %d, %s' % (len(num), w, h,
            'every %d. (the sharpest of its group)' % step if clip and step > 1 else 'all'))
    sys.stdout.flush()
    row = clip or ordered
    o = dict(ImageReader__camera_params='%f,%f,%f,0,0' % (lens / 36 * w, w / 2, h / 2)) if lens else {}
    feat = out + '/features.db'
    run('feature_extractor', log, database_path=feat, image_path=im_dir, ImageReader__camera_model='RADIAL',
        ImageReader__single_camera=1, SiftExtraction__max_num_features=spots, **o)
    found, last = [], None

    def attempt(how, fast):
        nonlocal last
        tag = '%s_%s' % (how, 'fast' if fast else 'careful')
        db = out + '/%s.db' % how
        dst = out + '/sparse/' + tag
        os.makedirs(dst)
        if last != how:
            shutil.copyfile(feat, db)
            open(out + '/pairs.txt',
                'w').write('\n'.join('%06d.jpg %06d.jpg' % (num[i], num[j]) for i, j in pairs(len(num), how)))
            run('matches_importer', log, database_path=db, match_list_path=out + '/pairs.txt', match_type='pairs')
            last = how
        k = 'GlobalMapper' if fast else 'Mapper'
        run('global_mapper' if fast else 'mapper', log, database_path=db, image_path=im_dir, output_path=dst,
            **{k + '__ba_refine_focal_length': int(not hold)},
            **({} if fast else dict(Mapper__ba_global_frames_ratio=1.25, Mapper__ba_global_points_ratio=1.25)))
        best = None
        M = [q for q in sorted(os.listdir(dst)) if os.path.isdir(dst + '/' + q)]
        for q in M:
            d = dst + '/' + q
            run('model_converter', log, input_path=d, output_path=d, output_type='TXT')
            c, I, P = model(d)
            if best is None or len(I) > len(best['I']):
                best = dict(d=d, c=c, I=I, P=P)
        if best is None:
            print('    %s: no solution' % tag)
            return None
        best['I'] = {int(nm[:6]): m for nm, m in best['I'].values()}
        K = sorted(best['I'])
        best.update(tag=tag, pieces=len(M), K=K, jumps=jumps(K, [best['I'][q] for q in K]) if row else [],
            share=len(K) / len(num))
        print('    %s: %d of %d pictures%s' % (tag, len(K), len(num),
                ', THE WAY JUMPS at picture ' + ', '.join(map(str, best['jumps'][:8])) if best['jumps'] else ''))
        sys.stdout.flush()
        found.append(best)
        return best

    if row:  # pictures in a row: the first solution whose way does not break
        for how, fast in (('near', True), ('near', False)) if near else (('loop', True), ('near', True),
            ('near', False)):
            q = attempt(how, fast)
            if q and not q['jumps'] and q['share'] > .95:
                break
    else:  # single photos have no order: two different methods have to agree
        A, B = attempt('all', True), attempt('all', False)
        if A and B:
            both = [q for q in A['K'] if q in B['I']]
            pa, pb = [np.array([m['I'][q][:3, 3] for q in both]) for m in (A, B)]
            s, R, t = fit(pa, pb)
            e = np.linalg.norm(pa @ R.T * s + t - pb, axis=1)
            size = np.ptp(pb, 0).max()
            far = [q for q, v in zip(both, e) if v > .03 * size]
            if far:
                print(
                    '    THE TWO METHODS DISAGREE about %d of %d photos (up to %.0f %% of the whole size): things '
                    'that look alike were mistaken for one another? Photos: %s' % (
                        len(far), len(both), 100 * e.max() / size, ', '.join(map(str, far[:12]))))
                A['jumps'] = B['jumps'] = far
    if not found:
        sys.exit(
            'NO SOLUTION: the pictures do not hang together. Slower walk, more things with patterns in view, or '
            '--lens MM')
    q = min(found, key=lambda m: (len(m['jumps']) > 0, -round(m['share'], 2), len(m['jumps'])))
    d, c, I, P, K = q['d'], q['c'], q['I'], q['P'], q['K']
    f, _, _, k1, k2 = c['params']
    X = np.array([[float(v) for v in p[1:4]] for p in P])
    C = np.array([[int(v) for v in p[4:7]] for p in P], np.uint8)
    err = np.array([float(p[7]) for p in P])
    seen = np.array([(len(p) - 8) // 2 for p in P])
    ply(out + '/points.ply', X, C)
    keep = np.argsort(-seen + err)[:4000]
    pos = np.array([I[q][:3, 3] for q in K])
    look = np.array([-I[q][:3, 2] for q in K])
    turn = float(np.degrees(np.arccos(np.clip(look @ look.T, -1, 1))).max())
    dist = float(np.median(np.linalg.norm(X - pos.mean(0), axis=1)))
    e = float(np.average(err, weights=seen))
    J = dict(
        kind='raw', clip=os.path.abspath(src).replace('\\', '/') if clip else '', crop='', width=c['width'],
        height=c['height'], fps=float(fps), first=int(first), n=int(n), focal_px=f, lens_mm=f / c['width'] * 36,
        lens_range=[f / c['width'] * 36] * 2, k1=k1, k2=k2, error_px=e, turn_deg=turn,
        travel_share=float(np.ptp(pos, 0).max() / dist), tripod=False, frames=[int(v) for v in K],
        matrix=[I[v].tolist() for v in K], error=[round(e, 3)] * len(K),
        points=[dict(id=int(i), xyz=X[i].tolist(), px=[0.0, 0.0], at=int(K[0]), err=round(float(err[i]), 3))
            for i in keep],
        by='colmap', model=d, way=q['tag'], jumps=q['jumps'])
    json.dump(J, open(out + '/camera.json', 'w'))
    say = 'WRONG, do not use: the pieces are put together wrongly' if q['jumps'] else 'GOOD SOLVE' if q[
        'share'] > .95 and e < 1.0 else 'USABLE, look closely' if q[
        'share'] > .75 and e < 1.6 else 'WEAK: only a part of the pictures found its place'
    print(
        '%s (%s): %d of %d pictures, %d points, error %.2f px%s\nlens %.2f mm (35 mm film), bending k1 %+.4f k2 '
        '%+.4f; the camera turns %.0f degrees and travels %.0f %% of the usual distance to the points; %.0f s' % (
            say, q['tag'], len(K), len(num), len(X), e,
            ', the film fell into %d pieces (this is the largest)' % q['pieces'] if q['pieces'] > 1 else '',
            J['lens_mm'], k1, k2, turn, 100 * J['travel_share'], time.time() - t0))
    return J


def dense(out, size=800, mesh=False, fine=False):
    out = out.rstrip('/')
    J = json.load(open(out + '/camera.json'))
    log, d = out + '/colmap.txt', out + '/dense'
    if os.path.isdir(d):
        sys.exit(d + ' exists: delete or rename it first')
    run('image_undistorter', log, image_path=out + '/pictures', input_path=J['model'], output_path=d,
        output_type='COLMAP', max_image_size=size)
    f = d + '/stereo/patch-match.cfg'
    c = open(f).read()
    # each picture is compared with its 10 best partners instead of 20
    if not fine:
        open(f, 'w').write(c.replace('__auto__, 20', '__auto__, 10'))
    quick = {} if fine else dict(PatchMatchStereo__window_step=2, PatchMatchStereo__num_iterations=3)
    run('patch_match_stereo', log, workspace_path=d, workspace_format='COLMAP', PatchMatchStereo__geom_consistency=1,
        PatchMatchStereo__max_image_size=size, PatchMatchStereo__cache_size=8, **quick)
    run('stereo_fusion', log, workspace_path=d, workspace_format='COLMAP', input_type='geometric',
        output_path=d + '/fused.ply', StereoFusion__cache_size=8)
    v, _ = read_ply(d + '/fused.ply')
    print('%d points on the surface of the place' % len(v))
    if mesh:
        run('poisson_mesher', log, input_path=d + '/fused.ply', output_path=d + '/mesh.ply', PoissonMeshing__trim=8,
            PoissonMeshing__depth=11)
        v, q = read_ply(d + '/mesh.ply')
        print('mesh: %d corners, %d faces' % (len(v), len(q)))


def fit(A, B):
    """turning, size, shift that bring points A onto points B (Umeyama)"""
    a, b = A.mean(0), B.mean(0)
    U, S, V = np.linalg.svd((B - b).T @ (A - a) / len(A))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ V))])
    R = U @ D @ V
    s = np.trace(np.diag(S) @ D) / ((A - a) ** 2).sum(1).mean()
    return s, R, b - s * R @ a


def align(A, B):
    """the same for cameras (n x 4 x 4): the turning comes from where they LOOK, only size and shift from where they
    stand. With the places alone a short straight walk may be turned round its own line without a trace (measured:
    .4 degrees, a floor 18 mm too high)"""
    U, _, V = np.linalg.svd(np.einsum('nij,nkj->ik', B[:, :3, :3], A[:, :3, :3]))
    R = U @ np.diag([1, 1, np.linalg.det(U @ V)]) @ V
    a, b = A[:, :3, 3], B[:, :3, 3]
    p, q = (a - a.mean(0)) @ R.T, b - b.mean(0)
    s = (p * q).sum() / (p ** 2).sum()
    return s, R, b.mean(0) - s * R @ a.mean(0)


def like(out, place):
    out = out.rstrip('/')
    A, B = json.load(open(out + '/camera.json')), json.load(open(place))
    both = sorted(set(A['frames']) & set(B['frames']))
    q = lambda J: np.array([J['matrix'][J['frames'].index(k)] for k in both], float)
    s, R, t = align(q(A), q(B))
    print('1 unit = %.4f m' % s)
    for a, b in (('points.ply', 'place_points.ply'), ('dense/fused.ply', 'place_dense.ply'),
        ('dense/mesh.ply', 'place_mesh.ply')):
        if not os.path.isfile(out + '/' + a):
            continue
        v, f = read_ply(out + '/' + a)
        X = np.stack([v['x'], v['y'], v['z']], 1).astype(float) @ R.T * s + t
        C = np.stack([v['red'], v['green'], v['blue']], 1)
        if f is None:
            ply(out + '/' + b, X, C)
        else:
            w = np.zeros(len(X),
                [('x', '<f4'), ('y', '<f4'), ('z', '<f4'), ('red', 'u1'), ('green', 'u1'), ('blue', 'u1')])
            w['x'], w['y'], w['z'], w['red'], w['green'], w['blue'] = *X.T, *C.T
            g = np.zeros(len(f), [('n', 'u1'), ('i', '<i4', 3)])
            g['n'] = 3
            g['i'] = f
            with open(out + '/' + b, 'wb') as h:
                h.write(
                    (
                        'ply\nformat binary_little_endian 1.0\nelement vertex %d\nproperty float x\nproperty float '
                        'y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nelement '
                        'face %d\nproperty list uchar int vertex_indices\nend_header\n' % (
                            len(w), len(g))).encode())
                h.write(w.tobytes())
                h.write(g.tobytes())
        print(out + '/' + b, len(X))


def look(out, picture=None):
    """from above and from the side, in the plane in which the camera walked"""
    import cv2
    out = out.rstrip('/')
    J = json.load(open(out + '/camera.json'))
    f = next(q for q in (out + '/dense/fused.ply', out + '/points.ply') if os.path.isfile(q))
    v, _ = read_ply(f)
    X = np.stack([v['x'], v['y'], v['z']], 1).astype(float)
    C = np.stack([v['blue'], v['green'], v['red']], 1)
    M = np.array(J['matrix'])
    P = M[:, :3, 3]
    up = M[:, :3, 1].mean(0)
    up /= np.linalg.norm(up)
    a = np.cross(up, [1, 0, 0] if abs(up[0]) < .9 else [0, 1, 0])
    a /= np.linalg.norm(a)
    b = np.cross(up, a)
    E = np.stack([a, b, up])
    X, P = (X - P.mean(0)) @ E.T, (P - P.mean(0)) @ E.T
    lo, hi = np.percentile(X, 2, 0), np.percentile(X, 98, 0)
    lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
    W = 900
    s = W / max(hi[0] - lo[0], hi[1] - lo[1])
    pic = []
    for i, j in ((0, 1), (0, 2)):
        im = np.full((int((hi[j] - lo[j]) * s) + 40, W + 40, 3), 30, np.uint8)
        o = np.argsort(X[:, 3 - i - j] * (1 if j == 1 else -1))
        q = np.stack([(X[o, i] - lo[i]) * s + 20, (hi[j] - X[o, j]) * s + 20], 1).astype(int)
        g = (q[:, 0] >= 0) & (q[:, 0] < im.shape[1]) & (q[:, 1] >= 0) & (q[:, 1] < im.shape[0])
        im[q[g, 1], q[g, 0]] = C[o][g]
        if len(X) < 60000:
            im = cv2.dilate(im, np.ones((2, 2), np.uint8))
        p = np.stack([(P[:, i] - lo[i]) * s + 20, (hi[j] - P[:, j]) * s + 20], 1).astype(np.int32)
        cv2.polylines(im, [p], False, (60, 60, 255), 2, cv2.LINE_AA)
        cv2.circle(im, tuple(int(c) for c in p[0]), 6, (80, 255, 80), -1)
        pic.append(im)
    picture = picture or out + '/look.jpg'
    cv2.imwrite(picture, np.concatenate(pic, 0), [1, 92])
    print(picture, '(above: from above, green = start of the walk; below: from the side)')


def points(path, size=.004, name='SCAN'):
    """inside Blender: the filmed place as coloured points of `size` metres (Cycles draws them as small balls)"""
    import bpy
    v, f = read_ply(path)
    X = np.stack([v['x'], v['y'], v['z']], 1).astype(np.float32)
    C = np.stack([v['red'], v['green'], v['blue']], 1).astype(np.float32) / 255
    C = np.where(C <= .04045, C / 12.92, ((C + .055) / 1.055) ** 2.4)
    C = np.concatenate([C, np.ones((len(C), 1), np.float32)], 1).astype(np.float32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(X))
    me.vertices.foreach_set('co', X.ravel())
    if f is not None:
        me.loops.add(f.size)
        me.loops.foreach_set('vertex_index', f.ravel().astype(np.int32))
        me.polygons.add(len(f))
        me.polygons.foreach_set('loop_start', np.arange(0, f.size, 3, dtype=np.int32))
        me.update(calc_edges=True)
    a = me.attributes.new('colour', 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set('color', C.ravel())
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Roughness'].default_value = .8
    n = m.node_tree.nodes.new('ShaderNodeAttribute')
    n.attribute_name = 'colour'
    m.node_tree.links.new(n.outputs['Color'], b.inputs['Base Color'])
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if f is None:
        g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
        g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
        g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
        i, u, p, s = (g.nodes.new(k) for k in ('NodeGroupInput', 'NodeGroupOutput', 'GeometryNodeMeshToPoints',
                'GeometryNodeSetMaterial'))
        p.inputs['Radius'].default_value = size / 2
        s.inputs['Material'].default_value = m
        g.links.new(i.outputs[0], p.inputs[0])
        g.links.new(p.outputs[0], s.inputs[0])
        g.links.new(s.outputs[0], u.inputs[0])
        q = o.modifiers.new(name, 'NODES')
        q.node_group = g
    return o


if __name__ == '__main__':
    v = sys.argv[1:]
    opt = lambda k, d=None, t=float: t(v[v.index(k) + 1]) if k in v else d
    if len(v) < 2 or v[0] not in ('cams', 'look', 'dense', 'like'):
        sys.exit(__doc__)
    # 2 = WRONG: whatever comes next in a chain of commands must not go on with it
    if v[0] == 'cams':
        cams(v[1], v[2], opt('--from', 0.0), opt('--to'), opt('--most', 160, int), opt('--width', 1600, int),
            opt('--lens'), '--hold' in v, '--near' in v, '--ordered' in v, opt('--spots', 2500, int))
        sys.exit(2 if json.load(open(v[2].rstrip('/') + '/camera.json')).get('jumps') else 0)
    elif v[0] == 'dense':
        dense(v[1], opt('--size', 800, int), '--mesh' in v, '--fine' in v)
    elif v[0] == 'like':
        like(v[1], v[2])
    else:
        look(v[1], v[2] if len(v) > 2 else None)
