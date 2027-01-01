"""Reads the .packed files of Mitsuba 3.10: the shapes and pictures of a whole scene in one file. Needs no Mitsuba.

    python kit.py run room_packed ROOM/meshes.packed          what is in it: entries, corners, triangles, megapixels

In plain Python:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit; from room_packed import Packed
    f = Packed("ROOM/meshes.packed"); f.names; m = f.mesh(3)      # m["p"] corners (n, 3), m["n"] directions, m["uv"],
                                                                  # m["f"] triangles (k, 3), m["mat"], m["weld"] = which
                                                                  # corners are the same place
    f = Packed("ROOM/textures.packed"); a, info = f.picture("textures/Map #1")      # height, width, channels, 0 to 255,
                                                                  # row 0 = top row of the file

It only reads, and needs neither Mitsuba nor a graphics card. Beware: in Mitsuba itself PackedFile(NAME) opens a file
for WRITING and empties it at once; PackedFile.open(NAME) reads. Format: docs/src/key_topics/file_formats.rst of
Mitsuba.
"""

# kit: runs=python card=no test=test_room_packed from=mitsuba

import collections, mmap, os, struct, sys
import numpy as np, numba as nb

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


@nb.njit(nogil=True, cache=False)
def _lz4(s, d):
    """one LZ4 block"""
    i = 0
    o = 0
    n = len(s)
    m = len(d)
    while i < n:
        t = s[i]
        i += 1
        k = int(t) >> 4
        if k == 15:
            while True:
                b = s[i]
                i += 1
                k += int(b)
                if b != 255:
                    break
        if i + k > n or o + k > m:
            return -1
        d[o:o + k] = s[i:i + k]
        i += k
        o += k
        if i >= n:
            break
        back = int(s[i]) | (int(s[i + 1]) << 8)
        i += 2
        k = int(t) & 15
        if k == 15:
            while True:
                b = s[i]
                i += 1
                k += int(b)
                if b != 255:
                    break
        k += 4
        if back == 0 or back > o or o + k > m:
            return -2
        if back >= k:
            d[o:o + k] = d[o - back:o - back + k]
            o += k
        else:
            for _ in range(k):
                d[o] = d[o - back]
                o += 1
    return o


class Packed:
    def __init__(s, file):
        s.f = open(file, 'rb')
        s.m = mmap.mmap(s.f.fileno(), 0, access=mmap.ACCESS_READ)
        s.b = np.frombuffer(s.m, np.uint8)
        magic, ver, n, _, at = struct.unpack_from('<8sHHIQ', s.m, 0)
        if magic != b'MIPACKED' or ver != 1:
            raise ValueError('no packed file: ' + file)
        R = [struct.unpack_from('<QQII', s.m, at + 24 * i) for i in range(n)]
        t = at + 24 * n
        s.at = [(a, b) for a, b, _, _ in R]
        s.names = [s.m[t + c:t + c + d].decode('utf8') for _, _, c, d in R]
        s.index = {k: i for i, k in reversed(list(enumerate(s.names)))}

    def __len__(s):
        return len(s.at)

    def _array(s, p, typ):
        size, block = struct.unpack_from('<QI', s.m, p)
        p += 12
        out = np.empty(size, np.uint8)
        o = 0
        while o < size:
            c, = struct.unpack_from('<I', s.m, p)
            p += 4
            k = min(block, size - o)
            r = _lz4(s.b[p:p + c], out[o:o + k])
            if r != k:
                raise ValueError('damaged block: %d instead of %d' % (r, k))
            p += c
            o += k
        return out.view(typ), p

    def mesh(s, i):
        i = s.index[i] if isinstance(i, str) else i
        p = s.at[i][0]
        magic, ver, fl, V, F, P, N, A = struct.unpack_from('<4s7I', s.m, p)
        p += 32
        if magic != b'MESH' or ver != 1:
            raise ValueError('entry %d is no shape' % i)
        extra = []
        for _ in range(A):
            k, = struct.unpack_from('<I', s.m, p)
            q = s.m[p + 4:p + 4 + k].decode('utf8')
            p += 4 + k
            extra.append((q, s.m[p + 1]))
            p += 2
        v, p = s._array(p, np.float32)
        v = v.reshape(V, 8)
        f, p = s._array(p, np.uint32)
        f = f.reshape(F, 4)
        weld = None
        if P:
            weld, p = s._array(p, np.uint32)
        if N:
            _, p = s._array(p, np.uint32)
        at = {}
        for q, dim in extra:
            a, p = s._array(p, np.float32)
            at[q] = a.reshape(-1, dim)
        # with bit 2 a whole frame is stored there, coded: not needed so far
        n = None if not fl & 1 or fl & 2 or fl & 16 else v[:, 3:6]
        return dict(name=s.names[i], p=v[:, :3], n=n, frame=bool(fl & 2), flat=bool(fl & 16),
            uv=v[:, 6:8] if fl & 4 else None, f=f[:, :3], mat=f[:, 3], weld=weld, places=P, extra=at)

    def picture(s, i):
        from PIL import Image
        i = s.index[i] if isinstance(i, str) else i
        p = s.at[i][0]
        magic, ver, fmt, srgb, lev, ch, w, h = struct.unpack_from('<4sI4B2I', s.m, p)
        if magic != b'BTEX' or ver != 1:
            raise ValueError('entry %d is no picture' % i)
        d, _ = s._array(p + 20, np.uint8)
        W, H = (w + 3) // 4 * 4, (h + 3) // 4 * 4
        mode = {4: 'L', 5: 'RGB', 7: 'RGBA'}[fmt]
        a = np.asarray(Image.frombytes(mode, (W, H), d.tobytes(), 'bcn', (fmt, 'BC%d' % fmt)))[:h, :w]
        if fmt == 5:
            a = a[..., :2]
        elif fmt == 7 and ch == 3:
            a = a[..., :3]
        return a, dict(name=s.names[i], format=fmt, srgb=bool(srgb), channels=ch, size=(w, h))


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    f = Packed(sys.argv[1])
    c = collections.Counter()
    V = F = 0
    mp = 0
    for i in range(len(f)):
        k = f.m[f.at[i][0]:f.at[i][0] + 4]
        if k == b'MESH':
            q = struct.unpack_from('<7I', f.m, f.at[i][0] + 4)
            V += q[2]
            F += q[3]
            c['flags %d, welded %s' % (q[1], bool(q[4]))] += 1
        else:
            q = struct.unpack_from('<I4B2I', f.m, f.at[i][0] + 4)
            mp += q[5] * q[6] / 1e6
            c['BC%d srgb %d levels %d channels %d' % q[1:5]] += 1
    print(sys.argv[1], len(f), 'entries', dict(c), '%d corners, %d triangles, %.0f megapixels' % (V, F, mp))
