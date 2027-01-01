"""Is a picture that was cleaned afterwards the same as one that Blender has cleaned itself?

    python kit.py test test_farm_clean            about a minute, processor only; must end with ALL RIGHT

A small noisy scene (glass, metal, a matt ground, one lamp) is drawn twice: with Blender's own cleaning, and with the
raw layers of farm_raw_layers.py and then farm_clean.py. For the three ways of cleaning that Blender knows, as 8 and 16
bit PNG, and as pure light of record.py with its distances.
"""


# kit: runs=python needs=blender

import json
import os
import shutil
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import picture_gate as gate
import render_film as loop

T, bad = moviekit.temp("test_farm_clean"), []
RAW, CLEAN = (moviekit.skill("render", "scripts", q) for q in ("farm_raw_layers.py", "farm_clean.py"))
shutil.rmtree(T, ignore_errors=True)
os.makedirs(T)
open(T + "/build.py", "w", encoding="utf-8").write('''
import bpy, os
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
c = s.cycles
c.samples, c.use_denoising, c.seed, c.use_adaptive_sampling = 12, True, 3, False
c.denoiser, c.denoising_input_passes, c.denoising_quality = "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL", "HIGH"
c.denoising_prefilter = os.environ["PREFILTER"]
s.render.resolution_x, s.render.resolution_y = 480, 270
s.frame_start, s.frame_end = 1, 2
s.view_settings.view_transform, s.view_settings.look, s.view_settings.exposure = "AgX", "AgX - Medium High Contrast", .4
def thing(make, place, colour, metal=0, rough=.5, glass=0):
    make()
    o = bpy.context.object
    o.location = place
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value, b["Metallic"].default_value, b["Roughness"].default_value, b["Transmission Weight"].default_value = (*colour, 1), metal, rough, glass
    o.data.materials.append(m)
    return o
P = bpy.ops.mesh
thing(lambda: P.primitive_plane_add(size=30), (0, 0, 0), (.6, .5, .35), rough=.9)
thing(lambda: P.primitive_monkey_add(size=2), (-1.6, 0, 1.1), (.8, .2, .1))
thing(lambda: P.primitive_uv_sphere_add(radius=.9), (.6, .3, .9), (.9, .9, .9), metal=1, rough=.15)
ball = thing(lambda: P.primitive_uv_sphere_add(radius=.6), (2.2, -.8, .6), (1, 1, 1), rough=0, glass=1)
for f, x in ((1, 2.2), (2, 2.5)):
    ball.location.x = x
    ball.keyframe_insert("location", frame=f)
bpy.ops.object.light_add(type="AREA", location=(3, -4, 5), rotation=(.8, .4, .5))
bpy.context.object.data.energy, bpy.context.object.data.size = 600, 1.5
bpy.ops.object.camera_add(location=(0, -9, 3), rotation=(1.33, 0, 0))
s.camera = bpy.context.object
s.world = bpy.data.worlds.new("W")
s.world.use_nodes = True
s.world.node_tree.nodes["Background"].inputs[0].default_value = (.1, .14, .2, 1)
''')


def ok(name, good, what=""):
    print("TEST %s %s  %s" % ("ok " if good else "BAD", name, what), flush=True)
    if not good:
        bad.append(name)


def draw(out, prefilter, kind, raw):
    """two pictures through the drawing program of this kit"""
    os.makedirs(out, exist_ok=True)
    job = out + "/job.json"
    json.dump(dict(task="film", out=out, kind=kind, first=[1], sun=None, around=[[0, 0, 1], 12]), open(job, "w"))
    c, e = loop.blender([T + "/build.py"], job, 4, extra=("-P", RAW) if raw else ())
    r = subprocess.run(c, env=dict(e, PREFILTER=prefilter, CUDA_VISIBLE_DEVICES="-1"), capture_output=True, text=True,
        errors="replace")
    if r.returncode:
        print((r.stdout + r.stderr)[-1500:])


