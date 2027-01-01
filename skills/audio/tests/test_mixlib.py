"""Does the mixing desk put sounds where, as loud and as far away as it says?

    python kit.py test test_mixlib                 30 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=python

import contextlib
import io
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import mixlib as M
import my_sounds
import numpy as np
import owners
import soundfile as sf
import voice_place

bad, SR, g = [], M.SR, np.random.default_rng(7)
D = moviekit.temp("test_mixlib_%d" % os.getpid()) + "/"


def ok(name, good, what=""):
    print("TEST", "ok " if good else "BAD", name, what if not good else "")
    good or bad.append(name)


def burst(n=4800):
    return g.normal(size=n) * np.exp(-np.arange(n) / 700) * .3


def first(x):
    """where a clap arrives: first sample above a third of the top"""
    return int(np.argmax(np.abs(x) > np.abs(x).max() / 3))


clap = np.zeros(400)
clap[0] = 1
b = M.track(3)
M.put(b, clap, 1.25, -6, note=False)
M.put(b, clap, 2, 0, pan=1, note=False)
ok("put: on the sample, 6 dB down", b[60000, 0] == b[60000, 1] and abs(b[60000, 0] - .501) < .001)
ok("put: pan 1 is only right", abs(b[96000, 0]) < 1e-9 and b[96000, 1] > 1.4)
M.put(b, np.ones(480), -.005, note=False)
M.put(b, np.ones(480), 2.995, note=False)
ok("put: what hangs over the edges is cut", b[0, 0] == 1 and b[239, 0] == 1 and b[240, 0] == 0 and b[-1, 0] == 1)

near, far = (M.place(clap, (0, d, 20), (0, 0, 20)) for d in (4, 8))
ok("outdoors: twice as far = 6 dB quieter", abs(20 * np.log10(near.max() / far.max()) - 6.02) < .1)
ok("and later: 8 m = 23.3 ms", abs(first(far[:, 0]) / SR - 8 / 343) < 5e-5, first(far[:, 0]) / SR)
q = M.place(clap, (5, 0, 20), (0, 0, 20))
lag = (first(q[:, 0]) - first(q[:, 1])) / SR
ok("from the right: the right side hears it .50 ms earlier and louder", abs(lag - .17 / 343) < 4e-5
   and 5 < 20 * np.log10(q[:, 1].max() / q[:, 0].max()) < 7.5, lag)
q = M.place(clap, (5, 0, 20), (0, 0, 20), look=(0, -1, 0))
ok("turned round, it comes from the left", first(q[:, 0]) < first(q[:, 1]))
R = ((-3, 4), (-2, 6), (0, 3))
q = M.place(clap, (2, 4, 1), (0, 0, 1.6), room=R, walls="bare")
want = voice_place.decay((7, 8, 3), "bare")[2:5].mean()
ok("in a room: the reverberation of its size", abs(voice_place.rt(q[:len(q) - 400, 0]) / want - 1) < .15, want)
h = [M.place(clap, (0, y, 1.5), (0, 0, 1.6), room=R)[:, 0] for y in (1, 5)]
part = [(x[:first(x) + 120] ** 2).sum() / (x ** 2).sum() for x in h]
ok("far away one hears more of the room than close by", part[0] > 2 * part[1], part)
q = [M.place(burst(), (0, 2, 1.5), (0, 0, 1.6), room=R, through=w) for w in (None, "door")]
ok("a closed door takes 15 to 24 dB away", 15 < M.level(q[0][:4800]) - M.level(q[1][:4800]) < 24)
try:
    M.place(clap, (9, 0, 1), room=R)
    ok("a sound outside the room is refused", False)
except ValueError:
    ok("a sound outside the room is refused", True)

a = M.auto([(0, 0), (1, -12), (2, 0)], 3 * SR)[:, 0]
ok("auto: 12 dB down from 1 to 2 s, no step", abs(20 * np.log10(a[int(1.5 * SR)]) + 12) < .05 and a[0] > .999
   and np.abs(np.diff(a)).max() < 1e-3)
t = np.arange(SR) / SR
low, mid = (M.heard(.1 * np.sin(2 * np.pi * f * t)) for f in (80, 1000))
ok("heard: 80 Hz is 22 dB less for the ear than 1 kHz", abs(mid - low - 22.4) < 1.5, mid - low)

my_sounds.use(D + "shelf")
x = g.normal(size=3 * SR) * 2e-4
x[int(1.4 * SR):int(1.4 * SR) + 4800] += burst()
sf.write(D + "door.wav", x, SR)
with contextlib.redirect_stdout(io.StringIO()):
    my_sounds.add(D + "door.wav", "door_test", "house", "a door", parts=["shut"], licence="own")
owners.PLAN.clear()
fx = M.track(12)
T = (1.5, 3.2, 5.0, 6.6, 8.1, 9.7)
for s in T:
    M.recorded(fx, "door_test", s, "shut", lufs=-20)
e = np.convolve((fx ** 2).sum(1), np.ones(240) / 240, "same")
at = [(np.argmax(e[int((s - .4) * SR):int((s + .4) * SR)]) / SR + s - .4) for s in T]
ok("recorded: the hit meets the second", max(abs(p - s) for p, s in zip(at, T)) < .02, at)
bed = g.normal(size=(12 * SR, 2)) * 1e-3
with contextlib.redirect_stdout(io.StringIO()) as said:
    y = M.finish(bed, fx, D + "mix.wav", target=-23, end=11.5)
    tab = M.table(dict(door=fx, room=bed), bed="room")
ok("finish: -23 LUFS, peak below -1 dB", abs(M.loud(y) + 23) < .5 and M.true_peak(y) < -.9, (M.loud(y), M.true_peak(y)))
ok("silent after the end", np.abs(y[int(11.5 * SR) + 10:]).max() < 1e-5)
z = M.master(np.r_[burst(), np.zeros(SR)][:, None] * [1, 1] + M.track(1.1)[:SR + 4800], -14)
ok("master: -14 LUFS of a hard hit without a peak above -1 dB", M.true_peak(z) < -.95, M.true_peak(z))
plan = json.load(open(D + "mix_plan.json", encoding="utf-8"))
rows = owners.check(plan, M.load(D + "mix_effects.wav"), SR, M.load(D + "mix.wav"))
ok("the plan has an owner for every sound", len(plan) == 6 and not rows, rows)
ok("table: the door stands above the room", 20 < tab["door"][2] < 60 and tab["room"][2] < 3, tab)
loud = np.sin(2 * np.pi * 997 * np.arange(2 * SR) / SR)[:, None] * [1, 1] * .5
loud[SR:SR + 2000] = g.choice([-.97, .97], size=(2000, 1))
sf.write(D + "hot.wav", loud, SR, subtype="PCM_24")
n = M.safe_for_aac(D + "hot.wav")
ok("safe_for_aac finds the hot spot and lowers only it", n and all(.95 < s < 1.1 for s, _ in n)
   and np.abs(M.load(D + "hot.wav")[:40000] - loud[:40000]).max() < 1e-5, n)
shutil.rmtree(D)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
