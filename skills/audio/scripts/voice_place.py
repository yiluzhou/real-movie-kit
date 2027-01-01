"""Puts a dry voice into a real place: the next room behind a closed door, a telephone, a hall, a bathroom, a car, a
yard, a loudspeaker in a station.

For a line somebody says IN the film (a call from the kitchen); the narrator stays dry and close.

    python kit.py run voice_place VOICE.wav OUT.wav --place door [--far 3] [--voice raised] [--true]
    python kit.py run voice_place VOICE.wav FOLDER --try door,phone,hall    one file per place, all equally loud: choose
                                                                            by ear
    python kit.py run voice_place list                                      the places; --test: 60 s

    --far     metres between us and the voice (behind a door: between us and the door)
    --true    keeps the true loudness (a voice behind a door IS 23 dB quieter than at 1 m); without it the result is as
              loud as the dry voice
    --voice   normal, raised, loud, shout (6, 13, 20 dB more): only for the numbers. Whoever calls through a door has to
              be RECORDED calling; a quiet voice made louder stays a quiet voice

How: no echo effect, but the place itself. Size and walls of the room give its reverberation (Eyring), the first
reflections come from mirrored sources, the later ones as a decaying noise of exactly the energy a room of that size
holds. A door takes away what doors take away in each octave, and what arrives at the door is already the sound of the
OTHER room: that is why a voice from the next room sounds far, not only dull.

Printed: reverberation in seconds; direct sound against room; how dull it got (1 to 4 kHz against 250 to 500 Hz);
loudness against the dry voice at 1 m; STI = how much of the words somebody understands who stands there in a quiet
house: above .60 easily, .45 to .60 with attention, below .45 the viewer needs the words in another way (caption,
somebody who repeats them), below .30 only a murmur. Example: through a door with a normal voice .10, called loudly .45.

Input: a recording WITHOUT a room. Then place it left or right and mix it; the bed of OUR room runs on under it. Limits:
the losses of doors and glass are from a usual textbook table, written down from memory and not measured; the walls are
estimates, set so that the reverberation is what such places usually have (living room .5 s, school hall 1.5, church 4).

Idea: "medium and space" of cinecode (MIT, https://github.com/sarpstar/cinecode); that one adds a few fixed echoes, the
rooms, doors and numbers here are our own.
"""


# kit: runs=python card=no test=self:--test from=cinecode

import sys, os, numpy as np, soundfile as sf
from scipy import signal as S, fft as Q

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

# what the air itself swallows, per metre; ROUND: a mouth sends twice as much forwards as on average, so the room gets
# half
SR, C = 48000, 343.0
F = np.array([125, 250, 500, 1000, 2000, 4000, 8000.])
AIR = np.array([.0005, .001, .002, .005, .010, .030, .100]) / 4.343
ROUND = .5 ** .5
WALL = dict(home=[.12, .13, .16, .19, .21, .23, .26], bare=[.10, .08, .07, .07, .08, .09, .11],
    tiles=[.09, .08, .08, .09, .10, .10, .12], hall=[.16, .16, .17, .18, .19, .20, .24],
    stone=[.08, .09, .10, .11, .12, .13, .15], car=[.35, .45, .55, .62, .66, .70, .72])
