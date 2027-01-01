"""Measures in the finished film whether every sound starts when the picture shows its cause.

    python kit.py run sync FILM.mp4 "1.20 door shuts" "3.35 step" ... [--within 250] [--fps 24]
    python kit.py run sync FILM.mp4 --list EVENTS.json         [{"t": 1.2, "what": "door shuts"}, {"frame": 30, ...}]

The second of an event is the moment of CONTACT in the picture (foot lands, door meets its frame), taken from the
numbers of the scene, not guessed. For each one the steepest rise of the sound nearby is found, in low, middle and high
tones apart. Also takes a sound file. A few seconds.

What viewers notice (ITU-R BT.1359): sound earlier than 45 ms or later than 125 ms. Here a fault begins at one picture
early or 90 ms late. Reading the list: all early by the same = the track starts wrong; growing = two clocks; a single
one = wrong moment. A weak event (rise below 6 dB) cannot be judged: another sound covers it, or it is missing. Rises of
6 to 10 dB can be the unrest of a noisy room: look at the printed dB. Exit code = how many are out of time.
"""

# kit: runs=python card=no test=test_sync from=astra-3d-studio

import sys, json, subprocess
import numpy as np
from scipy import signal as S
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

SR = 24000


def sound(p):
    b = subprocess.run([moviekit.tool('ffmpeg'), '-v', 'error', '-i', p, '-map', '0:a:0', '-ac', '2', '-ar', str(SR),
            '-f', 'f32le', '-'],
        capture_output=True).stdout
    a = np.frombuffer(b, np.float32).reshape(-1, 2)
    return a if len(a) else sys.exit('no sound in ' + p)


def rises(a):
    """level in dB every 2 ms in four bands (both channels together), smoothed over 6 ms"""
    out = []
    for lo, hi in ((60, 250), (250, 1000), (1000, 4000), (4000, 11000)):
        x = S.sosfilt(S.butter(3, (lo, hi), 'band', fs=SR, output='sos'), a, axis=0)
        e = (x ** 2).sum(1)
        h = SR // 500
        e = e[:len(e) // h * h].reshape(-1, h).mean(1)
        w = np.hanning(5)[1:-1]
        out.append(10 * np.log10(np.convolve(e, w / w.sum(), 'same') + 1e-10))
    return np.array(out)


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__)
        sys.exit(1)
    opt = lambda k, d: type(d)(a[a.index(k) + 1]) if k in a else d
    fps, win = opt('--fps', 24.0), opt('--within', 250.0) / 1000
    E = []
    if '--list' in a:
        E = [(e['t'] if 't' in e else (e['frame'] - 1) / fps,
                e.get('what', '')) for e in json.load(open(a[a.index('--list') + 1], encoding='utf-8'))]
    skip = {a.index(k) + 1 for k in ('--fps', '--within', '--list') if k in a}
    for i, q in enumerate(a[1:], 1):
        if i in skip or q.startswith('--'):
            continue
        t, _, w = q.partition(' ')
        E.append((float(t), w))
    R = rises(sound(a[0]))
    bad, off = 0, []
    for t, w in sorted(E):
        i0, i1 = max(8, int((t - win) * 500)), min(R.shape[1] - 26, int((t + win) * 500))
        best = None
        for b in range(4):
            L = R[b]
            now = np.array([L[i:i + 10].max() - np.median(L[max(0, i - 40):i - 2]) for i in range(i0, i1)])
            k = int(now.argmax())
            up = now[k]
            j = i0 + k
            base = np.median(L[max(0, j - 40):j - 2])
            # where it has risen by a third
            while j < i1 + 10 and L[j] < base + .35 * up:
                j += 1
            score = up - 14 * abs(j / 500 - t) / win  # near ones first
            if best is None or score > best[0]:
                best = (score, up, j / 500 - t, ('low', 'middle', 'high', 'very high')[b])
        _, up, d, band = best
        ms = 1000 * d
        if up < 6:
            print('  %7.3f s  %-26s cannot be judged: nothing rises by 6 dB nearby (best %.1f dB)' % (t, w, up))
            continue
        f = ms < -1000 / fps or ms > 90
        bad += f
        off.append(ms)
        print('%s %7.3f s  %-26s %+5.0f ms = %+.1f pictures (%s tones, +%.0f dB)' % ('FAULT' if f else 'ok   ', t, w,
                ms, d * fps, band, up))
    if len(off) > 2:
        print('all together: %+.0f ms in the middle, spread %.0f ms%s' % (np.median(off), np.ptp(off),
                '   the whole track sits wrong' if abs(np.median(off)) > 30 and np.ptp(off) < 30 else ''))
    print('IN TIME' if not bad else '%d OUT OF TIME' % bad)
    sys.exit(bad)


if __name__ == '__main__':
    main()
