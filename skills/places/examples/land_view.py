"""One square kilometre of Yosemite Valley out of laser heights, with its true sun of an October afternoon.

    python kit.py run land_fetch LAND --middle 37.7456,-119.5936 --size 1000 --points 1000          (ask the user first)
    python kit.py run land_view -- LAND OUT/high.png high|low|side [--fast]           1 to 2 minutes, processor only
    python kit.py run develop OUT/light_high --still 1 OUT/high_air.png --sight 60000          puts the air in

The sun (20.7 high, compass 241.8) is that of October 12, 4:30 pm, from `land_fetch --sun`. The picture is kept as pure
light, so haze and exposure are chosen afterwards. --fast: a quarter of the triangles.
"""

# kit: runs=blender card=no

import bpy, sys, os, math, numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import land, real_light as rl
from mathutils import Vector
av = sys.argv[sys.argv.index('--') + 1:]
D, out, view = av[0], os.path.abspath(av[1]), av[2]
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
a, J = land._load(D)
h, w = a.shape
print('lowest at', np.unravel_index(a.argmin(), a.shape), 'highest at', np.unravel_index(a.argmax(), a.shape),
    'edges N E S W', [round(float(v), 0) for v in (a[0].mean(), a[:, -1].mean(), a[-1].mean(), a[:, 0].mean())])
g = land.ground(sc, D, step=2 if '--fast' in av else 1)
land.rock_and_green(g)
land.trees(sc, D, n=16000, tall=(14, 38), clear=[(-420, -470, 25)])
land.far(sc)
rl.daylight(sc, elevation=20.7, azimuth=241.8)
land.horizon(sc)
c = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
sc.collection.objects.link(c)
sc.camera = c
c.data.clip_end = 20000
P = dict(low=((-440, -300, 26), (330, 260, 330), 28), high=((-1700, 100, 520), (100, -60, 380), 62),
    side=((-505, 60, 260), (300, 330, 420), 28))[view]
x, y, z = P[0]
c.location = (x, y, float(land.height(D, x, y)) + z if abs(x) < 516 and abs(y) < 516 else z)
c.rotation_euler = (Vector(P[1]) - c.location).to_track_quat('-Z', 'Y').to_euler()
r = sc.render
r.engine = 'CYCLES'
k = sc.cycles
k.device = 'CPU'
k.samples = 40
k.use_denoising = True
r.resolution_x, r.resolution_y = 1280, 720
print(rl.camera(sc, lens=P[2], f=11, ev='meter', kelvin=5400, focus=600)['say'])
import record
R = os.path.dirname(out) + '/light_' + view
k.samples = 40
record.start(sc, R, sun=(20.7, 241.8), around=((0, 0, 400), 1900), frames=[1])
record.film(sc, R, frames=[1], samples=40)
print('VIEW done')
sys.stdout.flush()
os._exit(0)
