"""Looks for real film and photos that may be used in a film, with licence, maker and page. Downloads nothing.

    python kit.py run find_footage steam rising from a kettle [--film | --photo] [--n 8] [--all] [--html OUT.html]
    python kit.py run find_footage old harbour --from commons,archive,nasa,openverse
    python kit.py run find_footage --test                                     without the net, ends with ALL RIGHT

    --film, --photo   only moving pictures, only photos
    --all             also shows what must NOT be used, and why
    --html FILE       a page with links to open and look at (its small pictures come from the sites when it is opened)

Where: Wikimedia Commons (photos and film), Internet Archive (old films: Prelinger, newsreels, US government), NASA
(photos and film), Openverse (photos of Flickr, museums and others). No account, no key; only the search words are sent.
A source that does not answer is named and left out.

    YES            nobody has to be named (CC0, public domain); naming is good manners
    YES, NAME IT   CC BY: the line has to stand in the description of the film. CC BY-NC too, but only while the film
                   earns nothing (it says so)
    ASK            share-alike (CC BY-SA, GFDL): the finished film might have to carry the same licence; NASA with
                   somebody else's name on it; anything unclear
    NO             no derivatives (ND), research or personal use only, all rights reserved, no licence at all

Before a file is really fetched: ask your user (name, size, licence), open its page once and see whether the uploader is
the MAKER (on the Internet Archive the licence is only what the uploader says), no brand, no recognisable person close
up (the licence is about the picture, not about the person), and never show it as something it is not. After fetching:
one line in the film's list of credits.
Idea and list of sources: asset_search.py of cinecode (MIT); written anew, the licences judged by our own rules.
"""

# kit: runs=python card=no test=self:--test from=cinecode

import sys, re, json, html, subprocess, urllib.parse, concurrent.futures as cf
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

AGENT = 'open-footage-finder/1.0'
q_ = urllib.parse.quote


def ask(url, wait=30):
    r = subprocess.run(['curl', '-s', '-S', '-L', '-f', '-m', str(wait), '-A', AGENT, url], capture_output=True)
    if r.returncode:
        raise OSError(r.stderr.decode(errors='replace').strip()[-120:] or 'no answer')
    return json.loads(r.stdout.decode('utf-8'))


def judge(licence, url='', extra=''):
    """what a licence means for a non-commercial film that is put on YouTube: (mark, short name, why)"""
    s = re.sub(r'[\s_]+', ' ', ('%s %s' % (licence or '', url or '')).lower())
    m = re.search(r'(?:licenses/|cc[ -]?)(by(?:-nc)?(?:-(?:sa|nd))?)\b[/ -]*([\d.]*)',
        s.replace('by nc', 'by-nc').replace('nc sa', 'nc-sa').replace('nc nd', 'nc-nd').replace('by sa',
            'by-sa').replace('by nd', 'by-nd'))
    if re.search(r'all rights reserved|personal use|research (?:use )?only|study only|fair use|non-free|editorial',
        s):
        return 'NO', (licence or '?')[:28], 'not open'
    if re.search(r'publicdomain/zero|\bcc0\b|cc-zero', s):
        return 'YES', 'CC0', ''
    if m:
        k = m[1].upper()
        n = ('CC ' + k + ' ' + m[2]).strip()
        if 'ND' in k:
            return 'NO', n, 'no changes allowed: cutting it into a film is a change'
        if 'SA' in k:
            return 'ASK', n, 'share-alike: the film might have to carry the same licence'
        return 'YES, NAME IT', n, 'only while the film is non-commercial' if 'NC' in k else ''
    if re.search(r'gfdl|free art|copyleft|odbl', s):
        return 'ASK', (licence or '?')[:28], 'share-alike of another kind'
    if re.search(
        r'publicdomain|public domain|\bpdm?\b|pd[- ](?:us|old|art|self|usgov|nasa)|no known copyright|no restrictions',
        s):
        return ('ASK', 'public domain?',
            'says "no known restrictions", nobody promises it') if 'no known' in s else ('YES', 'public domain', '')
    if 'attribution' in s and not re.search(r'share|deriv', s):
        return 'YES, NAME IT', (licence or '?')[:28], ''
    if s.strip() in ('', 'none', 'unknown'):
        return 'NO', 'none given', 'no licence at all'
    return 'ASK', (licence or url)[:28], 'read the page'


