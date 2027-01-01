"""Finds the camera of a filmed clip, its lens and its place in every picture (matchmove), step 2 after follow.

    python kit.py run solve -- SPOTS.npz CAMERA.json                       lens unknown: 20, 28, 45 and 75 mm are tried
    python kit.py run solve -- SPOTS.npz CAMERA.json --lens 26 --hold      lens known, kept as it is

    --lens MM    as on a picture 36 mm wide ("35 mm equivalent"): phone main camera about 24 to 26, wide 13 to 14, tele
                 48 to 120, drone 24
    --hold       keeps that lens. Needed when the camera travels straight without turning: then ANY lens fits (it says
                 LENS NOT FIRM)
    --bend no    clips with straight lines (renders, corrected drone film): the lens is not allowed to bend them
    --tripod     the camera only turned on the spot. Gives directions, no depth: right for putting something far away,
                 not for measuring
    --spots 260  how many of the followed spots it uses

Works with Blender's own solver (libmv), processor only, 10 to 60 s. Cars, people and steam are thrown out in rounds,
because no camera can explain them and the walls together.
The result has the right shape, but no up, no ground and no metre yet: next is place.
Measured on the exam film (bent phone lens, shaking hand): lens 26.1 mm, true 26.0. On a calm shot of 10 s: 30.5, true
30.0, path .6 mm off on a way of 38 cm.
"""

# kit: runs=blender card=no test=test_footage from=cinematic-city

import bpy, sys, os, json, math, tempfile, time, ctypes

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

CRT = ctypes.CDLL('ucrtbase' if os.name == 'nt' else None)
import numpy as np
av = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if len(av) < 2:
    print(__doc__)
    sys.exit(1)
