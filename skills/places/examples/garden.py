"""A corner of an American back garden in late sun, with lawn, leaves, stains and a turned sky at work. Copy from here.

    python kit.py run garden -- build GARDEN.blend [--width 1920]          builds and saves, processor only: 80 s, the
                                                                           first time 5 minutes (leaf sheets, stains)
    python kit.py run garden GARDEN.blend -- render FOLDER eye,down,leaf [--samples 192] [--cpu] [--crop l,b,r,t]
                                                                           draws the three views: at standing height,
                                                                           straight down, a leaf at arm's length

House parts and hose are built here and are simpler than the rest. x to the right along the house, y towards the
house, z up; the house wall stands at y = 0, the lawn lies in front of it.

109 m2 of lawn, 10 fence panels, 8 trees, 12.9 million triangles drawn; 22 to 32 s a picture on an RTX 3090 in HD with
128 samples (1.6 GB), 4 to 10 minutes on the processor.
"""

# kit: runs=blender needs=nanolize,surfaces-garden card=optional

import json
import math
import os
import sys
import time


import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import garden_base as gb
import lawn
import leaves
import real_light as rl
import sky_for_sun
import stains

A = sys.argv[sys.argv.index('--') + 1:]
opt = lambda n, d: type(d)(A[A.index(n) + 1]) if n in A else d
MODE, OUT, WIDTH = A[0], os.path.abspath(A[1]), opt('--width', 1920)
T0 = time.time()
sc = bpy.context.scene


def render(views):
    c = sc.cycles
    c.samples, c.use_denoising, c.use_adaptive_sampling, c.adaptive_threshold, c.denoiser = opt('--samples',
        192), True, True, .015, 'OPENIMAGEDENOISE'
    if '--cpu' not in A:
        p = bpy.context.preferences.addons['cycles'].preferences
        p.compute_device_type = 'OPTIX'
        p.get_devices()
        for d in p.devices:
            d.use = d.type == 'OPTIX'
        c.device, c.denoising_use_gpu = 'GPU', True
    sc.render.image_settings.file_format = 'PNG'
    if '--width' in A:
        sc.render.resolution_percentage = round(100 * WIDTH / sc.render.resolution_x)
    for v in views:
        shot = json.loads(sc['shots'])[v]
        sc.camera = bpy.data.objects['CAMERA_' + v]
        sc.view_settings.exposure = shot['exposure']
        if '--crop' in A:  # only a piece, in full size: left, bottom, right, top as shares of the picture
            r_ = sc.render
            r_.use_border = r_.use_crop_to_border = True
            r_.border_min_x, r_.border_min_y, r_.border_max_x, r_.border_max_y = [float(q) for q in opt('--crop',
                    '').split(',')]
        sc.render.filepath = os.path.join(OUT, v + opt('--tag', '') + '.png')
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print('RENDER %s %.0f s' % (v, time.time() - t), flush=True)


if MODE == 'render':
    render(A[2].split(','))
    sys.exit()
for o in list(sc.objects):
    bpy.data.objects.remove(o)
sc.render.engine = 'CYCLES'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = WIDTH, round(WIDTH * 9 / 16), 100
ELEV, AZI = 29, 246  # late afternoon, the sun stands on the left and behind the camera
K = sky_for_sun.light(sc, ELEV, AZI, sky_lux=17000)
SUN = np.array(K['to_sun'])

# ------------------------------------------------------------------ cameras
VIEWS = {'eye': dict(at=(-.75, -5.35, 1.60), to=(.35, 0, .98), lens=28, f=16, focus=2.6, over=.45),
         'down': dict(at=(-1.05, -3.35, 1.60), to=(-1.05, -3.349, 0), lens=40, f=11, focus=1.55),
         'leaf': dict(at=(-.75, -5.35, 1.60), to=(-1.75, -5.72, 1.72), lens=32, f=16, focus=.46, over=.2)}
CAMS = {}
for v_, q_ in VIEWS.items():
    o = bpy.data.objects.new('CAMERA_' + v_, bpy.data.cameras.new('CAMERA_' + v_))
    sc.collection.objects.link(o)
    o.location, o.data.lens, o.data.clip_start = q_['at'], q_['lens'], .02
    o.rotation_euler = (Vector(q_['to']) - Vector(q_['at'])).to_track_quat('-Z', 'Y').to_euler()
    CAMS[v_] = o
