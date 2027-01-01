"""Turns a recorded or computed movement (BVH) into an action with pinned feet that our people can wear.

It reads two kinds of files: NVIDIA's 77 joints called SOMA (Kimodo, ARDY, GEM-X) and the clips of the CMU library.

    python kit.py run soma_to_kit bake MOTION.bvh OUT.npz [start second] [seconds]      a SOMA file
    python kit.py run soma_to_kit cmu CLIP.bvh OUT.npz [start second] [seconds]         a clip of the CMU library
    python kit.py run soma_to_kit check MOTION.bvh [more.bvh]      directions of the limbs, sliding feet, floating
    python kit.py run soma_to_kit pack MOTION.bvh OUT.bvh.gz       the same movement in a tenth of the size (numbers
                                      rounded to a thousandth of a degree and of a centimetre); moves.py reads it

In Blender afterwards: moves.act(p, "OUT.npz"). Files of movements.py keep their room exact with moves.made instead.

The base is mocap.py of NVIDIA's film kit (walking_kit.py); it is not changed, this file is a table of names plus four
corrections, each found by measuring:
  * the spine: SOMA's chest joint sits 20 cm above the hips, where the simple skeleton has "spine2". With the names
    taken one to one the trunk was up to 13 degrees off in a deep bend; as below it is 1.4 degrees.
  * TRAP: SOMA's "LeftLeg" is the THIGH (the shin is "LeftShin"); in CMU's and Mixamo's files "LeftLeg" is the SHIN.
  * the rest direction of a bone is read from ALL children of a joint. SOMA's head has jaw and eyes as children, its
    hand five fingers, its chest two collar bones: without correction the head hangs 31 degrees forward.
  * the unit is centimetres (Kimodo) or metres (GEM-X; tried with a made-up file only), not CMU's own; found from the
    length of the thigh.

"FLOATS" in the output of check: both feet are off the floor for that long. Look at the movement before using it.
"""

# kit: runs=module-python needs=nanolize card=no test=test_clips from=nanolize,kimodo,cmu-mocap

import json
import os
import sys


import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import gzip  # noqa: E402

from walking_kit import mocap, plain_load as _plain_load, unpacked  # noqa: E402

TABLE = {"hips": "Hips", "spine": "Spine2", "spine2": "Chest", "chest": "Chest", "neck": "Neck1", "head": "Head"}
for s, S in (("L", "Left"), ("R", "Right")):
    TABLE.update({f"shoulder.{s}": S + "Shoulder", f"upper_arm.{s}": S + "Arm", f"forearm.{s}": S + "ForeArm",
                  f"hand.{s}": S + "Hand", f"thigh.{s}": S + "Leg", f"shin.{s}": S + "Shin",
                  f"foot.{s}": S + "Foot", f"toe.{s}": S + "ToeBase"})
UPRIGHT = ["spine", "spine2", "chest", "neck", "head", "shoulder.L", "shoulder.R"]  # both rest poses stand straight


def unit_of(path):
    """Kimodo writes centimetres, GEM-X (in RGBMocap) metres: told apart by the length of the thigh."""
    src = _plain_load(path, 1.0)
    return 0.01 if np.linalg.norm(src["offset"][src["names"].index("LeftShin")]) > 3 else 1.0


def load_soma(path, unit=None, table=None):
    """mocap.load_bvh for SOMA files: same dictionary, rest directions set right."""
    table = table or TABLE
    src = _plain_load(path, unit_of(path) if unit is None else unit)
    off, names = src["offset"].copy(), src["names"]
    kids = {j: [k for k, p in enumerate(src["parent"]) if p == j] for j in range(len(names))}
    for b in UPRIGHT:  # rest pose = rest pose: our bone keeps its own direction
        i, j = mocap.IDX[b], names.index(table[b])
        off[kids[j]] = (mocap.TAIL[i] - mocap.HEAD[i]) / len(kids[j])
    for S in ("Left", "Right"):  # the hand points along its middle finger
        j = names.index(S + "Hand")
        if S + "HandMiddle2" in names:
            along = src["offset"][names.index(S + "HandMiddle1")] + src["offset"][names.index(S + "HandMiddle2")]
            off[kids[j]] = along / len(kids[j])
    src["offset"] = off
    return src


