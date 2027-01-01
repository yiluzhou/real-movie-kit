"""Repairs and measures filmed clips and finished films, from the colours of two cameras to hum, loops and loudness.

For a clip that comes from a phone, for two cameras or two microphones that recorded the same moment, for a sound that
has to repeat, and to see a whole film at one glance. Processor only.

    python kit.py run cutting look FILM.mp4                     black, frozen, silent stretches, loudness, true peak:
                                                                the first thing to run on a finished file
    python kit.py run cutting strip FILM.mp4 OUT.jpg [ROWS]     a whole film as one small picture: every column is a
                                                                moment; cuts are sharp edges, returning shots and
                                                                jumps of colour are seen at once
    python kit.py run cutting colour A.mp4 B.mp4 OUT.mp4 --at 1.0 [--in_b 1.4] [--patches "x,y,w,h; ..."]
            B gets the colours of A: the same moment in both (seconds), or the same things: patches in A, --patches_b
            in B, all as shares of the picture 0..1; at least 4, better 8: grey, white, dark, skin and the strong
            colours
    python kit.py run cutting sync A.mp4 B.wav                  how much later B starts than A, by the sound (1 ms),
                                                                and how sure; below .3: not the same moment
    python kit.py run cutting clean CLIP.mp4 OUT.wav [--most 20] [--low 70]
            hum of the mains and steady hiss out of a voice; nothing gets late. Only where one hears them: it changes
            the voice a little
    python kit.py run cutting loop SOUND.wav OUT.wav SECONDS    a piece that repeats without a seam, tested; says no
                                                                when there is none (rain, wind, streets, crowds:
                                                                `my_sounds`, skill audio, finds better places)
    python kit.py run cutting duck VOICE.wav MUSIC.wav OUT.wav [--by 12]
            music steps back by exactly so many dB while somebody speaks (finer: `carve`, skill audio)
    python kit.py run cutting attack SOUND.wav ...              when the hard part of a sound begins: put THIS on the
                                                                moment, not the start of the file
    python kit.py run cutting test                              everything against known truth, 30 s, ends with ALL
                                                                RIGHT

Measured: two made-up cameras 8.2 to 10.8 steps of colour apart, .4 to 1.2 afterwards (below 2 one hardly sees it);
two recordings laid together to 1 ms, also with noise and echo; pauses of a voice with hum and hiss -37 to -63 dB. A
far, echoing microphone shifts the sound by 8 to 39 ms: clap once. Two cameras in different places and a real second
microphone were not tried.

ffmpeg filters that make the sound late without a word (measured): afftdn 25 ms, alimiter 5 ms. Cure:
apad=pad_len=1200,afftdn=...,atrim=start_sample=1200,asetpts=N/SR/TB and alimiter=...:latency=1.
"""

# Ideas from ffmpeg-skill 5.6.0 by kajisho5 (MIT, https://github.com/kajisho5/ffmpeg-skill), rebuilt and measured; own
# code.

# kit: runs=python card=no test=self:test from=ffmpeg-skill

import argparse, os, re, shutil, subprocess, sys, tempfile
import numpy as np, soundfile as sf
from scipy import signal as S
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
from scipy.special import exp1

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")
SR = 48000
db = lambda x: 20 * np.log10(np.maximum(x, 1e-9))
rms = lambda x: db(np.sqrt((np.asarray(x) ** 2).mean()))


def ff(*a, raw=False):
    r = subprocess.run([FF, '-hide_banner', '-nostdin', '-y', '-threads', '6', *map(str, a)], capture_output=True)
    if r.returncode:
        raise SystemExit(r.stderr.decode('utf8', 'replace')[-1500:])
    return r.stdout if raw else r.stderr.decode('utf8', 'replace')


def sound(p, sr=SR, ch=1, *a):
    return np.frombuffer(ff(*a, '-i', p, '-vn', '-f', 'f32le', '-ac', ch, '-ar', sr, '-', raw=True),
        np.float32).astype(np.float64).reshape(-1, ch).squeeze()


def save(p, x, sr=SR):
    sf.write(p, np.asarray(x, np.float32), sr, subtype='PCM_24')


def seconds(p):
    h, m, s = re.search(r'Duration: (\d+):(\d+):([\d.]+)',
        subprocess.run([FF, '-hide_banner', '-i', p], capture_output=True).stderr.decode('utf8', 'replace')).groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


