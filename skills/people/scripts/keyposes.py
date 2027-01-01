"""Says without words what a person shall do, as key poses and a path for NVIDIA's motion generator Kimodo.

Without its text part Kimodo knows only the path, the poses, the hands and the feet. So an action is told by two to four
poses: "at 2.6 s stand before the chair, from 3.6 s on sit on it", "at 2 s the right hand is on the handle".
The hand goes exactly to a point in metres (two-bone solution), the soles stand on the floor.

    python kit.py run keyposes list                     the three scenes of this file (movements.py has more)
    python kit.py run keyposes sit_down OUT.json        walks 2 m, turns round, sits down on a chair of .45 m and stays
    python kit.py run keyposes open_door OUT.json       walks to a door, takes the handle (1.02 m high), pulls, walks on
    python kit.py run keyposes carry_box OUT.json       picks a box off the floor and carries it 2.5 m
    python kit.py run keyposes test                     hands on their points, soles on the floor, joints human

Then: python kit.py run kimodo_notext --constraints OUT.json --seconds N --samples 6   (movements.py does both steps)

    from keyposes import Pose, sit, crouch, way, constraint         # the parts for a scene of your own

Axes and units are Kimodo's: metres, y up, the person starts at 0,0 and looks along +z, its left is +x. T-pose = zero.
Limits written by NVIDIA (docs/source/key_concepts/limitations.md): 10 s in one piece, fewer than 20 poses of one kind.
Needs numpy only; the skeleton is read from a movement of this kit.
"""

# kit: runs=module-python card=no test=self:test from=kimodo

import json
import os
import sys


import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

from walking_kit import clip

FPS = 30


def skeleton(path=None):
    """names, parents and offsets (metres) of the 77 joints. Every file that Kimodo writes begins with its T-pose"""
    path = path or clip("open_gate")
    names, parent, off, stack = [], [], [], []
    for line in open(path):
        w = line.split()
        if not w:
            continue
        if w[0] in ("ROOT", "JOINT"):
            names.append(w[1])
            parent.append(stack[-1] if stack else -1)
            off.append(None)
        elif w[0] == "OFFSET":
            off[-1] = [float(v) / 100 for v in w[1:4]]
        elif w[0] == "{":
            stack.append(len(names) - 1)
        elif w[0] == "}":
            stack.pop()
        elif w[0] == "MOTION":
            break
    return names[1:], [p - 1 for p in parent[1:]], np.array(off[1:])  # without the wrapper "Root"


NAMES, PARENT, OFF = skeleton()
J = {n: i for i, n in enumerate(NAMES)}


def rot(axis, deg):
    a = np.radians(deg)
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * (K @ K)


def axis_angle(R):
    c = np.clip((np.trace(R) - 1) / 2, -1, 1)
    a = np.arccos(c)
    if a < 1e-6:
        return np.zeros(3)
    if np.pi - a < 1e-3:
        w, v = np.linalg.eigh((R + R.T) / 2)
        return v[:, -1] * a
    return a / (2 * np.sin(a)) * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])


