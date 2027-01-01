"""Gives developed light the colours of a ready colour table (.cube): a film stock, a print, a look somebody graded.

    python kit.py run develop FOLDER OUT.mp4 --table LOOK.cube --coded vlog --camera     the usual way, see `develop`
    python kit.py run colour_table LOOK.cube
            what is in the table: what it makes of a grey card, of black and of bright light, for each way of coding;
            the way that gives a grey card 90 to 140 of 255 is nearly always the right one

    --coded vlog        the table expects the picture of a camera with V-Log and V-Gamut (default)
            acescct     the table expects ACEScct
            display     the table expects a finished picture, as most free looks do; Blender's own look comes first

A table changes colours only. Halo, grain and softness of a film are not in it. Grey card = .18, the scene's own white
balance and exposure are kept. Where tables of real films come from: references/cinema-film.md
"""

# Own code. V-Log and V-Gamut after Panasonic's reference manual, ACEScct after the Academy's specification, .cube
# after Adobe's Cube LUT Specification 1.0: published formulas and numbers only.

# kit: runs=python card=no test=test_colour_table from=v-log,acescct

import os, sys, math

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np
from numba import njit, prange

CODED = ("vlog", "acescct", "display")
GREY = .18


def to_xyz(corners, white):
    """matrix of a colour space out of its three corners and its white (x, y)"""
    M = np.array([[x / y, 1, (1 - x - y) / y] for x, y in corners]).T
    return M * np.linalg.solve(M, [white[0] / white[1], 1, (1 - white[0] - white[1]) / white[1]])


def other_white(a, b):
    """Bradford: from the white a to the white b"""
    B = np.array([[.8951, .2664, -.1614], [-.7502, 1.7135, .0367], [.0389, -.0685, 1.0296]])
    p, q = (B @ [x / y, 1, (1 - x - y) / y] for x, y in (a, b))
    return np.linalg.inv(B) @ np.diag(q / p) @ B


D65, D60 = (.3127, .3290), (.32168, .33767)
SRGB = to_xyz(((.64, .33), (.30, .60), (.15, .06)), D65)
TO = {"vlog": np.linalg.inv(to_xyz(((.730, .280), (.165, .840), (.100, -.030)), D65)) @ SRGB,
    "acescct": np.linalg.inv(to_xyz(((.713, .293), (.165, .830), (.128, .044)), D60)) @ other_white(D65, D60) @ SRGB}


def code(light, coded):
    """light in the colours of sRGB, grey card = .18 -> what the camera would have written"""
    x = np.asarray(light, np.float32) @ TO[coded].T.astype(np.float32)
    if coded == "vlog":
        return np.where(x < .01, 5.6 * x + .125, .241514 * np.log10(np.maximum(x, .01) + .00873) + .598206)
    return np.where(x <= .0078125, 10.5402377416545 * x + .0729055341958355,
        (np.log2(np.maximum(x, .0078125)) + 9.72) / 17.52)


def load(path):
    """a .cube file -> (table[red, green, blue, 3], lowest input, highest input)"""
    size, lo, hi, rows = 0, np.zeros(3), np.ones(3), []
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for n, line in enumerate(f, 1):
            w = line.split()
            if not w or w[0][0] == "#" or w[0] == "TITLE":
                continue
            if w[0] == "LUT_1D_SIZE":
                sys.exit("%s holds curves (LUT_1D_SIZE); a three-dimensional table is needed (LUT_3D_SIZE)" % path)
            try:
                if w[0] == "LUT_3D_SIZE":
                    size = int(w[1])
                elif w[0] in ("DOMAIN_MIN", "DOMAIN_MAX"):
                    v = np.array([float(q) for q in w[1:4]])
                    lo, hi = (v, hi) if w[0] == "DOMAIN_MIN" else (lo, v)
                elif w[0] == "LUT_3D_INPUT_RANGE":
                    lo, hi = np.full(3, float(w[1])), np.full(3, float(w[2]))
                else:
                    r, g, b = w
                    rows.append((float(r), float(g), float(b)))
            except (ValueError, IndexError):
                sys.exit("%s, line %d: cannot be read: %s" % (path, n, line.strip()[:60]))
    if size < 2 or len(rows) != size ** 3:
        sys.exit("%s is not a whole .cube table: size %d wants %d lines of colour, there are %d"
            % (path, size, size ** 3, len(rows)))
    if not (hi > lo).all() or not np.isfinite(rows).all():
        sys.exit("%s: numbers that make no sense" % path)
    # in the file red runs fastest
    return np.array(rows, np.float32).reshape(size, size, size, 3).transpose(2, 1, 0, 3).copy(), lo, hi


@njit(parallel=True, cache=True)
def through(im, T, lo, hi):
    """every point through the table, mixed out of its eight neighbours"""
    h, w, _ = im.shape
    n = T.shape[0] - 1
    o = np.empty((h, w, 3), np.float32)
    for j in prange(h):
        for i in range(w):
            q = [0, 0, 0]
            a = [0., 0., 0.]
            for c in range(3):
                v = min(max((im[j, i, c] - lo[c]) / (hi[c] - lo[c]), 0.), 1.) * n
                q[c] = min(int(v), n - 1)
                a[c] = v - q[c]
            for c in range(3):
                r = 0.
                for k in range(8):
                    x, y, z = k & 1, (k >> 1) & 1, (k >> 2) & 1
                    r += T[q[0] + x, q[1] + y, q[2] + z, c] * (a[0] if x else 1 - a[0]) * (
                        a[1] if y else 1 - a[1]) * (a[2] if z else 1 - a[2])
                o[j, i, c] = r
    return o


class Look:
    """Look(path, coded)(picture): light with a grey card of .18, or a finished picture 0..1 for `display`"""
    def __init__(s, path, coded="vlog"):
        if coded not in CODED:
            sys.exit("--coded %s: there are %s" % (coded, ", ".join(CODED)))
        s.path, s.coded = path, coded
        s.T, s.lo, s.hi = load(path)
    def __call__(s, im):
        x = im if s.coded == "display" else code(im, s.coded)
        return through(np.asarray(x, np.float32), s.T, s.lo, s.hi)
    def grey(s):
        """what a grey card becomes, 0 to 255"""
        return s(np.full((1, 1, 3), .46 if s.coded == "display" else GREY, np.float32))[0, 0] * 255


def main():
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    for c in CODED:
        L = Look(sys.argv[1], c)
        g = L.grey()
        x = (0., .2, 1.) if c == "display" else (0., GREY / 8, GREY * 16)
        e = [L(np.full((1, 1, 3), v, np.float32))[0, 0].mean() * 255 for v in x]
        print("%-8s grey card %3.0f %3.0f %3.0f   black %3.0f   dark %3.0f   bright %3.0f%s" % (c, *g, *e,
                "   <- fits" if 90 <= g.mean() <= 140 and e[0] < 40 and e[2] > 200 else ""))
    print("size %d" % L.T.shape[0])


if __name__ == "__main__":
    main()
