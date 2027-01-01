"""Finds, fetches and credits free 3D objects, photographed surfaces and skies (Poly Haven, ambientCG, NVIDIA).

About 3,800 objects, 870 surfaces and 1,080 skies, plus ambientCG: look here before anything is modelled by hand. What
is fetched lies in the library of objects (moviekit.objects(), in the store); in a Blender script objects.py uses it.

    python kit.py run library find beaker            every word has to fit; prints name, size and licence and draws one
                                                     picture of all finds (made/library_lists/found.jpg):
                                                     choose by eye. Needs the net: it fetches the two lists on first
                                                     use and small preview pictures, together about 40 MB
           [--kind model|pbr|hdri] [--from ph,acg,nv] [--n 30] [--out SHEET.jpg]
    python kit.py run library get nv:labware_beaker_500ml_a01 ph:boulder_01 "acg:Tiles074 res=4k group=tiles"
                                                     downloads and converts, processor only, 8 to 60 s each
    python kit.py run library have [words]           what is here; sheets/*.jpg show it with a scale beside every object
    python kit.py run library drop NAME ...          takes things out again
    python kit.py run library credits FILM.blend ... | NAME ...      the lines that belong into the film's description
    python kit.py run library update                 makes the lists of names anew (Poly Haven grows every week)

Sources: ph = Poly Haven, acg = ambientCG, both CC0, nobody has to be named. nv = NVIDIA SimReady Assets (Hugging Face),
CC BY 4.0: the description of the film MUST name them (`credits` prints the line). Ask the user before `get`: one thing
is 1 to 400 MB. Requests carry the client name asset-fetch/1.0 and nothing else.

The loader for ph and acg is library_fetch.py of NVlabs' film kit (Apache 2.0), fetched and not changed; nv_convert.py
adds NVIDIA's USD files. Needs the program curl. `find` writes only into the kit's own store, never into a library of yours. Checked by
test_library: search, licences, credits, without the net; fetching was used for 18 objects, 19 surfaces, 3 leaf sheets.
"""

# kit: runs=python needs=nanolize card=no test=test_library from=polyhaven,ambientcg,simready,nanolize

import sys, os, re, json, shutil, subprocess, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

STORE = moviekit.objects()
# the makers' catalogues (made on first use, `update` renews them), preview pictures, the last search
LISTS = moviekit.made('library_lists')
RAW = os.path.join(STORE, '_raw')
HF = 'https://huggingface.co/%sdatasets/nvidia/simready-assets/'
# never the graphics card: something else may be drawing on it
ENV = moviekit.child_env(cpu=True)
CREDIT = {
    'NVIDIA SimReady Assets': '3D objects: "NVIDIA SimReady Assets" by NVIDIA, https://huggingface.co/datasets/nvidia/simready-assets, licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/); materials and file format changed.'}


def loader():
    """the program of NVlabs that fetches and converts things of Poly Haven and ambientCG"""
    return moviekit.store('nanolize', 'nano-code2video/harness/tools/library_fetch.py')


def curl(url, dst=None, tries=3):
    """The answer as bytes, or the file dst (True)."""
    for k in range(tries):
        r = subprocess.run(['curl', '-s', '-S', '-L', '-f', '-m', '900', '--connect-timeout', '20', '-A',
                'asset-fetch/1.0', *(['-o', dst + '.part'] if dst else []), url], capture_output=True)
        if r.returncode == 0:
            return os.replace(dst + '.part', dst) or True if dst else r.stdout
        time.sleep(2 + 3 * k)
    raise RuntimeError('%s: %s' % (url, r.stderr.decode(errors='replace').strip()[-160:]))


def words(s):
    return re.sub(r'([a-z])([A-Z0-9])', r'\1 \2', s).replace('_', ' ').lower()