sc.camera = CAMS['eye']

# ------------------------------------------------------------------ house
WALL_W, WALL_H, SLAB_D, SLAB_Z = 4.6, 2.58, 2.3, .035
WIN = (1.35, .98, 2.25, 2.12)
TAP = (3.02, .52)
W = stains.Sheet('G_WALL', 'lap', WALL_W, WALL_H, px=950, seed=3, lap=.1016, colour=(.55, .545, .50))
W.cause('soffit').cause('sill', x0=WIN[0] - .10, x1=WIN[2] + .10, y=WIN[1] - .05).cause('tap', x=TAP[0],
    y=TAP[1]).cause('soil', over='slab').cause('nails')
wall = W.wall(holes=[WIN])
wall.location = (0, 0, SLAB_Z + .004)
POT, POT_WAS, CHAIR = (.62, 1.80), (1.02, 1.93), [(2.62, .62), (3.06, .55), (2.69, 1.05), (3.13, .98)]
S = stains.Sheet('G_SLAB', 'slab', WALL_W, SLAB_D, px=950, seed=4, joints=dict(x=[2.3], y=[]))
S.cause('lane', way=[(1.6, 0), (1.9, 1.2), (2.2, 2.3)], width=.55).cause('pot', x=POT[0], y=POT[1],
    r=.115).cause('pot', x=POT_WAS[0], y=POT_WAS[1], r=.115, was=True)
S.cause('feet', at=CHAIR).cause('tap', x=TAP[0] - .02, y=SLAB_D - .20).cause('edge', side='y0',
    of='lawn').cause('edge', side='x0', of='lawn').cause('edge', side='y1', of='wall')
S.cause('tree', n=9).cause('crack', a=(2.3, .75), b=(3.4, 0))
slab = S.slab(thick=.12)
slab.location = (0, -SLAB_D, SLAB_Z)

F = stains.Sheet('G_FENCE', 'boards', 2.38, 1.83, px=950, seed=5).cause('rails',
    y=(.25, .95, 1.62)).cause('soil').cause('top')
F2 = stains.Sheet('G_FENCE2', 'boards', 2.38, 1.83, px=700, seed=6).cause('rails',
    y=(.25, .95, 1.62)).cause('soil').cause('top')
posts, fences = [], []
for i in range(3):  # beside the house
    P = (F, F2)[i % 2]
    for o in P.fence():
        o.location = (-.10 - 2.40 * (i + 1), .22, .03)
    posts += [(-.10 - 2.40 * (i + 1) + x, .22 + y) for x, y in P.posts]
    fences.append(('fence', gb.box(-.10 - 2.40 * (i + 1), .19, -.10 - 2.40 * i, .24)))
for i in range(7):  # along the left border, pickets towards us
    P = (F2, F)[i % 2]
    for o in P.fence():
        o.rotation_euler = (0, 0, math.pi / 2)
        o.location = (-7.42, .20 - 2.40 * (i + 1), .03)
    fences.append(('fence', gb.box(-7.46, .20 - 2.40 * (i + 1), -7.40, .20 - 2.40 * i)))


def paint(name, col, rough=.45, noise=.05, spec=.45, metal=0.0, scale=9.0):
    n = gb.Nodes(name)
    p = n.new('ShaderNodeNewGeometry').outputs['Position']
    a = n.noise(p, scale, 4, .6)
    dirt = n.ramp(a, .45, .8, 0, 1)
    c = n.mix(n.math('MULTIPLY', dirt, noise * 4), col, tuple(v * .45 for v in col))
    return n.out(n.bsdf(c, n.math('ADD', rough, n.math('MULTIPLY', n.math('SUBTRACT', a, .5), .35)),
            n.bump(n.noise(p, 240, 2), .0002, .6), spec, 1.5, Metallic=metal))


