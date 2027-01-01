"""Finds one of 320 short free sounds (SFX Kit by Wyzowl, CC0) for titles, labels, numbers and drawings, and lays a
whole list of them exactly in time and in level, quieter while somebody speaks.

    python kit.py run sfxkit find page turns [--n 12] [--all]
        the best ones: name, length, what it sounds like, when not to use it. --all: also the swelling kinds
    python kit.py run sfxkit show pop-small-in
        everything the makers say about one sound
    python kit.py run sfxkit lay CUES.txt OUT.wav --length 45 [--voice VOICE.wav] [--below 20] [--fps 24]
        OUT.wav: only the effects, 48 kHz stereo, to be added to voice and music. One line of CUES.txt for each sound:
           12.40  props-page-turn                 second at which it HAPPENS in the picture, not the start of a file
           #298   pop-small-in      -3  pan=-.4   picture 298 (with --fps); 3 dB softer; a little to the left
           20.1   data-countup-medium  long=1.3   runs with something that takes 1.3 s: the speed is fitted

In a mix: import sfxkit; x, t0 = sfxkit.sound("pop-small-in", 12.40)     x = samples x 2 at 48 kHz, t0 = where it has to
begin; then mixlib.put(bus, x, t0, -6)

ALL OF THEM ARE CALCULATED, none is recorded. Good for pops, ticks, chimes, writing, buttons, numbers. NOT for films
that shall look filmed: there take recordings (my_sounds, sonniss, find_sound). Whooshes, risers, booms and stings are
hidden in find, and lay warns about them: in our films such swelling noise was heard as "strong wind". Effects stay
about 20 dB below the voice. Let the user hear a dozen of them (sfx_listen) before a whole film is built on them.

Checked: 320 sounds meet their moment to .1 ms, the makers' table of loudness is right (middle .01 dB off, worst .4).
"""

# kit: runs=python needs=sfx-kit card=no test=test_sfxkit from=sfx-kit

import sys, os, json, re
import numpy as np, soundfile as sf
from scipy.signal import resample_poly, sosfilt, butter, bilinear_zpk, lfilter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

SR = 48000
# what is heard as "strong wind", and its loud relatives
SWELL = {'whooshes', 'swishes-and-zips', 'swipes', 'reverse-whooshes', 'risers-and-fallers', 'cinematic-hits',
    'booms-and-bass', 'logo-stings'}
db = lambda x: 10 ** (x / 20)
_T = {}


def where(*inside):
    """the folder of the fetched sounds"""
    return moviekit.store('sfx-kit', *inside)


def table():
    if not _T:
        with open(where('sounds.json'), encoding='utf-8') as f:
            _T.update({s['id']: s for s in json.load(f)['sounds']})
    return _T


def one(name):
    T = table()
    if name in T:
        return T[name]
    near = [k for k in T if all(p in k for p in re.split(r'[-_ ]', name))] or [q['id']
        for _, q in find(re.split(r'[-_ ]', name), 5, True)]
    raise SystemExit('no sound "%s". Near it: %s' % (name, ', '.join(near[:8]) or '-'))


def _stem(w):
    w = w.lower()
    return re.sub(r'e$', '', re.sub(r'(ing|ies|es|s|ed)$', '', w)) if len(w) > 4 else w


def find(words, n=12, everything=False):
    """[(points, sound)]: a word counts 5 in the name, 4 in the tags, 3 in "use it for", 2 in the description; one that
    stands in "do not use it for" counts against it"""
    W = [_stem(w) for w in words if w not in ('a', 'the', 'of', 'on', 'in', 'to', 'and')]
    R = []
    for s in table().values():
        if not everything and s['category'] in SWELL:
            continue
        S = {k: [_stem(x) for x in re.findall(r'[a-z0-9]+', v.lower())]
            for k, v in dict(name=s['id'].replace('-', ' ') + ' ' + s['name'], tags=' '.join(s['tags']),
                use=' '.join(s['use_for']), says=s['description'], no=' '.join(s['avoid_for'])).items()}
        p = [max([g for k, g in (('name', 5), ('tags', 4), ('use', 3), ('says', 2)) if w in S[k]] or [0]) - (1.5
                if w in S['no'] else 0) for w in W]
        got = sum(q > 0 for q in p)
        if got:
            R.append((sum(p) + 4 * (got == len(W))
                    + .5 * sum(max(S['name'].count(w) - 1,
                            0) for w in W) - .02 * len(S['says']) - .2 * s['id'].count('-'), s))
    return sorted(R, key=lambda r: (-r[0], r[1]['id']))[:n]


