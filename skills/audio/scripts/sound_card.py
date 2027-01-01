"""Says what is in a sound file, for somebody who cannot listen: numbers in one line, the seconds at which something
happens, and a picture of many sounds on one sheet.

    python kit.py run sound_card FILE_OR_FOLDER [...] [--sheet OUT.png] [--json OUT.json] [--jobs 4]
                         twelve sounds a sheet (OUT_1.png, OUT_2.png ...): name, curve, tones from 40 Hz (below) to
                         20 kHz (above); green = something begins, red = the hardest moment
    python kit.py run sound_card zoom FILE FROM TO OUT.png [--top 20000]
                         these seconds large, with a ruler for time and tones. Lines on top of each other = a voice, an
                         animal, a creak; a wall from bottom to top = a hit; a cloud = rain, wind, cloth, breath
    python kit.py run sound_card test                             20 s, sounds made with known moments

What the words mean
    at .30 / .62-1.40 (.71)   something happens from .62 to 1.40 s, hardest at .71: this moment has to meet the picture
                              (light is faster than sound: never before it)
    even                      nothing sticks out (rain, a street, a room): lay it under a whole scene, my_sounds.bed()
                              makes it as long as wanted
    every .60 s               comes back regularly (steps, a clock): the beat
    floor -52                 the noise between the events in dB. Above -45 one hears it come and go with the sound:
                              fade it, or lay it under a room that hisses as much
    begins hard, ends hard    cut in the middle of the sound: fade it in or out over some hundredths of a second,
                              otherwise it clicks
    phone -9                  so many dB quieter when a phone adds left and right: below -4 take one side only (or the
                              middle, if one side is much louder)
    up to 11 kHz              nothing above it: an old or squeezed recording, dull beside others
    rumble                    more than half of its strength lies below 70 Hz: cut it (high-pass at 80)
    EMPTY, CLIPPED, HUM 60    no sound in it (a broken file can also play as a crack), flattened peaks, mains hum

It says when and how loud, never what: a door and a drum look alike. For that there are the name, the picture and the
ears of the user (listen_page). Spoken words: spoken. Reads WAV, AIFF, FLAC, OGG and MP3.
Also checked against four real recordings with known moments: a door, a wall clock, steps on wood, a winter morning.
"""

# kit: runs=python card=no test=self:test

import sys, os, json, glob
import numpy as np, soundfile as sf
from scipy import signal as S, ndimage as N

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

SR = 48000
dB = lambda p: 10 * np.log10(np.maximum(p, 1e-12))


