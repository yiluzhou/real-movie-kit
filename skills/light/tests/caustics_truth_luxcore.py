"""The same glass, table, sun and camera in LuxCore, whose two-way light paths find such patterns by themselves, slowly.

This is the judge for caustics.py, not a test to run every time: first make the pattern with examples/glass_of_water.py,
then

    python kit.py run caustics_truth_luxcore OUT.png SECONDS THREADS        280 s on ten threads is still grainy
"""

# kit: runs=optics

import sys, json, math, struct, numpy as np, time, pyluxcore as L
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

OUT, SEC, TH = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
J = json.load(open(moviekit.made('caustics') + '/tumbler.json'))
S, Z = J['sun'], J['z']
L.Init(lambda m: None)
P = L.Properties
s = L.Scene()
put = lambda t: s.Parse(P().SetFromString(t))
W, H = 960, 540


def ply(f):
    b = open(f, 'rb').read()
    i = b.index(b'end_header\n') + 11
    h = b[:i].decode()
    n, m = [int(h.split('element %s ' % k)[1].split()[0]) for k in ('vertex', 'face')]
    V = np.frombuffer(b, '<f4', n * 6, i).reshape(n, 6)
    T = np.frombuffer(b, np.dtype([('n', 'u1'), ('v', '<i4', 3)]), m, i + n * 24)['v']
    return V, T


put('''scene.camera.type = perspective
scene.camera.lookat.orig = -0.10 -0.62 %f
scene.camera.lookat.target = 0.045 0.03 %f
scene.camera.fieldofview = %f
scene.materials.table.type = matte
scene.materials.table.kd = 0.62 0.58 0.52
scene.materials.wall.type = matte
scene.materials.wall.kd = 0.55 0.54 0.50
scene.lights.sun.type = sun
scene.lights.sun.dir = %f %f %f
scene.lights.sun.turbidity = 2.5
scene.lights.sun.gain = 1 1 1
scene.lights.sky.type = sky2
scene.lights.sky.dir = %f %f %f
scene.lights.sky.turbidity = 2.5
scene.lights.sky.gain = 1 1 1
''' % (Z + .33, Z + .030, 2 * math.degrees(math.atan(18 / 58)), *S, *S))
one = lambda v: float(np.mean(v))
for i, p in enumerate(J['parts']):
    V, T = ply(p['file'])
    s.DefineMesh('m%d' % i, [tuple(map(float, q)) for q in V[:, :3]], [tuple(map(int, t)) for t in T],
        [tuple(map(float, q)) for q in V[:, 3:]], None, None, None)
    put(
        'scene.materials.g%d.type = glass\nscene.materials.g%d.kr = 1 1 1\nscene.materials.g%d.kt = %f %f %f\nscene.materials.g%d.interiorior = %f\nscene.materials.g%d.exteriorior = %f\nscene.objects.o%d.shape = m%d\nscene.objects.o%d.material = g%d\n' % (
            i, i, i, *p['tint'], i, one(p['inside']), i, one(p['outside']), i, i, i, i))


def quad(n, v, m):
    s.DefineMesh(n, v, [(0, 1, 2), (0, 2, 3)], None, None, None, None)
    put('scene.objects.%s.shape = %s\nscene.objects.%s.material = %s\n' % (n, n, n, m))


quad('tab', [(-1, -.6, Z), (1, -.6, Z), (1, .7, Z), (-1, .7, Z)], 'table')
quad('wal', [(9, 6, 0), (-9, 6, 0), (-9, 6, 1.2), (9, 6, 1.2)], 'wall')
c = L.RenderConfig(P().SetFromString('''renderengine.type = BIDIRCPU
sampler.type = METROPOLIS
path.maxdepth = 14
light.maxdepth = 14
native.threads.count = %d
film.opencl.enable = 0
film.width = %d
film.height = %d
film.outputs.0.type = RGB_IMAGEPIPELINE
film.outputs.0.filename = %s
film.outputs.1.type = RGB
film.outputs.1.filename = %s
film.imagepipelines.0.0.type = TONEMAP_AUTOLINEAR
film.imagepipelines.0.1.type = GAMMA_CORRECTION
film.imagepipelines.0.1.value = 2.2
''' % (TH, W, H, OUT, OUT.replace('.png', '.exr'))), s)
R = L.RenderSession(c)
R.Start()
t = time.time()
while time.time() - t < SEC:
    time.sleep(2)
    R.UpdateStats()
R.Stop()
R.GetFilm().Save()
print('LUXCORE %d s' % SEC)