def pages(url):
    """All entries of a folder on Hugging Face (1,000 a page)."""
    out = []
    while url:
        r = subprocess.run(['curl', '-s', '-S', '-L', '-f', '-m', '120', '-A', 'asset-fetch/1.0', '-w',
                '\nLINK %header{link}', url], capture_output=True)
        assert r.returncode == 0, r.stderr.decode(errors='replace')[-200:]
        body, link = r.stdout.decode('utf-8').rsplit('\nLINK ', 1)
        out += json.loads(body)
        m = re.search(r'<([^>]+)>;\s*rel="next"', link)
        url = m[1] if m else None
    return out


def update():
    os.makedirs(LISTS, exist_ok=True)
    A = json.loads(curl('https://api.polyhaven.com/assets'))
    kinds = {0: 'hdri', 1: 'pbr', 2: 'model'}
    P = {'ph:' + k: dict(kind=kinds[v['type']], name=v['name'],
            text=words(' '.join([k, v['name'], v.get('category') or '', *v.get('tags', []),
                    *v.get('categories', [])])), size=[round(x / 1000, 2) for x in v.get('dimensions') or []],
            thumb='https://cdn.polyhaven.com/asset_img/thumbs/%s.png?width=256&height=256' % k) for k, v in A.items()
        if v.get('type') in kinds}
    N = {'nv:' + t['path']: dict(kind='model', name=words(re.sub(r'_[a-z]\d\d$', '', t['path'])),
            text=words(t['path']),
            size=[]) for t in pages(HF % 'api/' + 'tree/main?recursive=false&limit=1000') if t['type'] == 'directory'
        and not t['path'].startswith('.')}
    for f, d in (('ph.json', P), ('nv.json', N)):
        json.dump(d, open(os.path.join(LISTS, f), 'w', encoding='utf-8'), indent=0)
    print('%d things of Poly Haven, %d of NVIDIA; ambientCG is asked live' % (len(P), len(N)))


def listed(f):
    if not os.path.exists(os.path.join(LISTS, f)):
        update()
    return json.load(open(os.path.join(LISTS, f), encoding='utf-8'))


def acg(q, n):
    kinds = {'Material': 'pbr', 'Decal': 'pbr', 'Atlas': 'atlas', '3DModel': 'model', 'HDRI': 'hdri'}
    A = json.loads(
        curl(
            'https://ambientcg.com/api/v2/full_json?q=%s&limit=%d&include=tagData,dimensionsData,displayData,imageData' % (
                quote(','.join(q)), n))).get('foundAssets', [])
    return {'acg:' + v['assetId']: dict(kind=kinds.get(v['dataType'], '?'), name=v.get('displayName') or v['assetId'],
            text=words(' '.join([v['assetId'], v.get('displayCategory') or '', *v.get('tags', [])])),
            size=[round(float(x) / 100, 2) for x in (v.get('dimensionX'), v.get('dimensionY'),
                    v.get('dimensionZ')) if x], thumb=(v.get('previewImage') or {}).get('256-PNG')) for v in A}


def nv_files(name):
    return [t for t in pages(HF % 'api/' + 'tree/main/%s?recursive=true&limit=1000' % quote(name))
        if t['type'] == 'file']


def nv_thumb(name):
    p = [t['path'] for t in nv_files(name) if '/simready_usd/.thumbs/' in t['path'] and t['path'].endswith('.png')]
    p.sort(key=lambda s: (not s.endswith('_light.png'), '256x256' not in s, 'transparent' in s, len(s)))
    return HF % '' + 'resolve/main/' + quote(p[0]) if p else None


def fits(text, q):
    """0 = every word asked for stands there (also as plural), 1 = a word begins with it (wood, wooden), 2 = only inside another word (mug in smugglers), 3 = not there."""
    return max(0 if re.search(r'\b%s(s|es)?\b' % re.escape(w), text) else 1 if re.search(r'\b' + re.escape(w),
            text) else 2 if w in text else 3 for w in q)


