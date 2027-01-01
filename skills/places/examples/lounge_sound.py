"""The sound of the lounge as a hand-held camera hears it: every sound at its place, with the reflections of such a room.

    python kit.py run lounge_sound FOLDER [--bed BED.wav] [--clinks CLINKS.wav]        FOLDER/mix.wav, mix.png, a table

What sounds, when and where; each has an owner in the picture:

    all       two refrigerators under the bar       behind the counter, left      the room
    .35 s     an old man tells something            at the table, back to us      his hands (1.7 and 5.8 s)
    .25 s on  shoes on a wooden floor               from the door to the bar      the guest
    4.92 s    a glass is put down on wood           bar                           the woman at the bar
    6.20 s    a cup is put down on the table        table                         the woman at the table
    all       a soft murmur, far clinking           from the whole room           nobody

You bring the recordings, none is in the kit (skill audio: sonniss, find_sound, sound_for). FOLDER holds voice.wav
(dry, a made or recorded voice), fridge.wav (stereo), footsteps.wav with footsteps.json ([seconds of the hits]),
steps.json (written by the example lounge as LOUNGE_steps.json). --bed: a murmur, for example made by sound_for.
--clinks: glass and cup in one file, with a .json beside it: {"glass": [from, to], "cup": [from, to]} in seconds.

Room, reflections and the two microphones: space.py and toolbox.py of gary-hometown-3d (MIT). Result: -21 LUFS.
"""

# kit: runs=python needs=gary-hometown-3d card=no from=gary-hometown-3d

import json, os, sys
import numpy as np, soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

sys.path.insert(0, moviekit.store('gary-hometown-3d', 'audio'))
from toolbox import RATE, as_bed, cut, decibel, fade, gain, lufs, read, running_level
from space import POINTS, SOUND, pick_up, shoebox, split, unit
from scipy import signal
A = sys.argv[1:]
OUT = A[0].rstrip('/') + '/'
opt = lambda k: A[A.index(k) + 1] if k in A else None
LEN = 8.0
n = int(LEN * RATE)
rng = np.random.default_rng(4)
bus = {}
# seconds in eight pitches: large, but full of sofas, curtains and wood
ROOM = ((-6.0, 4.0), (-10.0, 10.3), (0, 3.1))
DECAY = [.85, .80, .72, .66, .60, .52, .42, .28]
ears = np.array([-2.53, -8.8, 1.48])
look = unit(np.array([[-2.67, -2.2, 1.13]]) - ears)[0]
right = unit(np.cross(look, [0, 0, 1])[None])[0]


def place(name, x, at, where, level, room=0.0, colour=None, seconds=1.0, seed=1):
    """a dry sound at a place: straight way to both microphones plus the reflections; level = decibels at 1 m, the way
    takes away the rest; colour = decibels in eight pitches (who turns the back sounds duller)"""
    where = np.asarray(where, float)
    toward = where - ears
    far = np.linalg.norm(toward)
    sens, early = pick_up(right[None], look[None], (toward / far)[None])
    az = np.arctan2(toward @ right, toward @ look)
    sens = sens * gain(np.array([-1, 1]) * 3.2 * np.sin(np.clip(az * 1.6, -1.5, 1.5)))[None, None]
    x = np.asarray(x, np.float32)
    out = np.zeros((len(x) + int(seconds * RATE) + 64, 2), np.float32)
    c = np.ones(len(POINTS)) if colour is None else gain(np.asarray(colour, float))
    col = sum(b * c[k] for k, b in enumerate(split(x)))
    for k, b in enumerate(split(col.astype(np.float32))):
        for s in (0, 1):
            out[32:32 + len(x), s] += np.roll(b * sens[0, k, s], int(round(-early[0, s]))) / far
    # the room hears all sides of him, not only his back
    answer = shoebox(ROOM, where, ears, right, look, DECAY, seed, seconds=seconds)
    full = sum(b for b in split(x)) if colour is not None else col
    for s in (0, 1):
        w = signal.fftconvolve(.5 * col + .5 * full, answer[:, s])[:len(out) - 32]
        out[32:32 + len(w), s] += w * gain(room) / far
    track = bus.setdefault(name, np.zeros((n, 2), np.float32))
    a = int(round((at + far / SOUND) * RATE)) - 32
    s0, s1 = max(0, a), min(n, a + len(out))
    if s1 > s0:
        track[s0:s1] += out[s0 - a:s1 - a] * gain(level)


