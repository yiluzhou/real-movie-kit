"""Finds real recordings that may be used (CC0 and CC BY, mostly from freesound.org) through the open search of
Openverse. No account, no key.

    python kit.py run find_sound find old wooden door closing [--long 15] [--cc0]
        prints number, seconds, licence, name, maker, page. Let the user listen on the page first
    python kit.py run find_sound get NUMBER [NUMBER ...] --to FOLDER
        downloads them and writes who made them into FOLDER/CREDITS.md. ONLY after the user has said yes to these files

Say what one would hear ("glass shatter on stone"), not a mood ("dramatic hit"). 20 searches a minute, 200 a day.
Searching sends only these words.

CC BY: the line in CREDITS.md has to stand in the description of the film; my_sounds add takes it over, my_sounds
credits prints it. In a mix a sound begins one picture after what causes it, never before (light is faster); measure
with sync.

Openverse gives the listening copy (mp3, good enough under a film); the original (wav) needs a free account at
freesound.org. Uses curl, which Windows, macOS and most Linux systems have. The way was found in HyperFrames by HeyGen
(Apache 2.0); the code is our own.
"""

# kit: runs=python card=no test=test_find_sound from=openverse,hyperframes

import sys, os, json, re, subprocess, urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

API = 'https://api.openverse.org/v1/audio/'


def ask(url):
    r = subprocess.run(['curl', '-s', '-S', '-L', '-f', '-m', '40', '-A', 'sound-finder/1.0', url],
        capture_output=True)
    if r.returncode:
        sys.exit('no answer: ' + r.stderr.decode(errors='replace').strip()[-200:])
    return json.loads(r.stdout.decode('utf-8'))


def find(words, long=20., cc0=False):
    J = ask(API + '?'
        + urllib.parse.urlencode(dict(q=' '.join(words), license='cc0' if cc0 else 'cc0,by', page_size=20)))
    L = [q for q in J.get('results', []) if q.get('license') in ('cc0',
            'by') and (q.get('duration') or 0) / 1000 <= long]
    print('%d found, %d fit (at most %g s):' % (J.get('result_count', 0), len(L), long))
    for q in L:
        print('  %s  %5.1f s  %-5s  %s  | %s | %s' % (q['id'], (q.get('duration') or 0) / 1000,
                'CC0' if q['license'] == 'cc0' else 'CC BY', (q.get('title') or '?')[:60],
                (q.get('creator') or '?')[:24], q.get('foreign_landing_url')))
    return L


def get(ids, to):
    os.makedirs(to, exist_ok=True)
    for i in ids:
        q = ask(API + urllib.parse.quote(i) + '/')
        if q.get('license') not in ('cc0', 'by'):
            print('left out, licence', q.get('license'), q.get('title'))
            continue
        n = re.sub(r'[^A-Za-z0-9]+', '_', q.get('title') or 'sound').strip('_')[:50]
        f = os.path.join(to, '%s_%s.%s' % (n, i[:6], q.get('filetype') or 'mp3'))
        r = subprocess.run(['curl', '-s', '-L', '-f', '-m', '120', '-A', 'sound-finder/1.0', '-o', f, q['url']])
        if r.returncode or os.path.getsize(f) < 1000:
            print('did not come:', q.get('title'))
            continue
        with open(os.path.join(to, 'CREDITS.md'), 'a', encoding='utf-8') as h:
            h.write('- `%s`: %s (%s)\n' % (os.path.basename(f),
                    (q.get('attribution') or '"%s" by %s' % (q.get('title'), q.get('creator'))).strip(),
                    q.get('foreign_landing_url')))
        print(f, '%.0f KB' % (os.path.getsize(f) / 1e3), 'CC0' if q['license'] == 'cc0' else 'CC BY: name the maker')


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ('find', 'get'):
        sys.exit(__doc__)
    if a[0] == 'find':
        long = float(a[a.index('--long') + 1]) if '--long' in a else 20.
        w = [q for i, q in enumerate(a[1:], 1) if not q.startswith('--') and a[i - 1] != '--long']
        find(w, long, '--cc0' in a)
    else:
        if '--to' not in a:
            sys.exit('--to FOLDER is missing')
        k = a.index('--to')
        get([q for i, q in enumerate(a) if i not in (0, k, k + 1)], a[k + 1])
