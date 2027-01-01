"""Does sync measure how early or late a sound comes, and name only what a viewer would notice?

    python kit.py test test_sync                   5 s, no graphics card; must end with ALL RIGHT
"""


# kit: runs=python

import contextlib
import io
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np
import soundfile as sf
import sync

SR, bad, g, D = 48000, [], np.random.default_rng(3), moviekit.temp("test_sync_%d" % os.getpid()) + "/"
T = (1.0, 2.5, 4.0, 5.5)


def ok(name, good, what=""):
    print("TEST", "ok " if good else "BAD", name, "" if good else what)
    good or bad.append(name)


def film(late, name, room=5e-4):
    """quiet noise with a hit for each event, so many seconds after it"""
    x = g.normal(size=7 * SR) * room
    for t, d in zip(T, late):
        i = int((t + d) * SR)
        x[i:i + 9600] += g.normal(size=9600) * np.exp(-np.arange(9600) / 1500) * .2
    sf.write(D + name, x, SR)
    return D + name


def run(*a):
    """(how many are out of time, what it said, the milliseconds)"""
    sys.argv, said = ["sync", *a], io.StringIO()
    with contextlib.redirect_stdout(said):
        try:
            sync.main()
        except SystemExit as e:
            return e.code, said.getvalue(), [int(q) for q in re.findall(r"([+-]\d+) ms = ", said.getvalue())]


E = ["%.3f event %d" % q for q in zip(T, range(4))]
n, s, ms = run(film((.02, .02, .02, .02), "a.wav"), *E)
ok("20 ms after the cause: in time", n == 0 and "IN TIME" in s and all(abs(q - 20) <= 8 for q in ms), ms)
n, s, ms = run(film((.02, -.076, .02, .15), "b.wav"), *E)
ok("76 ms early and 150 ms late are faults, the others not",
    n == 2 and abs(ms[1] + 76) <= 8 and abs(ms[3] - 150) <= 8, s)
n, s, ms = run(film((.1, .1, .1, .1), "c.wav"), *E)
ok("all late by the same: the track sits wrong", n == 4 and "the whole track sits wrong" in s, s)
with open(D + "list.json", "w") as f:
    json.dump([dict(frame=25, what="a"), dict(t=2.5, what="b"), dict(t=3.2, what="nothing there")], f)
n, s, ms = run(film((.02, .02, .02, .02), "d.wav", 0), "--list", D + "list.json", "--fps", "24")
ok("a list with pictures and seconds; what makes no sound cannot be judged", n == 0 and len(ms) == 2
   and "cannot be judged" in s, s)
shutil.rmtree(D)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