def _read(s):
    x, r = sf.read(where(s['file']), always_2d=True)
    x = np.repeat(x, 2, 1) if x.shape[1] == 1 else x
    return x if r == SR else resample_poly(x, SR, r, axis=0)


def _faster(x, rate):
    """like a tape: shorter and higher"""
    if abs(rate - 1) < 1e-4:
        return x
    n = int(round(len(x) / rate))
    i = np.arange(n) * rate
    k = np.arange(len(x))
    return np.stack([np.interp(i, k, c) for c in x.T], 1)


def sound(name, meet, long=None, rate=1.0, end=None):
    """(samples, second at which they have to begin) so that the right part of the sound meets the moment `meet`.
    long: the thing takes so many seconds; end: cut off softly so many seconds after `meet`"""
    s = one(name)
    lo, hi = s['adapt']['rate']
    span = s.get('span_seconds')
    if long and span:
        rate = span / long
        rate = min(max(rate, lo), hi)
    elif rate != 1:
        rate = min(max(rate, lo), hi)
    x = _faster(_read(s), rate)
    at = s['sync']['at'] / rate
    t0 = meet - at
    if t0 < 0:
        k = int(round(-t0 * SR))
        x = x[k:].copy()
        f = min(int(.015 * SR), len(x))
        x[:f] *= np.linspace(0, 1, f)[:, None]
        t0 = 0.0
    if end is not None:
        k = int(round((meet + end - t0) * SR))
        if 0 < k < len(x):
            x = x[:k].copy()
            f = min(int(.04 * SR), k)
            x[-f:] *= np.cos(np.linspace(0, np.pi / 2, f))[:, None] ** 2
    return x, t0


def _k(x):
    """the ear's weighting of ITU-R BS.1770 at 48 kHz"""
    y = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x,
        axis=0)
    return lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], y, axis=0)


def loudest(x, w=.150):
    """the loudest 150 thousandths of a second, LUFS: the measure of the kit"""
    p = (_k(np.r_[x, np.zeros((int(w * SR), 2))]) ** 2).sum(1)
    c = np.r_[0, np.cumsum(p)]
    n = int(w * SR)
    return -.691 + 10 * np.log10((c[n:] - c[:-n]).max() / n + 1e-12)


