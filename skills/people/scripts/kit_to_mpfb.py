"""Puts a movement with pinned feet onto the skeleton of a person made with MPFB, as keys on its bones, inside Blender.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, kit_to_mpfb
    r = kit_to_mpfb.drive(p.rig, "sit.npz", rig="mixamo", frame_start=1)      # p from people.make; r: size, pictures

The way of a movement: recording.bvh -> soma_to_kit -> action.npz -> this file -> person. moves.py calls it for you;
use it directly only for a movement of your own.

MPFB offers several skeletons. Take "mixamo": 52 bones, fingers, plain names (the table below also knows game_engine).
How it works: every bone gets the turn of the source bone IN THE WORLD, corrected by the difference of the two rest
poses (A-poses with different arm angles); the size comes from the length of the legs, so a child of 1.2 m makes smaller
steps by itself; then both legs are solved again so that the ankles stand exactly where the pinned feet stand.

    python kit.py run kit_to_mpfb -- test RIG.json ACTION.npz [size]      checks it without a person, on a skeleton
                                      built from MPFB's own bone table (src/mpfb/data/rigs/standard/rig.mixamo.json)

Measured: arms right to 0.2 degrees, ankles within 3.4 mm of their pinned places. fingers= curls the free fingers
(0 straight, 1 fist); the recordings know nothing about fingers.
"""

# kit: runs=module needs=nanolize card=no test=test_people from=nanolize,mpfb

import json
import os
import sys


import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy  # noqa: E402
from mathutils import Quaternion  # noqa: E402
from walking_kit import mocap  # noqa: E402

# bone of the simple skeleton: (bone of the rig, the bone it points at); None = both rest poses stand straight
MIXAMO = {"hips": ("Hips", None), "spine": ("Spine", None), "spine2": ("Spine1", None), "chest": ("Spine2", None),
          "neck": ("Neck", None), "head": ("Head", None)}
GAME = {"hips": ("pelvis", None), "spine": ("spine_01", None), "spine2": ("spine_02", None), "chest": ("spine_03", None),
        "neck": ("neck_01", None), "head": ("head", None)}
for s, S, g in (("L", "Left", "_l"), ("R", "Right", "_r")):
    MIXAMO.update({f"shoulder.{s}": (S + "Shoulder", None), f"upper_arm.{s}": (S + "Arm", S + "ForeArm"),
                   f"forearm.{s}": (S + "ForeArm", S + "Hand"), f"hand.{s}": (S + "Hand", S + "HandMiddle1"),
                   f"thigh.{s}": (S + "UpLeg", S + "Leg"), f"shin.{s}": (S + "Leg", S + "Foot"),
                   f"foot.{s}": (S + "Foot", S + "ToeBase"), f"toe.{s}": (S + "ToeBase", None)})
    GAME.update({f"shoulder.{s}": ("clavicle" + g, None), f"upper_arm.{s}": ("upperarm" + g, "lowerarm" + g),
                 f"forearm.{s}": ("lowerarm" + g, "hand" + g), f"hand.{s}": ("hand" + g, "middle_01" + g),
                 f"thigh.{s}": ("thigh" + g, "calf" + g), f"shin.{s}": ("calf" + g, "foot" + g),
                 f"foot.{s}": ("foot" + g, "ball" + g), f"toe.{s}": ("ball" + g, None)})
RIGS = {"mixamo": ("mixamorig:", MIXAMO), "game_engine": ("", GAME)}


def _load(action):
    d = action if isinstance(action, dict) else mocap.load(action)
    return mocap.quat2mat(np.asarray(d["quat"], float)), np.asarray(d["root"], float), d


