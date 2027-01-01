"""Does the render loop keep its promises: order, going on, crash, pause, stop, changed scene, memory, light, freezing?

    python kit.py test test_render_film            about a minute, processor only; must end with ALL RIGHT

A small scene built by a script (a ball that rolls over a floor) is drawn in 96 x 54 pixels, and everything that goes
wrong in a long night is done to it on purpose. The pictures must be the same, pixel by pixel, as from a plain loop in
one program.
"""


# kit: runs=python needs=blender slow=70s

import glob
import os
import re
import shutil
import subprocess
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import render_film as loop

T, bad = moviekit.temp("test_render_film"), []
SCENE = T + "/build.py"
shutil.rmtree(T, ignore_errors=True)
os.makedirs(T)
open(SCENE, "w", encoding="utf-8").write('''
import bpy, os, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
s.cycles.samples, s.cycles.use_denoising, s.cycles.seed = 4, False, 3
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 192, 108, 50
s.frame_start, s.frame_end = 1, 14
bpy.ops.mesh.primitive_plane_add(size=20)
bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(-3, 0, 1))
ball = bpy.context.object
for f, x in ((1, -3), (14, 3)):
    ball.location.x = x
    ball.keyframe_insert("location", frame=f)
for o, c in ((ball, (.8, .1, .05, 1)), (bpy.data.objects["Plane"], (.5, .5, .5, 1))):
    m = bpy.data.materials.new(o.name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = c
    o.data.materials.append(m)
bpy.ops.object.light_add(type="SUN", rotation=(.6, .2, 0))
bpy.context.object.data.energy = 4
bpy.ops.object.camera_add(location=(0, -12, 4), rotation=(1.3, 0, 0))
s.camera = bpy.context.object
w = bpy.data.worlds.new("W")
s.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.3, .4, .6, 1)
at, mark = os.environ.get("CRASH_AT"), os.environ.get("CRASH_ONCE", "")
if at:                                                   # the night in which Blender falls over
    def fall(scene, d=None):
        if scene.frame_current == int(at) and not (mark and os.path.exists(mark)):
            if mark:
                open(mark, "w").close()
            os._exit(11)
    bpy.app.handlers.render_pre.append(fall)
''')
TOOL = [sys.executable, loop.__file__]
SMALL = ["--threads", "3", "--memory", "1", "--no-gate"]


def ok(name, good, what=""):
    print("TEST %s %s  %s" % ("ok " if good else "BAD", name, what), flush=True)
    if not good:
        bad.append(name)


def run(*a, **env):
    r = subprocess.run([*TOOL, *a], capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=dict(os.environ, **env), timeout=300)
    return r.returncode, r.stdout + r.stderr


def drawn(out):
    """the order in which the last programs drew"""
    return [int(q) for p in sorted(glob.glob(out + "/log_?.txt"),
            key=os.path.getmtime) for q in re.findall(r"DREW (\d+)",
            open(p, encoding="utf-8", errors="replace").read())]


def same(a, b):
    x, y = cv2.imread(a, cv2.IMREAD_UNCHANGED), cv2.imread(b, cv2.IMREAD_UNCHANGED)
    return x is not None and y is not None and x.shape == y.shape and not np.any(x != y)


# the truth: one program, one plain loop
plain = T + "/plain.py"
open(plain, "w", encoding="utf-8").write('''
import bpy
s = bpy.context.scene
s.cycles.device = "CPU"
i = s.render.image_settings
i.file_format, i.color_mode, i.color_depth = "PNG", "RGB", "8"
for f in range(1, 15):
    s.frame_set(f)
    s.render.filepath = "%s/plain/%%04d.png" %% f
    bpy.ops.render.render(write_still=True)
''' % T)
subprocess.run([moviekit.tool("blender"), "-b", "--factory-startup", "-t", "3", "-P", SCENE, "-P", plain],
    capture_output=True, env=moviekit.child_env(cpu=True))

A = T + "/a"
code, said = run(SCENE, A, *[q for q in SMALL if q != "--no-gate"])
ok("the whole scene", code == 0 and len(loop.done(A)) == 14, said.strip().split("\n")[-1])
ok("every sixth first", drawn(A) == [1, 7, 13, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 14], drawn(A))
ok("the same pixels as a plain loop",
    all(same("%s/%04d.png" % (A, f), "%s/plain/%04d.png" % (T, f)) for f in range(1, 15)))
ok("compared with the neighbours at the end", "nothing stands out" in said)
ok("no litter",
    not [q for q in os.listdir(A) if q.endswith((".lock", ".json.part")) or "_part" in q or q.startswith("job")],
    os.listdir(A))

times = {f: t for f, t in loop.done(A).items()}
for f in (3, 9):
    os.remove("%s/%04d.png" % (A, f))
code, said = run(SCENE, A, *SMALL)
now = loop.done(A)
ok("goes on with what is missing",
    code == 0 and sorted(drawn(A)) == [3, 9] and all(now[f] == t for f, t in times.items() if f not in (3, 9)),
    drawn(A))

