"""Does the reader of Mitsuba's .packed files read right, and does room_unpack make the right plain files out of them?

    python kit.py test test_room_packed        5 s, without any room; must end with ALL RIGHT

Writes two small .packed files by the published format (one shape, two pictures, LZ4 blocks with and without repeats), a
room description beside them, and reads everything back.
"""

# kit: runs=python

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit
import room_packed

d = tempfile.mkdtemp(dir=moviekit.temp()).replace("\\", "/")
bad = []


def say(what, ok, more=""):
    print("TEST %s  %s  %s" % ("ok " if ok else "BAD", what, more))
    ok or bad.append(what)


def plain(b):
    """an LZ4 block without any repeat"""
    n = len(b)
    head = bytes([min(n, 15) << 4])
    if n >= 15:
        k = n - 15
        head += b"\xff" * (k // 255) + bytes([k % 255])
    return head + b


def array(b, block=64):
    b = bytes(b)
    out = struct.pack("<QI", len(b), block)
    for i in range(0, len(b), block):
        c = plain(b[i:i + block])
        out += struct.pack("<I", len(c)) + c
    return out


def packed(path, entries):
    """header, entries, table of contents, names"""
    body, at, names, where = b"", [], b"", []
    for name, e in entries:
        at.append((24 + len(body), len(e)))
        where.append((len(names), len(name.encode())))
        names += name.encode()
        body += e
    toc = b"".join(struct.pack("<QQII", a, b, c, k) for (a, b), (c, k) in zip(at, where))
    open(path, "wb").write(struct.pack("<8sHHIQ", b"MIPACKED", 1, len(entries), 0, 24 + len(body)) + body + toc + names)


# "abcabcabcabcX": 3 letters, a repeat of 9 from 3 back, one more letter
s = np.frombuffer(bytes([0x35]) + b"abc" + struct.pack("<H", 3) + bytes([0x10]) + b"X", np.uint8)
o = np.zeros(13, np.uint8)
say("LZ4 with a repeat", room_packed._lz4(s, o) == 13 and o.tobytes() == b"abcabcabcabcX", o.tobytes().decode())

P = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], np.float32)
N = np.tile(np.float32((0, 0, 1)), (4, 1))
U = P[:, :2]
F = np.array([(0, 1, 2, 7), (0, 2, 3, 7)], np.uint32)
mesh = struct.pack("<4s7I", b"MESH", 1, 1 | 4, 4, 2, 0, 0, 0) + array(np.concatenate([P, N, U], 1).astype("<f4").tobytes()) + array(
    F.astype("<u4").tobytes())
packed(d + "/meshes.packed", [("Table-0", mesh)])
# BC4: one grey value in every block of 4 x 4 points
grey = lambda v: struct.pack("<4sI4B2I", b"BTEX", 1, 4, 0, 1, 1, 8, 8) + array(bytes([v, v, 0, 0, 0, 0, 0, 0]) * 4)
packed(d + "/textures.packed", [("textures/Gloss 1", grey(200)), ("textures/Gloss 2", grey(31))])
open(d + "/made_up.xml", "w").write("""<scene version="3.0.0"><bsdf type="principled" id="mat-Wood"><rgb name="base_color" value="0.4 0.2 0.1"/>
<float name="roughness" value="0.5"/></bsdf><shape type="packed"><string name="filename" value="meshes.packed"/>
<integer name="index" value="0"/><transform name="to_world"><scale value="2"/><rotate y="1" angle="90"/><translate x="1" y="2" z="3"/>
</transform><ref id="mat-Wood" name="bsdf"/></shape></scene>""")

m = room_packed.Packed(d + "/meshes.packed").mesh("Table-0")
say("a shape comes back", np.array_equal(m["p"], P) and np.array_equal(m["n"], N) and np.array_equal(m["uv"], U) and np.array_equal(
    m["f"], F[:, :3]) and (m["mat"] == 7).all())
a, info = room_packed.Packed(d + "/textures.packed").picture("textures/Gloss 2")
say("a picture comes back", a.shape == (8, 8) and (a == 31).all() and info["size"] == (8, 8), "%s, value %d" % (a.shape, a[0, 0]))
r = subprocess.run([sys.executable, moviekit.skill("places", "scripts", "room_unpack.py"), d], capture_output=True, text=True)
J = json.load(open(d + "/plain/room.json", encoding="utf8")) if r.returncode == 0 else {}
say("room_unpack runs", bool(J), (r.stdout + r.stderr).strip()[-160:] if not J else "")
if J:
    say("shapes as plain arrays", np.array_equal(np.load(d + "/plain/shape_p.npy"), P) and np.array_equal(np.load(
        d + "/plain/shape_f.npy"), F[:, :3]) and J["shapes"][0]["v"] == [0, 4])
    q = J["pictures"]["textures/Gloss 1"]
    say("pictures as plain files", (cv2.imread(d + "/plain/" + q["file"], 0) == 200).all(), q["file"])
    M = np.array(next(s["v"]["to_world"] for s in J["scene"] if s["tag"] == "shape"))
    # the corner (0, 0, 1): twice as large (0, 0, 2), a quarter turn about y (2, 0, 0), then moved by (1, 2, 3)
    want = np.array([3, 2, 3, 1])
    got = M @ np.array([0, 0, 1, 1])
    say("scale, turn, move in the written order", np.allclose(got, want), got.round(3).tolist())
shutil.rmtree(d, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