plain = lambda t, n=70: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', str(t or '')))).strip()[:n]


def item(src, kind, title, maker, lic, page, size='', thumb=''):
    return dict(src=src, kind=kind, title=plain(title), maker=plain(maker, 40) or '?', mark=lic[0], licence=lic[1],
        why=lic[2], page=page, size=size, thumb=thumb)


# ---- reading the answers (kept apart from asking, so that they can be tested without the net)
def read_commons(J, kind):
    out = []
    for p in sorted((J.get('query') or {}).get('pages', {}).values(), key=lambda p: p.get('index', 0)):
        i = (p.get('imageinfo') or [{}])[0]
        m = i.get('extmetadata') or {}
        g = lambda k: (m.get(k) or {}).get('value', '')
        film = str(i.get('mime', '')).startswith('video') or p.get('title', '').lower().endswith(('.webm', '.ogv'))
        if i.get('mime', '').startswith(('audio', 'application/pdf')) or film != (kind == 'film'):
            continue
        out.append(item('commons', kind, p.get('title', '')[5:], g('Artist'),
                judge(g('LicenseShortName') or g('License'), g('LicenseUrl'), g('UsageTerms')),
                i.get('descriptionurl', ''),
                '%sx%s%s' % (i.get('width', '?'), i.get('height', '?'),
                    ', %.0f s' % i['duration'] if i.get('duration') else ''), i.get('thumburl', '')))
    return out


def read_archive(J, kind):
    first = lambda v: v[0] if isinstance(v, list) and v else v or ''
    return [item('archive', kind, first(d.get('title')), first(d.get('creator')),
            judge('',
                first(d.get('licenseurl'))) if d.get('licenseurl')
            else (('ASK', 'Prelinger',
                    'usually public domain, the page says it') if 'prelinger' in str(d.get('collection')) else ('NO',
                    'none given', 'no licence at all')), 'https://archive.org/details/' + d['identifier'],
            '%s, %s' % (str(first(d.get('date')))[:4] or '?', first(d.get('runtime')) or 'length ?'),
            'https://archive.org/services/img/' + d['identifier']) for d in (J.get('response') or {}).get('docs', [])]


def read_nasa(J, kind):
    out = []
    for d in (J.get('collection') or {}).get('items', []):
        m = (d.get('data') or [{}])[0]
        who = m.get('photographer') or m.get('secondary_creator') or ''
        foreign = re.search(r'copyright|©|courtesy of(?! nasa)|getty|spacex|esa/',
            ' '.join(str(m.get(k, '')) for k in ('description', 'photographer', 'secondary_creator')).lower())
        out.append(item('nasa', kind, m.get('title'), who or 'NASA ' + str(m.get('center', '')),
                ('ASK', 'NASA', 'somebody else is named on it') if foreign else ('YES, NAME IT', 'NASA',
                    'write "NASA"; not as if NASA recommended the film'),
                'https://images.nasa.gov/details/' + q_(str(m.get('nasa_id', ''))),
                str(m.get('date_created', ''))[:10],
                next((l.get('href', '') for l in d.get('links') or [] if l.get('render') == 'image'), '')))
    return out


def read_openverse(J, kind):
    return [item('openverse', kind, d.get('title'), d.get('creator'),
            judge('CC0' if d.get('license') == 'cc0' else 'public domain' if d.get('license') == 'pdm' else 'cc '
                + str(d.get('license')) + ' ' + str(d.get('license_version') or ''), d.get('license_url') or ''),
            d.get('foreign_landing_url') or '',
            '%sx%s, %s' % (d.get('width') or '?', d.get('height') or '?', d.get('source')),
            d.get('thumbnail') or '') for d in J.get('results', [])]


