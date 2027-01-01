"""Draws one movement as a row of figures, the same man at several moments side by side, before it goes into a film.

    python kit.py run move_preview -- MOVEMENT OUT.png "0,1,2,3" [turn in degrees] [step in metres]

    MOVEMENT   a name of this kit ("sit", "open_gate"; walking_kit.ready() lists them), a .npz of soma_to_kit, or a .bvh
               of Kimodo
    "0,1,2,3"  the moments in seconds;  turn  90 = seen from the side;  step  distance between the figures, 1.1

Processor, 4 threads, about 25 s. The man is the dressed figure of NVIDIA's film kit (body CC0, MakeHuman). Its hand
mesh is not among what we fetch, so the sleeves end without hands: this picture is for judging the movement only.
"""

# kit: runs=blender needs=nanolize card=no from=nanolize

import os, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import walking_kit, soma_to_kit
walking_kit.folder()
import bpy, figures, dressed
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
file = walking_kit.clip(a[0])
act = walking_kit.mocap.load(file) if file.endswith(".npz") else soma_to_kit.action(file)
times = [float(t) for t in a[2].split(",")]
turn, step = float(a[3]) if len(a) > 3 else 90.0, float(a[4]) if len(a) > 4 else 1.1
figures.action_data = lambda name: act  # this movement instead of its own library
dressed.retarget = lambda clip, name: dict(clip, quat=dressed.shod(clip["quat"], clip["root"]))
if not os.path.exists(os.path.join(os.path.expanduser("~"), "assets", "closeup",
        "hand_hm08_L.npz")) and not os.environ.get("C2V_CLOSEUP_HAND"):
    dressed._hand = lambda *a, **k: print(
        "note: the hand mesh of NVIDIA's kit (hand_hm08_L.npz) is not here: sleeves without hands")
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
sc.render.fps = 24
for i, t in enumerate(times):
    arm = dressed.figure(f"P{i}", "move", height=1.76, wear="shirt" if i % 2 else "jacket",
        frame_start=1 - round(t * 24))
    k = min(round(t * 24), len(act["root"]) - 1)
    r = act["root"][k]
    h = np.radians(turn)
    arm.rotation_euler[2] = h
    arm.location = (i * step - (np.cos(h) * r[0] - np.sin(h) * r[1]), -(np.sin(h) * r[0] + np.cos(h) * r[1]), 0)
bpy.ops.mesh.primitive_plane_add(size=60)
m = bpy.data.materials.new("floor")
m.use_nodes = True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.32, .31, .29, 1)
bpy.context.object.data.materials.append(m)
bpy.ops.object.light_add(type="SUN", rotation=(.75, .25, .6))
bpy.context.object.data.energy = 3.2
bpy.context.object.data.angle = .02
sc.world = sc.world or bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes.get("Background") or sc.world.node_tree.nodes.new("ShaderNodeBackground")
bg.inputs[0].default_value = (.55, .68, .9, 1)
bg.inputs[1].default_value = .55
w = (len(times) - 1) * step + 1.5
mid = (len(times) - 1) * step / 2
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.lens = 50
dist = w * 50 / 36
cam.location = (mid, -dist, 1.25)
cam.rotation_euler = (Vector((mid, 0, .88)) - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 24
sc.cycles.use_denoising = True
sc.render.threads_mode = "FIXED"
sc.render.threads = 4
sc.render.resolution_x = 1600
sc.render.resolution_y = int(1600 * 2.15 / w)
sc.render.filepath = os.path.abspath(a[1])
sc.frame_set(1)
bpy.ops.render.render(write_still=True)