def speech(v, hold=.25):
    """(yes/no every 10 ms: does somebody speak; how loud the speaking parts are, LUFS)"""
    h = SR // 100
    p = (_k(v) ** 2).sum(1)
    p = p[:len(p) // h * h].reshape(-1, h).mean(1)
    q = np.convolve(p, np.ones(5) / 5, 'same')
    on = q > np.percentile(q, 95) * 10 ** -2.6
    k = int(hold * 100)
    near = np.convolve(on, np.ones(2 * k + 1), 'same') > 0
    return near, -.691 + 10 * np.log10(p[on].mean() + 1e-12)


def cues(path, fps):
    L = []
    for i, ln in enumerate(open(path, encoding='utf-8'), 1):
        ln = ln.split('//')[0].strip()
        if not ln:
            continue
        t = ln.split()
        k = dict(q.split('=') for q in t[2:] if '=' in q)
        g = [q for q in t[2:] if '=' not in q]
        try:
            L.append(dict(line=i, t=(float(t[0][1:]) - 1) / fps if t[0][0] == '#' else float(t[0]), id=t[1],
                    db=float(g[0]) if g else 0.0, **{q: float(v) for q, v in k.items()}))
        except (ValueError, IndexError):
            raise SystemExit('line %d not understood: %s' % (i, ln))
    return sorted(L, key=lambda c: c['t'])


def lay(L, length, voice=None, below=20.0, late=.02, seed=1):
    """bus (samples x 2) and a list of remarks. below: a middling effect stays so many dB under the voice (without a
    voice: under -16 LUFS, a usual voice). late: sound comes this much after its cause, never before: light is faster"""
    # +20.5: the kit's middling effect
    bus, say, last, G = np.zeros((int(round(length * SR)), 2)), [], {}, np.random.default_rng(seed)
    on, v = speech(voice) if voice is not None else (np.zeros(1, bool), -16.0)
    base = v - below + 20.5
    for c in L:
        s = one(c['id'])
        again = c['t'] - last.get(c['id'], -99) < 6
        last[c['id']] = c['t']
        lo, hi = s['adapt']['rate']
        r = min(max(c.get('rate', 1.0) * (1 + (G.uniform(-.035, .035) if again and lo < 1 < hi else 0)), lo),
            hi) if not c.get('long') else 1.0
        x, t0 = sound(c['id'], c['t'] + late, long=c.get('long'), rate=r, end=c.get('end'))
        g = base + c['db'] + (G.uniform(-1.2, .4) if again else 0)
        a, b = t0 + s['timing']['onset'], t0 + s['timing']['body_end']
        under = on[int(a * 100):int(b * 100) + 1].any()
        if under:
            g += s['under_voiceover_db']
        n0 = len(say)
        P = 'line %d, %.2f s, %s: ' % (c.get('line', 0), c['t'], c['id'])
        if s['category'] in SWELL:
            say.append(P + 'a swelling or booming kind; such sounds were heard as "strong wind"')
        if under and any(q.lower().startswith('on top of speech') for q in s['avoid_for']):
            say.append(P + 'covers a voice even when it is soft, and somebody speaks here')
        if c.get('long') and s.get('span_seconds') and not lo <= s['span_seconds'] / c['long'] <= hi:
            say.append(P + 'cannot be stretched to %.2f s (fits %.2f to %.2f)' % (c['long'], *s['fits_seconds']))
        if c['t'] - s['sync']['at'] + late < 0:
            say.append(P + 'its beginning lies before the film and was cut off')
        if c['t'] > length:
            say.append(P + 'lies behind the end')
            continue
        p = c.get('pan', 0.0)
        x = x * db(g) * np.array([np.cos((p + 1) * np.pi / 4), np.sin((p + 1) * np.pi / 4)]) * 2 ** .5
        i = int(round(t0 * SR))
        x = x[:max(len(bus) - i, 0)]
        bus[i:i + len(x)] += x
        print('  %7.2f s  %-32s %+5.1f dB%s%s' % (c['t'], c['id'], g, '  under the voice' if under else '',
                '  (again: a little different)' if again else ''))
    T = np.array([c['t'] for c in L])
    if len(T) and (m := max((np.abs(T - t) < 5).sum() for t in T)) > 6:
        say.append('%d effects within 10 s: fewer, each with a cause one can see' % m)
    top = np.abs(bus).max() if len(bus) else 0
    if top > db(-3):
        say.append('the loudest spot is %.1f dB: lower --below' % (20 * np.log10(top)))
    return bus, say


if __name__ == '__main__':
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if len(a) < 2 or a[0] not in ('find', 'show', 'lay'):
        sys.exit(__doc__)
    if a[0] == 'find':
        n = int(opt('--n', 12))
        w = [q for i, q in enumerate(a[1:], 1) if not q.startswith('--') and a[i - 1] != '--n']
        R = find(w, n, '--all' in a)
        for p, s in R:
            print('%-32s %5.2f s  %s\n%33s not: %s' % (s['id'], s['duration'], s['description'], '',
                    '; '.join(s['avoid_for'])))
        if not R:
            print('nothing. Say what one hears or sees ("coin", "paper", "tick"), or look into', where('catalogue.md'))
        if '--all' not in a and (k := sum(s['category'] in SWELL for _, s in find(w, 99, True))):
            print('(%d more among the swelling kinds, hidden: --all)' % k)
    elif a[0] == 'show':
        print(json.dumps({k: v for k, v in one(a[1]).items() if k != 'sha256'}, indent=1, ensure_ascii=False))
    else:
        fps = float(opt('--fps', 24))
        L = cues(a[1], fps)
        v = None
        if opt('--voice'):
            v, r = sf.read(opt('--voice'), always_2d=True)
            v = np.repeat(v, 2, 1) if v.shape[1] == 1 else v[:, :2]
            v = v if r == SR else resample_poly(v, SR, r, axis=0)
        n = float(opt('--length', 0)) or (len(v) / SR if v is not None else max(c['t'] for c in L) + 3)
        bus, say = lay(L, n, v, float(opt('--below', 20)), float(opt('--late', .02)))
        sf.write(a[2], bus, SR, subtype='PCM_24')
        print('%s: %.1f s, %d sounds, loudest spot %.1f dB' % (a[2], n, len(L),
                20 * np.log10(np.abs(bus).max() + 1e-9)))
        [print('! ' + q) for q in say]