ways = (("ACCURATE", "png"), ("NONE", "png16"), ("FAST", "png"), ("ACCURATE", "light"))
for way, kind in ways:
    n = "%s_%s" % (way, kind)
    draw("%s/own/%s" % (T, n), way, kind, False)
    draw("%s/raw/%s" % (T, n), way, kind, True)
size = sum(os.path.getsize(os.path.join(d, f)) for d, _, F in os.walk(T + "/raw") for f in F if f.startswith("raw_")
    and f.endswith(".exr")) / 8
r = subprocess.run([moviekit.tool("blender"), "-b", "--factory-startup", "-t", "4", "-P", CLEAN, "--", T + "/raw", T + "/clean", "--threads", "4"], capture_output=True, text=True, errors="replace",
                   env=dict(moviekit.child_env(cpu=True)))
ok("one program cleans all four folders", r.returncode == 0 and "CLEAN 8 pictures" in r.stdout,
    r.stdout.strip().split("\n")[-1][:150])
for way, kind in ways:
    n = "%s_%s" % (way, kind)
    a, b, raw = (gate.pictures("%s/%s/%s" % (T, q, n)) for q in ("own", "clean", "raw"))
    if sorted(a) != [1, 2] or sorted(b) != [1, 2]:
        ok(n, False, "pictures are missing: own %s, clean %s" % (sorted(a), sorted(b)))
        continue
    look = gate.table("%s/own/%s" % (T, n))
    R = [gate.compare(a[f], b[f], look) for f in (1, 2)]
    soft, mean = max(q["soft"] for q in R), max(q["mean"] for q in R)
    noisy = gate.compare(a[1], raw[1], look)["mean"]
    ok("%s: cleaned afterwards = cleaned by Blender" % n, soft < 0.25 and mean < 0.35 and noisy > 4 * mean,
        "largest block %.3f, mean %.3f of 255; before cleaning %.2f" % (soft, mean, noisy))

# the light picture carries its distances and can be developed like one that was drawn here
import OpenEXR


def layer(p, part):
    with OpenEXR.File(p, separate_channels=True) as f:
        return next(np.array(c.pixels) for q in f.parts for k, c in q.channels.items() if part in k
            and "Denois" not in k)


p, q = ("%s/%s/ACCURATE_light/f0002.exr" % (T, k) for k in ("own", "clean"))
ok("the light picture is an .exr", os.path.exists(p) and os.path.exists(q))
if os.path.exists(q):
    for k in ("Depth", "Mist"):
        x, y = layer(p, k), layer(q, k)
        ok("%s of the light picture" % k,
            x.shape == y.shape and np.abs(np.minimum(x, 1e5) - np.minimum(y, 1e5)).max() < 1e-3)
    import develop

    c, z, m = develop.read(q)
    ok("develop reads it",
        c.shape == (270, 480, 3) and z is not None and m is not None and 0.01 < float(c.mean()) < 100)
print("      raw layers: %.2f MB for a picture of 480 x 270, %.0f MB for 4K" % (size / 1e6, size / 1e6 * 64))

# what cannot work says so
open(T + "/build2.py", "w", encoding="utf-8").write(open(T + "/build.py", encoding="utf-8").read() + '''
s.use_nodes = True
g = s.node_tree.nodes.new("CompositorNodeGlare")
''')
json.dump(dict(task="film", out=T + "/no", kind="png", first=[1]), open(T + "/no.json", "w"))
os.makedirs(T + "/no")
c, e = loop.blender([T + "/build2.py"], T + "/no.json", 4, extra=("-P", RAW))
r = subprocess.run(c, env=dict(e, PREFILTER="NONE", CUDA_VISIBLE_DEVICES="-1"), capture_output=True, text=True,
    errors="replace")
ok("a scene with compositor nodes of its own is refused", r.returncode == 8 and not loop.done(T + "/no"),
    next((q for q in r.stdout.split("\n") if q.startswith("RAW this")), ""))
if not bad:
    shutil.rmtree(T, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad) + "  see " + T)
sys.exit(bool(bad))
