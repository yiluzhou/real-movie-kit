"""Finds a recorded sound (a door, steps, rain) on your own shelf and gives the right piece of it ready for a film: cut, faded,
cleaned below, as loud as wanted, fit for a phone, with the moment that has to meet the picture.

The shelf is a folder with recordings and a table, sounds.json, one entry for each: what it is, where its parts begin,
end and hit, licence, source. It begins empty; `add` measures a file and writes the entry. LOOK HERE FIRST, then in
sonniss (7,500 by professionals) and find_sound (Freesound).

    python kit.py run my_sounds find door [creak ...]            name, what it is, its parts, what to look out for
    python kit.py run my_sounds list [house|kitchen|steps|animals|weather|street|people|toys|...]
    python kit.py run my_sounds take door_bedroom shut OUT.wav [--lufs -23] [--rate 1.1] [--seconds 60]
                                                                 one piece as a file, 48 kHz stereo
    python kit.py run my_sounds add FILE NAME --shelf house --what "bedroom door of wood: opens, falls shut"
           --parts open,shut             names for the sounds in it, in their order (sound_card finds them)
           --part shut=.70,1.66,1.00     or exactly: from, to, hardest moment, in seconds of the file; can be repeated
           --bed [.5,33]                 an even sound (rain, a street, a room) from .5 to 33 s: for a whole scene
           --licence own|cc0|cc-by|sonniss --source "who made it, page"     both are read by themselves when the file
                                         was fetched by sonniss or find_sound (FROM.md, CREDITS.md beside it)
           --note "..." --low 80         a remark for later; cut everything below 80 Hz
    python kit.py run my_sounds check                            is the shelf right? every file, part, hit and loudness
    python kit.py run my_sounds credits [NAME ...]               the lines that have to stand in the film's description
    python kit.py run my_sounds new [FOLDER]                     an empty shelf; --in FOLDER: another one for this call
    python kit.py run my_sounds test                             on a shelf of its own, 15 s

In the mix of a film (48 kHz stereo; mixlib has put and more):

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, my_sounds, mixlib
    x, hit = my_sounds.sound("door_bedroom", "shut", lufs=-26)   # and the second inside x at which it hits
    mixlib.put(bus, x, t_picture, hit=hit)                       # the hit meets the picture, never earlier
    x = my_sounds.bed("rain_window", 42.0, lufs=-40)             # longer than the recording without a seam

lufs of a single sound = its loudest 0.4 s, of a bed = the whole. Rough places: voice -16 to -20, a door in the room
-24, steps -32, rain outside -40, cloth -42, a quiet room -48. Always done: a slow cut below (low), one side only where
a phone would lose the sound, another speed where the table says so (rate; 1.2 turns a European hum of 50 Hz into 60).

LICENCES. own, cc0: free. cc-by: the maker's line goes into the description of the film (credits). sonniss: in any film,
nobody has to be named, but THE FILES THEMSELVES ARE NEVER HANDED ON, also not changed, and no AI is trained with them.
"""

# kit: runs=python card=no test=self:test

import sys, os, json, re
import numpy as np, soundfile as sf
from scipy import signal as S

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

SR = 48000
KINDS = ('.wav', '.flac', '.aif', '.aiff', '.ogg', '.mp3')
# licences under which nobody has to be named in the description of a film
FREE = ('own', 'cc0', 'sonniss')
_T = {}
_IN = []
SAME = [('door', 'gate'), ('step', 'steps', 'footsteps', 'walk'), ('kid', 'kids', 'child', 'children', 'boy', 'girl'),
    ('laugh', 'laughs', 'laughter', 'giggle'), ('fridge', 'refrigerator'), ('clock', 'tick'),
    ('bird', 'birds', 'blackbird'), ('stream', 'creek', 'brook'), ('sea', 'ocean', 'waves'),
    ('clap', 'claps', 'applause'), ('heart', 'heartbeat', 'pulse'), ('car', 'traffic', 'street'),
    ('lab', 'laboratory'), ('paper', 'page', 'pages', 'notepad'), ('cloth', 'shirt', 'clothes', 'fabric'),
    ('lamp', 'light'), ('storm', 'thunder'), ('drip', 'drop', 'drops'), ('write', 'pen', 'marker'),
    ('fire', 'campfire'), ('rooster', 'cock'), ('floor', 'floorboard'), ('bus', 'truck')]


