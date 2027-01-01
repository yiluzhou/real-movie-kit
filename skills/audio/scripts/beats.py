"""Finds the beat of a piece of music: tempo, every beat, the strong moments, and where the cuts of a film could lie.

    python kit.py run beats SONG.mp3                                 tempo, steadiness, the strongest moments
    python kit.py run beats SONG.mp3 OUT.json                        all beats with their strength
    python kit.py run beats SONG.mp3 --cuts 3 --fps 24               cuts about every 3 s, each on a strong beat, in whole pictures
    python kit.py run beats SONG.mp3 --listen OUT.wav                the music with a click on every beat: for the user's ears
    python kit.py run beats --test                                   own check, 15 s, ends with ALL RIGHT

    --from 12 --to 40      only this stretch       --tempo 60-180      limits of the tempo in beats a minute

It looks for sudden new energy in all tones together, finds the distance at which it comes back, and lays the most even row of beats
through it. Right for music with a beat; a slow string piece or a singer who speeds up and slows down gives a poor row: look at
"steady" (above .9 good, below .6 do not use). Half or double tempo is a matter of opinion: --tempo decides. It does not know which
beat is the first of the bar. Checked with made-up music of known tempo: beats less than 12 ms beside the truth.
Cutting: the new picture comes ON the beat or one picture before it, never after. Not every beat: the same length three times is a machine.
"""

# The row of beats by looking back for the best one before it: D. Ellis, "Beat Tracking by Dynamic Programming", 2007. Own code.

# kit: runs=python card=no test=self:--test from=ellis-beats

import json
import os
import subprocess
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d, uniform_filter1d
from scipy.signal import stft

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

SR, HOP = 22050, 110                                                # 5 ms from look to look
LATE = .013                                                         # so much too early a look sees a hit (measured, the same at every tempo)