# its loud fifth at 0 dB, so that `level` means something
def at_one_metre(x):
    x = np.asarray(x, float)
    return x / np.sqrt(np.mean(np.sort(x ** 2)[-max(1, len(x) // 5):]))


# ---------------------------------------------------------------- the room itself
k = read(OUT + 'fridge.wav', 0, LEN + .2, stereo=True)[:n]
mid, side = k.mean(1), (k[:, 0] - k[:, 1]) / 2
f = as_bed(np.stack([mid * 1.25 + side * .3, mid * .75 - side * .3], 1))
bus['fridge'] = (f / np.sqrt(np.mean(f ** 2)) * gain(-52)).astype(np.float32)
# ventilation: noise that gets weaker upwards, different left and right
air = signal.lfilter([1], [1, -.985], rng.normal(size=(n + RATE, 2)), axis=0)[RATE:]
air = cut(air, 60, 900)
bus['air'] = (air / np.sqrt(np.mean(air ** 2)) * gain(-56)).astype(np.float32)
if opt('--bed'):
    b = read(opt('--bed'), 0, LEN + .3, stereo=False)[:n]
    b = np.pad(b, (0, max(0, n - len(b))))
    b = as_bed(b)
    w = np.stack([b, np.roll(b, int(.0137 * RATE))], 1)
    w = cut(w, 120, 9000)
    bus['murmur'] = (w / np.sqrt(np.mean(w ** 2)) * gain(-53)).astype(np.float32)
# ---------------------------------------------------------------- the old man
# head 1.17 m above the floor, turned away from us
v, r = sf.read(OUT + 'voice.wav')
v = v if v.ndim == 1 else v.mean(1)
v = signal.resample_poly(v, RATE, r) if r != RATE else v
v = at_one_metre(fade(cut(v, 70), .01, .05))
place('voice', v, .35, (-2.22, -2.80, 1.17), -19, 0, [0, 0, -1, -2, -4, -7, -10, -13], seed=3)
# ---------------------------------------------------------------- the guest
# one recorded step for each of his steps, nearer and nearer
s = read(OUT + 'footsteps.wav', 0, 40)
# where each step stands in the recording: seconds of its hit
hits = json.load(open(OUT + 'footsteps.json'))
steps = json.load(open(OUT + 'steps.json'))
for i, (t, side, x, y) in enumerate(steps):
    if t > LEN:
        continue
    h = hits[(5 * i + 2) % len(hits)]
    g = fade(s[int((h - .06) * RATE):int((h + .34) * RATE)], .01, .12)
    g = g / np.abs(g).max()
    place('steps', g, t - .06, (x, y, .05), -17 + float(rng.uniform(-1.5, 1.5)), 2, [1, 1, 0, 0, -1, -2, -3, -4],
        seed=10 + i)
# ---------------------------------------------------------------- glass and cup
if opt('--clinks'):
    # {"glass": [from, to], "cup": [from, to]} in seconds
    c = read(opt('--clinks'), 0, 30)
    J = json.load(open(opt('--clinks').replace('.wav', '.json')))
    for name, t, where, lv in (('glass', 119 / 24 - 1 / 24, (-4.15, -1.6, 1.2), -17),
        ('cup', 150 / 24 - 1 / 24, (-1.66, -2.72, .72), -19)):
        a, b = J[name]
        g = fade(c[int(a * RATE):int(b * RATE)], .002, .08)
        g = g / np.abs(g).max()
        place(name, g, t - int(np.argmax(np.abs(g) > .3)) / RATE, where, lv, 1, seed=30)
# ---------------------------------------------------------------- mix
mix = sum(bus.values()) * fade(np.ones(n), .08, .10)[:, None]
peak = lambda x: float(decibel(signal.resample_poly(x, 4, 1, axis=0)).max())
lift = min(-21.0 - lufs(mix), -2.5 - peak(mix))
mix = mix * gain(lift)
sf.write(OUT + 'mix.wav', mix.astype(np.float32), RATE, subtype='PCM_24')
print('whole mix: %.1f LUFS, highest peak %.1f dB, lifted by %.1f dB' % (lufs(mix), peak(mix), lift))
floor = decibel(np.sqrt(np.mean(((bus['fridge'] + bus['air']) * gain(lift)) ** 2)))
for k, x in bus.items():
    x = x * gain(lift)
    l = running_level(x, .05)
    print(
        '%-7s mean %6.1f dB  loudest 50 ms %6.1f dB at %5.2f s  (%.0f dB over the empty room)  left-right %+.1f dB' % (
            k, decibel(np.sqrt(np.mean(x ** 2))), decibel(l.max()), l.argmax() / RATE, decibel(l.max()) - floor,
            decibel(np.sqrt(np.mean(x[:, 0] ** 2))) - decibel(np.sqrt(np.mean(x[:, 1] ** 2)))))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig, ax = plt.subplots(len(bus) + 2, 1, figsize=(18, 1.3 * len(bus) + 5), sharex=True)
for i, (k, x) in enumerate([('MIX', mix)] + [(k, x * gain(lift)) for k, x in bus.items()]):
    e = decibel(running_level(x, .01))[::240]
    ax[i].plot(np.arange(len(e)) * 240 / RATE, e, lw=.8)
    ax[i].set_ylim(-85, -5)
    ax[i].set_title(k, loc='left', fontsize=8)
    ax[i].grid(alpha=.3)
F, TT, S = signal.spectrogram(mix.mean(1), RATE, nperseg=2048, noverlap=1536)
ax[-1].pcolormesh(TT, F / 1000, 10 * np.log10(S + 1e-14), vmin=-120, vmax=-50, shading='auto', cmap='magma')
ax[-1].set_ylim(0, 12)
ax[-1].set_xticks(range(0, 9))
plt.tight_layout()
plt.savefig(OUT + 'mix.png', dpi=70)