text = open(SCENE, encoding="utf-8").read()
open(SCENE, "w", encoding="utf-8").write(text + "\n# changed\n")
os.remove(A + "/0004.png")
code, said = run(SCENE, A, *SMALL)
ok("refuses a scene that has changed",
    code not in (0, 3) and "build.py" in said and not os.path.exists(A + "/0004.png"),
    said.strip().split("\n")[0][:110])
code, said = run(SCENE, A, *SMALL, "--mix")
ok("goes on with --mix", code == 0)

B, mark = T + "/b", T + "/fallen"
code, said = run(SCENE, B, *SMALL, CRASH_AT="5", CRASH_ONCE=mark)
ok("a crash in the night",
    code == 0 and len(loop.done(B)) == 14 and os.path.exists(mark) and "while drawing picture 5" in said
    and same(B + "/0005.png", T + "/plain/0005.png"))
C = T + "/c"
code, said = run(SCENE, C, *SMALL, CRASH_AT="6")
ok("a picture that always crashes is left out",
    code == 1 and sorted(loop.done(C)) == [f for f in range(1, 15) if f != 6] and "left out: 6" in said,
    said.strip().split("\n")[-2][-90:])

# pause and stop while it runs
D = T + "/d"
p = subprocess.Popen([*TOOL, SCENE, D, *SMALL], stdout=open(T + "/d.txt", "w"), stderr=subprocess.STDOUT)
words = lambda: open(T + "/d.txt", encoding="utf-8", errors="replace").read()


def until(what, limit=60):
    t = time.time()
    while time.time() - t < limit and not what():
        time.sleep(0.1)
    return what()


until(lambda: len(loop.done(D)) >= 2)
open(D + "/pause", "w").close()
ok("pause", until(lambda: "PAUSED" in words()), "%d pictures" % len(loop.done(D)))
n = len(loop.done(D))
time.sleep(1.5)
still = len(loop.done(D)) == n and not loop.in_work(D)
state = subprocess.run([*TOOL, "--look", D], capture_output=True, text=True).stdout
ok("nothing is drawn during the pause, and --look says so",
    still and "the file pause lies there" in state and "nobody draws" in state, state.split("\n")[0][-60:])
os.remove(D + "/pause")
ok("goes on by itself", until(lambda: len(loop.done(D)) > n))
open(D + "/stop", "w").close()
code = p.wait(60)
ok("stop", code == 3 and "ended by: stop" in words() and not os.path.exists(D + "/stop"),
    words().strip().split("\n")[-2][-70:])
code, said = run(SCENE, D, *SMALL, "--programs", "2")
ok("two programs finish it together, no picture twice",
    code == 0 and len(loop.done(D)) == 14 and len(drawn(D)) == len(set(drawn(D))))

code, said = run(SCENE, T + "/e", "--threads", "3", "--memory", "99999", "--minutes", "0.05")
ok("waits when memory is short, and ends in time", code == 3 and "99999 wanted" in said and not loop.done(T + "/e"),
    said.strip().split("\n")[0][9:])

F = T + "/f"
code, said = run(SCENE, F, *SMALL, "--freeze", "--frames", "1-3")
open(SCENE, "a", encoding="utf-8").write("raise SystemExit('broken by a later change')\n")
code2, said2 = run(SCENE, F, *SMALL, "--freeze", "--frames", "1-5")
ok("a frozen scene does not care about later changes",
    code == code2 == 0 and sorted(loop.done(F)) == [1, 2, 3, 4, 5] and same(F + "/0005.png", T + "/plain/0005.png"),
    said2.strip().split("\n")[-1][-80:])
code, said = run(SCENE, T + "/g", *SMALL)
ok("an error in the scene script ends it at once",
    code == 1 and said.count("a program has ended") <= 3 and "broken by a later change" in said)

open(SCENE, "w", encoding="utf-8").write(text)
L = T + "/light"
code, said = run(SCENE, L, *SMALL, "--frames", "1-3", "--light", "40,200,0,0,0,8", "--samples", "4")
import picture_gate

ok("pure light with record",
    code == 0 and sorted(loop.done(L)) == [1, 2,
        3] and all(os.path.exists(L + "/" + q) for q in ("light.json", "camera.json", "look.npy", "sun.npz")),
    said.strip().split("\n")[-1])
if code == 0:
    seen = picture_gate.read(L + "/f0002.exr", picture_gate.table(L))
    there = cv2.imread(T + "/plain/0002.png")[..., ::-1] / 255.0
    ok("the same picture as from the finished ones, apart from the noise",
        abs(float(seen.mean() - there.mean())) < 0.02, "%.3f and %.3f" % (seen.mean(), there.mean()))
if not bad:
    shutil.rmtree(T, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad) + "  see " + T)
sys.exit(bool(bad))