def use(path):
    """another shelf from now on, in this program only"""
    _IN[:] = [os.path.abspath(path).replace('\\', '/')]


def folder():
    """where the shelf is: use(), --in, `python kit.py use sounds FOLDER`, or the folder sounds in the store"""
    return (_IN[0] if _IN else moviekit.store('sounds', must=False)).rstrip('/') + '/'


def table():
    """{name: entry}; empty as long as there is no shelf"""
    k = folder()
    if k not in _T:
        p = k + 'sounds.json'
        _T[k] = {r['name']: r for r in json.load(open(p, encoding='utf-8'))} if os.path.exists(p) else {}
    return _T[k]


def save():
    """one entry a line, so that a change can be seen at once"""
    k = folder()
    os.makedirs(k, exist_ok=True)
    with open(k + 'sounds.json.part', 'w', encoding='utf-8', newline='\n') as f:
        f.write('[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False) for r in table().values()) + '\n]\n')
    os.replace(k + 'sounds.json.part', k + 'sounds.json')


def words(s):
    return set(re.findall(r'[a-z0-9]+', s.lower()))


def find(q):
    out = []
    for r in table().values():
        a, b = words(r['name']), words(r['name'] + ' ' + r['what'] + ' ' + r['shelf'] + ' '
            + ' '.join(r.get('parts', {})))
        n = 0
        for w in q:
            w = w.lower()
            g = {w, w.rstrip('s'), w + 's'} | {v for G in SAME if w in G for v in G}
            f = 3 if g & a else 2 if g & b else 1 if len(w) > 3 and any(v.startswith(w) or w.startswith(v)
                and len(v) > 3 for v in b) else 0
            n += f
            if not f:
                break
        else:
            out.append((-n, r['name'], r))
    return [r for _, _, r in sorted(out, key=lambda v: v[:2])]


def line(r):
    t = '%-24s %5.1f s  %-8s %s' % (r['name'], r['seconds'], r['licence'], r['what'])
    if r.get('parts'):
        t += '\n%26sparts: %s' % ('', ', '.join('%s (hits at %.2f)' % (k, v[2]) for k, v in r['parts'].items()))
    if r.get('weak'):
        t += '\n%26sWEAK: better take another one' % ''
    if r.get('bed'):
        t += '\n%26sa bed: lay it under a whole scene' % ''
    if r.get('note'):
        t += '\n%26s%s' % ('', r['note'])
    return t


def _k(x):
    return S.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621],
        S.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x,
            axis=0), axis=0)


def loud(x, w=.4):
    """LUFS of the loudest 0.4 s (w=None: of everything)"""
    if w is None:
        return -.691 + 10 * np.log10((_k(x) ** 2).sum(1).mean() + 1e-12)
    n = int(w * SR)
    p = (_k(np.r_[np.zeros((n, 2)), x, np.zeros((n, 2))]) ** 2).sum(1)
    c = np.r_[0, np.cumsum(p)]
    return -.691 + 10 * np.log10((c[n:] - c[:-n]).max() / n + 1e-12)


def _read(r, a=0., b=None):
    p = folder() + r['file']
    i = sf.info(p)
    x, sr = sf.read(p, start=int(a * i.samplerate), stop=None if b is None else min(i.frames, int(b * i.samplerate)),
        always_2d=True, dtype='float64')
    x = x[:, :2] if x.shape[1] > 1 else np.repeat(x, 2, 1)
    side = r.get('side')
    if side:
        x = np.repeat(x[:, :1] if side == 'left' else x[:, 1:2], 2, 1)
    return x, sr


def _pace(x, sr, rate):
    from fractions import Fraction
    f = Fraction(SR, int(sr)) / Fraction(rate).limit_denominator(200)
    f = f.limit_denominator(2000)
    return x if f == 1 else S.resample_poly(x, f.numerator, f.denominator, axis=0)


def _level(x, lufs, w):
    if lufs is None:
        return x
    g = 10 ** ((lufs - loud(x, w)) / 20)
    top = np.abs(x).max() * g
    # one drop on the microphone, one hard hit: only this place is held down, softly, not the whole sound
    if top > .89:
        y = x * g
        a = np.abs(y).max(1)
        n = int(.004 * SR)
        h = S.windows.hann(2 * n + 1)
        from scipy.ndimage import maximum_filter1d as m
        need = np.minimum(1, .88 / np.maximum(m(a, 2 * n + 1), 1e-9))
        return y * np.convolve(np.pad(need, n, mode='edge'), h / h.sum(), 'valid')[:, None]
    return x * g