def solve(rest, parent, table, W_kit, root_kit):
    """numpy only. rest: {bone: head (3)} of the rig in metres; parent: {bone: parent}. Returns turns {bone: (F,3,3)},
    the path of the root bone (F,3), the size factor and the wanted ankles."""
    P = mocap.fk(W_kit, root_kit)
    h = {k: np.asarray(rest[v[0]], float) for k, v in table.items()}
    leg = np.mean([np.linalg.norm(h["thigh." + s] - h["shin." + s]) + np.linalg.norm(h["shin." + s] - h["foot." + s])
            for s in "LR"])
    i = mocap.IDX
    leg_kit = np.linalg.norm(mocap.HEAD[i["thigh.L"]] - mocap.HEAD[i["shin.L"]]) + np.linalg.norm(
        mocap.HEAD[i["shin.L"]] - mocap.HEAD[i["foot.L"]])
    k = leg / leg_kit
    W = {}
    for b, (bone, to) in table.items():
        w = W_kit[:, i[b]]
        if to:
            w = w @ mocap.minrot(np.asarray(rest[to], float) - h[b], mocap.TAIL[i[b]] - mocap.HEAD[i[b]])
        W[b] = w
    for s in "LR":  # the sole stays flat where the kit's sole is flat
        W["foot." + s], W["toe." + s] = W_kit[:, i["foot." + s]].copy(), W_kit[:, i["toe." + s]].copy()
    mid_kit = (P[:, i["thigh.L"]] + P[:, i["thigh.R"]]) / 2
    mid = (h["thigh.L"] + h["thigh.R"]) / 2
    lift = np.mean([h["foot." + s][2] - k * mocap.HEAD[i["foot." + s]][2] for s in "LR"])
    root = k * mid_kit + [0, 0, lift] - np.einsum("fij,j->fi", W["hips"], mid - h["hips"])
    ankle = {}
    for s in "LR":
        hip = root + np.einsum("fij,j->fi", W["hips"], h["thigh." + s] - h["hips"])
        goal = k * P[:, i["foot." + s]] + [0, 0, h["foot." + s][2] - k * mocap.HEAD[i["foot." + s]][2]]
        a, b = h["shin." + s] - h["thigh." + s], h["foot." + s] - h["shin." + s]
        l1, l2 = np.linalg.norm(a), np.linalg.norm(b)
        knee = hip + np.einsum("fij,j->fi", W["thigh." + s], a)
        foot = knee + np.einsum("fij,j->fi", W["shin." + s], b)
        v = goal - hip
        d = np.clip(np.linalg.norm(v, axis=1), abs(l1 - l2) + 1e-3, (l1 + l2) * 0.9995)
        u = mocap._unit(v)
        n = mocap._unit((knee - hip) - u * np.sum((knee - hip) * u, axis=1, keepdims=True))
        x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
        knee2 = hip + u * x[:, None] + n * np.sqrt(np.maximum(l1 * l1 - x * x, 0))[:, None]
        W["thigh." + s] = mocap.minrot(knee - hip, knee2 - hip) @ W["thigh." + s]
        W["shin." + s] = mocap.minrot(foot - knee, hip + u * d[:, None] - knee2) @ W["shin." + s]
        ankle[s] = goal
    return W, root, k, ankle


def drive(arm, action, rig="mixamo", frame_start=1, fingers=0.35):
    """Key the armature `arm` (its object scale and turn stay yours: place it with the object, not with the bones).
    fingers: how far the free fingers curl, 0 straight .. 1 fist; MPFB's rest hand is a flat, spread hand."""
    prefix, names = RIGS[rig]
    table = {b: (prefix + v[0], prefix + v[1] if v[1] else None) for b, v in names.items()}
    bones = arm.data.bones
    missing = [v[0] for v in table.values() if v[0] not in bones]
    if missing:
        raise SystemExit(f"{arm.name} is no {rig} rig, missing: {missing[:4]}")
    rest = {b.name: np.array(b.head_local) for b in bones}
    W_kit, root_kit, act = _load(action)
    W, root, k, ankle = solve(rest, {b.name: b.parent.name if b.parent else None for b in bones}, table, W_kit,
        root_kit)
    F = len(root)
    of = {v[0]: W[b] for b, v in table.items()}
    eye = np.broadcast_to(np.eye(3), (F, 3, 3))

    def turn_of(bone):  # world turn of a bone; a bone without a role follows its parent
        while bone is not None:
            if bone.name in of:
                return of[bone.name]
            bone = bone.parent
        return eye

    frames = frame_start + np.arange(F) * bpy.context.scene.render.fps / float(act["fps"])
    ad = arm.animation_data_create()
    ad.action = bpy.data.actions.new(arm.name + "_move")
    todo = [bones[v[0]] for v in table.values()]
    curl = [b for b in bones if rig == "mixamo" and "Hand" in b.name and b.name[-1] in "123"
        and "Thumb" not in b.name]

    def curve(path, index, values):
        fc = ad.action.fcurves.new(path, index=index)
        fc.keyframe_points.add(len(values))
        fc.keyframe_points.foreach_set("co", np.stack([frames[:len(values)], values], 1).ravel())
        fc.keyframe_points.foreach_set("interpolation", [1] * len(values))  # linear
        fc.update()
        if ad.action_slot is None:  # Blender 4.4 and newer: an action without its slot moves nothing
            ad.action_slot = ad.action.slots[0]

    for b in todo:
        R = np.array(b.matrix_local.to_3x3())
        basis = R.T @ np.swapaxes(turn_of(b.parent), 1, 2) @ of[b.name] @ R
        q = mocap.mat2quat(basis)
        flip = np.cumprod(np.r_[1, np.where((q[1:] * q[:-1]).sum(1) < 0, -1, 1)])
        q = q * flip[:, None]
        arm.pose.bones[b.name].rotation_mode = "QUATERNION"
        for c in range(4):
            curve(f'pose.bones["{b.name}"].rotation_quaternion', c, q[:, c])
        if b.name == table["hips"][0]:
            loc = np.einsum("ij,fj->fi", R.T, root - rest[b.name])
            for c in range(3):
                curve(f'pose.bones["{b.name}"].location', c, loc[:, c])
    for b in curl:  # bend towards the palm: about the axis across the hand
        side = "Left" if "Left" in b.name else "Right"
        hand = rest[f"{prefix}{side}Hand"]
        across = rest[f"{prefix}{side}HandPinky1"] - rest[f"{prefix}{side}HandIndex1"]
        along = rest[f"{prefix}{side}HandMiddle1"] - hand
        palm = np.cross(along, across) * (1 if side == "Left" else -1)
        ax = mocap._unit(np.cross(along, palm))
        R = np.array(b.matrix_local.to_3x3())
        ang = -fingers * np.radians({"1": 55, "2": 75, "3": 45}[b.name[-1]])
        pb = arm.pose.bones[b.name]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion(R.T @ ax, ang)
    return dict(size=float(k), frames=F, first=float(frames[0]), last=float(frames[-1]), ankle=ankle,
                contact=np.asarray(act["contact"]), meta=str(act["meta"]))


