"""Clears the way for a voice in the music under it: while somebody speaks, only those tones of the music step back that
cover the voice.

The music keeps its bass and its sparkle and need not be turned down as a whole.

    python kit.py run carve VOICE.wav MUSIC.wav OUT.wav [--depth 7] [--duck 2] [--clear 6]
        OUT = the music alone, as long as MUSIC; mix it with the voice as before. A few seconds for a minute
    python kit.py run carve --test

    --clear   how many dB the voice shall stand above the music in every region it uses (6 = easy to follow, 9 = for
              older ears and phones)
    --depth   a region steps back by at most so many dB
    --duck    the whole music steps back by so many dB while somebody speaks

Glides down in 0.08 s (a little before the word) and back in 0.4 s, so nothing pumps. Both files as they stand in the
mix: same start, true levels (first set the volumes, then this). Listen to the result on a phone and with headphones:
numbers say that the voice is free, not that the music still sounds good.

Idea: "carve" of HyperFrames by HeyGen (Apache 2.0); measuring and code are our own.
"""

# kit: runs=python card=no test=self:--test from=hyperframes

import sys, os, numpy as np, soundfile as sf
from scipy import signal as S
from scipy.ndimage import maximum_filter1d, uniform_filter1d

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

N, HOP = 2048, 512
EDGE = np.array([150, 300, 500, 800, 1250, 2000, 3150, 5000, 8000.])


def regions(sr):
    """smooth weights: every tone belongs to its regions, no hard edges"""
    f = np.log2(np.maximum(np.fft.rfftfreq(N, 1 / sr), 20))
    c = np.log2(np.sqrt(EDGE[:-1] * EDGE[1:]))
    W = np.maximum(0, 1 - np.abs(f[None] - c[:, None]) / np.diff(c).mean())
    return W


def carve(voice, music, sr, depth=7.0, duck=2.0, clear=6.0):
    v = voice.mean(1) if voice.ndim > 1 else voice
    m = music if music.ndim > 1 else music[:, None]
    n = len(m)
    v = np.pad(v, (0, max(0, n - len(v))))[:n]
    W = regions(sr)
    st = lambda x: S.stft(x, sr, nperseg=N, noverlap=N - HOP)[2]
    Z = st(v)
    P = np.abs(Z) ** 2
    M = [st(m[:, c]) for c in range(m.shape[1])]
    Q = np.mean([np.abs(q) ** 2 for q in M], 0)
    db = lambda x: 10 * np.log10(np.maximum(x, 1e-12))
    w = 5
    Lv, Lm = db(uniform_filter1d(W @ P, w, axis=1)), db(uniform_filter1d(W @ Q, 15, axis=1))
    all_ = db(uniform_filter1d(P.sum(0), w))
    talk = all_ > max(np.percentile(all_, 95) - 32, -75)
    used = talk[None] & (Lv > np.max(Lv, 0) - 26)
    want = np.where(used, np.clip(clear - (Lv - Lm), 0, depth), 0) + duck * talk[None]
    k = sr / HOP
    g = maximum_filter1d(want, max(1, int(.10 * k)) * 2 + 1, axis=1)
    up, dn = np.exp(-1 / (.08 * k / 2.3)), np.exp(-1 / (.4 * k / 2.3))
    y = np.zeros_like(g)
    s = g[:, 0]
    for t in range(g.shape[1]):
        a = np.where(g[:, t] > s, up, dn)
        s = a * s + (1 - a) * g[:, t]
        y[:, t] = s
    gain = 10 ** (-(W.T @ y) / 20)
    lost = W.sum(0) < 1
    base = 10 ** (-(1 - np.clip(W.sum(0), 0, 1))[:, None] * (y.min(0) if duck else 0) / 20)
    gain = gain * base
    out = np.stack([S.istft(q * gain, sr, nperseg=N, noverlap=N - HOP)[1][:n] for q in M], 1)
    out = np.pad(out, ((0, n - len(out)), (0, 0)))
    after = db(uniform_filter1d(W @ (Q * gain ** 2), 15, axis=1))
    return out, dict(talk=float(talk.mean()), before=float((Lv - Lm)[used].mean()) if used.any() else 0,
        after=float((Lv - after)[used].mean()) if used.any() else 0,
        covered=float(((Lv - Lm)[used] < clear).mean()) if used.any() else 0,
        still=float(((Lv - after)[used] < clear - .5).mean()) if used.any() else 0, deepest=float(y.max()))


