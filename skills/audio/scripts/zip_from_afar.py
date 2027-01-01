"""Looks into a zip on the net without downloading it, and fetches only the files one wants out of it.

A sound collection of 7 GB of which a film needs four sounds costs 30 MB that way.

    python kit.py run zip_from_afar list URL [URL ...] [--find dog,door,car] [--json OUT.json]
                                 names and sizes; reads only the table of contents at the end of the zip, some 100 KB
    python kit.py run zip_from_afar get URL "part of the name" [...] --to FOLDER
                                 fetches these files, tests each against its checksum, writes FOLDER/FROM.md (address,
                                 date, size). ONLY after the user has said yes to these files and to their licence
    python kit.py run zip_from_afar test                                  against a small server of its own, 2 s

Works when the server answers `Accept-Ranges: bytes` (it says so if not). Knows zips above 4 GB. Refuses names that
would write outside the folder. Some servers send the whole file now and then although one asked for a piece: it hangs
up and asks again.
"""

# kit: runs=python card=no test=self:test

import sys, os, re, io, json, struct, zlib, time, zipfile, http.client, urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# says honestly what it is
AGENT = {'User-Agent': 'zip-reader/1.0'}


def ask(url, a=None, b=None, head=False):
    if not head and a is None:
        raise ValueError('never the whole file')
    q = urllib.request.Request(url,
        headers=dict(AGENT, **({'Range': 'bytes=%d-%d' % (a, b)} if a is not None else {})),
        method='HEAD' if head else 'GET')
    w = 'this server sends only whole files: no single ones can be fetched'
    # some servers send the whole file now and then although they can do better (seen with Cloudflare): hang up at once
    # and ask again. The same when the line breaks
    for again in range(5):
        try:
            with urllib.request.urlopen(q, timeout=60) as r:
                if head:
                    return int(r.headers.get('Content-Length') or 0), (r.headers.get('Accept-Ranges')
                        or '').lower() == 'bytes'
                if r.status == 206:
                    d = r.read()
                    if len(d) == b - a + 1 or again == 4:
                        return d
        except (OSError, http.client.HTTPException) as e:
            if getattr(e, 'code', 500) in (401, 403, 404, 410) or again == 4:
                raise SystemExit('no answer: %s %s' % (url.split('/')[-1], e))
            w = 'no answer: %s' % e
        time.sleep(1.5 * (again + 1))
    raise SystemExit(w)