# decibels: hollow American room door with a gap below; heavy sealed door; single window pane
LOSS = dict(door=[14, 19, 23, 18, 17, 21, 24], solid=[29, 31, 31, 31, 39, 43, 45], glass=[18, 21, 26, 31, 33, 22, 30])
#           what one says about it                                             room (m)          walls    far  more
PLACES = dict(
    door=('next room, ordinary hollow room door shut',                         (4.2, 5.2, 2.44), 'home', 2.5, dict(behind=((3.6, 4.0, 2.44), 'home', 2.2, 'door', .18))),
    solid=('next room, heavy front door shut',                                 (4.2, 5.2, 2.44), 'home', 2.5, dict(behind=((3.6, 4.0, 2.44), 'home', 2.2, 'solid', .18))),
    window=('somebody outside, window shut',                                   (4.2, 5.2, 2.44), 'home', 2.0, dict(behind=(None, None, 5.0, 'glass', .31))),
    room=('across a furnished living room',                                    (4.2, 5.2, 2.44), 'home', 3.0, {}),
    empty=('empty room, bare walls',                                           (4.2, 5.2, 2.44), 'bare', 3.0, {}),
    bath=('tiled bathroom',                                                    (2.0, 2.6, 2.44), 'tiles', 1.2, {}),
    hall=('school hall, large lobby',                                          (14, 22, 7), 'hall', 9.0, {}),
    church=('stone church',                                                    (16, 38, 15), 'stone', 12.0, {}),
    car=('inside a car',                                                       (1.45, 2.4, 1.2), 'car', .8, {}),
    yard=('outside, the wall of a house 9 m behind',                           None, None, 6.0, {}),
    phone=('on the telephone, at our ear',                                     None, None, 0.0, dict(line=(300, 3400))),
    speaker=('phone on the table, loudspeaker on',                             (4.2, 5.2, 2.44), 'home', 1.0, dict(line=(300, 3400), box=(550, 5000))),
    station=('announcement over three horns in a large hall',                  (24, 60, 12), 'hall', 9.0, dict(box=(380, 4500), horns=(9, 21, 34))))


def shares(n):
    """how much each of the seven octaves takes of every tone; together always 1"""
    f = np.log2(np.maximum(np.fft.rfftfreq(n, 1 / SR), 1) / F[0])
    W = np.sin(np.maximum(0, 1 - np.abs(f[None] - np.arange(7)[:, None])) * np.pi / 2) ** 2
    W[0][f < 0] = 1
    W[6][f > 6] = 1
    return W


# seven octaves that add up to x again
def split(x):
    return Q.irfft(Q.rfft(x)[None] * shares(len(x)), len(x), axis=1, workers=4)


