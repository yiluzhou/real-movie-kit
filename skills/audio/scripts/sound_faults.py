"""Finds faults in a finished sound file and says when they happen: clicks, holes, missing highs, mains hum.

    python kit.py run sound_faults FILE [FILE ...]             WAV, FLAC, OGG; about 5 s for four minutes of sound

For whoever cannot listen, and for what nobody hears any more at the hundredth time. A hit is a place to listen to, not
a proof: a dry stroke on wood can look like a click. Cause of most clicks: a sound that starts or ends without a fade;
every sound gets 5 ms at both ends. Look at the picture of the sound as well (sound_card zoom): it shows cut highs and
seams. Exit code 1 if something was found.
"""

# kit: runs=python card=no test=test_sound_faults

import sys
import numpy as np, soundfile as sf
from scipy import signal as s, ndimage as ni
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


def runs(q, least):
    """Stretches where q is true for at least `least` elements: [(from, to)]."""
    e = np.flatnonzero(np.diff(np.r_[0, np.asarray(q, int), 0]))
    return [(a, b) for a, b in zip(e[::2], e[1::2]) if b - a >= least]


def clicks(x, sr):
    """One or two samples that jump out of a smooth surrounding: the bend of the curve against the strongest bends in
    the 12 ms before and after."""
    d = np.abs(np.diff(x, 3, axis=0)).max(1)
    w = int(.012 * sr)
    g = int(.0004 * sr)
    before = ni.maximum_filter1d(d, w, origin=0)
    hit = []
    for i in np.flatnonzero((d == ni.maximum_filter1d(d, 2 * g + 1)) & (d > .02)):
        a, b = d[max(0, i - w):max(0, i - g)], d[i + g:i + w]
        if len(a) and len(b) and d[i] > 12 * max(a.max(), b.max(), 1e-4):
            hit.append(((i + 1) / sr, d[i] / max(a.max(), b.max(), 1e-4)))
    return hit


def holes(x, sr):
    """Nothing at all for more than 25 ms in the middle of the sound."""
    k = int(.005 * sr)
    p = np.sqrt(np.maximum(ni.uniform_filter1d((x ** 2).max(1), k), 0))
    loud = np.flatnonzero(p > 1e-3)
    if not len(loud):
        return []
    return [(a / sr, b / sr) for a, b in runs(p < 1e-5, int(.025 * sr)) if a > loud[0] and b < loud[-1]]


def highs(m, sr):
    """Seconds in which 9 to 15 kHz are gone although the middle goes on: a piece that was squeezed or filtered."""
    f, t, z = s.stft(m, sr, nperseg=4096, noverlap=2048)
    P = np.abs(z) ** 2
    band = lambda a, b: 10 * np.log10(P[(f > a) & (f < b)].mean(0) + 1e-14)
    mid, hi = band(1000, 4000), band(9000, 15000)
    on = mid > -85
    q = ni.median_filter(hi - mid, 23)
    if on.sum() < 20:
        return []
    return [(t[a], t[min(b, len(t) - 1)]) for a, b in runs(on & (q < np.median(q[on]) - 25) & (q < -40),
            int(1.0 * sr / 2048))]


def hum(m, sr):
    """A thin steady line exactly at 50 or 60 Hz or their multiples. Notes lie beside these numbers (G is 49.0 Hz, B
    61.7), so the top of the line is measured to a tenth of a hertz. Under loud bass it is not found, nor heard."""
    n = 2 * sr
    f, t, z = s.stft(m, sr, nperseg=n, noverlap=n - int(.25 * sr), window='blackmanharris', boundary=None,
        padded=False)
    L = 20 * np.log10(np.abs(z) + 1e-9)
    out = []
    for f0 in (50, 60, 100, 120, 150, 180, 240, 300):
        i = np.flatnonzero(np.abs(f - f0) < 2.6)
        W = L[i]
        k = np.clip(W.argmax(0), 1, len(i) - 2)
        c = np.arange(W.shape[1])
        a, b, e = W[k - 1, c], W[k, c], W[k + 1, c]
        top = f[i][k] + .5 * (a - e) / np.where(np.abs(a - 2 * b + e) < 1e-9, 1e-9, a - 2 * b + e) * (f[1] - f[0])
        near = (np.abs(f - f0) > 3.5) & (np.abs(f - f0) < 9)
        q = (np.abs(top - f0) < .15) & (b - L[near].max(0) > 6) & (b > -75)
        out += [(f0, t[u], t[v - 1], float(np.median(b[u:v]))) for u, v in runs(q, int(2.5 / .25))]
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    bad = 0
    for p in sys.argv[1:]:
        x, sr = sf.read(p, dtype='float64', always_2d=True)
        m = x.mean(1)
        C, H, T, B = clicks(x, sr), holes(x, sr), highs(m, sr), hum(m, sr)
        n = len(C) + len(H) + len(T) + len(B)
        bad += n
        print('SOUND %s, %.1f s: %s' % (p.replace('\\', '/').split('/')[-1], len(x) / sr,
                'nothing found' if not n else '%d places' % n))
        if C:
            print('  clicks at ' + ', '.join('%.3f s (%.0f times)' % c for c in sorted(C, key=lambda q: -q[1])[:12])
                + (' ... %d in all' % len(C) if len(C) > 12 else ''))
        if H:
            print('  holes ' + ', '.join('%.3f to %.3f s' % h for h in H[:12])
                + (' ... %d in all' % len(H) if len(H) > 12 else ''))
        if T:
            print('  highs missing ' + ', '.join('%.1f to %.1f s' % h for h in T[:12]))
        if B:
            print('  hum ' + ', '.join('%d Hz from %.1f to %.1f s (%.0f dB)' % h for h in B[:12]))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