def cmu_action(path, start=0.0, seconds=6.0, lock=True):
    """The same for a clip of the CMU library. NVIDIA's distant figures take CMU's shoulder bone by its direction, which
    begins at the spine and climbs: on a dressed person the shoulders then stand up at the ears. As in its own
    dressed.retarget, only the TURN of the shoulder is taken here, and the hand goes straight on from the forearm."""
    def load(p, unit=None):
        src = _plain_load(p, unit)
        off = src["offset"].copy()
        for b in ("shoulder.L", "shoulder.R"):
            j = src["names"].index(mocap.SOURCE[b])
            kids = [k for k, q in enumerate(src["parent"]) if q == j]
            off[kids] = (mocap.TAIL[mocap.IDX[b]] - mocap.HEAD[mocap.IDX[b]]) / len(kids)
        src["offset"] = off
        return src
    mocap.load_bvh = load
    try:
        a = mocap.clip_action(path, start, seconds, lock=lock)
    finally:
        mocap.load_bvh = _plain_load
    for s in "LR":
        a["quat"][:, mocap.IDX["hand." + s]] = a["quat"][:, mocap.IDX["forearm." + s]]
    return a


def floating(act, height=0.02):
    """Longest time (s) in which neither foot is nearer than `height` to the floor. Walking, sitting, carrying: must be 0."""
    W = mocap.quat2mat(np.asarray(act["quat"], float))
    P = mocap.fk(W, np.asarray(act["root"], float))
    low = np.minimum.reduce([p[:, 2] for s in "LR" for p in mocap.sole_points(W, P, s)])
    run = best = 0
    for up in low > height:
        run = run + 1 if up else 0
        best = max(best, run)
    return best / float(act["fps"])


def action(path, start=0.0, seconds=None, lock=True, table=None):
    """The kit's action dictionary (quat, root, contact, meta ...) at 24 pictures a second, feet pinned."""
    src = _plain_load(path, unit_of(path))
    length = (src["G"].shape[0] - 1) / src["fps"]
    seconds = min(seconds or length, length - start)
    mocap.load_bvh = lambda p, unit=None: load_soma(p, None, table)
    try:
        return mocap.clip_action(path, start, seconds, lock=lock, joints=table or TABLE)
    finally:
        mocap.load_bvh = _plain_load


LIMBS = {"upper_arm": ("Arm", "ForeArm"), "forearm": ("ForeArm", "Hand"), "thigh": ("Leg", "Shin"),
    "shin": ("Shin", "Foot")}


def source_points(path):
    """Joint positions of the source in Blender axes, metres: the truth to compare with."""
    s = _plain_load(path, unit_of(path))
    P = np.zeros((s["G"].shape[0], len(s["names"]), 3))
    for j, p in enumerate(s["parent"]):
        if s["names"][j] == "Hips":
            P[:, j] = s["root"]
        elif p >= 0:
            P[:, j] = P[:, p] + np.einsum("fij,j->fi", s["G"][:, p], s["offset"][j])
    return s, P