def search(src, words, kind, n):
    w = ' '.join(words)
    e = urllib.parse.urlencode
    if src == 'commons':
        return read_commons(ask('https://commons.wikimedia.org/w/api.php?'
                + e(dict(action='query', format='json', generator='search', gsrnamespace=6,
                        gsrsearch=w + (' filetype:video' if kind == 'film' else ' filetype:bitmap'), gsrlimit=n,
                        prop='imageinfo', iiprop='url|size|mime|extmetadata', iiurlwidth=320))), kind)
    if src == 'archive':
        return read_archive(ask('https://archive.org/advancedsearch.php?'
                + e([('q',
                        '(%s) AND mediatype:movies AND (licenseurl:* OR collection:prelinger)' % ' AND '.join(words)),
                        *[('fl[]', f) for f in ('identifier', 'title', 'creator', 'date', 'licenseurl', 'collection',
                        'runtime')], ('rows', n), ('output', 'json')])), kind) if kind == 'film' else []
    if src == 'nasa':
        return read_nasa(ask('https://images-api.nasa.gov/search?'
                + e(dict(q=w, media_type='video' if kind == 'film' else 'image', page_size=n))), kind)
    if src == 'openverse':
        return read_openverse(ask('https://api.openverse.org/v1/images/?'
                + e(dict(q=w, category='photograph', page_size=n))), kind) if kind == 'photo' else []


def test():
    bad = []
    ok = lambda n, a, b: (print('  %-74s %-14s wanted %s' % (n, a, b)), bad.append(n) if a != b else 0)
    for s, want in (('CC0', 'YES'), ('Public domain', 'YES'), ('PD-USGov', 'YES'), ('CC BY 4.0', 'YES, NAME IT'),
        ('CC BY-NC 2.0', 'YES, NAME IT'), ('cc by-nc 4.0', 'YES, NAME IT'), ('CC BY-SA 3.0', 'ASK'),
        ('CC BY-NC-SA 4.0', 'ASK'), ('GFDL', 'ASK'), ('CC BY-ND 2.0', 'NO'), ('CC BY-NC-ND 4.0', 'NO'),
        ('All rights reserved', 'NO'), ('Personal use only', 'NO'), ('', 'NO'),
        ('No known copyright restrictions', 'ASK'), ('Attribution', 'YES, NAME IT'), ('Some museum licence', 'ASK')):
        ok('licence "%s"' % s, judge(s)[0], want)
    for u, want in (('http://creativecommons.org/licenses/by-nc-nd/3.0/', 'NO'),
        ('https://creativecommons.org/licenses/by/4.0/', 'YES, NAME IT'),
        ('http://creativecommons.org/publicdomain/mark/1.0/', 'YES'),
        ('https://creativecommons.org/publicdomain/zero/1.0/', 'YES'),
        ('https://creativecommons.org/licenses/by-sa/4.0', 'ASK')):
        ok('address ' + u, judge('', u)[0], want)
    C = {
        'query': {'pages': {'1': {'index': 2, 'title': 'File:Kettle.webm',
                    'imageinfo': [{'mime': 'video/webm', 'width': 1920, 'height': 1080, 'duration': 14.2,
                    'descriptionurl': 'https://c/K',
                    'extmetadata': {'Artist': {'value': '<a href="x">Ann &amp; Bo</a>'},
                    'LicenseShortName': {'value': 'CC BY 4.0'}}}]},
                '2': {'index': 1, 'title': 'File:Pot.jpg',
                    'imageinfo': [{'mime': 'image/jpeg', 'width': 9, 'height': 9, 'extmetadata': {}}]}}}}
    r = read_commons(C, 'film')
    ok('Commons: only the film is kept', len(r), 1)
    ok('Commons: maker without web code', r[0]['maker'], 'Ann & Bo')
    ok('Commons: size and length', r[0]['size'], '1920x1080, 14 s')
    ok('Commons: photo without licence', read_commons(C, 'photo')[0]['mark'], 'NO')
    A = {
        'response': {'docs': [{'identifier': 'a1', 'title': 'Kitchen', 'collection': ['prelinger'],
                    'date': '1949-01-01'},
                {'identifier': 'a2', 'title': ['X'],
                    'licenseurl': 'http://creativecommons.org/licenses/by-nc-nd/3.0/'}]}}
    r = read_archive(A, 'film')
    ok('Archive: Prelinger film without licence line', r[0]['mark'], 'ASK')
    ok('Archive: no derivatives', r[1]['mark'], 'NO')
    N = {
        'collection': {
            'items': [{'data': [{'title': 'Launch', 'nasa_id': 'k 1', 'center': 'KSC', 'description': 'A launch'}]},
                {'data': [{'title': 'Ship', 'nasa_id': '2', 'photographer': 'SpaceX'}]}]}}
    r = read_nasa(N, 'photo')
    ok('NASA: own picture', r[0]['mark'], 'YES, NAME IT')
    ok('NASA: page address', r[0]['page'], 'https://images.nasa.gov/details/k%201')
    ok('NASA: somebody else is named', r[1]['mark'], 'ASK')
    ok('Openverse: BY-NC with number',
        read_openverse({'results': [{'license': 'by-nc', 'license_version': '2.0', 'title': 't'}]},
            'photo')[0]['licence'], 'CC BY-NC 2.0')
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    return bool(bad)