def find(q, kind=None, src='ph,acg,nv', n=30, out=None):
    q = [w.lower() for w in q]
    src = src.split(',')
    C, H = {}, {}
    for s in src:
        L = {} if s not in ('ph', 'nv', 'acg') else acg(q, 40) if s == 'acg' else listed(s + '.json')
        H[s] = {k: v for k, v in L.items() if (not kind or v['kind'] == kind)
            and (s == 'acg' or fits(v['text'], q) < 3)}
    # real hits: then no mug from "smugglers"
    if any(fits(v['text'], q) < 2 for h in H.values() for v in h.values()):
        H = {s: {k: v for k, v in h.items() if fits(v['text'], q) < 2} for s, h in H.items()}
    for s, h in H.items():
        C[s] = sorted(h, key=lambda k: (fits(words(k), q), fits(h[k]['text'], q), len(k)))
        globals().setdefault('_L', {}).update(h)
    pick, i = [], 0  # turn by turn from every source, so that none fills the sheet alone
    while len(pick) < n and any(len(v) > i for v in C.values()):
        pick += [v[i] for v in C.values() if len(v) > i]
        i += 1
    pick = sorted(pick[:n], key=lambda k: src.index(k.split(':')[0]))
    have = {it['source_id'].lower(): it['id'] for it in index()['items'] if it.get('source_id')}
    for s in src:
        print('%s: %d found%s' % (s, len(C[s]),
                ', %d shown' % sum(p.startswith(s + ':') for p in pick) if C[s] else ''))
    for k in pick:
        v = _L[k]
        print('  %-46s %-6s %-22s %s%s' % (k, v['kind'],
                ' x '.join('%g' % x for x in v['size']) + (' m' if v['size'] else ''),
                'CC BY: name NVIDIA' if k.startswith('nv:') else 'CC0',
                '   (is here: %s)' % have[k.split(':')[1].lower()] if k.split(':')[1].lower() in have else ''))
    if pick:
        print('look at', sheet(pick, out or os.path.join(LISTS, 'found.jpg')))


