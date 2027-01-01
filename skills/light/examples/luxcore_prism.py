"""White light through a glass prism falls apart into its colours: dispersion and caustics are computed, not painted.

An example for LuxCore (Apache 2.0), the program to reach for when light itself is the subject: rainbows, lenses, gems.

    python kit.py run luxcore_prism OUT.png SECONDS THREADS WIDTH HEIGHT
"""

# kit: runs=optics

import math, sys, time
import pyluxcore as L
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

OUT, SECONDS, THREADS, W, H = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
A, B = 1.728, 0.01342  # Cauchy numbers of a dense flint glass (SF10); B is what splits the colours
# the beam's angle for the smallest deviation
n = A + B / .5876 ** 2
i = math.asin(n / 2)
a = i - math.radians(30)
L.Init(lambda m: None)
P = L.Properties
s = L.Scene()
put = lambda t: s.Parse(P().SetFromString(t))


def mesh(name, v, f):
    s.DefineMesh(name, [tuple(map(float, p)) for p in v], f, None, None, None, None)


# the wall stands across the beam
d = (math.cos(a), -math.sin(a))
ex = (.25, .433)
D = 2.1
wc = (ex[0] + d[0] * D, ex[1] + d[1] * D)
t = (d[1], -d[0])
put(f'''
scene.camera.type = perspective
scene.camera.lookat.orig = -1.55 2.75 1.35
scene.camera.lookat.target = 0.85 -0.1 0.3
scene.camera.fieldofview = 38
scene.materials.glass.type = glass
scene.materials.glass.kr = 1 1 1
scene.materials.glass.kt = 1 1 1
scene.materials.glass.interiorior = {n}
scene.materials.glass.cauchyb = {B}
scene.materials.wall.type = matte
scene.materials.wall.kd = 0.8 0.8 0.8
scene.materials.table.type = matte
scene.materials.table.kd = 0.12 0.12 0.14
scene.lights.room.type = constantinfinite
scene.lights.room.gain = 0.07 0.08 0.10
''')
h, top = math.sqrt(3) / 2, .62
mesh('prism', [(-.5, 0, 0), (.5, 0, 0), (0, h, 0), (-.5, 0, top), (.5, 0, top), (0, h, top)],
     [(0, 2, 1), (3, 4, 5), (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)])
mesh('table', [(-9, -9, -.002), (9, -9, -.002), (9, 9, -.002), (-9, 9, -.002)], [(0, 1, 2), (0, 2, 3)])
w = 1.5
mesh('wall',
    [(wc[0] - t[0] * w, wc[1] - t[1] * w, 0), (wc[0] + t[0] * w, wc[1] + t[1] * w, 0),
        (wc[0] + t[0] * w, wc[1] + t[1] * w, 1.1), (wc[0] - t[0] * w, wc[1] - t[1] * w, 1.1)], [(0, 1, 2), (0, 2, 3)])
for o, m in (('prism', 'glass'), ('table', 'table'), ('wall', 'wall')):
    put(f'scene.objects.{o}.shape = {o}\nscene.objects.{o}.material = {m}\n')
for k in range(9):
    z = .13 + k * .045
    e = (-.25, .433)
    put(f'''scene.lights.beam{k}.type = laser
scene.lights.beam{k}.position = {e[0] - 2 * math.cos(a)} {e[1] - 2 * math.sin(a)} {z}
scene.lights.beam{k}.target = {e[0]} {e[1]} {z}
scene.lights.beam{k}.radius = 0.028
scene.lights.beam{k}.color = 1 1 1
scene.lights.beam{k}.gain = 13 13 13
''')
c = L.RenderConfig(P().SetFromString(f'''
renderengine.type = BIDIRCPU
sampler.type = SOBOL
native.threads.count = {THREADS}
film.opencl.enable = 0
film.width = {W}
film.height = {H}
film.outputs.0.type = RGB_IMAGEPIPELINE
film.outputs.0.filename = {OUT}
film.imagepipelines.0.0.type = TONEMAP_LINEAR
film.imagepipelines.0.0.scale = 1.6
film.imagepipelines.0.1.type = GAMMA_CORRECTION
film.imagepipelines.0.1.value = 2.2
'''), s)
r = L.RenderSession(c)
r.Start()
t0 = time.time()
while time.time() - t0 < SECONDS:
    time.sleep(1)
    r.UpdateStats()
r.Stop()
r.GetFilm().SaveOutputs()
print('samples per pixel', round(r.GetStats().Get('stats.renderengine.pass').GetFloat()), 'deviation',
    round(math.degrees(2 * a), 1), 'deg')
