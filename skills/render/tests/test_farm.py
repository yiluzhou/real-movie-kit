"""Do the tools for several computers work? With a made-up second computer: a folder that only gets what is sent to it.

    python kit.py test test_farm            about three minutes, processor only; must end with ALL RIGHT

Sending, starting, looking, stopping; then one small film shared between this computer and the made-up ones: with
textures that have to be found again over there, with a stop in the middle, with a computer that spoils one picture, one
whose pictures are a little darker, and one that cannot clean its noise. Every picture of the film must be the one that
a plain loop draws here. Not tested this way: SSH itself and the scheduled tasks of Windows.
"""



# kit: runs=python needs=blender slow=200s

import json
import os
import shutil
import subprocess
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import picture_gate as gate
import render_film as loop

T, bad = moviekit.temp("test_farm"), []
shutil.rmtree(T, ignore_errors=True)
for d in ("film/tex", "elsewhere", "plain"):
    os.makedirs(T + "/" + d)
TOOLS = moviekit.skill("render", "scripts")
N = 20
cv2.imwrite(T + "/film/tex/checker.png",
    np.kron(np.indices((8, 8)).sum(0) % 2, np.ones((16, 16))).astype(np.uint8)[...,
        None] * np.uint8([200, 180, 90]) + 40)
cv2.imwrite(T + "/elsewhere/stripes.png", np.tile((np.arange(128) // 8 % 2 * 160 + 60).astype(np.uint8), (128, 1)))
open(T + "/make.py", "w", encoding="utf-8").write('''
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
T = %r
bpy.ops.wm.save_as_mainfile(filepath=T + "/film/scene.blend")
s = bpy.context.scene
s.render.engine = "CYCLES"
c = s.cycles
c.samples, c.use_denoising, c.seed, c.use_adaptive_sampling = 8, True, 3, False
c.denoiser, c.denoising_input_passes, c.denoising_prefilter, c.denoising_quality = "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL", "ACCURATE", "HIGH"
s.render.resolution_x, s.render.resolution_y = 192, 108
s.frame_start, s.frame_end = 1, %d
def thing(o, picture):
    m = bpy.data.materials.new(o.name)
    m.use_nodes = True
    n = m.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(picture)
    m.node_tree.links.new(n.outputs[0], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    o.data.materials.append(m)
bpy.ops.mesh.primitive_plane_add(size=14)
thing(bpy.context.object, T + "/elsewhere/stripes.png")
bpy.ops.mesh.primitive_cube_add(size=1.6, location=(-3, 0, .8))
box = bpy.context.object
thing(box, T + "/film/tex/checker.png")
for f, x in ((1, -3), (%d, 3)):
    box.location.x, box.rotation_euler.z = x, x / 3
    box.keyframe_insert("location", frame=f)
    box.keyframe_insert("rotation_euler", frame=f)
bpy.ops.object.light_add(type="SUN", rotation=(.6, .2, 0))
sun = bpy.context.object
sun.name = "Sun"
for f, e in ((1, 4), (11, 4), (12, 9), (13, 4)):         # a flash that is meant, in one single picture
    sun.data.energy = e
    sun.data.keyframe_insert("energy", frame=f)
for k in sun.data.animation_data.action.fcurves[0].keyframe_points:
    k.interpolation = "CONSTANT"
bpy.ops.object.camera_add(location=(0, -11, 4), rotation=(1.28, 0, 0))
s.camera = bpy.context.object
s.world = bpy.data.worlds.new("W")
s.world.use_nodes = True
s.world.node_tree.nodes["Background"].inputs[0].default_value = (.3, .4, .6, 1)
bpy.data.images["checker.png"].filepath = "//tex/checker.png"                  # one path relative to the scene, one absolute
bpy.ops.wm.save_mainfile()
i = s.render.image_settings
i.file_format, i.color_mode, i.color_depth = "PNG", "RGB", "8"
for f in range(1, %d):
    s.frame_set(f)
    s.render.filepath = "%%s/plain/%%04d.png" %% (T, f)
    bpy.ops.render.render(write_still=True)
''' % (T, N, N, N + 1))
# computers that do something wrong: one picture without sun, and everything a little darker
for name, rule in (("spoil_one", "s.frame_current == 16"), ("darker", "True")):
    open("%s/%s.py" % (T, name), "w", encoding="utf-8").write('''
import bpy
def wrong(s, d=None):
    if %s:
        s.view_settings.exposure = -.08 if %r == "darker" else -.6
    else:
        s.view_settings.exposure = 0
bpy.app.handlers.frame_change_pre.append(wrong)
''' % (rule, name))


def ok(name, good, what=""):
    print("TEST %s %s  %s" % ("ok " if good else "BAD", name, what), flush=True)
    if not good:
        bad.append(name)


SCENE = T + "/film/scene.blend"
r = subprocess.run([moviekit.tool("blender"), "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1", "-P",
        T + "/make.py"], capture_output=True, text=True, errors="replace", env=moviekit.child_env(cpu=True))
if r.returncode:
    sys.exit("WRONG the test scene could not be made\n" + r.stdout[-800:] + r.stderr[-800:])

# settings of their own, so that nothing of this computer is touched
settings = T + "/settings.json"
far = dict(address="local", copy=True, threads=4)
farm = dict(here=dict(address="local", threads=4, folder=T + "/here"), attic=dict(far, folder=T + "/attic"),
    cellar=dict(far, folder=T + "/cellar", extra=["-P", T + "/spoil_one.py"]),
    shed=dict(far, folder=T + "/shed", extra=["-P", T + "/darker.py"]))
json.dump(dict(moviekit.SETTINGS, store=moviekit.STORE, farm=farm), open(settings, "w", encoding="utf-8"), indent=1)
ENV = dict(os.environ, MOVIEKIT_SETTINGS=settings, CUDA_VISIBLE_DEVICES="-1", PYTHONUTF8="1")


def run(tool, *a, back=False):
    c = [sys.executable, "%s/%s.py" % (TOOLS, tool), *a]
    if back:
        return subprocess.Popen(c, env=ENV, stdout=open(T + "/back.txt", "w"), stderr=subprocess.STDOUT)
    r = subprocess.run(c, env=ENV, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=400)
    return r.returncode, r.stdout + r.stderr


def right(out, limit=0.0):
    """every picture of the film against the plain loop"""
    have, worst = gate.pictures(out), 0
    if sorted(have) != list(range(1, N + 1)):
        return False, "there are " + ", ".join(map(str, sorted(have)))
    for f, p in have.items():
        worst = max(worst, gate.compare("%s/plain/%04d.png" % (T, f), p)["soft"])
    return worst <= limit, "largest difference %.3f of 255" % worst


def who(out):
    if not os.path.exists(out + "/drawn_by.txt"):
        return {}
    t = [q.split() for q in open(out + "/drawn_by.txt", encoding="utf-8").read().splitlines()]
    return {n: sorted(int(f) for f, k in t if k == n) for n in {k for _, k in t}}


code, said = run("farm", "add", "barn", "--address", "192.0.2.10", "--user", "me", "--system", "linux", "--folder",
    "/home/me/farm", "--cards", "0,1", "--cannot-clean")
S = json.load(open(settings, encoding="utf-8"))
ok("add writes one computer and keeps the rest",
    code == 0 and S["farm"]["barn"]["cards"] == [0,
        1] and S["farm"]["barn"]["cleans"] is False and S["farm"]["attic"] == farm["attic"]
    and S["store"] == moviekit.STORE)
code, said = run("farm", "prepare", "attic")
ok("prepare", code == 0 and "NOT THE SAME" not in said and os.path.exists(T + "/attic/kit/lib/moviekit.py"),
    said.strip().split("\n")[-1])
code, said = run("farm", "attic")
ok("a glance", code == 0 and "attic" in said and "processor" in said, said.strip()[:120])
code, one = run("farm", "send", "attic", T + "/film")
code2, two = run("farm", "send", "attic", T + "/film")
rest = T.replace(":", "", 1)
ok("sends only what is new",
    code == code2 == 0 and "2 files sent" in one and "0 files sent" in two
    and os.path.exists("%s/attic/files/%s/film/tex/checker.png" % (T, rest)), one.strip().split("\n")[0])
code, said = run("farm", "run", "attic", "still", "--wait", "90", "--", "{blender}", "-b", SCENE, "-o",
    "{out}/still_", "-f", "3")
run("farm", "fetch", "attic", "still_0003.png", T + "/fetched")
ok("a job with a path of this computer, and its picture comes back",
    code == 0 and os.path.exists(T + "/fetched/still_0003.png"), said.strip().split("\n")[-1][-90:])
run("farm", "run", "attic", "sleep", "--", "{python}", "-c",
    "import time; print('asleep', flush=True); time.sleep(300)")
time.sleep(1.5)
_, a = run("farm", "look", "attic", "sleep")
run("farm", "stop", "attic", "sleep")
_, b = run("farm", "look", "attic", "sleep")
ok("looks at a job and ends it", "running" in a and "asleep" in a and "ended with code -9" in b,
    b.strip().split("\n")[0])

# files of many sizes: once the end of the stream was left unread and both sides waited for ever
import farm as tool

pc = tool.PC("attic", farm["attic"])
rng, t, same = np.random.default_rng(2), time.time(), True
for k in range(12):
    data = {"out/%04d.bin" % i: rng.bytes(int(rng.integers(1, 60000))) for i in range(1 + k % 5)}
    for n, b in data.items():
        open(T + "/attic/" + n, "wb").write(b)
    same &= sorted(pc.fetch(list(data), T + "/fetched", drop=True)) == sorted(data)
    same &= all(open(T + "/fetched/" + os.path.basename(n), "rb").read() == b for n, b in data.items())
ok("twelve fetches of many sizes", same and time.time() - t < 60, "%.1f s" % (time.time() - t))

# the whole film on two computers, with a stop in the middle
A = T + "/shared"
p = run("farm_share", SCENE, A, "--on", "here,attic", "--batch", "3", "--memory", "1", back=True)
t = time.time()
while len(loop.done(A)) < 5 and p.poll() is None and time.time() - t < 120:
    time.sleep(0.2)
open(A + "/stop", "w").close()
code = p.wait(120)
n = len(loop.done(A))
ok("stops when it is told to", code == 3 and 5 <= n < N and not os.path.exists(A + "/stop"), "%d pictures" % n)
code, said = run("farm_share", SCENE, A, "--on", "here,attic", "--batch", "3", "--memory", "1")
good, what = right(A)
W = who(A)
ok("goes on, and every picture is the one of a plain loop", code == 0 and good, what)
ok("both have drawn, nothing twice", set(W) == {"here", "attic"} and sum(map(len, W.values())) == N,
    {k: len(v) for k, v in W.items()})
ok("the flash that is meant stays", 12 in gate.pictures(A) and "LOOK AT picture 12" in said)
ok("the texture was found over there by another path",
    os.path.exists("%s/attic/files/%s/elsewhere/stripes.png" % (T, rest)))
ok("no litter",
    not [q for q in os.listdir(A) if q in ("arrived", "raw", "clean", "share.run", "ask.json", "needs.json")],
    sorted(q for q in os.listdir(A) if not q.endswith(".png")))

# a computer that spoils one picture
os.remove(A + "/0016.png")
code, said = run("farm_share", SCENE, A, "--on", "cellar,here", "--memory", "1", "--no-exam")
good, what = right(A)
ok("a spoiled picture is put aside and drawn by another",
    code == 0 and good and "PUT ASIDE picture 16 of cellar" in said and 16 in who(A)["here"] + who(A).get("attic",
        []), what)

# one whose pictures are all a little darker
B = T + "/exam"
code, said = run("farm_share", SCENE, B, "--on", "here,shed", "--memory", "1")
good, what = right(B)
ok("a computer that fails the exam is left out",
    code == 0 and good and "shed IS LEFT OUT" in said and set(who(B)) == {"here"},
    next((q for q in said.split("\n") if "EXAM" in q), "")[9:140])

# the same computer may take whole shots: nobody can compare across a cut
B = T + "/shots"
code, said = run("farm_share", SCENE, B, "--on", "here,shed", "--shots", "1-10,11-20", "--batch", "4", "--memory",
    "1", "--no-gate")
W = who(B)
shot = [{n for n, F in W.items() if any(a <= f <= b for f in F)} for a, b in ((1, 10), (11, 20))]
ok("whole shots for each computer",
    code == 0 and len(loop.done(B)) == N and [len(s) for s in shot] == [1, 1] and shot[0] != shot[1], shot)

# one that leaves the noise in; it is cleaned here
C = T + "/raw"
code, said = run("farm_share", SCENE, C, "--on", "here,attic", "--raw", "attic", "--clean", "cpu", "--batch", "3",
    "--memory", "1")
good, what = right(C, 0.3)
ok("pictures with noise are cleaned here", code == 0 and good and len(who(C).get("attic", [])) >= 3,
    what + ", attic drew %d" % len(who(C).get("attic", [])))

# a file that is missing over there ends the program before it draws a wrong picture
r = subprocess.run([moviekit.tool("blender"), "-b", SCENE, "-P", TOOLS + "/farm_remap.py"], capture_output=True,
    text=True, errors="replace", env=dict(moviekit.child_env(cpu=True), FARM_FILES=T + "/nothing"))
ok("all files are where they were: nothing to turn", r.returncode == 0 and "REMAP ok" in r.stdout)
os.rename(T + "/elsewhere", T + "/gone")
r = subprocess.run([moviekit.tool("blender"), "-b", SCENE, "-P", TOOLS + "/farm_remap.py"], capture_output=True,
    text=True, errors="replace", env=dict(moviekit.child_env(cpu=True), FARM_FILES=T + "/nothing"))
ok("a missing file ends the program", r.returncode == 3 and "MISSING" in r.stdout and "stripes.png" in r.stdout)
run("farm", "tidy", "attic", "--out")
ok("tidy",
    not os.path.exists(T + "/attic/jobs") and not os.path.exists(T + "/attic/out")
    and os.path.exists(T + "/attic/files"))
if not bad:
    shutil.rmtree(T, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad) + "  see " + T)
sys.exit(bool(bad))