class Pose:
    """Local turns of the 77 joints; bend() adds degrees, reach() puts a hand on a point, stand() puts the soles
    on the floor."""

    def __init__(self, at=(0.0, 0.0), heading=0.0):
        self.L = np.repeat(np.eye(3)[None], len(NAMES), 0)
        self.at, self.heading = np.asarray(at, float), heading
        self.L[J["Hips"]] = rot((0, 1, 0), heading)
        for S, k in (("Left", -1), ("Right", 1)):  # arms hang, elbows a little bent
            self.L[J[S + "Arm"]] = rot((0, 0, 1), k * 76)
            self.L[J[S + "ForeArm"]] = rot((0, 1, 0), k * 14)
        self.y = 1.0
        self.stand()

    def bend(self, joint, x=0.0, y=0.0, z=0.0):
        self.L[J[joint]] = self.L[J[joint]] @ rot((0, 1, 0), y) @ rot((1, 0, 0), x) @ rot((0, 0, 1), z)
        return self

    def fk(self):
        G, P = np.zeros((len(NAMES), 3, 3)), np.zeros((len(NAMES), 3))
        for i, p in enumerate(PARENT):
            if p < 0:
                G[i], P[i] = self.L[i], (self.at[0], self.y, self.at[1])
            else:
                G[i], P[i] = G[p] @ self.L[i], P[p] + G[p] @ OFF[i]
        return G, P

    def stand(self, ankle=0.085):
        """The lower ankle stands ankle metres high (SOMA's T-pose: hips 1.0, ankles about 0.06 to 0.09)."""
        P = self.fk()[1]
        self.y += ankle - min(P[J["LeftFoot"], 1], P[J["RightFoot"], 1])
        return self

    def world(self, x, y, z):
        """A point given from the person (x left, y up from the floor, z ahead) -> the room."""
        h = np.radians(self.heading)
        return np.array([self.at[0] + x * np.cos(h) + z * np.sin(h), y, self.at[1] - x * np.sin(h) + z * np.cos(h)])

    def reach(self, side, point, elbow=(0.35, -1.0, -0.25)):
        """Hand of `side` ("Left"/"Right") to a point of the room. elbow: where the elbow points (x outward,
        seen from the body)."""
        G, P = self.fk()
        k = 1 if side == "Left" else -1
        a, f, h = J[side + "Arm"], J[side + "ForeArm"], J[side + "Hand"]
        l1, l2 = np.linalg.norm(OFF[f]), np.linalg.norm(OFF[h])
        v = np.asarray(point, float) - P[a]
        d = np.linalg.norm(v)
        self.short = max(0.0, d - 0.985 * (l1 + l2))  # metres that the arm is too short
        if self.short > 0.01:
            print(f"note: the {side.lower()} hand stays {self.short * 100:.0f} cm short of its point: stand closer")
        d = np.clip(d, abs(l1 - l2) + 0.02, 0.985 * (l1 + l2))
        u = v / np.linalg.norm(v)
        hint = G[J["Chest"]] @ (np.array(elbow) * [k, 1, 1])
        n = hint - u * np.dot(hint, u)
        n /= np.linalg.norm(n)
        x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
        e = P[a] + u * x + n * np.sqrt(max(l1 * l1 - x * x, 0))
        up, fo = (e - P[a]) / l1, (P[a] + u * d - e) / l2
        ax = np.cross(up, fo)
        ax /= np.linalg.norm(ax)
        r0, a0 = np.array([k, 0, 0.0]), np.array([0, -k, 0.0])  # T-pose: arm along x, the elbow bends about -+y
        rest = np.stack([r0, a0, np.cross(r0, a0)], 1)
        Ga = np.stack([up, ax, np.cross(up, ax)], 1) @ rest.T
        Gf = np.stack([fo, ax, np.cross(fo, ax)], 1) @ rest.T
        self.L[a], self.L[f] = G[PARENT[a]].T @ Ga, Ga.T @ Gf
        self.L[h] = np.eye(3)
        return self


def sit(at, heading, seat=0.45):
    """Sitting: hip joints 9 cm above the seat, feet flat, hands on the thighs."""
    p = Pose(at, heading)
    lift = seat + 0.09  # height of the hip joints
    shin, thigh = np.linalg.norm(OFF[J["LeftFoot"]]), np.linalg.norm(OFF[J["LeftShin"]])
    # knees higher (+) or lower than the hips
    up = np.degrees(np.arcsin(np.clip((shin + 0.085 - lift) / thigh, -0.6, 0.6)))
    for S, k in (("Left", 1), ("Right", -1)):
        p.L[J[S + "Leg"]] = rot((0, 1, 0), k * 7) @ rot((1, 0, 0), -(90 + up))  # knees a little apart
        p.bend(S + "Shin", x=90 + up)
    p.bend("Spine1", x=-4).bend("Spine2", x=6)
    p.stand()
    P = p.fk()[1]
    for S in ("Left", "Right"):
        knee, hip = P[J[S + "Shin"]], P[J[S + "Leg"]]
        p.reach(S, hip + 0.72 * (knee - hip) + [0, 0.10, 0])
    return p


def crouch(at, heading, hands):
    """Bent down with bent knees; hands: two points seen from the person."""
    p = Pose(at, heading)
    for S, k in (("Left", 1), ("Right", -1)):
        p.L[J[S + "Leg"]] = rot((0, 1, 0), k * 14) @ rot((1, 0, 0), -128)  # counts from the tilted pelvis
        p.bend(S + "Shin", x=108)
        p.bend(S + "Foot", x=128 - 108 - 38)  # sole flat again
    p.bend("Hips", x=38)  # the whole trunk goes with the pelvis
    p.bend("Spine2", x=20).bend("Chest", x=18).bend("Neck1", x=-30)
    p.stand()
    for S, h in zip(("Left", "Right"), hands):
        p.reach(S, p.world(*h))
    return p


def constraint(poses, kind="fullbody", joints=None):
    """[(second, Pose), ...] -> one entry of the file. kind: fullbody, left-hand, right-hand, left-foot, right-foot."""
    c = {"type": kind, "frame_indices": [int(round(t * FPS)) for t, _ in poses],
         "local_joints_rot": [[axis_angle(R).round(5).tolist() for R in p.L] for _, p in poses],
         "root_positions": [[round(float(p.at[0]), 4), round(float(p.y), 4), round(float(p.at[1]), 4)] for _, p in poses]}
    return c


def way(points):
    """[(second, x, z), ...] -> way points on the floor (sparse: the model finds the steps itself)."""
    return {"type": "root2d", "frame_indices": [int(round(t * FPS)) for t, *_ in points],
            "smooth_root_2d": [[x, z] for _, x, z in points]}


