"""Do colour tables do exactly what they say?

    python kit.py test test_colour_table        a few seconds, no graphics card; must end with ALL RIGHT

1 codings against the makers' published values, 2 a table that only undoes the coding gives the picture back, 3 the
order red, green, blue and the range in the file, 4 broken files are refused, 5 `develop --table` keeps white balance
and exposure of the scene.
"""

# kit: runs=python

import json, os, shutil, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, cv2
import colour_table as C

good = []


def check(what, ok, say=""):
    good.append(bool(ok))
    print("TEST", "ok " if ok else "BAD", what, say, flush=True)


def write(path, f, n, lo=0., hi=1., head=True):
    """f(points) as a .cube file, red fastest"""
    g = np.linspace(lo, hi, n)
    b, gr, r = np.meshgrid(g, g, g, indexing="ij")
    v = f(np.stack([r, gr, b], -1).reshape(-1, 3))
    with open(path, "w") as o:
        o.write('TITLE "test"\n# a remark\nLUT_3D_SIZE %d\n' % n)
        o.write("DOMAIN_MIN %g %g %g\nDOMAIN_MAX %g %g %g\n" % (lo, lo, lo, hi, hi, hi) if head else "")
        o.writelines("%.7f %.7f %.7f\n" % tuple(q) for q in v)
    return path


def decode(x, coded):
    """the way back, written separately from the tool"""
    if coded == "vlog":
        y = np.where(x < .181, (x - .125) / 5.6, 10 ** ((x - .598206) / .241514) - .00873)
    else:
        y = np.where(x <= .155251141552511, (x - .0729055341958355) / 10.5402377416545, 2 ** (x * 17.52 - 9.72))
    return y @ np.linalg.inv(C.TO[coded]).T


def show(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, 12.92 * x, 1.055 * np.maximum(x, .0031308) ** (1 / 2.4) - .055)


def refused(path):
    try:
        C.load(path)
    except SystemExit as e:
        return bool(str(e))
    return False


d = moviekit.temp("test_colour_table")
shutil.rmtree(d, ignore_errors=True)
os.makedirs(d)
one = lambda v: np.full((1, 1, 3), v, np.float32)

g = [C.code(one(v), "vlog")[0, 0, 1] for v in (0, .18, .9)]
check("V-Log: 0, 18 and 90 % grey", np.abs(np.array(g) - (.125, .4233, .5885)).max() < 1e-3, str(np.round(g, 4)))
g = [C.code(one(v), "acescct")[0, 0, 1] for v in (0, .18, 1)]
check("ACEScct: 0, 18 and 100 %", np.abs(np.array(g) - (.0729, .4136, .5548)).max() < 1e-3, str(np.round(g, 4)))

r = np.random.default_rng(4)
x = (r.random((60, 80, 3)) * .9 + .02).astype(np.float32)
for c in ("vlog", "acescct"):
    L = C.Look(write(d + "/%s.cube" % c, lambda v: show(decode(v, c)), 65), c)
    e = np.abs(L(x) - show(x))
    check("a table that only undoes %s gives the picture back" % c, e.mean() < .004 and np.percentile(e, 99) < .03,
        "%.2f of 255 off on average" % (e.mean() * 255))
L = C.Look(write(d + "/order.cube", lambda v: v * (1, .5, .25), 5), "display")
e = np.abs(L(x) - x * np.float32((1, .5, .25))).max()
check("red, green and blue are not mixed up", e < 1e-5)
L = C.Look(write(d + "/range.cube", lambda v: v / 2, 9, -1., 2.), "display")
check("the range in the head of the file counts", np.abs(L(x) - x / 2).max() < 1e-5)

lines = open(d + "/order.cube").read().split("\n")
open(d + "/short.cube", "w").write("\n".join(lines[:-9]))
open(d + "/curve.cube", "w").write("LUT_1D_SIZE 2\n0 0 0\n1 1 1\n")
open(d + "/text.cube", "w").write("LUT_3D_SIZE 2\nthis is no table\n")
check("broken files are refused with a reason", all(refused(d + "/%s.cube" % n) for n in ("short", "curve", "text")))

# a small film as light: everything 3 stops too bright under a yellow lamp; its look takes both out again
F = d + "/film"
os.makedirs(F)
lamp = np.float32((1.5, 1., .5)) * 8
n = 65
ax = 2. ** np.linspace(-14, 10, n)
T = np.stack(np.meshgrid(*(.46 * (ax / lamp[c] / .18) ** .45 for c in range(3)), indexing="ij"), -1)
np.save(F + "/look.npy", np.clip(T, 0, 1).astype(np.float32))
im = np.empty((90, 160, 3), np.float32)
im[:] = .18 * lamp
im[:, 80:] = .18 * lamp / 4
z = np.full((90, 160), 3., np.float32)
import develop
json.dump(dict(fps=24, mist=50., frames={"1": dict(m=np.eye(4).tolist(), f=1., sx=0, sy=0)}), open(F + "/camera.json", "w"))
develop.read = lambda p: (im.copy(), z, z / 50)
open(F + "/f0001.exr", "w").close()
out = {}
for c, more in (("vlog", []), ("acescct", []), ("vlog", ["--ev", "1"])):
    p = d + "/out.png"
    sys.argv = ["develop", F, "--still", "1", p, "--table", d + "/%s.cube" % c, "--coded", c, *more]
    develop.main()
    a = cv2.imread(p, -1)[..., ::-1] / 65535.
    out[c, len(more)] = a[45, 40], a[45, 120]
for c in ("vlog", "acescct"):
    a, b = out[c, 0]
    check("develop --table, %s: grey card under a yellow lamp" % c, np.abs(a - show(.18)).max() < .02
        and np.abs(b - show(.045)).max() < .02, "%s, two stops darker %s of 255" % ((a * 255).round(), (b * 255).round()))
check("--ev 1 is one stop brighter", np.abs(out["vlog", 2][0] - show(.36)).max() < .02, str((out["vlog", 2][0] * 255).round()))

print("ALL RIGHT" if all(good) else "FAULTS: %d" % good.count(False))
shutil.rmtree(d, ignore_errors=True) if all(good) else print("files in", d)
sys.exit(good.count(False))