def contents(url):
    """every file in the zip: name, size packed, size unpacked, method, checksum, where it begins"""
    size, parts = ask(url, head=True)
    if not size or not parts:
        raise SystemExit('no: %s (size %s, single pieces %s)' % (url, size, parts))
    tail = ask(url, max(0, size - 66000), size - 1)
    i = tail.rfind(b'PK\5\6')
    if i < 0:
        raise SystemExit('this is not a zip')
    n, length, start = struct.unpack('<HII', tail[i + 10:i + 20])
    j = tail.rfind(b'PK\6\7', 0, i)
    if j >= 0 and (start == 0xffffffff or n == 0xffff or length == 0xffffffff):
        p = struct.unpack('<Q', tail[j + 8:j + 16])[0]
        e = ask(url, p, p + 55)
        n, length, start = struct.unpack('<QQQ', e[32:56])
    d = ask(url, start, start + length - 1)
    out, k = [], 0
    while k + 46 <= len(d) and d[k:k + 4] == b'PK\1\2':
        flag, method, crc, packed, full, ln, le, lc, at = *struct.unpack('<HH',
            d[k + 8:k + 12]), *struct.unpack('<III', d[k + 16:k + 28]), *struct.unpack('<HHH',
            d[k + 28:k + 34]), struct.unpack('<I', d[k + 42:k + 46])[0]
        name = d[k + 46:k + 46 + ln]
        x = d[k + 46 + ln:k + 46 + ln + le]
        try:
            name = name.decode('utf-8')
        except UnicodeDecodeError:
            name = name.decode('cp437')
        q = 0
        while q + 4 <= len(x):
            t, l = struct.unpack('<HH', x[q:q + 4])
            v = x[q + 4:q + 4 + l]
            q += 4 + l
            if t == 1:  # sizes above 4 GB stand here, only those that did not fit
                w = [struct.unpack('<Q', v[o:o + 8])[0] for o in range(0, len(v) // 8 * 8, 8)]
                if full == 0xffffffff and w:
                    full = w.pop(0)
                if packed == 0xffffffff and w:
                    packed = w.pop(0)
                if at == 0xffffffff and w:
                    at = w.pop(0)
        if not name.endswith('/'):
            out.append(dict(name=name, packed=packed, size=full, method=method, crc=crc, at=at,
                    locked=bool(flag & 1)))
        k += 46 + ln + le + lc
    return size, out


def fetch(url, e, folder):
    name = os.path.basename(e['name'].replace('\\', '/'))
    name = re.sub(r'[<>:"|?*\x00-\x1f]', '_', name)
    if not name or name in ('.', '..'):
        raise SystemExit('strange name: %r' % e['name'])
    if e['locked'] or e['method'] not in (0, 8):
        raise SystemExit('cannot unpack %s (method %d%s)' % (name, e['method'], ', locked' if e['locked'] else ''))
    h = ask(url, e['at'], e['at'] + 29)
    ln, le = struct.unpack('<HH', h[26:30])
    a = e['at'] + 30 + ln + le
    raw = ask(url, a, a + e['packed'] - 1) if e['packed'] else b''
    data = raw if e['method'] == 0 else zlib.decompress(raw, -15)
    if len(data) != e['size'] or zlib.crc32(data) != e['crc']:
        raise SystemExit('%s arrived damaged' % name)
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, name)
    if os.path.exists(p):
        raise SystemExit(p + ' exists already: another folder')
    open(p, 'wb').write(data)
    return p


def test():
    import threading, http.server, tempfile, shutil
    b = io.BytesIO()
    z = zipfile.ZipFile(b, 'w')
    big = os.urandom(300000)
    z.writestr('a/one.txt', 'hello ' * 500, zipfile.ZIP_DEFLATED)
    z.writestr('b/dög walks.wav', big, zipfile.ZIP_STORED)
    z.writestr('../../evil.txt', 'x')
    z.close()
    data = b.getvalue()
    sent = [0]

    class H(http.server.BaseHTTPRequestHandler):
        def do_HEAD(s):
            s.send_response(200)
            s.send_header('Content-Length', str(len(data)))
            s.send_header('Accept-Ranges', 'bytes')
            s.end_headers()

        def do_GET(s):
            a, c = map(int, re.match(r'bytes=(\d+)-(\d+)', s.headers['Range']).groups())
            q = data[a:c + 1]
            sent[0] += len(q)
            s.send_response(206)
            s.send_header('Content-Length', str(len(q)))
            s.end_headers()
            s.wfile.write(q)

        def log_message(s, *a):
            pass

    v = http.server.HTTPServer(('127.0.0.1', 0), H)
    threading.Thread(target=v.serve_forever, daemon=True).start()
    url = 'http://127.0.0.1:%d/x.zip' % v.server_port
    d = tempfile.mkdtemp(dir=moviekit.temp())
    n, L = contents(url)
    by = {e['name']: e for e in L}
    ok = [('three files are listed', len(L) == 3 and n == len(data)),
        ('a packed file comes out whole', open(fetch(url, by['a/one.txt'], d)).read() == 'hello ' * 500)]
    before = sent[0]
    fetch(url, by['b/dög walks.wav'], d)
    ok += [('a file with an umlaut, not packed', open(d + '/dög walks.wav', 'rb').read() == big),
        ('only this file was sent', sent[0] - before < 300200)]
    p = fetch(url, by['../../evil.txt'], d)
    ok.append(('a name with ../ stays in the folder', os.path.dirname(os.path.abspath(p)) == os.path.abspath(d)))
    bad = dict(by['a/one.txt'], crc=1)
    try:
        fetch(url, bad, d + '/2')
        ok.append(('damage is noticed', False))
    except SystemExit:
        ok.append(('damage is noticed', True))
    v.shutdown()
    shutil.rmtree(d)
    [print('TEST', 'ok ' if q else 'BAD', w) for w, q in ok]
    bad = [w for w, q in ok if not q]
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    sys.exit(bool(bad))


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda n: A[A.index(n) + 1] if n in A else None
    if not A or A[0] not in ('list', 'get', 'test'):
        sys.exit(__doc__)
    if A[0] == 'test':
        test()
        sys.exit()
    skip = {A.index(n) + 1 for n in ('--find', '--json', '--to') if n in A}
    free = [a for i, a in enumerate(A) if i and not a.startswith('--') and i not in skip]
    urls = [a for a in free if a.startswith('http')]
    words = [a for a in free if not a.startswith('http')]
    if A[0] == 'list':
        find = [w.strip().lower() for w in (opt('--find') or '').split(',') if w.strip()]
        every = {}
        for u in urls:
            try:
                n, L = contents(u)
            except SystemExit as e:
                print('%s: %s' % (u.split('/')[-1], e))
                continue
            every[u] = L
            hit = [e for e in L if not find or any(w in e['name'].lower() for w in find)]
            print('%s: %.2f GB, %d files%s' % (u.split('/')[-1], n / 1e9, len(L),
                    ', %d fit' % len(hit) if find else ''))
            for e in sorted(hit, key=lambda e: e['name'].lower()):
                print('  %8.1f MB  %s' % (e['packed'] / 1e6, os.path.basename(e['name'])))
        if opt('--json'):
            json.dump(every, open(opt('--json'), 'w', encoding='utf-8'), ensure_ascii=False)
    else:
        to = opt('--to') or sys.exit('where to? --to FOLDER')
        took = []
        for u in urls:
            for e in contents(u)[1]:
                if any(w.lower() in e['name'].lower() for w in words):
                    p = fetch(u, e, to)
                    took.append((p, e, u))
                    print('%.1f MB  %s' % (e['size'] / 1e6, p))
        if took:
            open(os.path.join(to, 'FROM.md'), 'a',
                encoding='utf-8').write(''.join('- `%s`: %s, %s, %.1f MB, fetched %s\n' % (os.path.basename(p), u,
                        e['name'], e['size'] / 1e6, time.strftime('%Y-%m-%d')) for p, e, u in took))
        print(len(took), 'files' if took else 'files: nothing has such a name')
