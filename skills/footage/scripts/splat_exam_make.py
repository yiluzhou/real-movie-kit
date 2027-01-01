"""Draws the exam for splats: a walk through the workshop of the kit as a phone would film it, with its true cameras,
and twelve control views from places where the phone never was.

    python kit.py run splat_exam_make -P skills/start/examples/workshop.py -- FOLDER [--only 0,30,60] [--samples 48]

FOLDER then holds pictures/, camera.json (true cameras), points.ply (about 2,000 points, as a camera finder gives them)
and views/. The one in data/exam_workshop was made with it; processor only, about 15 minutes. What is there already is
skipped. Any other scene script with a closed room works after changing WALK and VIEWS.
"""

# kit: runs=blender card=no

import json
import math
import os
import random
import struct
import sys

import bpy
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if not a:
    sys.exit(__doc__)
opt = lambda n, d: a[a.index(n) + 1] if n in a else d
OUT = os.path.abspath(a[0])
W, H, N, LENS = 480, 270, 112, 24
S = bpy.context.scene
S.frame_set(S.frame_end)                                                     # lid and lamp stand still
cam = S.camera
cam.animation_data_clear()
cam.data.lens, cam.data.sensor_width, cam.data.dof.use_dof = LENS, 36, False
S.render.use_motion_blur = False
S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = W, H, 100
S.render.image_settings.file_format, S.render.image_settings.quality = "JPEG", 88
S.cycles.device, S.cycles.samples, S.cycles.use_denoising = "CPU", int(opt("--samples", 48)), True
S.view_settings.exposure += .1                                               # one exposure for all


def place(at, to):
    cam.location = at
    cam.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()


def walk(k):
    """once round the bench; the phone looks across the room, turns to the walls and back, and goes up and down a little"""
    t = 2 * math.pi * k / N
    at = (1.75 * math.cos(t), .1 + 1.95 * math.sin(t), 1.45 + .25 * math.sin(3 * t))
    look = t + math.pi + .9 * math.sin(4 * t)
    return at, (at[0] + math.cos(look), at[1] + math.sin(look), at[2] - .22 + .12 * math.cos(5 * t))


r = random.Random(5)
VIEWS = []
while len(VIEWS) < 12:                                                       # inside the walk or outside it, never on it
    t, far = r.uniform(0, 2 * math.pi), r.choice((.62, 1.14))
    at = (1.75 * far * math.cos(t), .1 + 1.95 * far * math.sin(t), r.uniform(1.0, 1.95))
    b = t + math.pi + r.uniform(-.7, .7)
    VIEWS.append((at, (at[0] + math.cos(b), at[1] + math.sin(b), at[2] + r.uniform(-.35, .05))))

only = [int(q) for q in opt("--only", "").split(",") if q]
P = []


def series(folder, names, cameras, points=0):
    M = []
    for k, (at, to) in enumerate(cameras):
        place(at, to)
        M.append([[round(v, 6) for v in row] for row in cam.matrix_world])
        f = "%s/%s" % (folder, names % k)
        if (not only or k in only) and not os.path.exists(f):
            S.render.filepath = f
            bpy.ops.render.render(write_still=True)
        if points and os.path.exists(f):
            im = bpy.data.images.load(f)
            px = list(im.pixels)
            D, n = bpy.context.evaluated_depsgraph_get(), 0
            while n < points:
                x, y = r.randrange(W), r.randrange(H)
                d = cam.matrix_world.to_3x3() @ Vector(((x + .5 - W / 2) / W * 36, (y + .5 - H / 2) / W * 36, -LENS))
                hit, p, *_ = S.ray_cast(D, cam.matrix_world.translation, d.normalized())
                n += 1
                if hit and p.length < 9:
                    P.append((*p, *[int(255 * q) for q in px[4 * (y * W + x):][:3]]))
            bpy.data.images.remove(im)
    return dict(kind="placed", fps=1.0, first=0, k1=0.0, k2=0.0, lens_mm=LENS, width=W, height=H, focal_px=LENS / 36 * W, n=len(M), points=[], frames=list(range(len(M))), matrix=M)


for d in ("pictures", "views/photos"):
    os.makedirs(OUT + "/" + d, exist_ok=True)
J = series(OUT + "/pictures", "%06d.jpg", [walk(k) for k in range(N)], 18)
json.dump(J, open(OUT + "/camera.json", "w"))
json.dump(series(OUT + "/views/photos", "%04d.jpg", VIEWS), open(OUT + "/views/truth.json", "w"))
with open(OUT + "/points.ply", "wb") as f:
    f.write(("ply\nformat binary_little_endian 1.0\nelement vertex %d\nproperty float x\nproperty float y\nproperty float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n" % len(P)).encode())
    for p in P:
        f.write(struct.pack("<3f3B", *p))
print("EXAM %s: %d pictures, 12 control views, %d points" % (OUT, N, len(P)))