def block(S, x0, x1, y0, y1, z0, z1, r=.002, tilt=0.0):
    """A box with rounded edges, tilt = the front edge of its top is lower by so much (window sill)."""
    import bmesh
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1)
    for v in b.verts:
        v.co = (x0 + (v.co.x + .5) * (x1 - x0), y0 + (v.co.y + .5) * (y1 - y0),
            z0 + (v.co.z + .5) * (z1 - z0) - (tilt if v.co.y < 0 and v.co.z > 0 else 0))
    bmesh.ops.bevel(b, geom=list(b.edges), offset=r, segments=2, affect='EDGES', profile=.6)
    b.verts.index_update()
    S.add([v.co[:] for v in b.verts], None,
        [tuple(v.index for v in (f.verts[0], f.verts[i], f.verts[i + 1])) for f in b.faces for i in range(1,
                len(f.verts) - 1)])
    b.free()


def tube(S, P, R, n=12, cap=True):
    P, R = np.asarray(P, float), np.broadcast_to(np.asarray(R, float), len(P))
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    a = np.cross(T[0], (0, 0, 1) if abs(T[0, 2]) < .9 else (1, 0, 0))
    V = []
    for p, t, r in zip(P, T, R):
        a = a - t * (a @ t)
        a /= np.linalg.norm(a)
        b = np.cross(t, a)
        q = np.arange(n) / n * 2 * np.pi
        V.append(p + r * (np.cos(q)[:, None] * a + np.sin(q)[:, None] * b))
    k, m = np.meshgrid(np.arange(len(P) - 1), np.arange(n), indexing='ij')
    Q = np.stack([k * n + m, k * n + (m + 1) % n, (k + 1) * n + (m + 1) % n, (k + 1) * n + m], -1).reshape(-1, 4)
    v = np.concatenate(V + [P[:1], P[-1:]])
    e = len(P) * n
    t = [(e, (i + 1) % n, i) for i in range(n)] + [(e + 1, e - n + i,
            e - n + (i + 1) % n) for i in range(n)] if cap else None
    S.add(v, Q, t)


white = paint('H_white', (.66, .65, .61), .42, .06)
trim = gb.Soup()
x0, z0, x1, z1 = WIN[0], WIN[1] + SLAB_Z, WIN[2], WIN[3] + SLAB_Z
c = .092
block(trim, x0 - c, x0, -.030, .02, z0, z1)  # casing
block(trim, x1, x1 + c, -.030, .02, z0, z1)
block(trim, x0 - c - .012, x1 + c + .012, -.034, .02, z1, z1 + .115)
block(trim, x0 - c - .02, x1 + c + .02, -.050, .02, z1 + .115, z1 + .135, .003, .006)
block(trim, x0 - c - .035, x1 + c + .035, -.072, .10, z0 - .042, z0 + .004, .004, .012)  # sill, sloped
block(trim, x0 - c, x1 + c, -.024, .02, z0 - .115, z0 - .042)  # apron
mz = (z0 + z1) / 2 + .01
for a, b, y in ((z0, mz + .018, .055), (mz - .018, z1, .020)):  # two sashes, the lower one further in
    block(trim, x0 - .004, x0 + .046, y, y + .032, a, b)
    block(trim, x1 - .046, x1 + .004, y, y + .032, a, b)
    block(trim, x0 + .04, x1 - .04, y, y + .032, a, a + (.066 if y > .05 else .036))
    block(trim, x0 + .04, x1 - .04, y, y + .032, b - .036, b)
gb.link('H_window', trim.mesh('H_window', [white], False))
glass = gb.Nodes('H_glass')
g_ = glass.new('ShaderNodeBsdfGlossy')
g_.inputs['Roughness'].default_value = .02
wavy = glass.bump(glass.noise(glass.new('ShaderNodeNewGeometry').outputs['Position'], 3.2, 1), .0015, .5)
glass.put(g_.inputs['Normal'], wavy)
fr = glass.new('ShaderNodeFresnel')
glass.put(fr.inputs[0], glass.mixf(glass.new('ShaderNodeNewGeometry').outputs['Backfacing'], 1.52, 1 / 1.52))
tr = glass.new('ShaderNodeBsdfTransparent')
tr.inputs[0].default_value = (.86, .90, .87, 1)
glass.out(glass.mix_shader(glass.math('MULTIPLY', fr.outputs[0], 3.2, clamp=True), tr.outputs[0], g_.outputs[0]))
panes = gb.Soup()
for a, b, y in ((z0 + .06, mz, .071), (mz, z1 - .03, .036)):
    panes.add([(x0 + .04, y, a), (x1 - .04, y, a), (x1 - .04, y, b), (x0 + .04, y, b)], [(0, 1, 2, 3)])
