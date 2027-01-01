""""Films" a made-up room and measures every step of laying a thing into a clip against the truth.

    python kit.py test test_footage                          50 to 90 s, processor only; must end with ALL RIGHT
    python kit.py run test_footage KEEP_FOLDER               the same; the film and all pictures stay there to look at

The camera is held by a trembling hand, its lens bends lines, the picture has noise, and a red thing drives through by
itself. Everything is known, so everything can be measured: lens, way of the camera, height above the floor, corner of
a table, a wall, the sun, strength and colour of the light, the long edges that are found by themselves, whether a
rendered cube sits on its spot in the picture, its shadow, the grain.
"""

# kit: runs=python needs=blender

import sys, os, json, math, subprocess, tempfile, shutil
import numpy as np, cv2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

TOOLS = moviekit.skill("footage", "scripts") + "/"
W, H, N, FPS, LENS, K1 = 1120, 630, 80, 30, 26.0, -.035
F = LENS / 36 * W
SHADE = .35
g = np.random.default_rng(4)


def path(k):
    t = k / (N - 1)
    s = t * t * (3 - 2 * t)
    w = lambda a, f, p: a * math.sin(2 * math.pi * f * k / FPS + p)
    c = np.array([-.75 + 1.5 * s + w(.006, .9, 1), -1.3 + .7 * s + w(.005, .7, 2), 1.50 + w(.007, 1.1, 0)])
    yaw, pit, rol = math.radians(-9 + 20 * s + w(.25, 1.3, 3)), math.radians(-13 + w(.3, 1.0, 1)), math.radians(w(.5,
            .5, 0))
    z = lambda a: np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    x = np.array([[1, 0, 0], [0, math.cos(math.pi / 2 + pit), -math.sin(math.pi / 2 + pit)],
            [0, math.sin(math.pi / 2 + pit), math.cos(math.pi / 2 + pit)]])
    m = np.eye(4)
    m[:3, :3] = z(yaw) @ x @ z(rol)
    m[:3, 3] = c
    return m


def paper(w, h, base, lines=()):
    """a surface with enough to hold on to: stains of all sizes; lines = drawn edges (x0, y0, x1, y1 as shares)"""
    a = np.zeros((h, w), np.float32)
    for s, k in ((40, .25), (12, .35), (4, .5), (1.6, .45)):
        b = cv2.GaussianBlur(g.standard_normal((h, w)).astype(np.float32), (0, 0), s)
        a += k * b / b.std()
    im = np.clip(np.float32(base)[None, None] * (1 + .28 * a[..., None]), 0, 255)
    for x0, y0, x1, y1 in lines:
        cv2.line(im, (int(x0 * w), int(y0 * h)), (int(x1 * w), int(y1 * h)), (25, 25, 30), 5, cv2.LINE_AA)
    return im.astype(np.uint8)


def shady(t):
    """an evenly coloured mat on the floor, x -2.0 to -0.6, y 1.9 to 2.7, its left half in a real shadow: 0.35 of the
    light is left"""
    import over
    t[360:520, 200:480] = (70, 95, 120)
    q = t[360:520, 200:360].astype(np.float32) / 255
    t[360:520, 200:360] = np.clip(over.dis(over.lin(q) * SHADE) * 255 + .5, 0, 255)
    return t


# one calm place on the wall, as every real film has: there the grain can be measured
def poster(t):
    t[120:300, 480:720] = (150, 160, 150)
    return t