def main(a):
    val = {k: a[a.index(k) + 1] for k in ('--from', '--n', '--html') if k in a}
    skip = {i + 1 for i, q in enumerate(a) if q in val}
    words = [q for i, q in enumerate(a) if not q.startswith('--') and i not in skip]
    kinds = ['film'] if '--film' in a else ['photo'] if '--photo' in a else ['film', 'photo']
    n = int(val.get('--n', 8))
    srcs = val.get('--from', 'commons,archive,nasa,openverse').split(',')
    jobs = [(s,
            k) for k in kinds for s in srcs if not (s == 'archive' and k == 'photo')
        and not (s == 'openverse' and k == 'film')]
    got = []
    with cf.ThreadPoolExecutor(4) as pool:
        F = {pool.submit(search, s, words, k, n): (s, k) for s, k in jobs}
        for f, (s, k) in F.items():
            try:
                got += f.result() or []
            except Exception as e:
                print('  %s (%s) did not answer: %s' % (s, k, e))
    rank = {'YES': 0, 'YES, NAME IT': 1, 'ASK': 2, 'NO': 3}
    got.sort(key=lambda r: (r['kind'] != 'film', rank[r['mark']]))
    hidden = sum(r['mark'] == 'NO' for r in got)
    for r in got:
        if r['mark'] != 'NO' or '--all' in a:
            print('  %-5s %-12s %-15s %-52s | %s | %s | %s%s' % (r['kind'], r['mark'], r['licence'], r['title'][:52],
                    r['maker'], r['size'], r['page'], '  (' + r['why'] + ')' if r['why'] else ''))
    print('%d found, %d of them not allowed%s. Nothing was downloaded.' % (len(got), hidden,
            '' if '--all' in a or not hidden else ' (--all shows them)'))
    if '--html' in val:
        e = lambda q: html.escape(str(q), True)
        box = ('<div><a href="%s" target=_blank><img src="%s" loading=lazy alt=""></a><br>'
            '<b>%s</b> %s<br>%s<br>%s, %s, %s</div>')
        cell = lambda r: box % tuple(map(e, (r['page'], r['thumb'], r['mark'], r['licence'], r['title'], r['maker'],
                    r['kind'], r['size'])))
        open(val['--html'], 'w',
            encoding='utf-8').write(
            '<!doctype html><meta charset=utf-8><title>footage</title><style>body{font:15px sans-serif;margin:20px}'
            'div{display:inline-block;width:320px;margin:8px;vertical-align:top}'
            'img{width:320px;height:200px;object-fit:cover;background:#ddd}</style><h2>'
            + e(' '.join(words)) + '</h2>' + ''.join(cell(r) for r in got if r['mark'] != 'NO'))
        print('page:', val['--html'])


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    sys.exit(test()) if a[0] == '--test' else main(a)