gb.link('H_panes', panes.mesh('H_panes', [glass.mat], False))
room = gb.Soup()  # a dim room and a blind that is half down
rx0, rx1, ry1, rz0, rz1 = x0 - 1.0, x1 + 1.0, 2.6, .10, 2.55
room.add([(rx0, .13, rz0), (rx1, .13, rz0), (rx1, ry1, rz0), (rx0, ry1, rz0), (rx0, .13, rz1), (rx1, .13, rz1),
        (rx1, ry1, rz1), (rx0, ry1, rz1)], [(0, 1, 2, 3), (3, 2, 6, 7), (0, 3, 7, 4), (2, 1, 5, 6), (4, 7, 6, 5)])
gb.link('H_room', room.mesh('H_room', [paint('H_plaster', (.42, .39, .34), .8)], False))
inner = gb.Soup()
for a, b, cc, d in ((rx0, x0, rz0, rz1), (x1, rx1, rz0, rz1), (x0, x1, rz0, z0), (x0, x1, z1, rz1)):
    block(inner, a, b, .09, .13, cc, d, .001)
gb.link('H_inner', inner.mesh('H_inner', [white], False))
blind = gb.Soup()
bz = z1 - .02
for i in range(21):
    zz = bz - .03 - i * .0245
    t_ = .010
    blind.add([(x0 + .02, .098, zz + t_), (x1 - .02, .098, zz + t_), (x1 - .02, .122, zz - t_),
            (x0 + .02, .122, zz - t_)], [(0, 1, 2, 3)])
gb.link('H_blind', blind.mesh('H_blind', [paint('H_slats', (.62, .60, .54), .5)], False))

cur = gb.Soup()  # curtains drawn to both sides, in folds
for a, b, k in ((x0 - .02, x0 + .27, 1), (x1 - .22, x1 + .02, 2)):
    u, vz = np.meshgrid(np.linspace(0, 1, 60), np.linspace(0, 1, 14))
    fold = .020 * np.sin(u * 46 + k + .5 * np.sin(vz * 3)) + .009 * np.sin(u * 23 + 2 * k)
    X_ = a + (b - a) * u + .012 * np.sin(vz * 5 + k) * (1 - vz)
    cur.add(np.stack([X_, .175 + fold, z0 - .02 + (z1 - z0 + .04) * vz], -1).reshape(-1, 3),
        [(i * 60 + j, i * 60 + j + 1, (i + 1) * 60 + j + 1, (i + 1) * 60 + j) for i in range(13) for j in range(59)])
cl = gb.Nodes('H_curtain')
gb.link('H_curtain',
    cur.mesh('H_curtain',
        [cl.out(cl.mix_shader(.4, cl.bsdf((.58, .55, .48), .9, None, .2), cl.translucent((.62, .58, .48))))]))
# eaves: soffit, fascia, gutter with a downpipe at the corner
eave = gb.Soup()
top = WALL_H + SLAB_Z
block(eave, -.34, WALL_W + .4, -.46, .02, top - .004, top + .014)
block(eave, -.34, WALL_W + .4, -.482, -.46, top - .02, top + .16)
prof = np.array([(-.484, .165), (-.484, .062), (-.535, .060), (-.575, .075), (-.590, .105), (-.592, .140),
        (-.604, .150), (-.604, .166), (-.598, .166)])
gx = np.linspace(-.36, WALL_W + .42, 40)
V = np.array([(x, y, top + z) for x in gx for y, z in prof])
n_ = len(prof)
q = [(i * n_ + j, i * n_ + j + 1, (i + 1) * n_ + j + 1, (i + 1) * n_ + j) for i in range(39) for j in range(n_ - 1)]
eave.add(V, q)
e0 = [tuple(V[j]) for j in range(n_)]
eave.add(e0, None, [(0, j, j + 1) for j in range(1, n_ - 1)])
pipe = lambda y, z: [(.045 + dx, y + dy, z) for dx, dy in ((-.038, -.026), (.038, -.026), (.038, .026),
        (-.038, .026))]