def film(p):
    """planes: corners (top left, top right, bottom right, bottom left) and their surface, from far to near"""
    A = [
        (((-3, 4.5, 2.6), (3, 4.5, 2.6), (3, 4.5, 0), (-3, 4.5, 0)),
            poster(paper(1200, 520, (150, 170, 165), [(q, .05, q, .99) for q in (.22, .38, .62, .80)]))),
        (((-3, .3, 2.6), (-3, 4.5, 2.6), (-3, 4.5, 0), (-3, .3, 0)), paper(840, 520, (140, 150, 160))),
        (((3, 4.5, 2.6), (3, .3, 2.6), (3, .3, 0), (3, 4.5, 0)), paper(840, 520, (160, 150, 140))),
        (((-3, 4.5, 0), (3, 4.5, 0), (3, .3, 0), (-3, .3, 0)), shady(paper(1200, 840, (70, 95, 120)))),
        (((.2, 2.0, .75), (1.4, 2.0, .75), (1.4, 2.0, 0), (.2, 2.0, 0)), paper(480, 300, (50, 60, 110))),
        (((.2, 2.8, .75), (1.4, 2.8, .75), (1.4, 2.0, .75), (.2, 2.0, .75)), paper(480, 320, (90, 130, 180)))]
    car = paper(160, 100, (40, 40, 200))
    u, v = np.meshgrid(np.arange(W) + .5, np.arange(H) + .5)
    x, y = (u - W / 2) / F, (v - H / 2) / F
    a, b = x.copy(), y.copy()
    for _ in range(12):
        r = a * a + b * b
        a, b = x / (1 + K1 * r), y / (1 + K1 * r)
    # packed as well as a phone packs: cheap packing wipes the grain off calm places
    o = 1.12
    mx, my = (a * F + W * o / 2 - .5).astype(np.float32), (b * F + H * o / 2 - .5).astype(np.float32)
    out = subprocess.Popen([moviekit.tool("ffmpeg"), '-y', '-v', 'error', '-f',
            'rawvideo', '-pix_fmt', 'bgr24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-', '-vf',
            'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast',
            '-crf', '12', '-threads', '4', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
            p], stdin=subprocess.PIPE)
    for k in range(N):
        m = path(k)
        im = np.zeros((int(H * o), int(W * o), 3), np.uint8)
        q = -1.2 + 1.9 * k / N
        L = A[:4] + [(((q, 1.6, .012), (q + .34, 1.6, .012), (q + .34, 1.35, .012), (q, 1.35, .012)), car)] + A[4:]
        for c, t in L:
            # pixel of the surface -> pixel of the picture
            c = np.array(c, float)
            h, w = t.shape[:2]
            e1, e2 = c[1] - c[0], c[3] - c[0]
            T = np.stack([e1 / w, e2 / h, c[0] - m[:3, 3]], 1)
            K = np.array([[F, 0, im.shape[1] / 2], [0, F, im.shape[0] / 2], [0, 0, 1]]) @ np.diag([1, -1, -1]) @ m[:3,
                :3].T @ T
            # everything lies in front of the camera
            cv2.warpPerspective(t, K, (im.shape[1], im.shape[0]), dst=im, flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_TRANSPARENT)
        r = cv2.remap(im, mx, my, cv2.INTER_LINEAR)
        out.stdin.write(np.clip(r + g.normal(0, 2.0, r.shape) + .5, 0, 255).astype(np.uint8).tobytes())
    out.stdin.close()
    assert out.wait() == 0


def true_px(X, k):
    m = path(k)
    q = (np.array(X, float) - m[:3, 3]) @ m[:3, :3]
    x, y = q[0] / -q[2], q[1] / -q[2]
    r = x * x + y * y
    s = 1 + K1 * r
    return W / 2 + F * x * s, H / 2 - F * y * s


CUBE = r'''
import bpy, sys, os
sys.path.insert(0, %r)
import moviekit, footage
d = sys.argv[-1]
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
s = footage.stage(sc, d + '/place.json', shutter=0)
s.floor('Floor', (-3, -2.6, 3, 1.5), z=0, grey=.4)
s.light((.5, .55, .6), elevation=40, azimuth=300)
s.sun.data.energy = 4
bpy.ops.mesh.primitive_cube_add(size=.3, location=(0, 0, .15))
c = bpy.context.object
c.matrix_world.translation = %s
s.grey(d + '/cg', frame=40, samples=16)
s.sun.data.energy = 4
s.sun.data.color = (1, 1, 1)
s.render(d + '/cg', frames=[1, 40, 80], samples=24)
c.scale *= 1.5
try:
    s.render(d + '/cg', frames=[2], samples=24)
    print('STAMP asleep')
except SystemExit:
    print('STAMP awake')
sys.stdout.flush()
os._exit(0)
'''