opt = lambda k, d=None: av[av.index(k) + 1] if k in av else d
T0 = time.time()
Z = np.load(av[0], allow_pickle=False)
O = Z['obs']
W, H, n = int(Z['W']), int(Z['H']), int(Z['n'])
own = Z['own']
NS = int(opt('--spots', 260))
HOLD = '--hold' in av
BEND = opt('--bend', 'yes') != 'no'
TRIPOD = '--tripod' in av
# long clips: every second, third ... picture is enough for the points, all pictures get a camera in the end
fr = O[:, 0].astype(int)
ids = O[:, 1].astype(int)
L = np.bincount(ids)
STEP = max(1, n // 400)

# ---- which spots: long ones first, every field of the picture and every moment must have some
short = max(12, min(24, n // 6))
good = [i for i in np.argsort(-L) if L[i] >= short and own[i] < .5]
first = {}
order = np.argsort(ids, kind='stable')
cut = np.searchsorted(ids[order], np.arange(len(L) + 1))
rows = lambda i: O[order[cut[i]:cut[i + 1]]]
cell = lambda p: (int(min(7, p[0] * 8 / W)), int(min(4, p[1] * 5 / H)))
need = np.zeros((n, 8, 5), np.int16)
take = []
for goal in (2, 4, 8, 16):
    for i in good:
        if len(take) >= NS:
            break
        if i in first:
            continue
        r = rows(i)
        m = r[len(r) // 2, 2:]
        c = cell(m)
        a, b = int(r[0, 0]), int(r[-1, 0]) + 1
        if (need[a:b, c[0], c[1]] < goal).mean() > .3:
            need[a:b, c[0], c[1]] += 1
            take.append(i)
            first[i] = r
if len(take) < 12:
    sys.exit('TOO FEW SPOTS (%d) that live long enough. Try another part of the clip' % len(take))

bpy.ops.wm.read_factory_settings(use_empty=False)
win = bpy.context.window_manager.windows[0]
area = win.screen.areas[-1]
area.type = 'CLIP_EDITOR'
space = area.spaces.active
region = next(r for r in area.regions if r.type == 'WINDOW')
d = tempfile.mkdtemp(prefix='solve_')
p = os.path.join(d, 'size.png')
im = bpy.data.images.new('size', W, H)
im.filepath_raw = p
im.file_format = 'PNG'
im.save()
tr = cam = st = None
tracks = {}


class quiet:
    """the solver writes pages of remarks straight to the screen; they say nothing that is not measured below"""
    def __enter__(s):
        sys.stdout.flush()
        sys.stderr.flush()
        s.n = os.open(os.devnull, os.O_WRONLY)
        s.o = [os.dup(1), os.dup(2)]
        os.dup2(s.n, 1)
        os.dup2(s.n, 2)
    def __exit__(s, *a):
        sys.stdout.flush()
        sys.stderr.flush()
        CRT.fflush(None)
        [os.dup2(o, k) for o, k in zip(s.o, (1, 2))]
        [os.close(q) for q in (*s.o, s.n)]


def board(step):
    """a fresh clip that holds the spots in every step-th picture: a few pictures are enough to find the lens and to
    throw out what moves by itself, and ten times faster"""
    global tr, cam, st, tracks
    clip = bpy.data.movieclips.load(p)
    space.clip = clip
    tr = clip.tracking
    cam = tr.camera
    st = tr.settings
    cam.sensor_width = 36
    cam.pixel_aspect = 1
    cam.distortion_model = 'POLYNOMIAL'
    tracks = {}
    for i, r in first.items():
        q = r[(r[:, 0] % step == 0)] if step > 1 else r
        if len(q) < 3:
            continue
        t = tr.tracks.new(name=str(i), frame=int(q[0, 0]) + 1)
        tracks[i] = t
        for k, _, x, y in q:
            t.markers.insert_frame(int(k) + 1, co=(x / W, 1 - y / H))


def solve(focal, k1=0.0, k2=0.0, keys=None, refine=True):
    cam.focal_length_pixels = focal
    cam.k1, cam.k2, cam.k3 = k1, k2, 0
    cam.principal_point_pixels = (W / 2, H / 2)
    st.refine_intrinsics_focal_length = refine and not HOLD
    st.refine_intrinsics_radial_distortion = refine and BEND
    st.refine_intrinsics_principal_point = False
    st.refine_intrinsics_tangential_distortion = False
    st.use_tripod_solver = TRIPOD
    o = tr.objects[0]
    st.use_keyframe_selection = keys is None and not TRIPOD
    if keys:
        o.keyframe_a, o.keyframe_b = keys
    with quiet(), bpy.context.temp_override(window=win, area=area, region=region, space_data=space):
        try:
            bpy.ops.clip.solve_camera('EXEC_DEFAULT')
        except RuntimeError:
            return None
    R = tr.reconstruction
    return None if not R.is_valid or not len(R.cameras) else dict(err=R.average_error, f=cam.focal_length_pixels,
        k1=cam.k1, k2=cam.k2, n=len(R.cameras), keys=(o.keyframe_a, o.keyframe_b))


def pairs(step):
    """pairs of moments that share enough spots and lie far apart, in movement of the picture and not in time"""
    out = []
    K = list(range(0, n, step))
    for a in K[::max(1, len(K) // 12)]:
        for gap in (n // 12, n // 6, n // 3, n // 2, int(n * .8)):
            b = min(K[-1], round((a + max(step, gap)) / step) * step)
            m = [r for r in first.values() if r[0, 0] <= a and r[-1, 0] >= b]
            if len(m) < max(12, .12 * len(first)) or b <= a:
                continue
            # what a stretched flat picture cannot explain = parallax
            u = np.array([r[int(a - r[0, 0]), 2:] for r in m])
            v = np.array([r[int(b - r[0, 0]), 2:] for r in m])
            s = np.linalg.lstsq(np.c_[u, np.ones(len(u))], v, rcond=None)[0]
            par = float(np.median(np.linalg.norm(np.c_[u, np.ones(len(u))] @ s - v, axis=1)))
            out.append((par * math.sqrt(min(1, len(m) / 40)), a + 1, b + 1, len(m)))
    return sorted(out, reverse=True)


def clean(rnds, floor=.6):
    """rounds: throw out what does not fit, solve again"""
    global best, tracks, first
    for rnd in range(rnds):
        s = solve(best['f'], best['k1'], best['k2'], best['keys'] if not TRIPOD else None) or best
        E = {i: t.average_error for i, t in tracks.items() if t.has_bundle}
        best = dict(s)
        if not E:
            return
        med = float(np.median(list(E.values())))
        lim = max(floor, 2.4 * med)
        out = sorted([i for i, e in E.items() if e > lim], key=lambda i: -E[i])[:max(0, len(tracks) - 40)]
        print('  round %d: %d spots, error %.2f px, lens %.2f mm, %d thrown out' % (rnd + 1, len(tracks), s['err'],
                s['f'] / W * 36, len(out)), flush=True)
        if not out:
            return
        with quiet(), bpy.context.temp_override(window=win, area=area, region=region, space_data=space):
            for t in tr.tracks:
                t.select = False
            for i in out:
                tracks[i].select = True
            bpy.ops.clip.delete_track('EXEC_DEFAULT')
        gone = set(out)
        keep = {t.name: t for t in tr.tracks}
        tracks = {i: keep[str(i)] for i in tracks if i not in gone and str(i) in keep}
        first = {i: r for i, r in first.items() if i not in gone}


few = max(1, round(n / 36))
board(few)
PA = pairs(few)
keys = [(a, b) for _, a, b, _ in PA[:4]] or [None]
best = None
if PA and PA[0][0] < .8 and not TRIPOD:
    print('LITTLE PARALLAX (%.1f px): the camera hardly travels. If it only turns, use --tripod' % PA[0][0])
for mm in [float(opt('--lens'))] if opt('--lens') else [20, 28, 45, 75]:
    for k in keys if not TRIPOD else [None]:
        s = solve(mm / 36 * W, keys=k)
        if s and s['f'] > 0 and 8 < s['f'] / W * 36 < 400 and (best is None or s['err'] < best['err'] * .98):
            best = dict(s)
            print('  start with %g mm, pictures %s: lens %.1f mm, error %.2f px' % (mm, s['keys'], s['f'] / W * 36,
                    s['err']), flush=True)
if best is None:
    sys.exit(
        'NO SOLUTION: another part of the clip, or --lens with the true value, or mark points by hand '
        '(references/marks-and-scans.md of the skill footage)')
clean(7)
lo = hi = best['f']
# how firmly does the clip fix the lens? Hold other lenses and see whether the error minds
if not HOLD and not TRIPOD:
    HOLD = True
    b0 = dict(best)
    e0 = solve(b0['f'], b0['k1'], b0['k2'], b0['keys'])['err']
    ends = []
    for sign in (-1, 1):
        a, c = 0.0, None
        for x in (.01, .02, .04, .08, .16, .3):
            q = solve(b0['f'] * (1 + x) ** sign, b0['k1'], b0['k2'], b0['keys'])
            if q is None or q['err'] > e0 * 1.03 + .004:
                c = x
                break
            a = x
        ends.append(b0['f'] * (1 + (a if c is None else (a + c) / 2)) ** sign)
    lo, hi = ends
    HOLD = False
if STEP < few:
    board(STEP)
    near = lambda k: min(max(1, round((k - 1) / STEP) * STEP + 1), n)
    best['keys'] = tuple(near(k) for k in best['keys'])
    clean(2, .8)
s = solve(best['f'], best['k1'], best['k2'], best['keys'] if not TRIPOD else None) or best
R = tr.reconstruction
C = {c.frame - 1: ([list(r) for r in c.matrix], c.average_error) for c in R.cameras}
P = {i: list(t.bundle) for i, t in tracks.items() if t.has_bundle}
M = np.array([np.array(C[k][0]) for k in sorted(C)])
f = cam.focal_length_pixels
look = -M[:, :3, 2]
turn = float(np.degrees(np.arccos(np.clip(look @ look.T, -1, 1))).max())
travel = float(np.ptp(M[:, :3, 3], 0).max()) if len(M) else 0
X = np.array(list(P.values()))
dist = float(np.median(np.linalg.norm(X - M[:, :3, 3].mean(0), axis=1))) if len(X) else 0
half = {i: first[i][len(first[i]) // 2] for i in P}  # where each spot was seen in the middle of its life
J = dict(
    kind='raw', clip=str(Z['clip']), crop=str(Z['crop']), width=W, height=H, fps=float(Z['fps']),
    first=int(Z['first']), n=n, focal_px=f, lens_mm=f / W * 36, lens_range=[lo / W * 36, hi / W * 36], k1=cam.k1,
    k2=cam.k2, error_px=R.average_error, turn_deg=turn, travel_share=travel / max(dist, 1e-9), tripod=TRIPOD,
    frames=sorted(C), matrix=[C[k][0] for k in sorted(C)], error=[round(C[k][1], 3) for k in sorted(C)],
    points=[dict(id=int(i), xyz=P[i], px=[float(half[i][2]), float(half[i][3])], at=int(half[i][0]),
            err=round(tracks[i].average_error, 3)) for i in P])
json.dump(J, open(av[1], 'w'))
gap = sorted(set(range(0, n, STEP)) - set(C))
if R.average_error < .8 and len(gap) < .03 * n:
    say = 'GOOD SOLVE'
elif R.average_error < 1.6:
    say = 'USABLE, look closely'
else:
    say = 'WEAK SOLVE: a sharper or longer piece, or --lens with the true value'
print('%s: error %.2f px, %d points, %d of %d pictures%s' % (say, R.average_error, len(P), len(C), n,
        ', every %d.' % STEP if STEP > 1 else ''))
print(
    'lens %.2f mm (35 mm film), bending k1 %+.4f k2 %+.4f; the camera turns %.1f degrees and travels %.0f %% of the '
    'usual distance to the points' % (
        f / W * 36, cam.k1, cam.k2, turn, 100 * travel / max(dist, 1e-9)))
if not HOLD and not TRIPOD:
    w = (hi - lo) / (lo + hi) * 2
    print('the clip fixes the lens to between %.1f and %.1f mm%s' % (lo / W * 36, hi / W * 36,
            '' if w < .06
            else ': LENS NOT FIRM. Sizes and heights are uncertain by the same share. If the lens is known (data of '
                'the phone, or right angles in the picture: place lens), solve again with --lens MM --hold'))
print('%.0f s -> %s' % (time.time() - T0, av[1]))
sys.stdout.flush()
import shutil
shutil.rmtree(d, ignore_errors=True)
os._exit(0)