def test():
    sr = 48000
    g = np.random.default_rng(3)
    t = np.arange(sr * 8) / sr
    pink = np.cumsum(g.standard_normal((len(t), 2)), 0)
    b, a = S.butter(2, 60 / (sr / 2), 'high')
    pink = S.lfilter(b, a, pink, axis=0)
    pink = pink + .5 * S.lfilter(*S.butter(2, (300 / (sr / 2), 6000 / (sr / 2)), 'band'),
        g.standard_normal((len(t), 2)), axis=0) * pink.std()
    pink *= .06 / pink.std()
    env = ((t % 4 > 1) & (t % 4 < 3)) * (.6 + .4 * np.sin(2 * np.pi * 4 * t))
    saw = S.sawtooth(2 * np.pi * 190 * t)
    v = sum(S.lfilter(*S.butter(2, (f * .85 / (sr / 2), f * 1.15 / (sr / 2)), 'band'), saw) * q for f, q in ((600, 1),
            (1500, .6), (2600, .4))) * env
    v *= .07 / v[env > 0].std()
    o, r = carve(v, pink, sr)
    ok = True
    quiet = (t % 4 > 3.7) | (t % 4 < .7)
    quiet &= (t > .3) & (t < 7.7)
    low = lambda x: S.lfilter(*S.butter(4, 110 / (sr / 2)), x, axis=0)
    talk = (t % 4 > 1.4) & (t % 4 < 2.8)
    rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)
    q = [('voice stands %.1f dB above the music in its regions, before %.1f' % (r['after'], r['before']),
            r['after'] > r['before'] + 3),
        ('nothing touched in the pauses: %.2f dB' % (rms(o[quiet]) - rms(pink[quiet])),
            abs(rms(o[quiet]) - rms(pink[quiet])) < .6),
        ('the bass steps back by the duck only: %.1f dB' % (rms(low(o)[talk]) - rms(low(pink)[talk])),
            -3.2 < rms(low(o)[talk]) - rms(low(pink)[talk]) < -.5),
        ('no region deeper than asked: %.1f dB' % r['deepest'], r['deepest'] <= 9.05),
        ('nothing jumps: largest step %.3f, in the music itself %.3f' % (np.abs(np.diff(o, axis=0)).max(),
                np.abs(np.diff(pink, axis=0)).max()),
            np.abs(np.diff(o, axis=0)).max() < 1.1 * np.abs(np.diff(pink, axis=0)).max())]
    for m, c in q:
        print('TEST', 'ok ' if c else 'BAD', m)
        ok &= bool(c)
    print('ALL RIGHT' if ok else 'WRONG: see BAD above')
    sys.exit(not ok)


if __name__ == '__main__':
    A = sys.argv[1:]
    opt = lambda n, d: float(A[A.index(n) + 1]) if n in A else d
    if '--test' in A:
        test()
    if len(A) < 3:
        sys.exit(__doc__)
    v, a = sf.read(A[0], always_2d=True)
    m, b = sf.read(A[1], always_2d=True)
    if a != b:
        v = S.resample_poly(v, b, a, axis=0)
    o, r = carve(v, m, b, opt('--depth', 7), opt('--duck', 2), opt('--clear', 6))
    sf.write(A[2], o, b, subtype='PCM_24')
    print('somebody speaks %.0f %% of the time; before, music covered %.0f %% of the voice\'s regions, now %.0f %%; '
        'the voice stands %.1f dB above it instead of %.1f; deepest dip %.1f dB -> %s' % (
            100 * r['talk'], 100 * r['covered'], 100 * r['still'], r['after'], r['before'], r['deepest'], A[2]))