def hear(path, a=0.0, b=None):
    r = subprocess.run([moviekit.tool("ffmpeg"), "-v", "error", "-nostdin", "-ss", str(a), *(["-to", str(b)] if b else []), "-i", path, "-vn",
            "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        sys.exit("no sound in %s %s" % (path, r.stderr.decode("utf-8", "replace")[-200:]))
    return np.frombuffer(r.stdout, np.float32).copy()


def news(x):
    """how much new energy arrives at each look"""
    _, _, S = stft(x, SR, nperseg=1024, noverlap=1024 - HOP, boundary="zeros")
    f = np.linspace(0, SR / 2, S.shape[0])
    edges = np.geomspace(40, SR / 2, 33)
    B = np.array([np.abs(S[(f >= a) & (f < b) if ((f >= a) & (f < b)).any() else [np.argmin(abs(f - a))]]).mean(0) for a, b in zip(edges, edges[1:])])
    L = np.log1p(1000 * B / max(B.max(), 1e-9))
    d = np.maximum(L[:, 2:] - L[:, :-2], 0).sum(0)
    d = np.concatenate([[0], d, [0]])[:int(np.ceil(len(x) / HOP)) + 1]
    d = np.maximum(d - uniform_filter1d(d, int(.5 * SR / HOP)), 0)
    return gaussian_filter1d(d, 1.5) / max(d.std(), 1e-9)


def find(x, low=60.0, high=180.0):
    """-> tempo, seconds of the beats, strength 0 to 1 of each, steadiness"""
    d = news(x)
    rate = SR / HOP
    n = len(d)
    lags = np.arange(int(rate * 60 / high), int(rate * 60 / low) + 2)
    lags = lags[lags < n // 2]
    if not len(lags):
        sys.exit("too short for a beat")
    F = np.fft.rfft(d - d.mean(), 2 * n)
    A = np.fft.irfft(np.abs(F) ** 2)[:n]
    A /= max(A[0], 1e-9)
    at = lambda k: np.interp(k, np.arange(n), A)
    # a distance counts when twice and four times as far fits as well; about 110 a minute is what people tap
    score = (at(lags) + .5 * at(2 * lags) + .25 * at(4 * lags)) * np.exp(-.5 * (np.log2(60 * rate / lags / 110) / 1.1) ** 2)
    k = lags[int(np.argmax(score))]
    fine = np.arange(k - 1.5, k + 1.5, .02)                         # many beats apart tell the distance more exactly
    far = max(1, min(16, int(n / k / 2)))
    P = [sum(at(m * q) for m in range(1, far + 1)) for q in fine]
    p = float(fine[int(np.argmax(P))])
    best, back = d.copy(), np.full(n, -1)
    near, wide = int(round(p * .6)), int(round(p * 1.6))
    steps = np.arange(-wide, -near + 1)
    cost = -100 * np.log(-steps / p) ** 2
    for i in range(near, n):
        j = i + steps
        ok = j >= 0
        if not ok.any():
            continue
        v = best[j[ok]] + cost[ok]
        q = int(np.argmax(v))
        if v[q] > 0:
            best[i] = d[i] + v[q]
            back[i] = j[ok][q]
    i = int(np.argmax(best[-wide:])) + n - min(wide, n)
    B = []
    while i >= 0:
        B.append(i)
        i = back[i]
    B = np.array(B[::-1])
    strength = np.array([d[max(0, i - 4):i + 5].max() for i in B])
    # before the music and after it there is no beat
    loud = np.nonzero(strength > .15 * np.median(strength))[0]
    B, strength = B[loud[0]:loud[-1] + 1], strength[loud[0]:loud[-1] + 1]
    gaps = np.diff(B)
    again = float(np.mean([at(m * p) for m in range(1, 9)]))       # does it come back? made-up music .7 to .9, wind and noise below .04
    steady = float((np.abs(gaps - np.median(gaps)) < .08 * np.median(gaps)).mean() * min(1, again / .12)) if len(gaps) else 0.0
    return 60 * rate / p, B / rate + LATE, strength / max(strength.max(), 1e-9), steady


def cuts(T, S, every, fps, end):
    """strong beats about `every` seconds apart; never three alike in a row"""
    out, last = [], 0.0
    while True:
        m = (T > last + .55 * every) & (T < last + 1.5 * every)
        if not m.any():
            break
        t, s = T[m], S[m]
        v = s - .5 * np.abs(np.log2((t - last) / every))
        if len(out) > 1:
            a, b = out[-1] - out[-2], out[-2] - (out[-3] if len(out) > 2 else 0)
            if abs(a - b) < .1:
                v -= 1.0 * (np.abs(t - last - a) < .1)
        last = float(t[int(np.argmax(v))])
        if last > end - .4 * every:
            break
        out.append(last)
    return [int(np.floor(t * fps + .25)) for t in out]              # the picture that is there when the beat sounds


def test():
    bad = []

    def ok(name, good, more=""):
        print("TEST %-4s %s  %s" % ("ok" if good else "BAD", name, more))
        good or bad.append(name)

    rng = np.random.default_rng(3)

    def music(bpm, first, long, noise=.02, off=True):
        t = np.arange(int(long * SR)) / SR
        x = noise * rng.standard_normal(len(t)) + .08 * np.sin(2 * np.pi * 220 * t) + .05 * np.sin(2 * np.pi * 330 * t)
        K = np.arange(first, long - .3, 60 / bpm)
        for n, k in enumerate(K):
            i = int(k * SR)
            q = np.arange(int(.15 * SR)) / SR
            a = (1.0 if n % 4 == 0 else .6) * np.exp(-q * 30) * np.sin(2 * np.pi * (70 if n % 2 == 0 else 190) * q) + .3 * np.exp(-q * 90) * rng.standard_normal(len(q))
            x[i:i + len(a)] += a[:len(x) - i]
            h = int((k + 30 / bpm) * SR)                            # a soft hit between two beats
            if off and h + len(q) < len(x):
                x[h:h + len(q)] += .12 * np.exp(-q * 120) * rng.standard_normal(len(q))
        return x.astype(np.float32), K

    for bpm, first in ((100, .3), (127, .11), (84, .5)):
        x, K = music(bpm, first, 25)
        b, T, S, steady = find(x)
        e = np.array([np.abs(T - k).min() for k in K])
        ok("%d beats a minute" % bpm, abs(b - bpm) < .5, "found %.1f" % b)
        ok("  every beat at its place", np.median(e) < .012 and (e < .03).mean() > .95, "middle %.0f ms, %d of %d" % (1000 * np.median(e), (e < .03).sum(), len(K)))
        ok("  none invented, and steady", len(T) <= len(K) + 1 and steady > .9, "%d for %d, steady %.2f" % (len(T), len(K), steady))
    x, K = music(120, .25, 40)
    _, T, S, _ = find(x)
    C = np.array(cuts(T, S, 3, 24, 40))
    late = [c / 24 - K[np.argmin(abs(K - c / 24))] for c in C]
    ok("cuts lie on beats, at most one picture early, never late", max(late) < .012 and min(late) > -.055, "%d cuts" % len(C))
    g = np.diff(np.concatenate([[0], C]))
    ok("never three alike in a row", not any(abs(a - b) < 2 and abs(b - c) < 2 for a, b, c in zip(g, g[1:], g[2:])), list(g))
    hiss = np.cumsum(rng.standard_normal(20 * SR)).astype(np.float32)
    hiss = .1 * (hiss - uniform_filter1d(hiss, 2000)) / hiss.std()
    ok("wind has no beat and is not called steady", find(hiss)[3] < .6, "%.2f" % find(hiss)[3])
    print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad))
    return not bad


def main():
    A = sys.argv[1:]
    if "--test" in A:
        sys.exit(0 if test() else 1)
    opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
    files = [q for i, q in enumerate(A) if not q.startswith("--") and (i == 0 or not A[i - 1].startswith("--"))]
    if not files:
        sys.exit("beats SONG [OUT.json]    (python kit.py show beats)")
    a, b = float(opt("--from", 0)), opt("--to")
    x = hear(files[0], a, b)
    low, high = (float(q) for q in opt("--tempo", "60-180").split("-"))
    bpm, T, S, steady = find(x, low, high)
    T = T + a
    fps, end = float(opt("--fps", 24)), a + len(x) / SR
    print("BEATS %.1f a minute, %d beats from %.2f to %.2f s, steady %.2f%s" % (bpm, len(T), T[0], T[-1], steady,
            "" if steady > .6 else ": DO NOT CUT BY IT, listen first"))
    top = np.sort(np.argsort(-S)[:8])
    print("STRONG " + "  ".join("%.2f" % T[i] for i in top))
    if opt("--cuts"):
        C = cuts(T - a, S, float(opt("--cuts")), fps, end - a)
        edges = [0] + C + [int(round((end - a) * fps))]
        for i, (p, q) in enumerate(zip(edges, edges[1:]), 1):
            print("CUT %-3d from %.3f s, %d pictures = %.3f s long" % (i, a + p / fps, q - p, (q - p) / fps))
    if len(files) > 1:
        with open(files[1], "w", encoding="utf-8") as f:
            json.dump(dict(tempo=round(bpm, 2), steady=round(steady, 2), beats=[[round(float(t), 3), round(float(s), 2)] for t, s in zip(T, S)]), f)
    if opt("--listen"):
        q = np.arange(int(.03 * SR)) / SR
        c = .7 * np.exp(-q * 150) * np.sin(2 * np.pi * 1800 * q)
        y = .6 * x
        for t in T - a:
            i = int(t * SR)
            y[i:i + len(c)] += c[:len(y) - i]
        subprocess.run([moviekit.tool("ffmpeg"), "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", opt("--listen")],
                input=np.clip(y, -1, 1).astype(np.float32).tobytes(), check=True)


if __name__ == "__main__":
    main()