def read(p):
    x, sr = sf.read(p, dtype='float32', always_2d=True)
    x = np.nan_to_num(x[:, :2])
    if sr != SR and len(x) > 200:
        import math
        g = math.gcd(sr, SR)
        x = S.resample_poly(x, SR // g, sr // g, axis=0).astype(np.float32)
    return x, sr


def runs(q):
    e = np.flatnonzero(np.diff(np.r_[0, np.asarray(q, int), 0]))
    return list(zip(e[::2], e[1::2]))


def events(e, hop, floor, top):
    """where the level climbs out of the noise and falls back: [(from, to, hardest)] in seconds"""
    span = top - floor
    if span < 9:
        return []
    on, off = floor + max(8, .45 * span), floor + max(5, .28 * span)
    L = []
    for a, b in runs(e > off):
        if e[a:b].max() > on:
            L.append([a, b])
    M = []
    for a, b in L:
        if M and a - M[-1][1] < .12 / hop:
            M[-1][1] = b
        else:
            M.append([a, b])
    out = []
    # a long stretch in which one hit follows the other: divide it where it dips by 9 dB between two hits
    for a, b in M:
        s = N.uniform_filter1d(e[a:b], 5)
        P, _ = S.find_peaks(np.r_[-99, s, -99], prominence=9, distance=max(1, int(.09 / hop)))
        P = [p - 1 for p in P if s[min(p - 1, len(s) - 1)] > on - 2]
        cut = [0] + [int(p + np.argmin(s[p:q])) for p, q in zip(P, P[1:])] + [b - a]
        out += [(a + c, a + d, a + c + int(np.argmax(e[a + c:a + d]))) for c, d in zip(cut, cut[1:]) if d - c > 1]
    return [(a * hop, b * hop, h * hop) for a, b, h in out]


def beat(e, hop, floor, top):
    """does the curve repeat itself? the time after which it looks like itself again (a step is heel and toe, so
    counting hits would not do)"""
    if len(e) * hop < 3 or top - floor < 9:
        return None
    q = np.clip(e, floor + 4, None)
    q = N.gaussian_filter1d(q, .012 / hop)
    q = q - N.uniform_filter1d(q, int(3 / hop))
    q[q < 0] *= .5
    q -= q.mean()
    n = len(q)
    F = np.fft.rfft(q, 2 * n)
    c = np.fft.irfft(np.abs(F) ** 2)[:n] / np.arange(n, 0, -1)
    c /= c[0] + 1e-12
    a, b = int(.15 / hop), int(min(3, n * hop / 4.5) / hop)
    if b <= a + 3:
        return None
    P, _ = S.find_peaks(c[:b], prominence=.12)
    P = [k for k in P if k >= a]
    if not P or max(c[k] for k in P) < .3:
        return None
    m = max(c[k] for k in P)
    k = next(k for k in P if c[k] > .8 * m)
    d = .5 * (c[k - 1] - c[k + 1]) / (c[k - 1] - 2 * c[k] + c[k + 1] - 1e-12)
    return float((k + d) * hop)


def measure(p):
    x, sr0 = read(p)
    i = sf.info(p)
    r = dict(file=os.path.basename(p), seconds=round(i.frames / i.samplerate, 3), channels=i.channels,
        rate=i.samplerate, bits=i.subtype)
    say = r['say'] = []
    want = i.frames * i.channels * {'PCM_16': 2, 'PCM_24': 3, 'FLOAT': 4, 'PCM_32': 4, 'DOUBLE': 8}.get(i.subtype, 0)
    if i.frames / i.samplerate < .02 or not np.abs(x).max() > 1e-5:
        say.append('EMPTY: %.3f s of sound in %.2f MB' % (r['seconds'], os.path.getsize(p) / 1e6))
        return r, x, []
    if want and want < .3 * os.path.getsize(p) and os.path.getsize(p) > 60000:
        say.append('only %d %% of the file is sound' % (100 * want / os.path.getsize(p)))
    pk = float(np.abs(x).max())
    r['peak'] = round(20 * np.log10(pk), 1)
    y = S.sosfilt(S.butter(2, 60, 'high', fs=SR, output='sos'), x, axis=0)
    w = max(8, int(.01 * SR))
    hop = w // 2 / SR
    P = N.uniform_filter1d((y ** 2).max(1), w)[::w // 2]
    e = dB(P)
    live = e[e > -100]
    live = live if len(live) else e
    floor, top = float(np.percentile(live, 8)), float(np.percentile(live, 99.7))
    r['floor'] = round(floor)
    r['top'] = round(top)
    import pyloudnorm, warnings
    warnings.simplefilter('ignore')
    z = x if len(x) >= .45 * SR else np.r_[x, np.zeros((int(.45 * SR) - len(x), x.shape[1]), np.float32)]
    l = pyloudnorm.Meter(SR).integrated_loudness(z.astype(float))
    r['lufs'] = round(float(l), 1) if np.isfinite(l) else None
    k = SR
    s1 = dB(np.array([(y[a:a + k] ** 2).mean() for a in range(0, max(1, len(y) - k // 2), k)]))
    r['even'] = bool(len(s1) >= 6 and np.percentile(s1, 95) - np.percentile(s1, 5) < 7 and top - np.median(e) < 14)
    E = events(e, hop, floor, top)
    r['events'] = [[round(q, 2) for q in v] for v in E]
    r['beat'] = None if r['even'] else beat(e, hop, floor, top)
    a, b = dB((y[:240] ** 2).max()), dB((y[-240:] ** 2).max())
    r['cut'] = [bool(a > dB(pk ** 2) - 26), bool(b > dB(pk ** 2) - 26)]
    if x.shape[1] == 2:
        L, R = (y ** 2).mean(0) + 1e-14
        r['phone'] = round(float(dB(((y.sum(1) / 2) ** 2).mean()) - dB((L + R) / 2)), 1)
        r['side'] = round(float(dB(R) - dB(L)), 1)
        r['same'] = bool(np.abs(x[:, 0] - x[:, 1]).max() < 1e-4)
    f, Q = S.welch(x.max(1) if x.shape[1] == 1 else x[:, int(np.argmax((x ** 2).sum(0)))], SR,
        nperseg=min(4096, len(x)))
    D = 10 * np.log10(np.maximum(N.uniform_filter1d(Q, 5), 1e-22))
    r['low'] = round(float(Q[f < 70].sum() / Q.sum()), 2)
    hi = f[D > max(D[f > 200].max() - 70, -140)]
    r['up_to'] = round(float(hi.max()) / 1000, 1)
    m = float((f * Q)[f > 60].sum() / Q[f > 60].sum())
    r['middle'] = round(m)
    flat = np.abs(x).max(1) >= min(pk, .999) - 1e-4
    r['clipped'] = int(sum(b - a for a, b in runs(flat) if b - a >= 4)) if pk > .5 else 0
    if len(x) > 4 * SR:
        n = 2 * SR
        f, t, Z = S.stft(x.mean(1), SR, nperseg=n, noverlap=n // 2, window='blackmanharris', boundary=None,
            padded=False)
        H = 20 * np.log10(np.median(np.abs(Z), 1) + 1e-9)
        r['hum'] = [q for q in (50, 60, 100, 120, 150,
                180) if H[np.abs(f - q) < .6].max() - np.median(H[(np.abs(f - q) > 2) & (np.abs(f - q) < 9)]) > 14
            and H[np.abs(f - q) < .6].max() > -75]
    if r['clipped'] > 8:
        say.append('CLIPPED (%d samples)' % r['clipped'])
    if r.get('hum'):
        say.append('HUM ' + ', '.join(map(str, r['hum'])))
    if r['cut'][0]:
        say.append('begins hard')
    if r['cut'][1]:
        say.append('ends hard')
    if r.get('phone', 0) < -4:
        say.append('phone %.0f' % r['phone'])
    if abs(r.get('side', 0)) > 6:
        say.append('%s side %.0f dB louder' % ('right' if r['side'] > 0 else 'left', abs(r['side'])))
    if r['up_to'] < 12.5:
        say.append('up to %.0f kHz' % r['up_to'])
    if r['low'] > .5:
        say.append('rumble')
    return r, x, E


def line(r):
    if 'peak' not in r:
        return '%-60s %s' % (r['file'][:60], '; '.join(r['say']))
    v = r['events']
    t = 'even' if r['even'] else ('at '
        + ', '.join(('%.2f-%.2f (%.2f)' % tuple(q)) if q[1] - q[0] > .15 else '%.2f' % q[2] for q in v[:9])
        + (' ... %d in all' % len(v) if len(v) > 9 else '') if v else 'nothing sticks out')
    return '%-60s %5.1f s  %d ch  %s LUFS  peak %.0f  floor %d | %s%s%s' % (r['file'][:60], r['seconds'],
        r['channels'], r['lufs'], r['peak'], r['floor'], t, ' | every %.2f s' % r['beat'] if r['beat'] else '',
        ' | ' + '; '.join(r['say']) if r['say'] else '')


def cell(r, x, E, w=632, h=262):
    import cv2
    I = np.full((h, w, 3), 24, np.uint8)
    put = lambda s, at, c=(235, 235, 235), k=.42: cv2.putText(I, s.encode('ascii', 'replace').decode(), at,
        cv2.FONT_HERSHEY_SIMPLEX, k, c, 1, cv2.LINE_AA)
    put(('%s  ' % r['no'] if r.get('no') else '') + r['file'][:78], (6, 15), (120, 230, 255))
    if 'peak' not in r:
        put('; '.join(r['say']), (6, 34), (80, 80, 255))
        return I
    put('%.1f s  %s LUFS  peak %.0f  floor %d%s  %s' % (r['seconds'], r['lufs'], r['peak'], r['floor'],
            '  every %.2f s' % r['beat'] if r['beat'] else '', 'even' if r['even'] else ''), (6, 32))
    put('; '.join(r['say'])[:88], (6, 48), (90, 170, 255))
    a = np.abs(x).max(1)
    n = len(a)
    k = np.linspace(0, n, w + 1).astype(int)
    top = np.array([a[p:max(q, p + 1)].max() for p, q in zip(k, k[1:])]) / a.max()
    for c in range(w):
        d = int(top[c] * 21)
        cv2.line(I, (c, 76 - d), (c, 76 + d), (190, 170, 120), 1)
    m = x[:, int(np.argmax((x ** 2).sum(0)))]
    seg = 2048 if n > 2 * SR else 1024 if n > .5 * SR else 512
    m = m if n > seg else np.r_[m, np.zeros(seg - n + 1, np.float32)]
    step = max(1, int(np.ceil((len(m) - seg) / (3 * w))))
    step = min(step, seg // 4) if n < 20 * SR else step
    f, t, Z = S.stft(m, SR, nperseg=seg, noverlap=max(0, seg - step) if step < seg else 0, boundary=None,
        padded=False)
    D = 20 * np.log10(np.abs(Z) + 1e-7)
    hh = h - 100 - 16
    F = np.geomspace(40, 20000, hh)[::-1]
    row = np.interp(F, f, np.arange(len(f)))
    D = cv2.remap(D.astype(np.float32), np.tile(np.linspace(0, D.shape[1] - 1, w), (hh, 1)).astype(np.float32),
        np.tile(row[:, None], (1, w)).astype(np.float32), cv2.INTER_LINEAR)
    D += 10 * np.log10(np.maximum(F, 100) / 1000)[:, None]
    hi = np.percentile(D, 99.7)
    I[100:100 + hh] = cv2.applyColorMap((np.clip((D - hi + 62) / 62, 0, 1) * 255).astype(np.uint8),
        cv2.COLORMAP_INFERNO)
    for fr, name in ((100, '100'), (1000, '1k'), (10000, '10k')):
        yy = 100 + int(np.argmin(np.abs(F - fr)))
        cv2.line(I, (0, yy), (5, yy), (255, 255, 255), 1)
        put(name, (7, yy + 4), (200, 200, 200), .32)
    T = n / SR
    s = next(q for q in (.05, .1, .2, .5, 1, 2, 5, 10, 20, 60, 120, 600) if T / q < 11)
    for j in range(int(T / s) + 1):
        c = int(j * s / T * w)
        cv2.line(I, (c, h - 16), (c, h - 11), (255, 255, 255), 1)
        put(('%.2f' if s < .1 else '%.1f' if s < 1 else '%d') % (j * s), (min(c + 2, w - 28), h - 3), (200, 200, 200),
            .32)
    if not r['even']:
        for v in E[:60]:
            c = int(v[0] / T * w)
            cv2.line(I, (c, 54), (c, 98), (90, 220, 90), 1)
            c = int(v[2] / T * w)
            cv2.line(I, (c, 90), (c, 98), (70, 70, 255), 2)
    return I


def zoom(p, a, b, out, top=20000., w=1500, h=640):
    import cv2
    x, _ = read(p)
    x = x[int(a * SR):int(b * SR)]
    m = x[:, int(np.argmax((x ** 2).sum(0)))]
    T = len(m) / SR
    seg = 4096 if T > 6 else 2048 if T > 1.5 else 1024 if T > .4 else 512
    step = max(1, min(seg // 8, int(len(m) / w))) if T < 20 else int(len(m) / w)
    f, t, Z = S.stft(np.pad(m, seg // 2), SR, nperseg=seg, noverlap=max(0, seg - step), nfft=2 * seg, boundary=None,
        padded=False)
    D = 20 * np.log10(np.abs(Z) + 1e-7)
    F = np.geomspace(40, top, h)[::-1]
    row = np.interp(F, f, np.arange(len(f)))
    D = cv2.remap(D.astype(np.float32), np.tile(np.linspace(0, D.shape[1] - 1, w), (h, 1)).astype(np.float32),
        np.tile(row[:, None], (1, w)).astype(np.float32),
        cv2.INTER_LINEAR) + 10 * np.log10(np.maximum(F, 100) / 1000)[:, None]
    hi = np.percentile(D, 99.8)
    I = np.full((h + 130, w + 60, 3), 24, np.uint8)
    I[100:100 + h, 60:] = cv2.applyColorMap((np.clip((D - hi + 66) / 66, 0, 1) * 255).astype(np.uint8),
        cv2.COLORMAP_INFERNO)
    put = lambda s, at, c=(225, 225, 225), k=.45: cv2.putText(I, s.encode('ascii', 'replace').decode(), at,
        cv2.FONT_HERSHEY_SIMPLEX, k, c, 1, cv2.LINE_AA)
    k = np.linspace(0, len(m), w + 1).astype(int)
    v = np.array([np.abs(m[i:max(i + 1, j)]).max() for i, j in zip(k, k[1:])])
    pk = v.max() + 1e-9
    [cv2.line(I, (60 + c, 62 - int(q / pk * 34)), (60 + c, 62 + int(q / pk * 34)), (190, 170, 120),
            1) for c, q in enumerate(v)]
    put('%s   %.2f to %.2f s, peak %.0f dB' % (os.path.basename(p)[:110], a, a + T, 20 * np.log10(pk)), (6, 16),
        (120, 230, 255))
    for fr in (50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000):
        if fr <= top:
            y = 100 + int(np.argmin(np.abs(F - fr)))
            cv2.line(I, (54, y), (60, y), (255, 255, 255), 1)
            put('%d' % fr if fr < 1000 else '%dk' % (fr // 1000), (8, y + 4))
    s = next(q for q in (.02, .05, .1, .2, .5, 1, 2, 5, 10, 20) if T / q < 16)
    for j in range(int(np.ceil(a / s)), int((a + T) / s) + 1):
        c = 60 + int((j * s - a) / T * w)
        cv2.line(I, (c, 100 + h), (c, 106 + h), (255, 255, 255), 1)
        put(('%.2f' if s < .1 else '%.1f') % (j * s), (min(c + 3, w + 18), 122 + h))
    cv2.imencode('.png', I)[1].tofile(out)
    return I


def job(q):
    p, no = q
    try:
        r, x, E = measure(p)
        r['no'] = no
        return r, cell(r, x, E)
    except Exception as e:
        r = dict(file=os.path.basename(p), say=['CANNOT BE READ: %s' % e], no=no)
        return r, cell(r, None, None)


def look(paths, sheet=None, jobs=4, numbers=None):
    from concurrent.futures import ProcessPoolExecutor
    F = []
    for p in paths:
        F += sorted(q for q in glob.glob(glob.escape(p) + '/**/*',
                recursive=True)
            if q.lower().endswith(('.wav', '.aif', '.aiff', '.flac', '.ogg', '.mp3'))) if os.path.isdir(p) else [p]
    Q = [(p, (numbers or {}).get(os.path.basename(p))) for p in F]
    if len(Q) < 3 or jobs < 2:
        A = list(map(job, Q))
    else:
        with ProcessPoolExecutor(jobs) as P:
            A = list(P.map(job, Q))
    if sheet:
        import cv2
        for s in range(0, len(A), 12):
            C = [q[1] for q in A[s:s + 12]]
            C += [np.zeros_like(C[0])] * (-len(C) % 3)
            I = np.vstack([np.hstack([np.pad(c, ((2, 2), (2, 2), (0, 0))) for c in C[j:j + 3]]) for j in range(0,
                        len(C), 3)])
            b, e = os.path.splitext(sheet)
            f = '%s_%d%s' % (b, s // 12 + 1, e or '.png')
            cv2.imencode(e or '.png', I)[1].tofile(f)
    return [q[0] for q in A]


def test():
    import tempfile, shutil
    from concurrent.futures import ProcessPoolExecutor
    d = tempfile.mkdtemp(dir=moviekit.temp()) + '/'
    r = np.random.default_rng(4)
    noise = lambda n, k: r.normal(size=n) * 10 ** (k / 20)
    hit = lambda n: r.normal(size=n) * np.exp(-np.arange(n) / SR * 40) * .4
    J = []

    def put(x, at):
        [x.__setitem__(slice(int(t * SR), int(t * SR) + 7200),
                x[int(t * SR):int(t * SR) + 7200] + hit(7200)) for t in at]
        return x

    def save(name, x, *checks, sr=SR):
        sf.write(d + name, np.clip(x, -1, 1), sr, subtype='PCM_24')
        J.append((d + name, checks))
    q = noise(5 * SR, -20)
    g = np.sin(2 * np.pi * 220 * np.arange(3 * SR) / SR)
    word = lambda w: lambda m: any(w in s for s in m['say'])
    save('three.wav', put(noise(5 * SR, -62), (.6, 2, 3.55)),
        ('three hits at .60, 2.00, 3.55',
            lambda m: len(m['events']) == 3 and all(abs(v[2] - t) < .03 for v, t in zip(m['events'], (.6, 2, 3.55)))),
        ('noise floor -62', lambda m: abs(m['floor'] + 62) < 3),
        ('nothing to complain about, no beat', lambda m: not m['say'] and not m['beat']))
    save('steps.wav', put(noise(9 * SR, -60), np.arange(.3, 8.7, .55)),
        ('steps every .55 s', lambda m: m['beat'] and abs(m['beat'] - .55) < .01))
    save('heel_toe.wav', put(put(noise(9 * SR, -60), np.arange(.3, 8.7, .62)), np.arange(.45, 8.7, .62)),
        ('heel and toe are one step: .62 s', lambda m: m['beat'] and abs(m['beat'] - .62) < .01))
    save('rain.wav', noise(9 * SR, -30), ('rain is even, no beat', lambda m: m['even'] and not m['beat']),
        ('rain is cut at both ends', lambda m: m['cut'] == [True, True]))
    save('against.wav', np.c_[q, -q * .98],
        ('left against right disappears on a phone', lambda m: m['phone'] < -25 and word('phone')(m)))
    save('left.wav', np.c_[q, q * .05], ('left side louder', word('left side')))
    save('hum.wav', noise(8 * SR, -50) + .02 * np.sin(2 * np.pi * 60 * np.arange(8 * SR) / SR),
        ('hum of 60', lambda m: m['hum'] == [60]))
    save('clip.wav', np.clip(g * 1.6, -1, 1), ('flattened peaks', word('CLIPPED')))
    save('loud_not_flat.wav', g * .98,
        ('a loud clean tone is not called flattened', lambda m: not word('CLIPPED')(m)))
    save('dull.wav', S.sosfilt(S.butter(12, 5000, fs=SR, output='sos'), q),
        ('dull: 5 to 11 kHz', lambda m: 5 < m['up_to'] < 11 and word('up to')(m)))
    save('empty.wav', np.zeros(40), ('empty', word('EMPTY')))
    save('fast.wav', S.resample_poly(np.r_[noise(SR, -70), hit(9600), noise(SR, -70)], 4, 1),
        ('192 kHz: hit at 1.00', lambda m: len(m['events']) == 1 and abs(m['events'][0][2] - 1) < .03), sr=4 * SR)
    with ProcessPoolExecutor(4) as P:
        A = list(P.map(job, [(p, None) for p, _ in J]))
    ok = [(w, f(m), m) for (p, C), (m, _) in zip(J, A) for w, f in C]
    I = [c for _, c in A]
    z = zoom(d + 'three.wav', 0, 5, d + 'z.png')
    c = z[100:740, 60:].mean((0, 2))
    ok.append(('zoom: the hit at 2.00 s is where the ruler says',
            abs(int(np.argmax(c[500:700])) + 500 - 2.02 / 5 * 1500) < 15, {}))
    ok.append(('every sound has its picture', len({c.shape for c in I}) == 1 and all(c.std() > 5 for c in I), {}))
    shutil.rmtree(d)
    [print('TEST', 'ok ' if q else 'BAD', w, '' if q else m) for w, q, m in ok]
    bad = [w for w, q, _ in ok if not q]
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
    if not A:
        sys.exit(__doc__)
    if A[0] == 'test':
        test()
        sys.exit()
    if A[0] == 'zoom':
        zoom(A[1], float(A[2]), float(A[3]), A[4], float(opt('--top', 20000)))
        sys.exit()
    skip = {A.index(n) + 1 for n in ('--sheet', '--json', '--jobs') if n in A}
    F = [a for i, a in enumerate(A) if not a.startswith('--') and i not in skip]
    no = {}
    for p in F:  # numbers of the Sonniss list, if sonniss.py has fetched into this folder
        q = os.path.join(p, 'FROM.md')
        if os.path.isdir(p) and os.path.exists(q):
            import re
            no.update({f: k for f, k in re.findall(r'^- `([^`]+)`: number (\d+),', open(q, encoding='utf-8').read(),
                        re.M)})
    R = look(F, opt('--sheet'), int(opt('--jobs', 4)), no)
    [print(('%5s ' % r['no'] if r.get('no') else '') + line(r)) for r in R]
    if opt('--json'):
        json.dump(R, open(opt('--json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