def entry(name):
    """the line of one sound; if there is none, it says what is like it"""
    r = table().get(name)
    if r is None:
        near = ', '.join(q['name'] for q in find(re.split('_', name)[:1])[:6])
        raise SystemExit('no sound called %s on the shelf %s (%d sounds)%s' % (name, folder(), len(table()),
                '. Like it: ' + near if near else ''))
    return r


def sound(name, part=None, lufs=-23., rate=1., fade=(.004, .06), span=None):
    """(samples x 2 at 48 kHz, second inside them at which it hits). span: (from, to) in seconds of the file instead of
    a part. lufs=None: as loud as it was recorded"""
    r = entry(name)
    P = r.get('parts') or {'all': [0, r['seconds'], r.get('hit', 0)]}
    if part and part not in P:
        raise SystemExit('%s has these parts: %s' % (name, ', '.join(P)))
    a, b, h = (*span, span[0]) if span else P[part] if part else next(iter(P.values()))
    x, sr = _read(r, a, b)
    v = rate * r.get('rate', 1)
    x = _pace(x, sr, v)
    x = S.sosfilt(S.butter(2, r.get('low', 40), 'high', fs=SR, output='sos'), np.r_[x, np.zeros((int(.02 * SR), 2))],
        axis=0)
    i, o = (max(2, min(int(f * SR), len(x) // 3)) for f in fade)
    x[:i] *= np.linspace(0, 1, i)[:, None]
    x[-o:] *= np.cos(np.linspace(0, np.pi / 2, o))[:, None] ** 2
    return _level(x, lufs, .4), (h - a) / v


def circle(x, fade=.6):
    """a sound that can go round for ever (gives one round). Looks for two places in the same mood (loudness and tones
    in seven octaves over 1.2 s, as steep up or down), far apart, and lets the later one flow into the earlier one:
    moved by at most .03 s to where the waves fit, joined so that the loudness stays. Measured on 21 recorded beds: in
    19 the join is no more abrupt than the recording itself is all the time; fitting only the waves: in 8"""
    f = min(int(fade * SR), len(x) // 6)
    m = x.mean(1)
    k = SR // 20
    E = np.array([[10 * np.log10((b[i:i + k] ** 2).mean() + 1e-13) for i in range(0, len(m) - k, k)]
            for b in (S.sosfilt(S.butter(2, [c / 1.4, c * 1.4], 'band', fs=SR, output='sos'), m) for c in (125, 250,
                    500, 1000, 2000, 4000, 8000))]).T
    from scipy.ndimage import uniform_filter1d as calm
    E = calm(E, 5, axis=0)
    E = np.maximum(E, E.max() - 45)
    n, w = len(E), max(4, 2 * f // k)
    q = (E ** 2).sum(1)
    P = q[:, None] + q[None] - 2 * E @ E.T
    best = (1e9, 0, 0)
    for d in range(int(n * .55), n - w):  # d: how long one round is; along it: where it begins
        c = np.r_[0, np.cumsum(P.diagonal(d))]
        v = np.sqrt(np.maximum(c[w:] - c[:-w], 0) / w / 7)
        a = int(np.argmin(v))
        best = min(best, (v[a] + 1.5 * (1 - d / n), a, d))
    s, i = best[1] * k, (best[1] + best[2]) * k
    c = m[s:s + f]
    j = range(max(s + f, i - int(.03 * SR)), min(len(m) - f - 1, i + int(.03 * SR)), 2)
    r = np.array([np.dot(c, m[p:p + f]) / np.sqrt(np.dot(c, c) * np.dot(m[p:p + f], m[p:p + f]) + 1e-20) for p in j])
    i, r = j[int(np.argmax(r))], float(np.clip(r.max(), 0, 1))
    u = np.linspace(0, 1, f)
    g = 1 / np.sqrt(u ** 2 + (1 - u) ** 2 + 2 * r * u * (1 - u))
    y = x[s:i].copy()
    y[:f] = (x[i:i + f] * (1 - u)[:, None] + x[s:s + f] * u[:, None]) * g[:, None]
    return y


def bed(name, seconds, lufs=-40., rate=1., fade=1.0, start=None):
    """an even sound of this length. Longer than the recording: it goes round, joined where it fits"""
    r = entry(name)
    a, b = r.get('bed') if isinstance(r.get('bed'), list) else (0, r['seconds'])
    x, sr = _read(r, a, b)
    x = _pace(x, sr, rate * r.get('rate', 1))
    x = S.sosfilt(S.butter(2, r.get('low', 40), 'high', fs=SR, output='sos'), x, axis=0)[int(.05 * SR):]
    n = int(round(seconds * SR))
    if start:
        x = np.roll(x, -int(start * SR), 0) if len(x) < n else x[int(start * SR):]
    if len(x) < n:
        y = circle(x)
        x = np.tile(y, (int(np.ceil(n / len(y))), 1))
    x = _level(x[:n].copy(), lufs, None)
    f = min(int(fade * SR), n // 2)
    if f > 1:
        w = np.sin(np.linspace(0, np.pi / 2, f))[:, None]
        x[:f] *= w
        x[-f:] *= w[::-1]
    return x


def origin(path):
    """(licence, source) of a fetched file, out of the list that sonniss or find_sound has written beside it"""
    d, n = os.path.split(os.path.abspath(path))
    for book in ('FROM.md', 'CREDITS.md'):
        q = os.path.join(d, book)
        text = open(q, encoding='utf-8').read() if os.path.exists(q) else ''
        m = re.search(r'(?m)^- `%s`: (.*)$' % re.escape(n), text)
        if not m:
            continue
        s = re.match(r'number (\d+), \S+, "(.*)", [\d.]+ MB', m[1])
        if s and 'gdc-bundle-license' in text:
            return 'sonniss', 'Sonniss %s: %s' % (s[1], s[2])
        if book == 'CREDITS.md':
            return 'cc0' if re.search(r'CC0|publicdomain/zero', m[1]) else 'cc-by', m[1].strip()
    return None, None


def add(path, name, shelf, what, parts=None, part=None, bed=None, licence=None, source=None, note=None, low=None):
    """measures a recording, copies it onto the shelf and writes its entry. parts: names in the order of the sounds in
    it; part: {name: (from, to, hardest moment)}; bed: True or (from, to)"""
    import shutil
    import sound_card
    if not re.fullmatch(r'[a-z0-9_]+', name) or name in table():
        raise SystemExit('a name of small letters, digits and _, that is not on the shelf yet; not: ' + name)
    m = sound_card.measure(path)[0]
    if 'peak' not in m:
        raise SystemExit('%s: %s. Not taken.' % (path, '; '.join(m['say'])))
    lic, src = origin(path)
    licence, source = licence or lic, source or src or ('recorded by us' if licence == 'own' else None)
    if not licence or not source:
        raise SystemExit('whose sound is it? --licence own, cc0, cc-by ... and --source "maker, page". A sound whose '
            'licence nobody knows does not go onto the shelf')
    r = dict(name=name, shelf=shelf, what=what, file='', seconds=m['seconds'], channels=m['channels'])
    E, T = m['events'], m['seconds']
    if bed or m['even'] and not parts and not part:
        r['bed'] = list(bed) if isinstance(bed, (list, tuple)) else [min(.1, T / 9), round(T - min(.1, T / 9), 2)]
    elif part:
        r['parts'] = {k: [float(q) for q in v] for k, v in part.items()}
    else:
        if parts and len(parts) != len(E):
            raise SystemExit('%d names, but %d sounds were found: %s. Give them exactly: --part NAME=FROM,TO,HIT' % (
                    len(parts), len(E), ', '.join('%.2f-%.2f (%.2f)' % tuple(v) for v in E)))
        # a little air before and behind, but nothing of the neighbour
        edge = [0.] + [q for v in E for q in v[:2]] + [T]
        air = [[round(max(v[0] - .03, edge[2 * i]), 2), round(min(v[1] + .15, edge[2 * i + 3]), 2),
                v[2]] for i, v in enumerate(E)]
        if len(E) == 1 and not parts:
            r['hit'] = E[0][2]
        elif E:
            r['parts'] = dict(zip(parts or [str(i) for i in range(1, len(E) + 1)], air))
    for k, v in (('beat', m['beat'] and round(m['beat'], 3)), ('low', low or (80 if 'rumble' in m['say'] else None)),
        ('side', ('right' if m['side'] > 0 else 'left') if m.get('phone', 0) < -4 else None), ('note', note)):
        if v:
            r[k] = v
    r.update(licence=licence, source=source)
    k = folder()
    old = os.path.abspath(path).replace('\\', '/')
    r['file'] = old[len(k):] if old.startswith(k) else '%s/%s%s' % (shelf, name, os.path.splitext(path)[1].lower())
    if not old.startswith(k):
        os.makedirs(os.path.dirname(k + r['file']), exist_ok=True)
        shutil.copyfile(path, k + r['file'])
    table()[name] = r
    save()
    print(line(r))
    other = [q for q in m['say'] if q != 'rumble' and not q.startswith('phone')]
    if other:
        print('%26slook at it: %s' % ('', '; '.join(other)))
    return r


def credits(names=()):
    """the makers who have to be named"""
    L = [entry(n) for n in names] or list(table().values())
    return ['%s: %s' % (r['name'], r['source']) for r in L if r['licence'] not in FREE]


def check():
    """[(what, right?, what is wrong)] for the whole shelf"""
    ok, T, k = [], table(), folder()
    miss = [r['name'] for r in T.values() if not os.path.exists(k + r['file'])]
    ok.append(('every file is there: %d sounds' % len(T), not miss, miss))
    bad = [(r['name'], n, v) for r in T.values() for n, v in r.get('parts',
            {}).items() if not (0 <= v[0] < v[1] <= r['seconds'] + .02 and v[0] <= v[2] <= v[1])]
    ok.append(('every part lies inside its file, every hit inside its part', not bad, bad))
    L = {r['name']: sf.info(k + r['file']) for r in T.values() if r['name'] not in miss}
    bad = [n for n, i in L.items() if abs(i.frames / i.samplerate - T[n]['seconds']) > .06]
    ok.append(('the lengths in the table are true', not bad, bad))
    lies = set(os.path.relpath(os.path.join(d, f), k).replace('\\',
            '/') for d, _, F in os.walk(k) for f in F if f.lower().endswith(KINDS))
    ok.append(('no file without an entry', lies == {r['file'] for r in T.values()},
            sorted(lies ^ {r['file'] for r in T.values()})[:5]))
    bad = [r['name'] for r in T.values() if not r.get('licence') or not r.get('source')]
    ok.append(('licence and source are known', not bad, bad))
    late, wrong, clip = [], [], []
    for r in T.values():
        if r.get('bed') or r['name'] in miss:
            continue
        for n in r.get('parts') or [None]:
            x, h = sound(r['name'], n, lufs=-26.)
            e = S.fftconvolve((x ** 2).sum(1), np.ones(480) / 480, 'same')
            g = e[max(0, int((h - .05) * SR)):int((h + .05) * SR)].max() / e.max()
            if (r.get('parts') or r.get('hit')) and n not in r.get('soft', []) and g < .25:
                late.append((r['name'], n, round(float(np.argmax(e) / SR), 2), round(h, 2)))
            if abs(loud(x) + 26) > 1.6:
                wrong.append((r['name'], n, round(float(loud(x)), 1)))
            if np.abs(x).max() > .9:
                clip.append((r['name'], n))
    ok += [('the hit is at (or beside) the strongest moment of its part', not late, late),
        ('single sounds have the loudness asked for', not wrong, wrong), ('none is flattened', not clip, clip)]
    B, bad = [r['name'] for r in T.values() if r.get('bed') and r['name'] not in miss], []
    for b in B:
        x = bed(b, 8.0, -40)
        q = loud(x, None)
        if len(x) != 8 * SR or abs(q + 40) > 1.5 or np.abs(x).max() > .9:
            bad.append((b, len(x) / SR, round(float(q), 1)))
    ok.append(('%d beds: length and loudness' % len(B), not bad, bad))
    return ok


def test():
    """a shelf of sounds that are made here, with known moments"""
    import tempfile
    import shutil
    import contextlib
    import io
    d = tempfile.mkdtemp(dir=moviekit.temp()).replace('\\', '/') + '/'
    use(d + 'shelf')
    g = np.random.default_rng(4)
    noise = lambda sec, k: g.normal(size=int(sec * SR)) * 10 ** (k / 20)

    def hits(sec, at, floor=-66, long=.05):
        x = noise(sec, floor)
        for t, k in at:
            n = int(.5 * SR)
            x[int(t * SR):int(t * SR) + n] += g.normal(size=n) * np.exp(-np.arange(n) / SR / long) * 10 ** (k / 20)
        return x

    quiet = io.StringIO()
    ok = [('an empty shelf finds nothing and does not fail', table() == {} and find(['door']) == [], '')]
    os.makedirs(d + 'got')
    sf.write(d + 'got/door.wav', hits(4, ((.8, -22), (2.5, -10))), SR, subtype='PCM_24')
    sf.write(d + 'got/Cup Down 01.wav', hits(1.5, ((.6, -12),)), SR, subtype='PCM_24')
    rain = noise(12, -30) * (1 + .15 * np.sin(np.arange(12 * SR) / SR * 2.1))
    sf.write(d + 'got/rain.wav', np.c_[rain, .5 * rain + noise(12, -33)], SR, subtype='PCM_24')
    s = hits(3, ((1.2, -14),))
    sf.write(d + 'got/against.wav', np.c_[s, -.9 * s], SR, subtype='PCM_24')
    sf.write(d + 'got/empty.wav', np.zeros(50), SR)
    with open(d + 'got/FROM.md', 'w', encoding='utf-8') as f:
        f.write('https://sonniss.com/gdc-bundle-license/\n- `Cup Down 01.wav`: number 12, https://x/y.zip, '
            '"Lib - Kitchen/Cup Down 01.wav", 0.2 MB, fetched 2027-01-01\n')
    with open(d + 'got/CREDITS.md', 'w', encoding='utf-8') as f:
        f.write('- `rain.wav`: "Rain" by Somebody is licensed under CC BY 4.0. (https://example.org/1)\n')
    with contextlib.redirect_stdout(quiet):
        a = add(d + 'got/door.wav', 'door_test', 'house', 'a door that was made up: opens, falls shut',
            parts=['open', 'shut'], licence='own')
        b = add(d + 'got/Cup Down 01.wav', 'cup_down', 'kitchen', 'a cup is put down')
        c = add(d + 'got/rain.wav', 'rain_test', 'weather', 'steady rain')
        e = add(d + 'got/against.wav', 'against', 'toys', 'left against right', licence='cc0', source='test')
    ok += [('the sounds in a file are found and named',
            list(a['parts']) == ['open', 'shut'] and abs(a['parts']['shut'][2] - 2.5) < .03, a),
        ('a single sound gets its hit', abs(b['hit'] - .6) < .03, b),
        ('an even sound becomes a bed', 'bed' in c and c['bed'][1] > 11, c),
        ('licence and source are read from FROM.md and CREDITS.md',
            (b['licence'], b['source']) == ('sonniss', 'Sonniss 12: Lib - Kitchen/Cup Down 01.wav')
            and c['licence'] == 'cc-by' and 'Somebody' in c['source'], (b, c)),
        ('only the CC BY maker has to be named', len(credits()) == 1 and 'Somebody' in credits()[0], credits()),
        ('a sound that a phone would lose comes from one side', e.get('side') == 'left', e)]
    for q, k in ((dict(path=d + 'got/empty.wav', name='nothing', licence='own'), 'an empty file is refused'),
        (dict(path=d + 'got/door.wav', name='door_two'), 'a sound without a licence is refused'),
        (dict(path=d + 'got/door.wav', name='cup_down', licence='own'), 'a name that is taken is refused')):
        try:
            with contextlib.redirect_stdout(quiet):
                add(shelf='house', what='x', **q)
            ok.append((k, False, ''))
        except SystemExit:
            ok.append((k, True, ''))
    _T.clear()
    ok += [('the table can be read again', len(table()) == 4, list(table()))] + check()
    x, h = sound('door_test', 'shut', lufs=-20, rate=1.25)
    v = S.fftconvolve((x ** 2).sum(1), np.ones(240) / 240, 'same')
    ok.append(('faster: the hit is where sound() says', abs(np.argmax(v) / SR - h) < .01, (np.argmax(v) / SR, h)))
    x = bed('rain_test', 30., -40)
    q = np.abs(np.diff(x, 2, axis=0)).max(1)
    m = q[:len(q) // 4800 * 4800].reshape(-1, 4800).max(1)
    ok += [('12 s of rain made 30 s long: no click', m.max() < 3 * np.median(m), float(m.max() / np.median(m))),
        ('find: other words for the same thing', [r['name'] for r in find(['gate'])] == ['door_test'], find(['gate'])),
        ('find: nothing for a dragon', not find(['dragon']), '')]
    sf.write(d + 'shelf/house/stranger.wav', hits(1, ((.5, -12),)), SR)
    now = {w: q for w, q, _ in check()}
    ok.append(('a file without an entry is noticed', not now['no file without an entry'], ''))
    shutil.rmtree(d)
    return ok


def say(ok):
    for w, q, e in ok:
        print('TEST', 'ok ' if q else 'BAD', w, '' if q else e)
    bad = [w for w, q, _ in ok if not q]
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    sys.exit(bool(bad))


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda n, d=None: A[A.index(n) + 1] if n in A and A.index(n) + 1 < len(A) else d
    if not A or A[0] not in ('find', 'list', 'take', 'add', 'check', 'credits', 'new', 'test'):
        sys.exit(__doc__)
    WITH = ('--lufs', '--rate', '--seconds', '--in', '--shelf', '--what', '--parts', '--part', '--licence', '--source',
        '--note', '--low')
    skip = {i + 1 for i, a in enumerate(A) if a in WITH}
    number = lambda s: re.fullmatch(r'[\d.]+,[\d.]+', s or '')
    if number(opt('--bed')):
        skip.add(A.index('--bed') + 1)
    free = [a for i, a in enumerate(A) if i and not a.startswith('--') and i not in skip]
    if opt('--in'):
        use(opt('--in'))
    if A[0] == 'test':
        say(test())
    elif A[0] == 'check':
        say(check())
    elif A[0] == 'new':
        if free:
            use(free[0])
        if not os.path.exists(folder() + 'sounds.json'):
            save()
        print('%s: %d sounds%s' % (folder(), len(table()), '' if not free else '\nso that the kit takes this one '
                'from now on:  python kit.py use sounds "%s"' % folder().rstrip('/')))
    elif A[0] == 'credits':
        print('\n'.join(credits(free)) or 'nobody has to be named')
    elif A[0] == 'add':
        if len(free) != 2 or not opt('--shelf') or not opt('--what'):
            sys.exit('add FILE NAME --shelf house --what "what one hears"')
        P = [A[i + 1].partition('=') for i, a in enumerate(A) if a == '--part']
        add(free[0], free[1], opt('--shelf'), opt('--what'), opt('--parts') and opt('--parts').split(','),
            {k: v.split(',') for k, _, v in P}, number(opt('--bed')) and [float(q) for q in opt('--bed').split(',')]
            or '--bed' in A, opt('--licence'), opt('--source'), opt('--note'), float(opt('--low', 0)) or None)
    elif not table():
        print('the shelf %s is empty. Put a first recording on it with  add  (a phone is a good microphone), or look '
            'for one:\n  python kit.py run sonniss find %s\n  python kit.py run find_sound find %s' % (folder(),
                ' '.join(free[:3]) or 'door wood', ' '.join(free[:3]) or 'wooden door closing'))
    elif A[0] == 'find':
        R = find(free)
        [print(line(r)) for r in R]
        w = ' '.join(free)
        print('%d of your %d sounds fit%s' % (len(R), len(table()), '' if R
                else '. More: python kit.py run sonniss find %s; python kit.py run find_sound find %s' % (w, w)))
    elif A[0] == 'list':
        [print(line(r)) for r in table().values() if not free or r['shelf'] in free]
    else:
        if len(free) < 2:
            sys.exit('take NAME [PART] OUT.wav')
        r = entry(free[0])
        out = free[-1]
        if r.get('bed') and len(free) == 2:
            x, h = bed(free[0], float(opt('--seconds', 30)), float(opt('--lufs', -40)), float(opt('--rate', 1))), None
        else:
            x, h = sound(free[0], free[1] if len(free) > 2 else None, float(opt('--lufs', -23)),
                float(opt('--rate', 1)))
        sf.write(out, x, SR, subtype='PCM_24')
        print('%s  %.2f s%s, peak %.1f dB' % (out, len(x) / SR, '' if h is None else ', hits at %.2f s' % h,
                20 * np.log10(np.abs(x).max())))