def limb_error(path, table=None):
    """Largest and mean angle between each limb of the source and ours, in degrees, before the feet are pinned."""
    s, P = source_points(path)
    W, root, k = mocap.retarget(load_soma(path, None, table), table or TABLE)
    Q = mocap.fk(W, root)
    out = {}
    for limb, (a, b) in LIMBS.items():
        for side, S in (("L", "Left"), ("R", "Right")):
            want = mocap._unit(P[:, s["names"].index(S + b)] - P[:, s["names"].index(S + a)])
            i = mocap.IDX[f"{limb}.{side}"]
            have = mocap._unit(np.einsum("fij,j->fi", W[:, i], mocap.TAIL[i] - mocap.HEAD[i]))
            ang = np.degrees(np.arccos(np.clip((want * have).sum(1), -1, 1)))
            out[f"{limb}.{side}"] = (float(ang.max()), float(ang.mean()))
    trunk = mocap._unit(P[:, s["names"].index("Neck1")] - P[:, s["names"].index("Hips")])
    ours = mocap._unit(Q[:, mocap.IDX["neck"]] - Q[:, mocap.IDX["hips"]])
    ang = np.degrees(np.arccos(np.clip((trunk * ours).sum(1), -1, 1)))
    out["trunk"] = (float(ang.max()), float(ang.mean()))
    look = W[:, mocap.IDX["head"]] @ np.array([0, -1.0, 0])  # where the face points
    truth = s["G"][:, s["names"].index("Head")] @ np.array([0, -1.0, 0])
    ang = np.degrees(np.arccos(np.clip((look * truth).sum(1), -1, 1)))
    out["face"] = (float(ang.max()), float(ang.mean()))
    return out, k


def check(paths):
    bad = 0
    for p in paths:
        err, k = limb_error(p)
        worst = max(err.items(), key=lambda kv: kv[1][0])
        a = action(p)
        m = json.loads(a["meta"])
        ok = max(v[0] for n, v in err.items() if n not in ("trunk",)) < 1.0 and err["trunk"][0] < 3
        bad += not ok
        print(f"{'ok ' if ok else 'BAD'} {os.path.basename(p):32s} size x{k:.2f}  limbs worst {worst[0]} {worst[1][0]:.2f} deg, "
              f"trunk {err['trunk'][1]:.1f} deg, feet slide {m.get('slide_before_mm_L', 0):.0f}/{m.get('slide_before_mm_R', 0):.0f} "
              f"-> {m.get('slide_after_mm_L', 0):.0f}/{m.get('slide_after_mm_R', 0):.0f} mm, {a['quat'].shape[0]} pictures" +
              (f"  FLOATS {floating(a):.2f} s: look at it" if floating(a) > 0.1 else ""))
    # the test must be able to fail: left and right arm exchanged, and thigh/shin named as in CMU's files
    wrong = dict(TABLE, **{"upper_arm.L": "RightArm", "upper_arm.R": "LeftArm"})
    e, _ = limb_error(paths[0], wrong)
    print("planted fault (arms exchanged) is seen:", e["upper_arm.L"][0] > 20, f"{e['upper_arm.L'][0]:.0f} deg")
    return bad


def pack(path, out):
    """a BVH file made small: numbers rounded to a thousandth, packed with gzip"""
    t = open(path).read()
    at = t.index("\n", t.index("Frame Time")) + 1

    def short(v):
        v = ("%.3f" % float(v)).rstrip("0").rstrip(".")
        return "0" if v in ("-0", "") else v

    rows = [" ".join(short(v) for v in q.split()) for q in t[at:].split("\n") if q.strip()]
    with open(out, "wb") as f, gzip.GzipFile("", "wb", 9, f, mtime=0) as g:
        g.write((t[:at] + "\n".join(rows) + "\n").encode())
    print("%s: %d KB out of %d" % (out, os.path.getsize(out) // 1000, len(t) // 1000))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    if sys.argv[1] == "check":
        sys.exit(check([unpacked(p) for p in sys.argv[2:]]))
    if sys.argv[1] == "pack":
        sys.exit(pack(sys.argv[2], sys.argv[3]))
    src, dst = unpacked(sys.argv[2]), sys.argv[3]
    start = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
    if sys.argv[1] == "cmu":
        act = cmu_action(src, start, float(sys.argv[5]) if len(sys.argv) > 5 else 6.0)
    else:
        act = action(src, start, float(sys.argv[5]) if len(sys.argv) > 5 else None)
    if floating(act) > 0.1:
        print(f"note: both feet are off the floor for {floating(act):.2f} s")
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    np.savez(dst, **act)
    print(dst, act["meta"])
