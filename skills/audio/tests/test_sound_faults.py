"""Does sound_faults find a click, a hole, missing highs and hum where they were planted, and nothing in a clean sound?

    python kit.py test test_sound_faults           10 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=python

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np
import sound_faults as F
from scipy import signal

SR, bad, g = 48000, [], np.random.default_rng(3)


def ok(name, good, what=""):
    print("TEST", "ok " if good else "BAD", name, "" if good else what)
    good or bad.append(name)


def music(seconds=12):
    """a few notes (one on 49 Hz, close to the mains) over quiet noise, both sides a little different"""
    t = np.arange(seconds * SR) / SR
    x = sum(.08 * np.sin(2 * np.pi * f * t + k) * (.6 + .4 * np.sin(2 * np.pi * (.3 + .1 * k) * t)) for k, f in
            enumerate((49, 98, 196, 247, 392, 1175)))
    return x[:, None] + g.normal(size=(len(t), 2)) * .004


def all_of(x):
    m = x.mean(1)
    return F.clicks(x, SR), F.holes(x, SR), F.highs(m, SR), F.hum(m, SR)


ok("a clean sound passes", not any(all_of(music())), all_of(music()))
x = music()
x[int(3.2 * SR)] += .5
C, *rest = all_of(x)
ok("the click at 3.200 s, nothing else", len(C) == 1 and abs(C[0][0] - 3.2) < .002 and not any(rest), (C, rest))
x = music()
x[int(5 * SR):int(5.06 * SR)] = 0
H = F.holes(x, SR)
ok("the hole from 5.00 to 5.06 s", len(H) == 1 and abs(H[0][0] - 5) < .01 and abs(H[0][1] - 5.06) < .01, H)
x = music() + g.normal(size=(12 * SR, 2)) * .01
low = signal.sosfiltfilt(signal.butter(8, 6000, fs=SR, output="sos"), x, axis=0)
x[6 * SR:9 * SR] = low[6 * SR:9 * SR]
T = F.highs(x.mean(1), SR)
ok("highs missing from 6 to 9 s", len(T) == 1 and abs(T[0][0] - 6) < .3 and abs(T[0][1] - 9) < .3, T)
x = music() + .003 * np.sin(2 * np.pi * 60 * np.arange(12 * SR) / SR)[:, None]
B = F.hum(x.mean(1), SR)
ok("hum of 60 Hz, and the note on 49 Hz is none", {q[0] for q in B} == {60}, B)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
