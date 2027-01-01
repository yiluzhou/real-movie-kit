"""Turns a fetched furnished room (.packed, .xml of Mitsuba) into plain files that Blender reads: pictures, shapes, one
list.

    python kit.py run room_unpack AI57_010 [--big 4096]                    30 s; kit.py get room-... does it by itself
    python kit.py run room_unpack AI57_001 --zip FILE.zip [--etag TAG]   a further room: checks, unpacks its zip first

Writes ROOM/plain: pic/*.png and *.jpg, shape_*.npy (all shapes one after another), room.json, and sheet_*.jpg with
every picture small: LOOK at them for names, logos and faces before you film (references/furnished-rooms.md).

    --big 4096    longest side of a picture (larger ones are made smaller; 4096 is plenty for a 4K film unless the
                  camera touches the wall)
    --etag TAG    the checksum the server tells with `curl -I ADDRESS`
    --other       go on although the files are not the tested ones
"""

# kit: runs=python card=no test=test_room_packed from=evermotion-rooms,mitsuba

import sys, os, hashlib, json, time, re, math, zipfile, concurrent.futures as cf
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, cv2
import room_list
from room_packed import Packed


def pictures(room, out, big):
    f = Packed(room + '/textures.packed')
    os.makedirs(out, exist_ok=True)
    used = {}
    T = {}

    def one(i):
        a, k = f.picture(i)
        h, w = a.shape[:2]
        base = re.sub(r'[^A-Za-z0-9_.-]+', '_', k['name'].replace('textures/', ''))[:60].strip('_') or 'pic'
        name = '%03d_%s' % (i, base)
        s = min(1.0, big / max(w, h))
        note = {}
        if s < 1:
            a = cv2.resize(a, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
        if k['format'] == 5:  # directions of the surface: only x and y are stored
            x, y = (a[..., 0] / 127.5 - 1), (a[..., 1] / 127.5 - 1)
            z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1))
            a = np.dstack([a[..., 0], a[..., 1], np.clip(z * 127.5 + 127.5, 0, 255).round().astype(np.uint8)])
        if a.ndim == 3 and a.shape[2] == 4:
            if a[..., 3].min() > 250:
                a = a[..., :3]
            else:
                note['alpha'] = True
        if a.ndim == 3 and k['format'] == 7 and a.shape[2] == 3 and np.abs(a[..., 0].astype(int) - a[...,
                1]).max() <= 2 and np.abs(a[..., 2].astype(int) - a[..., 1]).max() <= 2:
            note['grey'] = True
        b = a if a.ndim == 2 else cv2.cvtColor(a, cv2.COLOR_RGB2BGR if a.shape[2] == 3 else cv2.COLOR_RGBA2BGRA)
        colour = k['srgb'] and not note.get('alpha')
        q = '%s/%s.%s' % (out, name, 'jpg' if colour else 'png')
        cv2.imwrite(q, b,
            [cv2.IMWRITE_JPEG_QUALITY, 97, cv2.IMWRITE_JPEG_SAMPLING_FACTOR,
                cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444] if colour else [cv2.IMWRITE_PNG_COMPRESSION, 2])
        t = cv2.resize(b[..., :3] if b.ndim == 3 else cv2.cvtColor(b, cv2.COLOR_GRAY2BGR),
            (max(1, round(b.shape[1] * 300 / max(b.shape[:2]))), max(1, round(b.shape[0] * 300 / max(b.shape[:2])))),
            interpolation=cv2.INTER_AREA)
        return k['name'], dict(file='pic/' + os.path.basename(q), srgb=k['srgb'],
            kind={4: 'value', 5: 'normal', 7: 'colour'}[k['format']], size=[b.shape[1], b.shape[0]], was=[w, h], i=i,
            **note), t
    with cf.ThreadPoolExecutor(6) as ex:
        R = list(ex.map(one, range(len(f))))
    return {n: d for n, d, _ in R}, [(d['i'], n,
            t) for n, d, t in R if d['kind'] == 'colour' and d['srgb']], [(d['i'], n,
            t) for n, d, t in R if not (d['kind'] == 'colour' and d['srgb'])]