def fir(db):
    """the filter of a door: seven numbers in decibels, without ringing before the sound"""
    # smallest-delay phase
    n = 8192
    f = np.log2(np.maximum(np.fft.rfftfreq(n, 1 / SR), 1) / F[0])
    L = np.interp(f, np.arange(7), -np.asarray(db, float)) / 20 * np.log(10)
    full = np.r_[L, L[-2:0:-1]]
    c = np.fft.ifft(full).real
    c[1:n // 2] *= 2
    c[n // 2 + 1:] = 0
    return np.fft.ifft(np.exp(np.fft.fft(c))).real[:2048]


def decay(room, wall):
    """seconds until the sound has fallen by 60 dB, in each octave (Eyring, with the air)"""
    a, b, c = room
    V, A = a * b * c, 2 * (a * b + b * c + a * c)
    return .161 * V / (-A * np.log(1 - np.array(WALL[wall])) + 4 * AIR * V)


def answer(room, wall, far, seed=1):
    """What two microphones (17 cm apart, looking at the voice) hear of one clap at `far` metres that is 1 loud at 1
    m. room None = outside: ground, and a wall 9 m behind."""
    far = max(far, .3)
    if room is None:
        n = int((far + 26) / C * SR) + 400
        h = np.zeros((n, 2))
        for d, k in ((far, 1.0), (np.hypot(far, 3.0), .45), (far + 18.0, .5)):
            for s in (0, 1):
                h[int(d / C * SR) + 40 * (k < 1) * s, s] += k / d
        return h
    R = np.array(room, float)
    m = R * [.42, .5, 0] + [0, -.38 * min(far, R[1]), 1.5 if R[2] > 1.6 else .8 * R[2]]
    m[1] = max(m[1], .3)
    src = m + [0, 0, 0]
    src[1] = m[1] + far
    if src[1] > R[1] - .2:
        k = np.sqrt(max(0, far ** 2 - (R[1] - .2 - m[1]) ** 2))
        src[1] = R[1] - .2
        src[0] = np.clip(m[0] + k, .2, R[0] - .2)
    src[2] = min(m[2] + .08, R[2] - .1)
    return between(room, wall, src, m, seed=seed)


def between(room, wall, src, m, right=(1, 0, 0), seed=1):
    """the same for any two places in a room (metres from its corner). right: where the right microphone lies, seen from
    the middle between both. Used by mixlib.place"""
    g = np.random.default_rng(seed)
    R, src, m, right = (np.array(q, float) for q in (room, src, m, right))
    T = decay(room, wall)
    V = R.prod()
    mix = max(.024, .0024 * np.sqrt(V))
    reach = mix * C
    far = np.linalg.norm(src - m)
    reach = max(reach, far * 1.02)
    N = np.ceil(reach / (2 * R)).astype(int) + 1
    q = np.stack(np.meshgrid(*[np.arange(-k, k + 1) for k in N], indexing='ij'), -1).reshape(-1, 3)
    n = Q.next_fast_len(int(min(T.max() * 1.15, 7) * SR) + int(reach / C * SR), True)
    B = np.zeros((7, n, 2))
    refl = np.sqrt(1 - np.array(WALL[wall]))
    for p in np.ndindex(2, 2, 2):  # early: every mirrored source that lies nearer than `reach`
        p = np.array(p)
        at = (1 - 2 * p) * src + 2 * q * R
        hits = np.abs(q - p).sum(1) + np.abs(q).sum(1)
        for s in (0, 1):
            d = np.linalg.norm(at - m - (-.085, .085)[s] * right, axis=1)
            ok = d < reach
            i = np.round(d[ok] / C * SR).astype(int)
            for b in range(7):
                np.add.at(B[b, :, s], i,
                    np.where(hits[ok] > 0, ROUND, 1) * refl[b] ** hits[ok] / d[ok] * np.exp(-AIR[b] * d[ok] / 2))
    W = shares(n)[:, :, None]
    early = Q.irfft((Q.rfft(B, axis=1, workers=4) * W).sum(0), n, axis=0, workers=4)
    # late: noise with the energy of the room; low tones alike at both microphones
    t = np.arange(n) / SR
    e = ROUND * np.sqrt(4 * np.pi * C / (V * SR) * np.exp(-13.816 * t[None] / T[:, None]))
    e[:, :int(reach / C * SR)] = 0
    k = np.array([1, .8, .4, 0, 0, 0, 0])[:, None]
    same = split(g.standard_normal(n)) * k * e
    return early + np.stack([(split(g.standard_normal(n)) * np.sqrt(1 - k ** 2) * e + same).sum(0) for _ in (0, 1)],
        1)


def telephone(x, lo, hi):
    """8000 numbers a second, 8 bits each, as a telephone line sends them"""
    y = S.sosfiltfilt(S.butter(5, (lo, hi), 'band', fs=SR, output='sos'), x)
    k = np.abs(y).max() + 1e-9
    e = S.sosfilt(S.butter(1, 6, fs=SR, output='sos'), np.abs(y / k))
    y = y / k * (.12 / (np.maximum(e, 0) + .06)) ** .35
    y = S.resample_poly(y, 1, 6)
    y /= np.abs(y).max() + 1e-9
    u = np.sign(y) * np.log1p(255 * np.abs(y)) / np.log(256)
    u = np.round(u * 127) / 127
    y = S.resample_poly(np.sign(u) * (256 ** np.abs(u) - 1) / 255, 6, 1)[:len(x)]
    return np.pad(y, (0, len(x) - len(y))) * k


def chain(place, far=None):
    """the one answer of the whole way (rooms, door), and what the listener's room does"""
    name, room, wall, d, more = PLACES[place]
    d = d if far is None else far
    if place == 'phone':
        h = np.zeros((SR // 10, 2))
        h[0] = 1
        return h
    if 'horns' in more:
        hs = [answer(room, wall, q, 5 + i) for i, q in enumerate(more['horns'])]
        n = max(len(h) for h in hs)
        return sum(np.pad(h, ((0, n - len(h)), (0, 0))) for h in hs)
    h = answer(room, wall, d)
    # area: 1.6 m2 of door send the sound on (window 1.2 m2)
    if 'behind' in more:
        r2, w2, d2, what, area = more['behind']
        a = S.fftconvolve(answer(r2, w2, d2, 9)[:, 0], fir(LOSS[what])) * area
        h = np.stack([S.fftconvolve(a, h[:, s]) for s in (0, 1)], 1)
    return h


def speak(x, place, far=None):
    more = PLACES[place][4]
    y = x
    if 'line' in more:
        y = telephone(y, *more['line'])
    if 'box' in more:
        y = S.sosfilt(S.butter(2, more['box'], 'band', fs=SR, output='sos'), y)
        k = np.abs(y).max() + 1e-9
        y = np.tanh(y / k * 1.8) * k / 1.8
    h = chain(place, far)
    return np.stack([S.fftconvolve(y, h[:, s]) for s in (0, 1)], 1), h, y


def lufs(x):
    x = x if x.ndim > 1 else x[:, None]
    y = S.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x,
        axis=0)
    y = S.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], y, axis=0)
    n, k = int(.4 * SR), int(.1 * SR)
    y = np.pad(y, ((0, max(0, n - len(y))), (0, 0)))
    c = np.r_[0, np.cumsum((y ** 2).sum(1))]
    P = (c[n::k] - c[:-n:k][:len(c[n::k])]) / n
    # one track comes out of both loudspeakers
    if x.shape[1] == 1:
        P = P * 2
    L = lambda q: -.691 + 10 * np.log10(np.maximum(q, 1e-12))
    g = P[L(P) > -70]
    g = g[L(g) > L(g.mean()) - 10] if len(g) else g
    return float(L(g.mean())) if len(g) else -99.


def sti(h, snr=None):
    """Speech transmission index out of the answer of a place (Schroeder's way, weights of IEC 60268-16 for a man's
    voice). snr: voice above noise in each octave"""
    h = np.r_[np.zeros(SR // 10), h, np.zeros(SR // 10)]
    M = np.array([.63, .8, 1, 1.25, 1.6, 2, 2.5, 3.15, 4, 5, 6.3, 8, 10, 12.5])
    a, b = np.array([.085, .127, .230, .233, .309, .224, .173]), np.array([.085, .078, .065, .011, .047, .095])
    n = len(h)
    t = np.arange(n) / SR
    k = 48
    E = split(h) ** 2
    E = np.add.reduceat(E, np.arange(0, n, k), axis=1)
    t = t[::k]
    m = np.abs(E @ np.exp(-2j * np.pi * np.outer(t, M))) / (E.sum(1, keepdims=True) + 1e-30)
    if snr is not None:
        m = m / (1 + 10 ** (-np.asarray(snr)[:, None] / 10))
    s = np.clip((10 * np.log10(np.clip(m, 1e-6, 1 - 1e-6) / (1 - np.clip(m, 1e-6, 1 - 1e-6))) + 15) / 30, 0,
        1).mean(1)
    return float(np.clip((a * s).sum() - (b * np.sqrt(s[:-1] * s[1:])).sum(), 0, 1))


def rt(h):
    """reverberation measured in the finished answer: slope between -5 and -25 dB, middle octaves"""
    out = []
    for q in split(h)[2:5]:
        e = np.cumsum(q[::-1] ** 2)[::-1]
        L = 10 * np.log10(e / e[0] + 1e-15)
        i, j = np.argmax(L < -5), np.argmax(L < -25)
        out.append(np.polyfit(np.arange(i, j) / SR, L[i:j], 1)[0] if j > i + 9 else -1e9)
    return float(np.mean([-60 / q for q in out]))


def report(x, h, y, place, effort=0):
    """what somebody hears who stands there: level of every octave at the ear against the dry voice at 1 m"""
    band = lambda q: 10 * np.log10((split(q) ** 2).sum(1) + 1e-20)
    clap = np.zeros(len(h))
    clap[0] = 1
    v = band(x)
    change = band(y) - v + band(h[:, 0]) - band(clap)
    A = np.array([-16.1, -8.6, -3.2, 0, 1.2, 1.0, -1.1])
    total = lambda q: 10 * np.log10((10 ** ((q + A) / 10)).sum())
    # a normal voice: 60 dB(A) at 1 m; a quiet house: noise curve NC-30
    level = v + change - total(v) + 60 + effort
    quiet = np.array([48, 41, 35, 31, 29, 28, 27.])
    more = PLACES[place][4]
    # the telephone is held at the ear
    if place == 'phone':
        level = np.where((F >= 300) & (F <= 3400), 65, 20)
    i = int(np.argmax(np.abs(h[:, 0]) > .4 * np.abs(h[:, 0]).max()))
    d, r = (h[max(0, i - 24):i + 120, 0] ** 2).sum(), (h[i + 120:, 0] ** 2).sum() + 1e-20
    dry = PLACES[place][1] is None
    return dict(rt=0. if dry else rt(h[:, 0]),
        direct=None if dry or 'behind' in more or 'horns' in more else 10 * np.log10(d / r),
        dull=float(change[1:3].mean() - change[3:6].mean()),
        loss=0. if place == 'phone' else total(v + change) - total(v), sti=sti(h[:, 0], level - quiet))


def load(p):
    x, sr = sf.read(p, always_2d=True)
    x = x.mean(1)
    return x if sr == SR else S.resample_poly(x, SR // np.gcd(SR, sr), sr // np.gcd(SR, sr))


def make(x, place, out, far=None, true=False, effort=0):
    z, h, y = speak(x, place, far)
    r = report(x, h, y, place, effort)
    want = lufs(x) + (r['loss'] if true else 0)
    z = z * 10 ** ((want - lufs(z)) / 20)
    k = np.abs(z).max()
    z = z * min(1, .89 / k)
    sf.write(out, z.astype(np.float32), SR, subtype='PCM_24')
    w = r['sti']
    print(
        '%-8s %-52s  reverb %4.2f s  voice against room %s  duller by %5.1f dB  loudness %6.1f dB  STI %.2f %s' % (
            place, PLACES[place][0], r['rt'], '   --   ' if r['direct'] is None else '%+5.1f dB' % r['direct'],
            r['dull'], r['loss'], w,
            'easy' if w >= .6 else 'with attention' if w >= .45 else 'NEEDS HELP: say the words another way too'
            if w >= .3 else 'A MURMUR'))
    return r


def test():
    bad = []
    ok = lambda n, a, b, tol: (print('TEST %s %-68s %8.2f  wanted %8.2f' % ('BAD' if abs(a - b) > tol else 'ok ', n, a, b)),
        bad.append(n) if abs(a - b) > tol else 0)
    g = np.random.default_rng(3)
    for p in ('room', 'bath', 'hall', 'church'):
        _, room, wall, far, _ = PLACES[p]
        h = answer(room, wall, far)[:, 0]
        T = decay(room, wall)
        ok(p + ': reverberation in seconds, against Eyring', rt(h), T[2:5].mean(), .13 * T[2:5].mean())
        i = int(np.argmax(np.abs(h) > .4 / far))
        ok(p + ': the voice arrives after so many ms', i / SR * 1000, far / C * 1000, .5)
        t0 = (i + 150) / SR
        ok(p + ': energy of the room after the first 3 ms, dB', 10 * np.log10((h[i + 150:] ** 2).sum()),
            10 * np.log10(
                (shares(9600).mean(1) * 2 * np.pi * C / np.prod(room) * T / 13.816 * np.exp(-13.816 * t0 / T)).sum()),
            2.0)
    n = g.standard_normal(SR * 4)
    f = fir(LOSS['door'])
    a, b = (10 * np.log10((split(q) ** 2).sum(1)) for q in (S.fftconvolve(n, f), n))
    [ok('door, octave %d Hz: dB taken away' % F[k], b[k] - a[k], LOSS['door'][k], 1.3) for k in range(7)]
    y = telephone(n, 300, 3400)
    fr, P = S.welch(y, SR, nperseg=4096)
    P = 10 * np.log10(P)
    mid = P[(fr > 500) & (fr < 3000)].mean()
    ok('telephone: 100 Hz below the voice band, at least 30 dB', min(30, mid - P[(fr > 60) & (fr < 140)].mean()), 30,
        .1)
    ok('telephone: 6 kHz, at least 30 dB', min(30, mid - P[(fr > 5500) & (fr < 6500)].mean()), 30, .1)
    T = 1.5
    t = np.arange(int(3 * SR)) / SR
    h = g.standard_normal(len(t)) * np.exp(-6.908 * t / T)
    M = np.array([.63, .8, 1, 1.25, 1.6, 2, 2.5, 3.15, 4, 5, 6.3, 8, 10, 12.5])
    m = 1 / np.sqrt(1 + (2 * np.pi * M * T / 13.816) ** 2)
    s = np.clip((10 * np.log10(m / (1 - m)) + 15) / 30, 0, 1).mean()
    ok('STI of a pure decay of 1.5 s, against the formula', sti(h), s, .02)
    ok('STI without any room', sti(np.eye(1, 4800)[0]), 1.0, .01)
    ok('STI when noise is as loud as the voice', sti(np.eye(1, 4800)[0], np.zeros(7)), .5, .01)
    v = np.zeros(SR * 3)
    v[SR // 2:SR * 2] = S.sosfilt(S.butter(2, (120, 6000), 'band', fs=SR, output='sos'),
        n[:SR * 3 // 2]) * (.5 + .5 * np.sin(np.arange(SR * 3 // 2) / SR * 25)) * .1
    R = {p: speak(v, p) for p in PLACES}
    [ok(p + ': finite, both sides alike within 3 dB',
            float(np.isfinite(R[p][0]).all()) * (
                abs(10 * np.log10((R[p][0][:, 0] ** 2).sum() / (R[p][0][:, 1] ** 2).sum())) < 3), 1,
            .1) for p in PLACES]
    q = {p: report(v, R[p][1], R[p][2], p) for p in PLACES}
    ok('yard, 6 m: quieter than at 1 m by, dB', q['yard']['loss'], 10 * np.log10(1 / 36 + .45 ** 2 / 45 + .25 / 576),
        1.5)
    one = np.zeros((SR // 10, 2))
    one[0] = 1
    z = report(v, one, v, 'room')
    ok('no way at all: loudness unchanged', z['loss'], 0, .1)
    ok('no way at all: not duller', z['dull'], 0, .1)
    ok('living room: energy of voice and room together, dB', q['room']['loss'],
        10 * np.log10(1 / 9
            + (2 * np.pi * C / np.prod(PLACES['room'][1]) * decay(PLACES['room'][1], 'home') / 13.816)[2:5].mean()),
        2.5)
    ok('order: car, room, hall, church lose words one after the other',
        float(q['car']['sti'] > q['room']['sti'] > q['hall']['sti'] > q['church']['sti']), 1, .1)
    ok('order: hollow door better than the heavy one', float(q['door']['sti'] > q['solid']['sti']), 1, .1)
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    return bool(bad)


if __name__ == '__main__':
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if not a:
        sys.exit(__doc__)
    if a[0] == '--test':
        sys.exit(test())
    if a[0] == 'list':
        [print('  %-8s %-52s usual distance %g m' % (p, q[0], q[3])) for p, q in PLACES.items()]
        sys.exit()
    x = load(a[0])
    far = float(opt('--far')) if '--far' in a else None
    eff = dict(normal=0, raised=6, loud=13, shout=20)[opt('--voice', 'normal')]
    if '--try' in a:
        os.makedirs(a[1], exist_ok=True)
        [make(x, p, os.path.join(a[1], '%d_%s.wav' % (i, p)), far, False,
                eff) for i, p in enumerate(opt('--try').split(','), 1)]
    else:
        make(x, opt('--place', 'door'), a[1], far, '--true' in a, eff)