def main():
    keep = len(sys.argv) > 1
    d = sys.argv[1] if keep else tempfile.mkdtemp(prefix='footage_')
    os.makedirs(d, exist_ok=True)
    d = d.replace(os.sep, '/')
    env = moviekit.child_env(cpu=True)
    bad = []
    say = lambda ok, t: (print(('ok    ' if ok else 'FAULT ') + t, flush=True), bad.append(t) if not ok else None)
    def run(*a, blender=None):
        if blender:
            c = [moviekit.tool("blender"), '-b', '--factory-startup', '-t', '4', '-P', blender, '--', *a]
        else:
            c = [sys.executable, TOOLS + a[0], *a[1:]]
        r = subprocess.run(c, env=env, capture_output=True, text=True, errors='replace')
        if r.returncode and not blender or 'Traceback' in r.stdout + r.stderr:
            print(r.stdout[-1500:], r.stderr[-2500:])
            sys.exit('%s FAILED' % a[0])
        return r.stdout
    clip = d + '/clip.mp4'
    film(clip)
    run('follow.py', clip, d + '/spots.npz', '--look', d + '/spots.jpg')
    o = np.load(d + '/spots.npz')['obs']
    k0 = 40
    at = -1.2 + 1.9 * k0 / N + .17
    car = [int(i) for i in np.unique(o[o[:, 0] == k0][:, 1])
        if np.hypot(*(o[(o[:, 0] == k0) & (o[:, 1] == i)][0, 2:] - true_px((at, 1.47, .012), k0))) < 45]
    r = run(d + '/spots.npz', d + '/camera.json', blender=TOOLS + 'solve.py')
    J = json.load(open(d + '/camera.json'))
    T = np.array([path(k) for k in J['frames']])
    say(abs(J['lens_mm'] / LENS - 1) < .04 and J['lens_range'][0] <= LENS * 1.01 and J['lens_range'][1] >= LENS * .99,
        'lens %.2f mm (true %.1f), the clip allows %.1f to %.1f' % (J['lens_mm'], LENS, *J['lens_range']))
    say(abs(J['k1'] - K1) < .03 and len(J['frames']) == N,
        'bending k1 %+.3f (true %+.3f), %d of %d pictures, error %.2f px' % (J['k1'], K1, len(J['frames']), N,
            J['error_px']))
    left = [p['id'] for p in J['points'] if p['id'] in car]
    say(len(car) > 2 and len(left) <= 1,
        'the car that drives by itself is thrown out: %d spots on it, %d left in the solution' % (len(car),
            len(left)))
    t0 = 40 / FPS
    px = lambda X, k=40: '%.2f,%.2f' % true_px(X, k)
    V = []
    for q in (.22, .62, .80):
        x = -3 + 6 * q
        V += ['--vertical', px((x, 4.5, 2.2)) + ',' + px((x, 4.5, .3))]
    x0, y0 = true_px((-1.6, 3.4, 0), 40)
    x1, y1 = true_px((1.0, 1.7, 0), 40)
    r = run('place.py', 'set', d + '/camera.json', d + '/place.json', '--t', str(t0), *V, '--ground',
        '%f,%f,%f,%f' % (min(x0, x1) - 150, y0 - 10, max(x0, x1) - 150, y1), '--known',
        px((-1.5, 3.0, 0)) + ',' + px((.1, 3.0, 0)) + ',1.6', '--known',
        px((-1.4, 2.0, 0)) + ',' + px((-1.4, 3.6, 0)) + ',1.6', '--tall',
        px((-.30, 4.5, 0)) + ',' + px((-.30, 4.5, 2.0)) + ',2.0', '--origin', px((0, 3.0, 0)), '--along',
        px((-1.0, 1.8, 0)) + ',' + px((-1.0, 4.0, 0)))
    P = json.load(open(d + '/place.json'))
    M = np.array(P['matrix'])
    off = np.array([0, 3.0, 0])
    e = np.linalg.norm(M[:, :3, 3] + off - T[:, :3, 3], axis=1)
    say(e.max() < .06,
        'the camera stands where it stood: %.1f cm off on average, %.1f at worst, on a way of %.2f m' % (
            100 * e.mean(), 100 * e.max(), np.linalg.norm(T[-1, :3, 3] - T[0, :3, 3])))
    r = run('place.py', 'pick', d + '/place.json', '--px', px((.2, 2.0, .75), 2) + '@%f' % (2 / FPS), '--px',
        px((.2, 2.0, .75), 78) + '@%f' % (78 / FPS))
    v = np.array([float(q) for q in r[r.index('[') + 1:r.index(']')].split()]) + off
    say(np.abs(v - [.2, 2.0, .75]).max() < .04,
        'corner of the table from two moments: %s (true 0.2, 2.0, 0.75)' % v.round(3))
    a, b = true_px((-2.2, 4.5, 2.2), 40), true_px((2.2, 4.5, .4), 40)
    r = run('place.py', 'wall', d + '/place.json', '--t', str(t0), '--box',
        '%f,%f,%f,%f' % (a[0], a[1], b[0] - a[0], b[1] - a[1]))
    n = [float(q) for q in r.split('--plane ')[1].split(',')]
    say(abs(n[1] + 1) < .01 and abs(-n[3] + 3.0 - 4.5) < .06,
        'the back wall: %.2f m away (true 4.50), turned %.1f degrees' % (3 - n[3], math.degrees(math.asin(n[0]))))
    s = np.array([math.sin(math.radians(300)), math.cos(math.radians(300))]) / math.tan(math.radians(40))
    L = []
    for X in ((-.6, 2.4), (-1.2, 3.0), (.0, 3.2)):
        h = .5
        L += ['--shadow', px((*X, 0)) + ',' + px((X[0] - s[0] * h, X[1] - s[1] * h, 0)) + ',' + px((*X, h))]
    r = run('place.py', 'sun', d + '/place.json', '--t', str(t0), *L)
    w = r.split('SUN azimuth ')[1]
    az, el = float(w.split(',')[0]), float(w.split('elevation ')[1].split(' ')[0])
    say(abs(az - 300) < 3 and abs(el - 40) < 3,
        'sun from three shadows: azimuth %.1f (300), height %.1f (40)' % (az, el))
    C = (-.5, .05 - .0, .15)
    open(d + '/cube.py', 'w').write(CUBE % (moviekit.ROOT + '/lib', C))
    r = run(d, blender=d + '/cube.py')
    say('STAMP awake' in r, 'a changed scene is not mixed into old pictures')
    at = lambda x, y: ','.join('%.1f' % v for v in (lambda q: (q[0] - 14, q[1] - 7, 28, 14))(true_px((x, y, 0), 39)))
    r = run('over.py', 'learn', d + '/place.json', d + '/cg', d + '/light.json', '--frame', '40', '--lit',
        at(-.9, 2.3), '--shade', at(-1.6, 2.3), '--z', '0', '--neutral')
    q = float(r.split('lit is ')[1].split(' ')[0])
    say(abs(q * SHADE - 1) < .12,
        'light from the film: the sunny floor is %.2f times as bright as the shade (true %.2f)' % (q, 1 / SHADE))
    Q = json.load(open(d + '/light.json'))
    say(max(Q['env']) / min(Q['env']) < 1.25 and Q['tint'][0] > Q['tint'][2],
        'and through the whole clip: soft light %.3f to %.3f; its colour %s (the floor is warm)' % (min(Q['env']),
            max(Q['env']), Q['tint']))
    r = run('place.py', 'edges', d + '/place.json', d + '/edges.png', '--t', str(t0))
    up = [[float(v) for v in l.split('--vertical ')[1].split(',')] for l in r.splitlines() if '--vertical ' in l]
    near = []
    for s_ in (.22, .38, .80):  # the fourth line is mostly hidden behind the table
        a, b = np.array(true_px((-3 + 6 * s_, 4.5, 2.2), 40)), np.array(true_px((-3 + 6 * s_, 4.5, .9), 40))
        u = (b - a) / np.linalg.norm(b - a)
        near.append(min((max(abs(u[0] * (e[i + 1] - a[1]) - u[1] * (e[i] - a[0])) for i in (0, 2)) for e in up),
                default=99))
    say(max(near) < 6,
        'edges finds the upright lines of the wall by itself: %s px beside the truth, %d edges in all' % (
            np.round(near, 1).tolist(), len(up)))
    import over
    from camfile import Cam
    c = Cam(d + '/place.json')
    worst = 0
    for f in (1, 40, 80):
        E = over.exr(d + '/cg/c%04d.exr' % f)
        al = over.layer(E, 'Combined')[..., 3]
        al = cv2.remap(al, *over.bend_map(c, W, al.shape[1], al.shape[0]), cv2.INTER_LINEAR)
        ys, xs = np.nonzero(al > .5)
        X = np.array([(C[0] + i * .15 + off[0], C[1] + j * .15 + off[1], C[2] + k * .15) for i in (-1,
                    1) for j in (-1, 1) for k in (-1, 1)])
        q = np.array([true_px(p, f - 1) for p in X])
        worst = max(worst, abs(xs.min() - q[:, 0].min()), abs(xs.max() - q[:, 0].max()),
            abs(ys.min() - q[:, 1].min()), abs(ys.max() - q[:, 1].max()))
    say(worst < 7,
        'a rendered cube, bent like the lens, covers its true spot in the film: %.1f pixels off at worst, first, '
        'middle and last picture (%d wide)' % (
            worst, W))
    S = over.layer(E, 'Shadow Catcher')[..., :3]
    say(S.min() < .7 and np.median(S) > .97,
        'its shadow darkens the floor to %.2f and leaves the rest alone (%.2f)' % (S.min(), np.median(S)))
    r = run('over.py', 'lay', d + '/place.json', d + '/cg', 'x', '--still', '40', d + '/laid.png', '--twice',
        d + '/light.json', '--haze', '.1', '--haze_at', at(-.9, 2.3))
    n = [float(v) for v in r.split('grain of the film [')[1].split(']')[0].split()]
    say(1 < min(n[1:5]) < 1.9 and max(n) < 2.6,
        'grain of a film full of detail: %.1f of 255 where it is calm, at most %.1f elsewhere (put in: 1.5)' % (
            min(n[1:5]), max(n)))
    print('ALL RIGHT' if not bad else 'FAULTS: %d' % len(bad))
    shutil.rmtree(d, ignore_errors=True) if not keep and not bad else print('pictures in', d)
    sys.exit(len(bad))


if __name__ == '__main__':
    main()