def sheets(T, name, out, cols=8, rows=5, cell=306):
    for p in range(0, len(T), cols * rows):
        s = np.full((rows * (cell + 16), cols * cell, 3), 24, np.uint8)
        for j, (i, n, t) in enumerate(T[p:p + cols * rows]):
            y, x = divmod(j, cols)
            y, x = y * (cell + 16), x * cell
            s[y:y + t.shape[0], x:x + t.shape[1]] = t
            cv2.putText(s, '%d %s' % (i, n.replace('textures/', '')[:38]), (x + 2, y + cell + 10),
                cv2.FONT_HERSHEY_SIMPLEX, .38, (230, 230, 230), 1, cv2.LINE_AA)
        cv2.imwrite('%s/sheet_%s_%d.jpg' % (out, name, p // (cols * rows) + 1), s, [cv2.IMWRITE_JPEG_QUALITY, 88])


def shapes(room, out):
    """all shapes one after another in large arrays: Blender takes pieces out of them, without a thousand small files"""
    f = Packed(room + '/meshes.packed')
    L = []
    P, N, U, F, W = [], [], [], [], []
    vo = fo = 0
    with cf.ThreadPoolExecutor(6) as ex:
        M = list(ex.map(f.mesh, range(len(f))))
    for m in M:
        if m['frame']:
            raise SystemExit('shape %s carries coded frames: room_packed does not know them yet' % m['name'])
        v, k = len(m['p']), len(m['f'])
        L.append(dict(name=m['name'], v=[vo, v], f=[fo, k], uv=m['uv'] is not None, flat=m['flat'],
                places=int(m['places']), extra=sorted(m['extra']),
                box=[m['p'].min(0).tolist(), m['p'].max(0).tolist()]))
        P.append(m['p'])
        N.append(m['n'] if m['n'] is not None else np.zeros((v, 3), np.float32))
        U.append(m['uv'] if m['uv'] is not None else np.zeros((v, 2), np.float32))
        F.append(m['f'].astype(np.uint32))
        W.append((m['weld'] if m['weld'] is not None else np.arange(v, dtype=np.uint32)).astype(np.uint32))
        vo += v
        fo += k
    for n, a in (('p', P), ('n', N), ('uv', U), ('f', F), ('weld', W)):
        np.save('%s/shape_%s.npy' % (out, n), np.concatenate(a))
    return L


def tree(e):
    """the XML as plain dictionaries: {tag, type, id, name, values {}, children []}"""
    d = dict(tag=e.tag)
    [d.__setitem__(k, e.get(k)) for k in ('type', 'id', 'name') if e.get(k)]
    if e.tag == 'transform':
        d['m'] = matrix(e).tolist()
        return d
    if e.tag == 'ref':
        return d
    v, c = {}, []
    for q in e:
        n = q.get('name')
        if q.tag == 'float':
            v[n] = float(q.get('value')) if not q.get('value').startswith('$') else q.get('value')
        elif q.tag == 'integer':
            v[n] = int(q.get('value')) if not q.get('value').startswith('$') else q.get('value')
        elif q.tag == 'boolean':
            v[n] = q.get('value') == 'true'
        elif q.tag == 'string':
            v[n] = q.get('value')
        elif q.tag == 'rgb':
            v[n] = [float(x) for x in q.get('value').replace(',', ' ').split()]
        elif q.tag == 'transform':
            v[n] = matrix(q).tolist()
        else:
            c.append(tree(q))
    if v:
        d['v'] = v
    if c:
        d['c'] = c
    return d


def matrix(e):
    """steps of a <transform>, the first written is applied first"""
    M = np.eye(4)
    num = lambda q, k, o: float(q.get(k, o))
    for q in e:
        A = np.eye(4)
        if q.tag == 'matrix':
            x = np.array([float(w) for w in q.get('value').replace(',', ' ').split()])
            if len(x) == 9:
                A[:3, :3] = x.reshape(3, 3)
            else:
                A = x.reshape(4, 4)
        elif q.tag == 'translate':
            A[:3,
                3] = [num(q, k,
                    0) for k in 'xyz'] if not q.get('value') else [float(w) for w in q.get('value').replace(',',
                    ' ').split()]
        elif q.tag == 'scale':
            w = [float(z) for z in (q.get('value') or '').replace(',', ' ').split()]
            s = w * 3 if len(w) == 1 else w if w else [num(q, k, 1) for k in 'xyz']
            A[:3, :3] = np.diag(s)
        elif q.tag == 'rotate':
            a = np.array([num(q, k,
                        0) for k in 'xyz']) if not q.get('value') else np.array([float(w)
                    for w in q.get('value').replace(',', ' ').split()])
            a = a / np.linalg.norm(a)
            t = math.radians(float(q.get('angle')))
            K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
            A[:3, :3] = np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K
        elif q.tag == 'lookat':
            o, t, u = (np.array([float(w) for w in q.get(k).replace(',', ' ').split()]) for k in ('origin', 'target',
                    'up'))
            d = t - o
            d /= np.linalg.norm(d)
            l = np.cross(u / np.linalg.norm(u), d)
            l /= np.linalg.norm(l)
            A[:3, 0], A[:3, 1], A[:3, 2], A[:3, 3] = l, np.cross(d, l), d, o
        else:
            raise SystemExit('unknown step in a transform: ' + q.tag)
        M = A @ M
    return M


def open_zip(f, tag, out):
    """unpacks the zip of the server into an empty folder; tag = its checksum there (ETag of `curl -I`): md5 of the
    md5 of
    every 64 MB"""
    if tag:
        want, parts = tag.strip('"').split('-')
        h, n = hashlib.md5(), 0
        with open(f, 'rb') as q:
            while True:
                b = q.read(64 << 20)
                if not b:
                    break
                h.update(hashlib.md5(b).digest())
                n += 1
        if h.hexdigest() != want or n != int(parts):
            sys.exit('the file is not the one of the server (%s-%d instead of %s): fetch it again' % (h.hexdigest(), n, tag))
        print('checksum of the server right')
    os.makedirs(out, exist_ok=True)
    if os.listdir(out):
        sys.exit('folder is not empty: ' + out)
    root = os.path.realpath(out)
    with zipfile.ZipFile(f) as z:
        for i in z.infolist():
            p = '/'.join(i.filename.split('/')[1:])  # without the folder of the same name
            if not p or i.is_dir():
                continue
            q = os.path.realpath(os.path.join(out, p))
            if not q.startswith(root + os.sep):
                sys.exit('name leaves the folder: ' + i.filename)
            os.makedirs(os.path.dirname(q), exist_ok=True)
            # reading to the end checks the CRC of the file
            with z.open(i) as a, open(q, 'wb') as b:
                while True:
                    c = a.read(8 << 20)
                    if not c:
                        break
                    b.write(c)


def checked(room, name):
    """the two large files against the checksums that were tested"""
    for n, want in room_list.SHA.get(name, {}).items():
        h = hashlib.sha256()
        with open(room + '/' + n, 'rb') as q:
            for b in iter(lambda: q.read(8 << 20), b''):
                h.update(b)
        if h.hexdigest() != want:
            sys.exit('%s/%s is not the file that was tested (sha256 %s). A new revision? Look at the README.txt of the room '
                'before you go on, then repeat with --other' % (room, n, h.hexdigest()))
        print('checksum right:', n)


def main():
    opt = lambda n, d=None: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
    if len(sys.argv) < 2 or sys.argv[1].startswith('--'):
        sys.exit(__doc__)
    name = sys.argv[1].rstrip('/\\')
    room = room_list.folder(name, must=not opt('--zip'))
    if opt('--zip'):
        open_zip(opt('--zip'), opt('--etag'), room)
    if '--other' not in sys.argv:
        checked(room, os.path.basename(room))
    big = int(opt('--big', 4096))
    out = room + '/plain'
    os.makedirs(out, exist_ok=True)
    t = time.time()
    x = [n for n in os.listdir(room) if n.endswith('.xml')][0]
    R = ET.parse(room + '/' + x).getroot()
    D = [tree(q) for q in R if q.tag not in ('import', 'default')]
    if '--no-pictures' in sys.argv and os.path.exists(out + '/room.json'):
        P = json.load(open(out + '/room.json', encoding='utf8'))['pictures']
    else:
        P, A, B = pictures(room, out + '/pic', big)
        sheets(A, 'colour', out)
        sheets(B, 'other', out)
    print('%d pictures, %.0f s' % (len(P), time.time() - t))
    S = shapes(room, out)
    print('%d shapes, %.0f s' % (len(S), time.time() - t))
    json.dump(dict(room=os.path.basename(room), pictures=P, shapes=S, scene=D),
        open(out + '/room.json', 'w', encoding='utf8'))
    print('done', out,
        '%.0f MB, %.0f s' % (sum(os.path.getsize(os.path.join(a, n)) for a, _, c in os.walk(out) for n in c) / 1e6,
            time.time() - t))


if __name__ == '__main__':
    main()