stations = [(-.535, top + .06), (-.535, top - .02), (-.075, top - .30), (-.075, .20), (-.16, .09), (-.26, .07)]
v = np.array([p for s in stations for p in pipe(*s)])
eave.add(v,
    [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for i in range(5) for j in range(4)])
gb.link('H_eave', eave.mesh('H_eave', [white], False))
corner = gb.Soup()  # corner board and the house behind it
block(corner, -.090, .004, -.026, .03, .02, top)
block(corner, -.092, -.066, -.022, .10, .02, top)
gb.link('H_corner', corner.mesh('H_corner', [white], False))
side = gb.Soup().add([(-.07, .02, 0), (-.07, 4, 0), (-.07, 4, top), (-.07, .02, top)], [(0, 1, 2, 3)])
side.add([(-.07, .30, 0), (WALL_W, .30, 0), (WALL_W, .30, top), (-.07, .30, top)][:0])
gb.link('H_side', side.mesh('H_side', [white], False))
roof = gb.Soup().add([(-.36, -.50, top + .17), (WALL_W + .4, -.50, top + .17), (WALL_W + .4, 3.5, top + 1.9),
        (-.36, 3.5, top + 1.9)], [(0, 1, 2, 3)])
gb.link('H_roof', roof.mesh('H_roof', [paint('H_shingle', (.10, .095, .09), .9)], False))

# tap with hose
brass, red = paint('H_brass', (.42, .29, .12), .42, .12, .5, .85, 60), paint('H_red', (.36, .035, .022), .45, .10, .5,
    0, 70)
tx, tz = TAP[0], TAP[1] + SLAB_Z
B = gb.Soup()
tube(B, [(tx, .0, tz), (tx, -.012, tz), (tx, -.014, tz)], [.030, .029, .020], 20)
tube(B,
    [(tx, 0, tz), (tx, -.030, tz), (tx, -.055, tz + .001), (tx, -.075, tz - .006), (tx, -.092, tz - .026),
        (tx, -.099, tz - .048)], [.0125, .0125, .015, .0145, .0125, .0125], 16)
tube(B, [(tx, -.0985, tz - .044), (tx, -.103, tz - .062)], [.0165, .0165], 16)
tube(B, [(tx, -.052, tz), (tx, -.063, tz + .036)], [.0115, .0085], 12)
gb.link('H_tap', B.mesh('H_tap', [brass]))
R_ = gb.Soup()
ct, ax_ = np.array((tx, -.0665, tz + .046)), np.array((0, -.29, .957))
u_, w_ = np.array((1, 0, 0)), np.cross(ax_, (1, 0, 0))
qa = np.linspace(0, 2 * np.pi, 33)
tube(R_, ct + (.027 * (1 + .07 * np.cos(qa * 6)))[:, None] * (np.cos(qa)[:, None] * u_ + np.sin(qa)[:, None] * w_),
    .0042, 8, False)
for i in range(3):
    d = math.cos(i * 1.047) * u_ + math.sin(i * 1.047) * w_
    tube(R_, [ct - d * .026, ct + d * .026], .0032, 6)
tube(R_, [ct - ax_ * .006, ct + ax_ * .007], .0075, 10)
gb.link('H_wheel', R_.mesh('H_wheel', [red]))

g = gb.rng(12, 'hose')
hc = np.array((3.62, -.62))  # coil on the slab, the other end runs on to the lawn
t = np.linspace(0, 4.6 * 2 * np.pi, 420)
rr = .23 + .035 * np.sin(t * .37 + 1) + .016 * np.sin(t * 1.9)
coil = np.stack([hc[0] + rr * np.cos(t) + .02 * np.sin(t * .21), hc[1] + rr * .92 * np.sin(t),
        SLAB_Z + .0105 + .0165 * (t / (2 * np.pi)) * .8 + .003 * np.sin(t * 2.3)], 1)
up_ = np.array([(tx, -.103, tz - .062), (tx + .005, -.112, tz - .12), (tx + .03, -.14, .25), (tx + .10, -.20, .09),
        (tx + .22, -.32, SLAB_Z + .013)])