def sheet(pick, out, cell=230, cols=6):
    from PIL import Image, ImageDraw, ImageFont
    d = os.path.join(LISTS, 'thumbs')
    os.makedirs(d, exist_ok=True)
    font = lambda s: ImageFont.truetype(moviekit.font(), s)

    def pic(k):
        p = os.path.join(d, k.replace(':', '_') + '.png')
        try:
            if not os.path.exists(p):
                u = _L[k].get('thumb') or (nv_thumb(k[3:]) if k.startswith('nv:') else None)
                curl(u, p, 2) if u else None
            return Image.open(p).convert('RGBA')
        except Exception as e:
            print('  no picture of', k, str(e)[:80])
    with ThreadPoolExecutor(6) as ex:
        P = list(ex.map(pic, pick))
    r = -(-len(pick) // cols)
    S = Image.new('RGB', (cols * (cell + 10) + 10, r * (cell + 52) + 10), (30, 32, 36))
    D = ImageDraw.Draw(S)
    for i, (k, im) in enumerate(zip(pick, P)):
        x, y = 10 + i % cols * (cell + 10), 10 + i // cols * (cell + 52)
        D.rectangle((x, y, x + cell, y + cell), fill=(214, 216, 220))
        s, name = k.split(':')
        if im:
            im.thumbnail((cell, cell))
            S.paste(im, (x + (cell - im.width) // 2, y + (cell - im.height) // 2), im)
        cut = [name[a:a + 30] for a in range(0, len(name), 30)][:2]
        for j, t in enumerate(cut):
            D.text((x, y + cell + 1 + 15 * j), (s + ':' if j == 0 else '   ') + t, font=font(13),
                fill=(240, 240, 240))
        D.text((x, y + cell + 32),
            _L[k]['kind'] + ('  ' + ' x '.join('%g' % v for v in _L[k]['size']) + ' m' if _L[k]['size'] else ''),
            font=font(12), fill=(160, 165, 172))
    S.save(out, quality=88)
    return out


def index():
    p = os.path.join(STORE, 'index.json')
    if not os.path.exists(p):
        os.makedirs(STORE, exist_ok=True)
        json.dump({'items': []}, open(p, 'w'))
        json.dump({}, open(os.path.join(STORE, 'hdri_light.json'), 'w'))
    return json.load(open(p, encoding='utf-8'))


def nv_get(spec):
    """One object of NVIDIA: only the files Blender needs, then nv_convert.py. Returns what went wrong, or ''."""
    name, *more = spec.split(':', 1)[1].split()
    o = dict(x.split('=', 1) for x in more)
    iid = 'nv_' + name.lower()
    meta = os.path.join(STORE, '_meta', 'model', iid + '.json')
    if os.path.exists(meta) and not o.get('redo'):
        return ''
    raw = os.path.join(RAW, iid)
    shutil.rmtree(raw, ignore_errors=True)
    T = [t for t in nv_files(name) if '/simready_usd/' in t['path']
        and not re.search(r'/(\.thumbs|source_assets|\.simready|runnables)/|\.mdl$', t['path'])]
    if not T:
        return 'no such object'

    def load(t):
        p = os.path.join(raw, 'src', *t['path'].split('/')[2:])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        return curl(HF % '' + 'resolve/main/' + quote(t['path']), p)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(load, T))
    root = next((t['path'].split('/', 2)[2] for t in T if re.fullmatch(r'[^/]+/simready_usd/sm_[^/]+\.usd[ac]?',
                t['path'])), None)
    if not root:
        return 'no main file found'
    group = o.pop('group', words(name).split()[0]).replace('_', ' ')
    rec = dict(src='nv', sid=name, key=iid, id=iid, kind='model', res='source', source='NVIDIA SimReady Assets',
        url='https://huggingface.co/datasets/nvidia/simready-assets/tree/main/' + name, licence='CC BY 4.0',
        author='NVIDIA', name=words(re.sub(r'_[a-z]\d\d$', '', name)), fetched=time.strftime('%Y-%m-%d'),
        src_tags=sorted(set(words(name).split())), src_desc='', src_category=group, root=root, group=group, **o)
    json.dump(rec, open(os.path.join(raw, 'item.json.use'), 'w'), indent=1)
    log = os.path.join(RAW, 'logs', iid + '.log')
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, 'w') as f:
        code = subprocess.run([moviekit.tool('blender'), '-b', '--factory-startup', '--disable-autoexec', '-noaudio',
                '-t', '4', '--python-exit-code', '1', '-P', moviekit.skill('things', 'scripts', 'nv_convert.py'),
                '--', STORE, raw, os.path.dirname(loader())], stdout=f, stderr=subprocess.STDOUT, env=ENV).returncode
    if code or not os.path.exists(meta):
        return 'conversion failed, see ' + log
    shutil.rmtree(raw, ignore_errors=True)
    return ''


def get(specs):
    index()
    nv = [s for s in specs if s.startswith('nv:')]
    rest = [s for s in specs if not s.startswith('nv:')]
    run = lambda *a: subprocess.run([sys.executable, '-X', 'utf8', loader(), STORE, *a, '--blender',
            moviekit.tool('blender'), '--threads', '4'], env=ENV).returncode
    for s in nv:
        t = time.time()
        try:
            bad = nv_get(s)
        except Exception as e:
            bad = str(e)
        print(s, bad or 'here, %.0f s' % (time.time() - t), flush=True)
    code = run(*rest, '--streams', '3', '--steps', 'fetch,convert,index') if rest else run('--steps', 'index')
    for s in rest:  # the downloads are not needed any more
        key = s.split()[0].replace(':', '_')
        done = [it for it in index()['items'] if (it.get('source_id') or '').lower() == key.split('_', 1)[1].lower()]
        if done:
            shutil.rmtree(os.path.join(RAW, key), ignore_errors=True)
    print('the library holds', {k: v for k, v in index().get('counts', {}).items()},
        '%.1f GB' % index().get('gigabytes', 0))
    return code


def drop(names):
    """Takes things out of the library again (they can be fetched again any time)."""
    for it in index()['items']:
        if it['id'] in names:
            for f in {os.path.dirname(v) if it['kind'] in ('model', 'pbr',
                    'atlas') else v for v in it['files'].values()}:
                p = os.path.join(STORE, f)
                shutil.rmtree(p) if os.path.isdir(p) else os.path.exists(p) and os.remove(p)
            for f in (os.path.join('thumbs', it['kind'], it['id'] + '.jpg'),
                os.path.join('_meta', it['kind'], it['id'] + '.json')):
                p = os.path.join(STORE, f)
                os.path.exists(p) and os.remove(p)
            print('taken out:', it['id'])
    return get([])


def credits(names):
    """Names of things, or .blend files that are searched for things of this library."""
    used, by = set(), {it['id']: it for it in index()['items']}
    for f in [n for n in names if n.lower().endswith('.blend')]:
        code = "import bpy; print('USED', *sorted({str(x.get('asset_model')) for k in ('objects', 'meshes', 'materials') for x in getattr(bpy.data, k) if x.get('asset_model')} | {i.filepath.replace(chr(92), '/').split('/')[-2] for i in bpy.data.images if i.filepath.count('/') + i.filepath.count(chr(92)) > 1}))"
        r = subprocess.run([moviekit.tool('blender'), '-b', '--disable-autoexec', f, '--python-expr', code],
            capture_output=True, text=True, encoding='utf-8', errors='replace', env=ENV).stdout
        used |= {w for l in r.splitlines() if l.startswith('USED') for w in l.split()[1:]}
    used |= {n for n in names if not n.lower().endswith('.blend')}
    K = [by[u] for u in sorted(used) if u in by]
    odd = [n for n in names if not n.lower().endswith('.blend') and n not in by]
    for u in odd:
        print('not in the library, so its licence is not known here:', u)
    for s in sorted({k['source'] for k in K}):
        mine = [k['id'] for k in K if k['source'] == s]
        print('%s (%s): %s' % (s, K[[k['source'] for k in K].index(s)]['licence'], ', '.join(mine)))
    must = [CREDIT[s] for s in sorted({k['source'] for k in K}) if s in CREDIT]
    print('\nInto the description of the film:\n' + '\n'.join(must) if must else '\nNobody has to be named (CC0).'
        if K and not odd else '' if odd else '\nNo thing of this library in it.')


if __name__ == '__main__':
    A = sys.argv[1:]
    what = A.pop(0) if A else ''
    opt = {}
    while any(a in ('--kind', '--from', '--n', '--out') for a in A):
        i = next(i for i, a in enumerate(A) if a in ('--kind', '--from', '--n', '--out'))
        opt[A[i][2:]] = A[i + 1]
        del A[i:i + 2]
    if what == 'find' and A:
        find(A, opt.get('kind'), opt.get('from', 'ph,acg,nv'), int(opt.get('n', 30)), opt.get('out'))
    elif what == 'get' and A:
        sys.exit(get(A))
    elif what == 'have':
        for it in index()['items']:
            if all(w.lower() in ' '.join([it['id'], it.get('group', ''), it.get('desc', ''),
                        *it.get('tags', [])]).lower() for w in A):
                print('%-6s %-44s %-26s %-10s %s' % (it['kind'], it['id'],
                        ' x '.join('%g' % x for x in it['size_m']) + ' m' if isinstance(it.get('size_m'),
                            list) else '%g m wide' % it['size_m'] if it.get('size_m') else '', it['licence'],
                        it.get('desc', '')[:80]))
    elif what == 'credits' and A:
        credits(A)
    elif what == 'drop' and A:
        drop(A)
    elif what == 'update':
        update()
    else:
        print(__doc__)