def rig_from_table(path, size=1.0):
    """TEST ONLY: MPFB's skeleton without its body, from src/mpfb/data/rigs/standard/rig.*.json (default positions)."""
    t = json.load(open(path))
    t = t.get("bones", t)
    data = bpy.data.armatures.new("test")
    arm = bpy.data.objects.new("test", data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n, b in t.items():
        e = data.edit_bones.new(n)
        e.head = [size * v for v in b["head"]["default_position"]]
        e.tail = [size * v for v in b["tail"]["default_position"]]
        e.roll = b.get("roll", 0)
    for n, b in t.items():
        if b.get("parent"):
            data.edit_bones[n].parent = data.edit_bones[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def test(table_file, action, size=1.0):
    sc = bpy.context.scene
    sc.render.fps = 24
    arm = rig_from_table(table_file, size)
    rig = "mixamo" if "mixamo" in os.path.basename(table_file) else "game_engine"
    r = drive(arm, action, rig)
    prefix, names = RIGS[rig]
    W_kit, root_kit, _ = _load(action)
    err, slide = {}, {"L": [], "R": []}
    start = {"L": None, "R": None}
    low = 9.0
    for f in range(r["frames"]):
        sc.frame_set(int(r["first"]) + f)
        pb = arm.pose.bones
        for b in ("upper_arm.L", "upper_arm.R", "forearm.L", "forearm.R", "thigh.L", "thigh.R", "shin.L", "shin.R"):
            v = pb[prefix + names[b][1]].head - pb[prefix + names[b][0]].head
            i = mocap.IDX[b]
            w = W_kit[f, i] @ (mocap.TAIL[i] - mocap.HEAD[i])
            err.setdefault(b[:-2],
                []).append(np.degrees(np.arccos(np.clip(np.dot(v.normalized(), w / np.linalg.norm(w)), -1, 1))))
        for si, s in enumerate("LR"):
            p = np.array(pb[prefix + names["foot." + s][0]].head)
            low = min(low, p[2])
            slide[s].append(1000 * np.linalg.norm(p - r["ankle"][s][f]))
    print(f"TEST {os.path.basename(table_file)} size {size}: {r['frames']} pictures, factor {r['size']:.3f}; limbs off by (mean / worst deg): " +
          ", ".join(f"{k} {np.mean(v):.1f}/{np.max(v):.1f}" for k, v in err.items()) +
          f"; ankles off their pinned places by at most {max(slide['L']):.1f} / {max(slide['R']):.1f} mm; lowest ankle {low:.3f} m")
    ok = np.max(err["upper_arm"]) < 1 and np.max(err["forearm"]) < 1 and max(slide["L"] + slide["R"]) < 15 * size + 5
    print("RESULT", "OK" if ok else "BAD")
    return arm, r


if __name__ == "__main__" and "--" in sys.argv:
    a = sys.argv[sys.argv.index("--") + 1:]
    if a and a[0] == "test":
        test(a[1], a[2], float(a[3]) if len(a) > 3 else 1.0)