def sit_down():
    chair, back = (0.0, 2.0), 180.0  # sits with the back to where it was going
    before = Pose((0.0, 1.72), back)
    s = sit(chair, back)
    return 6.0, [way([(0, 0, 0), (1.0, 0.05, 0.9)]), constraint([(2.6, before), (4.2, s), (5.0, s), (5.9, s)])]


def open_door():
    handle = np.array([-0.28, 1.02, 2.05])  # the door plane is z = 2.1, hinge on the left
    a = Pose((0.0, 1.80), 0).reach("Right", handle)  # an arm is 0.56 m long: stand close
    b = Pose((0.12, 1.30), 0).reach("Right", handle + [0.10, 0, -0.42])
    return 6.0, [way([(0, 0, 0), (1.0, 0, 0.9), (5.9, -0.05, 3.4)]), constraint([(1.9, a), (3.1, b)], "right-hand")]


def carry_box():
    grip = [(0.17, 0.20, 0.42), (-0.17, 0.20, 0.42)]
    down = crouch((0.0, 0.0), 0, grip)

    def hold(z):
        p = Pose((0.0, z), 0)
        return p.reach("Left", p.world(0.17, 1.05, 0.36)).reach("Right", p.world(-0.17, 1.05, 0.36))
    both = [(2.4, hold(0.05)), (3.6, hold(1.1)), (4.8, hold(2.5))]
    return 5.0, [constraint([(0.9, down)]), constraint(both, "left-hand"), constraint(both, "right-hand")]


SCENES = {"sit_down": sit_down, "open_door": open_door, "carry_box": carry_box}


def angle(p, a, b, c):
    P = p.fk()[1]
    u, v = P[J[a]] - P[J[b]], P[J[c]] - P[J[b]]
    return np.degrees(np.arccos(np.dot(u, v) / np.linalg.norm(u) / np.linalg.norm(v)))


def test():
    s = sit((0, 0), 0)
    G, P = s.fk()
    knee, hip, foot = P[J["LeftShin"]], P[J["LeftLeg"]], P[J["LeftFoot"]]
    print(f"sit: hip joint {hip[1]:.3f} m, knee {knee[1]:.3f} m and {knee[2] - hip[2]:.2f} m ahead, ankle {foot[1]:.3f} m, "
          f"knee angle {angle(s, 'LeftLeg', 'LeftShin', 'LeftFoot'):.0f} deg, arm short by {s.short * 100:.1f} cm")
    assert abs(hip[1] - 0.54) < 0.02 and knee[2] - hip[2] > 0.35 and abs(foot[1] - 0.085) < 0.002
    assert P[J["Head"], 1] > hip[1] + 0.45 and 70 < angle(s, "LeftLeg", "LeftShin", "LeftFoot") < 110
    t = np.array([-0.28, 1.02, 2.05])
    a = Pose((0.0, 1.80), 0).reach("Right", t)
    miss = np.linalg.norm(a.fk()[1][J["RightHand"]] - t)
    print(
        f"door: hand {miss * 1000:.1f} mm from the handle, elbow {angle(a, 'RightArm', 'RightForeArm', 'RightHand'):.0f} deg")
    assert miss < 0.002
    c = crouch((0, 0), 0, [(0.17, 0.20, 0.42), (-0.17, 0.20, 0.42)])
    Pc = c.fk()[1]
    miss = max(np.linalg.norm(Pc[J[S + "Hand"]] - c.world(k * 0.17, 0.20, 0.42)) for S, k in (("Left", 1),
            ("Right", -1)))
    print(
        f"box: hands {miss * 1000:.0f} mm from the box, hips {c.y:.2f} m, ankles {Pc[J['LeftFoot'], 1]:.3f} m, head {Pc[J['Head'], 1]:.2f} m")
    assert miss < 0.03 and 0.3 < c.y < 0.75
    r = Pose((1, 2), 90).reach("Left", Pose((1, 2), 90).world(0.2, 1.1, 0.4))  # looks along +x
    assert np.linalg.norm(r.fk()[1][J["LeftHand"]] - [1.4, 1.1, 1.8]) < 0.002
    for n, f in SCENES.items():
        sec, cs = f()
        assert sec <= 10 and all(max(c["frame_indices"]) < sec * FPS for c in cs)
        json.dumps(cs)
        print("scene", n, sec, "s:",
            ", ".join(f"{c['type']} at {[round(i / FPS, 1) for i in c['frame_indices']]}" for c in cs))
    print("ALL RIGHT")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] == "list":
        sys.exit(__doc__ + "\nscenes: " + ", ".join(SCENES))
    if sys.argv[1] == "test":
        test()
    else:
        seconds, cons = SCENES[sys.argv[1]]()
        json.dump(cons, open(sys.argv[2], "w"))
        print(sys.argv[2], "for --seconds", seconds)