def curve(P, n):
    """Smooth way through points (Catmull and Rom)."""
    P = np.asarray(P, float)
    Q = np.concatenate([2 * P[:1] - P[1:2], P, 2 * P[-1:] - P[-2:-1]])
    out = []
    for i in range(len(P) - 1):
        a, b, c_, d = Q[i:i + 4]
        s = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(.5 * (2 * b + (c_ - a) * s + (2 * a - 5 * b + 4 * c_ - d) * s ** 2
                + (3 * b - a - 3 * c_ + d) * s ** 3))
    return np.concatenate(out + [P[-1:]])


lead = curve(np.concatenate([up_, coil[3:4] + (0, 0, .0)]), 14)
tail = curve([coil[-1], (3.30, -1.15, SLAB_Z + .03), (2.75, -1.75, SLAB_Z + .0105), (2.10, -2.10, SLAB_Z + .0105),
        (1.45, -2.27, SLAB_Z + .012), (.85, -2.62, .050), (.30, -2.86, .046), (-.25, -2.80, .048),
        (-.62, -2.98, .046)], 16)
H = gb.Soup()
way = np.concatenate([lead[:-1], coil[4:], tail[1:]])
tube(H, way, .0105, 14)
hose_m = gb.Nodes('H_hose')
hp = hose_m.new('ShaderNodeNewGeometry').outputs['Position']
gb.link('H_hose',
    H.mesh('H_hose',
        [
            hose_m.out(hose_m.bsdf(hose_m.mix(hose_m.ramp(hose_m.noise(hp, 14, 4, .6), .4, .75), (.030, .085, .038),
                (.075, .110, .070)), .46, None, .45, 1.5))]))
E = gb.Soup()
tube(E, [tail[-1], tail[-1] + (tail[-1] - tail[-3]) / np.linalg.norm(tail[-1] - tail[-3]) * .035], [.0135, .0135], 14)
gb.link('H_hose_end', E.mesh('H_hose_end', [brass]))
on_grass = tail[(tail[:, 0] < .95)]
d_ = np.gradient(on_grass[:, :2], axis=0)
d_ = np.stack([-d_[:, 1], d_[:, 0]], 1) / np.linalg.norm(d_, axis=1)[:, None]
strip = np.concatenate([on_grass[::4, :2] + d_[::4] * .011, on_grass[::-4, :2] - d_[::-4] * .011])

# clay pot with a small shrub
clay = gb.Nodes('H_clay')
cp = clay.new('ShaderNodeNewGeometry').outputs['Position']
ca, cz = clay.noise(cp, 22, 5, .65), clay.new('ShaderNodeSeparateXYZ')
clay.put(cz.inputs[0], cp)
lime = clay.math('MULTIPLY', clay.ramp(ca, .45, .62), clay.ramp(cz.outputs[2], .20, .05))
clay_m = clay.out(clay.bsdf(clay.mix(clay.math('MULTIPLY', lime, .7),
            clay.mix(clay.ramp(ca, .3, .7), (.27, .105, .052), (.38, .165, .090)), (.50, .45, .39)), .78,
        clay.bump(clay.noise(cp, 190, 3), .0006, .7), .3))
pr = [(0, 0), (.108, 0), (.113, .004), (.133, .165), (.146, .166), (.150, .172), (.151, .208), (.146, .214),
    (.135, .213), (.131, .205), (.126, .185), (0, .183)]
N_ = 56
px_, py_ = POT[0], -SLAB_D + POT[1]
v = np.array([(px_ + r * math.cos(a), py_ + r * math.sin(a),
            SLAB_Z + z) for r, z in pr for a in np.arange(N_) / N_ * 2 * np.pi])
Q_ = [(i * N_ + j, i * N_ + (j + 1) % N_, (i + 1) * N_ + (j + 1) % N_,
        (i + 1) * N_ + j) for i in range(len(pr) - 1) for j in range(N_)]
gb.link('H_pot', gb.Soup().add(v, Q_).mesh('H_pot', [clay_m]))
earth = gb.Soup().add([(px_, py_, SLAB_Z + .192)]
    + [(px_ + .13 * math.cos(a), py_ + .13 * math.sin(a), SLAB_Z + .187) for a in np.arange(24) / 24 * 6.2832], None,
    [(0, i + 1, (i + 1) % 24 + 1) for i in range(24)])
