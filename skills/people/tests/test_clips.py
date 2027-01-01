"""Are the movement files of the kit whole, and do they arrive on the simple skeleton as they were recorded?

    python kit.py test test_clips               a few seconds, plain Python, no graphics card; must end with ALL RIGHT

The truth is the file itself: every limb of a Kimodo movement must point where the source points, before the feet are
pinned. Then planted feet must stand still, nobody may float, and a planted fault (left and right arm exchanged) must be
found. A packed file must come back as it was, rounded to a thousandth.
"""

# kit: runs=module-python needs=nanolize

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import soma_to_kit as S
import walking_kit as W

bad = []


def check(what, ok, say=""):
    print("TEST %-3s %s  %s" % ("ok" if ok else "BAD", what, say), flush=True)
    ok or bad.append(what)


names = W.ready()
check("all movements are there", len(names) == 16, ", ".join(names))
made = [n for n in names if W.clip(n).endswith(".bvh") and n != "35_01"]
limbs, trunk, slide, float_ = {}, {}, {}, {}
for n in made:
    f = W.clip(n)
    e, _ = S.limb_error(f)
    limbs[n] = max(v[0] for k, v in e.items() if k != "trunk")
    trunk[n] = e["trunk"][0]
    a = S.action(f)
    slide[n] = max(v for k, v in json.loads(a["meta"]).items() if k.startswith("slide_after"))
    float_[n] = S.floating(a)
worst = lambda d: "worst %s %.2f" % max(d.items(), key=lambda q: q[1])
check("arms, legs and face point where the source points", max(limbs.values()) < 1, worst(limbs) + " degrees")
check("the trunk leans as in the source", max(trunk.values()) < 3, worst(trunk) + " degrees")
check("planted feet stand still", max(slide.values()) < 30, worst(slide) + " mm")
bar = float_.pop("drink_at_bar")  # feet on the ring of a stool, not on the floor
check("nobody floats", max(float_.values()) < .1, worst(float_) + " s; feet on the ring of the bar stool %.2f s" % bar)
wrong = dict(S.TABLE, **{"upper_arm.L": "RightArm", "upper_arm.R": "LeftArm"})
e, _ = S.limb_error(W.clip(made[0]), wrong)
check("exchanged arms would be found", e["upper_arm.L"][0] > 20, "%.0f degrees" % e["upper_arm.L"][0])
for n in ("sit", "turn_and_sit", "stool"):
    d = W.mocap.load(W.clip(n))
    hips = d["root"][:, 2]
    whole = d["quat"].shape == (193, 22, 4) and np.abs(np.linalg.norm(d["quat"], axis=-1) - 1).max() < 1e-3
    check(n + ": 8 s, sits down", whole and np.ptp(hips) > .1, "hips %.2f to %.2f m" % (hips.min(), hips.max()))
w = W.mocap.walk_action(W.clip("35_01"))
v = float(np.linalg.norm(w["velocity"]))
close = json.loads(w["meta"])["close_cost"]
check("the walk closes to a circle at walking pace", 1.1 < v < 1.5 and close < 1, "%.2f m/s" % v)
# pack and unpack
f, out = W.clip(made[0]), moviekit.temp("test_clips") + "/again.bvh.gz"
S.pack(f, out)
a, b = W.plain_load(f, 1.0), W.plain_load(W.unpacked(out), 1.0)
check("a packed file comes back", a["names"] == b["names"] and np.abs(a["G"] - b["G"]).max() < 2e-4
    and np.abs(a["root"] - b["root"]).max() < 2e-3)
try:
    W.clip("no_such_movement")
    check("an unknown name is refused in words", False)
except SystemExit as q:
    check("an unknown name is refused in words", "Ready:" in str(q))
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