# ---- the whole film as one picture
def strip(film, out, rows=0, w=1440, h=120):
    d = seconds(film)
    rows = int(rows) or max(1, round(d / 120))
    ff('-i', film, '-an', '-vf',
        'fps=%d/%.3f:start_time=0:round=near,crop=iw/3:ih,scale=1:%d:flags=area,setsar=1,tile=%dx1,tile=1x%d:'
        'padding=16' % (
            w * rows, d, h, w, rows), '-frames:v', 1, '-update', 1, out)
    print('%s: %.0f s in %d rows of %.0f s, one column = %.2f s' % (out, d, rows, d / rows, d / rows / w))
    return out


# ---- two cameras alike
def picture(p, t, w=320):
    b = ff('-ss', t, '-i', p, '-frames:v', 1, '-vf',
        'scale=%d:-2:flags=area:in_color_matrix=bt709:in_range=tv,format=rgb24' % w, '-f', 'rawvideo', '-', raw=True)
    return np.frombuffer(b, np.uint8).reshape(-1, w, 3) / 255.0


def cells(im, k=8):
    h, w = im.shape[0] // k * k, im.shape[1] // k * k
    return im[:h, :w].reshape(h // k, k, w // k, k, 3).mean((1, 3)).reshape(-1, 3)


def patches(im, words):
    return np.array([im[int(y * im.shape[0]):max(int(y * im.shape[0]) + 1, int((y + h) * im.shape[0])),
                int(x * im.shape[1]):max(int(x * im.shape[1]) + 1, int((x + w) * im.shape[1]))].mean((0, 1))
            for x, y, w, h in [map(float, q.split(',')) for q in words.split(';') if q.strip()]])


def differ(a, b):
    from skimage.color import deltaE_ciede2000, rgb2lab
    return float(deltaE_ciede2000(rgb2lab(a.reshape(-1, 1, 3)), rgb2lab(b.reshape(-1, 1, 3))).mean())


def colour(A, B, out, at=1.0, in_b=None, pa=None, pb=None):
    """one 3 x 4 matrix takes the colours of B to those of A (T: 8.2 -> 1.2, below 2 one hardly sees it)"""
    in_b = at if in_b is None else in_b
    a, b = picture(A, at), picture(B, in_b)
    a, b = (patches(a, pa), patches(b, pb or pa)) if pa else (cells(a), cells(b))
    if len(a) < 4:
        raise SystemExit('at least 4 patches, better 8: grey, white, dark, skin, and the strong colours')
    M = np.linalg.lstsq(np.c_[b, np.ones(len(b))], a, rcond=None)[0]
    g = np.linspace(0, 1, 33)
    Bl, G, R = np.meshgrid(g, g, g, indexing='ij')
    q = np.clip(np.c_[R.ravel(), G.ravel(), Bl.ravel(), np.ones(33 ** 3)] @ M, 0, 1)
    d = tempfile.mkdtemp(prefix='cutting_')
    open(d + '/m.cube', 'w',
        newline='\n').write('LUT_3D_SIZE 33\n' + ''.join('%.6f %.6f %.6f\n' % tuple(r) for r in q))
    here = os.getcwd()
    A, B, out = map(os.path.abspath, (A, B, out))
    os.chdir(d)
    try:
        ff('-i', B, '-vf',
            'format=gbrp10le,lut3d=m.cube:interp=tetrahedral,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
            '-c:v', 'libx264', '-crf', 12, '-preset', 'medium', '-c:a', 'copy', out)
    finally:
        os.chdir(here)
        shutil.rmtree(d, ignore_errors=True)
    fit = np.clip(np.c_[b, np.ones(len(b))] @ M, 0, 1)
    r = differ(a, b), differ(a, fit)
    print('difference of the colours %.1f -> %.1f (below 2 one hardly sees it)' % r)
    return r


# ---- two recordings of one moment
def _env(x, step):
    k = len(x) // step
    e = np.sqrt((x[:k * step] ** 2).reshape(k, step).mean(1))
    return e - e.mean()


def sync(a, b, most=30.0, R=8000):
    """b starts so many seconds later than a, and how sure that is"""
    s = 160
    p, q = _env(a, s), _env(b, s)
    n = len(p) + len(q)
    c = np.fft.irfft(np.fft.rfft(p, 2 * n) * np.conj(np.fft.rfft(q, 2 * n)))
    A, B = np.r_[0, np.cumsum(p ** 2)], np.r_[0, np.cumsum(q ** 2)]
    L = int(most * R / s)
    lags = np.arange(-L, L + 1)
    r0, r1 = np.maximum(0, lags), np.minimum(len(p), len(q) + lags)
    m = min(len(p), len(q))
    ok = r1 - r0 >= max(10, int(.35 * m))
    lags, r0, r1 = lags[ok], r0[ok], r1[ok]
    v = c[lags % (2 * n)] / np.sqrt((A[r1] - A[r0]) * (B[r1 - lags] - B[r0 - lags]) + 1e-20) * ((r1 - r0) / m) ** .5
    i = int(v.argmax())
    far = np.abs(lags - lags[i]) > 5
    pk = np.r_[False, (v[1:-1] >= v[:-2]) & (v[1:-1] >= v[2:]), False]
    sec = v[far & pk].max(initial=0)
    sure = float(np.clip(v[i], 0, 1) * min(1, .5 + (v[i] - sec) / max(v[i], 1e-9)))
    f = 8
    p, q = _env(a, f), _env(b, f)
    m0 = lags[i] * s // f
    best = max(range(m0 - 40, m0 + 41),
        key=lambda l: (p[max(0, l):min(len(p), len(q) + l)] * q[max(0, l) - l:min(len(p), len(q) + l) - l]).mean())
    return best * f / R, sure


# ---- hum and hiss
def hum(x):
    """lines of the mains that stand 12 dB above their neighbours even in the quietest tenth of the time"""
    f, _, Z = S.stft(x, SR, nperseg=SR, noverlap=SR * 3 // 4)
    L = 10 * np.log10(np.percentile(np.abs(Z) ** 2, 10, axis=1) + 1e-20)
    found = []
    for base in (60, 50):
        found.append([k for k in range(base, 1001,
                    base) if L[k - 1:k + 2].max() > np.median(np.r_[L[k - 20:k - 4], L[k + 5:k + 21]]) + 12])
    return max(found, key=len)


def clean(x, most=20.0, low=70.0, lines=None):
    """x: samples or samples x channels. Learns for every tone how quiet it ever gets and turns down what does not rise
    above that, never by more than `most` dB, otherwise the room is gone and the voice sounds dead"""
    y = np.atleast_2d(x.T).astype(np.float64)
    lines = hum(y.mean(0)) if lines is None else lines
    if low:
        y = S.sosfiltfilt(S.butter(1, low, 'hp', fs=SR, output='sos'), y)
    for f in lines:
        b, a = S.iirnotch(f, f / (4 + .005 * f), fs=SR)
        y = S.filtfilt(b, a, y)
    Z = S.stft(y, SR, nperseg=2048, noverlap=1536)[2]
    P = (np.abs(Z) ** 2).mean(0)
    F = np.percentile(uniform_filter1d(P, 8, axis=1), 10, axis=1) * 2 + 1e-20
    left = np.zeros(len(F))
    G = np.empty(P.shape)
    least = 10 ** (-most / 20)
    for i in range(P.shape[1]):
        now = np.minimum(P[:, i] / F, 1e4)
        r = np.maximum(.97 * left / F + .03 * np.maximum(now - 1, 0), .003)
        part = r / (1 + r)
        g = np.clip(part * np.exp(.5 * exp1(np.maximum(part * now, 1e-8))), least, 1)
        left = g * g * P[:, i]
        G[:, i] = g
    G = .5 * G + .25 * (np.vstack([G[:1], G[:-1]]) + np.vstack([G[1:], G[-1:]]))
    o = S.istft(Z * G[None], SR, nperseg=2048, noverlap=1536)[1][:, :y.shape[1]]
    o = np.pad(o, ((0, 0), (0, y.shape[1] - o.shape[1])))
    return (o[0] if x.ndim == 1 else o.T), lines


# ---- a sound that repeats
def _tones(y):
    f, P = S.welch(y, SR, nperseg=8192)
    return np.array([10 * np.log10(P[(f >= c / 2 ** .5) & (f < c * 2 ** .5)].sum() + 1e-15) for c in (63, 125, 250,
                500, 1000, 2000, 4000, 8000, 16000)])


def seam(y):
    """the end against the beginning, as one hears it when the piece repeats: click (limit 3), level in dB (1.5), tones
    in dB (6)"""
    w = min(SR, len(y) // 2)
    z = np.r_[y[-w:], y[:w]]
    d = np.abs(np.diff(z, 2))
    near = d[w - 50:w + 48].max()
    a = np.r_[d[w - 2400:w - 100], d[w + 100:w + 2400]]
    A, B = _tones(z[:w]), _tones(z[w:])
    u = np.maximum(A, B) > max(A.max(), B.max()) - 30
    return near / max(np.percentile(a, 99), 1e-4), abs(rms(z[:w]) - rms(z[w:])), float(np.abs(A - B)[u].max())


def loop(x, target, search=1.0, fade=.25):
    """x: samples x channels"""
    m = x.mean(1) if x.ndim > 1 else x
    X = x if x.ndim > 1 else x[:, None]
    f = int(fade * SR)
    search = min(search, target * .3)
    lo, hi = max(f, int((target - search) * SR)), min(int((target + search) * SR), len(m) - f - 1)
    if hi <= lo:
        raise SystemExit('the sound is too short: %.1f s' % (len(m) / SR))
    def like(i, n, step=1):
        a, b = m[:n:step], m[i:i + n:step]
        d = np.sqrt((a * a).sum() * (b * b).sum())
        return (a * b).sum() / d if d > 1e-12 else 0
    c = range(lo, hi, 24)
    s = np.array([like(i, f, 4) for i in c])
    good = [i for i, q in zip(c, s) if q >= s.max() - .02]
    i = min(good, key=lambda q: abs(q - target * SR))
    i = max(range(max(1, i - 24), i + 25), key=lambda q: like(q, 4096))
    w = np.linspace(0, 1, f)[:, None]
    y = X[:i].copy()
    y[:f] = X[i:i + f] * (1 - w) + X[:f] * w
    return (y if x.ndim > 1 else y[:, 0])


# ---- music steps back
def duck(voice, music, out, by=12.0):
    ff('-i', voice, '-i', music, '-filter_complex',
        '[1:a]asplit=2[dry][raw];[raw]apad,asetnsamples=n=1024:p=0[wet];[0:a]dynaudnorm=f=250:g=15:m=20:t=0.004,'
        'dcshift=shift=0.000001,asetnsamples=n=1024:p=0[key];[wet][key]sidechaingate=threshold=0.05:ratio=9000:'
        'range=0:knee=1:attack=20:release=400[s];[s]volume=%.6f[cut];[dry][cut]amix=inputs=2:duration=first:'
        'normalize=0[m]' % (
            10 ** (-by / 20) - 1), '-map', '[m]', '-c:a', 'pcm_s24le', out)


def attack(p, under=30):
    x, sr = sf.read(p, always_2d=True)
    a = np.abs(x).max(1)
    return float(np.argmax(a > a.max() * 10 ** (-under / 20))) / sr


def look(p):
    s = ff('-i', p, '-vf', 'blackdetect=d=0.1:pix_th=0.1,freezedetect=n=-60dB:d=0.5', '-af',
        'silencedetect=noise=-50dB:d=0.5,ebur128=peak=true', '-f', 'null', '-')
    n = 0
    for name, pat in (('black', r'black_start:([\d.]+) black_end:([\d.]+)'),
        ('frozen from', r'freeze_start: ([\d.]+)'), ('silent from', r'silence_start: (-?[\d.]+)')):
        for m in re.finditer(pat, s):
            print('  %s %s' % (name, ' to '.join('%.2f s' % float(q) for q in m.groups())))
            n += 1
    e = s[s.rindex('Summary'):] if 'Summary' in s else ''
    g = lambda k: (re.search(k + r'\s+(-?[\d.]+|-inf)', e) or [0, '?'])[1]
    print('  loudness %s LUFS, true peak %s dBTP%s' % (g('I:'), g('Peak:'),
            '' if n else '; nothing black, frozen or silent'))
    return s


# ---- made-up material for the test
def _slow(g, n, step):
    """a smooth random curve, about -2 to 2, a new value every `step` samples"""
    k = g.standard_normal(n // step + 4)
    return np.interp(np.arange(n) / step, np.arange(len(k)), k)


def talk(seconds, seed, sr=SR):
    """somebody who speaks: a buzz whose pitch wanders, through a mouth that changes with every syllable; words, and
    real pauses"""
    g = np.random.default_rng(seed)
    n = int(seconds * sr)
    ph = 2 * np.pi * np.cumsum(125 * 2 ** (.18 * _slow(g, n, sr // 3))) / sr
    buzz = sum(np.sin(k * ph) / k for k in range(1, 28))
    mouths = [S.sosfilt(S.butter(2, (.8 * f1, 1.2 * f1), 'bp', fs=sr, output='sos'), buzz)
        + .5 * S.sosfilt(S.butter(2, (.88 * f2, 1.12 * f2), 'bp', fs=sr, output='sos'), buzz)
        + .6 * S.sosfilt(S.butter(1, (90, 400), 'bp', fs=sr, output='sos'), buzz)
        for f1, f2 in ((700, 1200), (400, 1900), (320, 2300), (450, 900), (560, 1700))]
    y = np.zeros(n)
    at = .3
    while at < seconds - .5:
        for _ in range(int(g.integers(5, 14))):
            a, b = int(at * sr), min(n, int((at + g.uniform(.10, .26)) * sr))
            if b - a < 400:
                break
            y[a:b] += g.uniform(.35, 1) * mouths[int(g.integers(5))][a:b] * np.hanning(b - a) ** .5
            at = b / sr + g.uniform(0, .05)
        at += g.uniform(.5, 1.3)
    return .28 * y / np.abs(y).max()


def murmur(seconds, seed, sr=SR, ch=1):
    """a room with people or a place outside: soft noise that swells and fades, now and then a clink"""
    g = np.random.default_rng(seed)
    n = int(seconds * sr)
    out = []
    for _ in range(ch):
        x = S.sosfilt(S.butter(1, (150, 1800), 'bp', fs=sr, output='sos'), g.standard_normal(n))
        x = x * 2 ** (.5 * _slow(g, n, sr // 2))
        for a in g.uniform(.2, seconds - .4, int(seconds * .7)):
            k = np.arange(int(.25 * sr)) / sr
            clink = np.sin(2 * np.pi * g.uniform(900, 2600) * k) * np.exp(-22 * k)
            x[int(a * sr):int(a * sr) + len(k)] += g.uniform(.5, 2) * x.std() * clink
        out.append(x)
    x = np.array(out).T.squeeze()
    return .08 * x / x.std()


def coloured(path, seconds=4., fps=24, w=640, h=360):
    """a film full of colours: large soft fields that glide, like a kitchen out of focus"""
    import cv2
    g = np.random.default_rng(6)
    f = sum(cv2.GaussianBlur(g.standard_normal((h, w + 200, 3)).astype(np.float32), (0, 0), s) * s * k
        for s, k in ((6, .5), (25, 1), (70, 1.4)))
    f = np.uint8(np.clip(.44 + .16 * f / f.std(), .03, .95) * 255)
    q = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (w, h), '-r',
            str(fps), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264',
            '-preset', 'fast', '-crf', '12', path], stdin=subprocess.PIPE)
    for i in range(int(seconds * fps)):
        q.stdin.write(f[:, 2 * i:2 * i + w].tobytes())
    q.stdin.close()
    assert q.wait() == 0


def test():
    """everything against known truth, with made-up voices, rooms and colours"""
    bad = []
    r = np.random.default_rng(2)
    d = tempfile.mkdtemp(prefix='cutting_test_').replace('\\', '/') + '/'
    R = 8000
    KIT = d + 'kitchen.mp4'
    coloured(KIT)
    def check(ok, words):
        print(('  right  ' if ok else '  WRONG  ') + words)
        bad.append(words) if not ok else None
    # two microphones: the second starts later, is thin, echoes, levels itself, hisses
    def second(x, delay, noise):
        y = S.sosfilt(S.butter(2, [300, 3000], 'bp', fs=R, output='sos'), x)
        h = r.normal(size=R // 2) * np.exp(-np.arange(R // 2) / R * 12)
        h[0] = 25
        y = np.convolve(y, h / 25)[:len(x)]
        y /= np.sqrt(np.maximum(uniform_filter1d(y ** 2, R), 0)) + .02
        y = y / y.std() + r.normal(size=len(y)) * 10 ** (-noise / 20)
        k = int(round(delay * R))
        return y[k:] if k > 0 else np.r_[r.normal(size=-k) * .1, y]
    a, v, w = murmur(40, 1, R), talk(40, 2, R), talk(40, 3, R)
    for n, x, k in (('murmur in a room', a, 1.237), ('voice', v, -2.504)):
        o, sure = sync(x, second(x, k, 6))
        check(abs(o - k) < .005 and sure > .4,
            '%s: second microphone %+.3f s, found %+.3f, sure %.2f' % (n, k, o, sure))
    o, sure = sync(v, second(w, 1, 6))
    check(sure < .3, 'two moments that do not belong together: sure only %.2f' % sure)
    # a second camera
    ff('-i', KIT, '-t', 4, '-vf',
        'colortemperature=temperature=4600:mix=.8,eq=contrast=1.12:saturation=0.78:gamma=0.90:brightness=0.02,'
        'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
        '-c:v', 'libx264', '-preset', 'fast', '-crf', 12, '-an', d + 'b.mp4')
    colour(KIT, d + 'b.mp4', d + 'c.mp4', 1.0)
    q = [differ(cells(picture(KIT, 3)), cells(picture(d + n, 3))) for n in ('b.mp4', 'c.mp4')]
    check(q[0] > 5 and q[1] < 2,
        'two cameras alike, measured at another moment in the finished file: %.1f -> %.1f' % tuple(q))
    # a clean voice made dirty
    c = talk(24, 4)
    n = len(c)
    t = np.arange(n) / SR
    dirt = S.sosfilt(S.butter(1, 3000, 'lp', fs=SR, output='sos'), r.normal(size=n))
    dirt *= 10 ** (-48 / 20) / dirt.std()
    dirt += sum(z * np.sin(2 * np.pi * f * t + p) for f, z, p in ((60, .010, 0), (120, .008, 1), (180, .005, 2)))
    y, lines = clean(c + dirt)
    e = np.sqrt(np.maximum(uniform_filter1d(c ** 2, 2400), 0))
    pau, say = e < 10 ** (-60 / 20), e > 10 ** (-35 / 20)
    lag = int(np.argmax(S.correlate(y[:SR * 8], c[:SR * 8], 'full', 'fft')) - (SR * 8 - 1))
    g = (y * c)[say].sum() / (c * c)[say].sum()
    check(set(lines) >= {60, 120, 180} and len(lines) < 6, 'hum found at %s Hz' % lines)
    check(rms(y[pau]) < rms((c + dirt)[pau]) - 15, 'pauses %.1f -> %.1f dB' % (rms((c + dirt)[pau]), rms(y[pau])))
    check(lag == 0 and len(y) == n, 'nothing got late: %d samples' % lag)
    check(rms(g * c[say]) - rms((y - g * c)[say]) > 10,
        'the voice stands %.1f dB above what is wrong with it (before %.1f)' % (
            rms(g * c[say]) - rms((y - g * c)[say]), rms(c[say]) - rms(dirt[say])))
    check(clean(c)[1] == [] , 'finds no hum in a clean voice: %s' % clean(c)[1])
    # loop, duck, attack, strip, late filters
    x = murmur(30, 5, ch=2)
    y = loop(x, 8)
    k = seam(y.mean(1))
    check(k[0] < 3 and k[1] < 1.5 and k[2] < 6,
        'murmur, %.2f s, without a seam: click %.1f, level %.1f dB, tones %.1f dB (just cut: click %.1f)' % (
            len(y) / SR, *k, seam(x[:8 * SR].mean(1))[0]))
    save(d + 'v.wav', c)
    m = r.normal(size=n) * .05
    save(d + 'm.wav', m)
    duck(d + 'v.wav', d + 'm.wav', d + 'o.wav', 12)
    o = sf.read(d + 'o.wav')[0][:n]
    k = 480
    E = lambda z: np.sqrt((z[:n // k * k] ** 2).reshape(-1, k).mean(1))
    L = db(E(c))
    s1, s0 = minimum_filter1d((L > -32).astype(int), 15) > 0, maximum_filter1d((L > -45).astype(int), 161) == 0
    q = db(E(o)) - db(E(m))
    check(abs(np.median(q[s1]) + 12) < .5 and abs(np.median(q[s0])) < .5,
        'music steps back by %.1f dB while somebody speaks, %.1f in pauses' % (np.median(q[s1]), np.median(q[s0])))
    z = np.r_[r.normal(size=int(.3 * SR)) * 1e-4, np.sin(np.arange(4800) * .3) * .5]
    save(d + 'a.wav', z)
    check(abs(attack(d + 'a.wav') - .3) < .005,
        'hard part of a sound begins at %.0f ms (true 300)' % (1000 * attack(d + 'a.wav')))
    import cv2
    ff('-f', 'lavfi', '-i', 'color=red:s=320x180:d=2:r=24', '-f', 'lavfi', '-i', 'color=lime:s=320x180:d=1:r=24',
        '-f', 'lavfi', '-i', 'color=blue:s=320x180:d=1:r=24', '-filter_complex', '[0][1][2]concat=n=3', '-c:v',
        'libx264', d + 'f.mp4')
    strip(d + 'f.mp4', d + 's.png')
    p = cv2.imread(d + 's.png')[60]
    check(p[300].argmax() == 2 and p[900].argmax() == 1 and p[1300].argmax() == 0 and len(p) == 1440,
        'strip: red half, green quarter, blue quarter')
    b = r.normal(size=SR * 2) * 2e-4
    b[SR:SR + 240] += np.hanning(240) * .5 * np.sin(np.arange(240) * .2)
    save(d + 'l.wav', b)
    for af, want in (('afftdn=nr=12:nf=-50', 1200),
        ('apad=pad_len=1200,afftdn=nr=12:nf=-50,atrim=start_sample=1200,asetpts=N/SR/TB', 0),
        ('alimiter=limit=0.89:level=disabled', 239), ('alimiter=limit=0.89:level=disabled:latency=1', 0)):
        ff('-i', d + 'l.wav', '-af', af, d + 'l2.wav')
        y = sf.read(d + 'l2.wav')[0]
        j = int(np.argmax(np.abs(y))) - int(np.argmax(np.abs(b)))
        check(abs(j - want) < 30 and len(y) == len(b), 'ffmpeg %s: %d samples late' % (af[:60], j))
    if not bad:
        shutil.rmtree(d, ignore_errors=True)
    print('ALL RIGHT' if not bad else '%d WRONG: %s' % (len(bad), '; '.join(bad)))
    sys.exit(bool(bad))


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('what', choices='strip colour sync clean loop duck attack look test'.split())
    a.add_argument('files', nargs='*')
    [a.add_argument('--' + n, type=float, default=v) for n, v in (('at', 1.0), ('in_b', None), ('most', 20.0),
            ('low', 70.0), ('by', 12.0))]
    a.add_argument('--patches')
    a.add_argument('--patches_b')
    q = a.parse_args()
    F = q.files
    if q.what == 'strip':
        strip(F[0], F[1], *F[2:3])
    elif q.what == 'colour':
        colour(*F[:3], q.at, q.in_b, q.patches, q.patches_b)
    elif q.what == 'sync':
        o, s = sync(sound(F[0], 8000), sound(F[1], 8000))
        print('%s starts %+.3f s %s %s; sure %.2f%s' % (os.path.basename(F[1]), abs(o),
                'later than' if o >= 0 else 'earlier than', os.path.basename(F[0]), s,
                '' if s >= .3 else ': NOT the same moment, or too much noise'))
    elif q.what == 'clean':
        x = sound(F[0], SR, 2)
        y, l = clean(x, q.most, q.low)
        save(F[1], y)
        u, v = (db(np.percentile(np.sqrt(np.maximum(uniform_filter1d(z.mean(1) ** 2, 2400), 0)), 10)) for z in (x, y))
        print('hum at %s Hz; quietest tenth %.1f -> %.1f dB; %s%s' % (l or 'no', u, v, F[1],
                '\nIt was clean enough already (below -50 dB): cleaning always changes the voice a little, better '
                'take the original'
                if u < -50 and not l else ''))
    elif q.what == 'loop':
        x, sr = sf.read(F[0], always_2d=True)
        y = loop(S.resample_poly(x, SR, sr) if sr != SR else x, float(F[2]))
        k = seam(y.mean(1))
        ok = k[0] < 3 and k[1] < 1.5 and k[2] < 6
        save(F[1], y) if ok else None
        print('%.3f s, click %.1f (limit 3), level %.1f dB (1.5), tones %.1f dB (6): %s' % (len(y) / SR, *k,
                'no seam, ' + F[1] if ok
                else 'NO good place found, nothing written: other length, or cut a ticking sound on a tick'))
        sys.exit(not ok)
    elif q.what == 'duck':
        duck(F[0], F[1], F[2], q.by)
        print(F[2])
    elif q.what == 'attack':
        [print('%6.0f ms  %s' % (1000 * attack(p), p)) for p in F]
    elif q.what == 'look':
        look(F[0])
    else:
        test()