gb.link('H_earth', earth.mesh('H_earth', [lawn.soil_material('H_soil')]))
for i in range(6):
    a = i * 2.4
    leaves.branch('beech', (px_ + .03 * math.cos(a), py_ + .03 * math.sin(a), SLAB_Z + .19),
        (.38 * math.cos(a), .38 * math.sin(a), 1), g.uniform(.30, .44), SUN, None, 40 + i, level='mid', yellow=0,
        density=1.25)

# ------------------------------------------------------------------ lawn
things = [lawn.thing('slab', gb.box(0, -SLAB_D, WALL_W + .5, .3), top=SLAB_Z), lawn.thing('wall', gb.box(-.10, .0, 0, 4), top=2.6), lawn.thing('hose', strip, top=.045, soft=True),
          lawn.lane([(1.95, -2.3), (1.2, -3.6), (-.4, -4.8), (-3.4, -6.4)], .42, .62)]
things += [lawn.thing(k, p, top=.05 if k == 'fence' else 1.8) for k, p in fences] + [lawn.thing('post',
        gb.box(x - .045, y - .045, x + .045, y + .045), top=1.8) for x, y in posts]
L = lawn.grow(gb.box(-7.4, -7.6, 5.0, 1.2), things, cams=list(CAMS.values()), width=WIDTH, seed=11, clover=.38,
    weeds=.45)
leaves.litter(L, 'fallen', per_m2=1.6, seed=3)
gd = gb.rng(5, 'on the slab')
leaves.lay('fallen',
    np.stack([np.concatenate([gd.uniform(.1, 4.4, 5), (.30, .16)]),
            np.concatenate([gd.uniform(-2.2, -.25, 5), (-.11, -.19)])], 1), SLAB_Z + .002, seed=8, label='SLAB')
beyond = gb.Soup().add([(-60, 1.0, -.02), (60, 1.0, -.02), (60, 80, -.02), (-60, 80, -.02), (-60, -60, -.03),
        (-7.3, -60, -.03), (-7.3, 1, -.03), (-60, 1, -.03), (-7.3, -60, -.04), (40, -60, -.04), (40, -7.5, -.04),
        (-7.3, -7.5, -.04)], [(0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11)])
gb.link('BEYOND', beyond.mesh('BEYOND', [paint('BEYOND', (.055, .075, .030), .9, .1)], False))

# ------------------------------------------------------------------ trees: neighbours behind the fence, a branch at
# arm's length
for i, (n, x, y, h,
    r) in enumerate((('maple', -3.4, 6.2, 7.6, 2.9), ('beech', -7.4, 5.0, 6.0, 2.2), ('maple', -.9, 9.5, 8.4, 3.0),
        ('beech', -11.5, -1.6, 6.2, 2.3), ('maple', -12.5, 2.2, 8.0, 2.9), ('maple', -13.5, -13.5, 7.0, 2.8),
        ('beech', -11.8, -17.5, 6.0, 2.4), ('beech', -15.5, -8.6, 4.4, 1.9))):
    leaves.crown(n, (x, y, 0), h, r, seed=60 + i)
BR = leaves.branch('maple', (-2.15, -5.05, 2.08), (.93, -.52, -.30), 1.10, SUN, CAMS['leaf'], 4, sun_gap=.085,
    clear=.24)

# ------------------------------------------------------------------ picture
sc.cycles.max_bounces, sc.cycles.diffuse_bounces, sc.cycles.glossy_bounces, sc.cycles.transmission_bounces, sc.cycles.transparent_max_bounces = 10, 4, 3, 8, 8
sc.cycles.sample_clamp_indirect = 40
shots = {}
for v_, q_ in VIEWS.items():
    sc.camera = CAMS[v_]
    c_ = rl.camera(sc, CAMS[v_], ev='meter', kelvin=5300, over=q_.get('over', 0), lens=q_['lens'], f=q_['f'],
        focus=q_['focus'])
    shots[v_] = dict(exposure=c_['exposure'], say=c_['say'])
    print(v_, c_['say'])
sc['shots'] = json.dumps(shots)
print('ALL', gb.cost(), 'build %.0f s' % (time.time() - T0), flush=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=False)
if '--and' in A:
    OUT = os.path.dirname(OUT)
    render(opt('--and', '').split(','))
