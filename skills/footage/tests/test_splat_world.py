"""Does an invented world arrive upright, in metres, with its floor at 0 and its colours on the right side?

    python kit.py test test_splat_world          processor only, about 30 s; must end with ALL RIGHT

A made-up room in the way in which Mundus writes its worlds (x right, y down, z ahead, start at 0): green floor, red wall
ahead, blue wall on the right, a white table that must not be taken for the floor.
"""

# kit: runs=torch slow=30s

import json, os, shutil, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np
import splats as P

bad, W = [], moviekit.temp("test_splat_world")
shutil.rmtree(W, ignore_errors=True)
os.makedirs(W)


def ok(name, good, what=""):
    print(("ok    " if good else "WRONG ") + name + "  " + str(what), flush=True)
    good or bad.append(name)


r = np.random.default_rng(1)


def plate(centre, half, thin, colour, n):
    """spots on a flat piece; thin: the axis across it"""
    x = np.array(centre) + r.uniform(-1, 1, (n, 3)) * half
    s = np.full((n, 3), .07)
    s[:, thin] = .004
    return x, np.log(s), np.tile((np.array(colour) - .5) / P.C0, (n, 1))


def room(deep):
    L = [plate((0, deep, 1), (3, .01, 4), 1, (.1, .7, .1), 9000), plate((0, deep - 1.2, 5), (3, 1.2, .01), 2, (.8, .1,
                .1), 4000), plate((3, deep - 1.2, 1), (.01, 1.2, 4), 0, (.1, .1, .8), 5000),
        plate((-1.5, deep - .75, 2), (.8, .01, .5), 1, (.95, .95, .95), 1500)]
    x, s, c = (np.concatenate(q).astype(np.float32) for q in zip(*L))
    n = len(x)
    h = np.zeros((n, 3, 3), np.float32)
    h[:, 1] = .2  # a colour that changes with the direction must turn with the world
    return dict(x=x, s=s, c=c, o=np.full(n, 3., np.float32), q=np.tile(np.float32([1, 0, 0, 0]), (n, 1)), h=h)


for deep in (1.45, 1.8):
    P.save(W + "/w.ply", room(deep))
    P.world(W + "/w.ply", W + "/o.ply")
    S = P.load(W + "/o.ply")
    g = S["x"][:9000, 2]
    ok("floor at 0 (it lay %.2f m below the start)" % deep, abs(g.mean()) < .02, "%.3f m" % g.mean())
ok("the wall ahead lies along +y, the right one along +x", abs(S["x"][9000:13000, 1].mean() - 5) < .02
    and abs(S["x"][13000:18000, 0].mean() - 3) < .02)

# the same picture before and after: once straight in their axes, once through OUT_start.json
J = json.load(open(W + "/o_start.json"))
a = P.picture(P.load(W + "/w.ply"), np.diag([1., -1, -1, 1]), 120., 320, 180)[0]
b = P.picture(S, np.array(J["matrix"][0]), 120., 320, 180)[0]
ok("the start camera sees what the other program saw", np.abs(a - b).max() < .02, "%.4f" % np.abs(a - b).max())
m = lambda y, x: b[y - 6:y + 6, x - 6:x + 6].mean((0, 1))
ok("red ahead, green below, blue on the right", m(75, 160).argmax() == 0 and m(165, 160).argmax() == 1
    and m(85, 308).argmax() == 2, [m(*q).round(2).tolist() for q in ((75, 160), (165, 160), (85, 308))])

P.world(W + "/w.ply", W + "/t.ply", floor="1.8", size=2., turn=90)
x = P.load(W + "/t.ply")["x"]
ok("--size, --turn and a given depth", abs(
        x[9000:13000, 0].mean() + 10) < .05 and abs(x[:9000, 2].mean() + 1.8) < .02, x[9000:13000].mean(0).round(2))
L = room(1.5)
k = L["x"][:, 1] < .2
P.save(W + "/n.ply", {q: v[k] for q, v in L.items()})
try:
    P.world(W + "/n.ply", W + "/n2.ply")
    ok("no floor: it says so", False)
except SystemExit as e:
    ok("no floor: it says so", "NO FLOOR" in str(e))

print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad))
shutil.rmtree(W, ignore_errors=True) if not bad else print("files in", W)
sys.exit(bool(bad))
