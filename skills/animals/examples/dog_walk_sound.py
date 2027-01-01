"""Mixes the sound of dog_walk as a phone six metres away hears it, with a quiet morning, steps, claws and a name tag.

    python kit.py run dog_walk_sound W --bed MORNING.wav --from 81 --steps STEPS.wav --claws CLAWS.wav      -> W/mix.wav

    --bed     a quiet outdoor recording of 13 s or more (birds, a far road), from second --from on, the same through
              both shots. Ours: "winter morning" by treytatum3, freesound.org 808589, CC0
    --steps   her shoes on concrete, one recording as long as the shot in which every step lies at its moment:
              W/walk_steps.json, written by dog_walk, holds the seconds of moves.walk. Skill audio lays them there
    --claws   the claws of the dog, four and a half a second, in the same way (seconds of dog.go, its "lands")
    --quiet -34    loudness of the bed;  --louder 6    of everything

Computed here: the name tag, a small steel disc, at every second or third beat of the trot and when the sitting dog
turns its head; and the wooden fence 4.7 m behind the walk, which sends every step back 25 ms later, 13 dB quieter and
duller. No other echo, it is outdoors. Every step is cut out on its own, so nothing of the background of its recording
comes along.
"""

# kit: runs=python card=no

import sys, json, numpy as np, soundfile as sf
from scipy import signal
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

A = sys.argv[1:]
W = A[0].rstrip('/') + '/'
opt = lambda k, d: type(d)(A[A.index(k) + 1]) if k in A else d
R = 48000
WALK, SIT = 192 / 24, 112 / 24
n = int((WALK + SIT) * R)
rng = np.random.default_rng(3)
db = lambda v: 10 ** (v / 20)


def load(p):
    x, r = sf.read(p)
    x = x.astype(float)
    return x if r == R else signal.resample_poly(x, R, r, axis=0)


hp = lambda x, f: signal.sosfiltfilt(signal.butter(2, f, 'high', fs=R, output='sos'), x, axis=0)
lp = lambda x, f: signal.sosfiltfilt(signal.butter(2, f, 'low', fs=R, output='sos'), x, axis=0)
level = lambda x: 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-12)
D = json.load(open(W + 'walk_steps.json'))
v = D['speed']


# her angle against the middle of the picture
def where(t):
    x = -5.1 + 1.18 * t
    look = -2.35 + 5.1 * t / 8
    return np.arctan2(x - .35, 6.4) - np.arctan2(look - .35, 6.5)


def put(out, x, t, gain, ahead=0.0, fence=True):
    """a dry mono sound at the moment t: to both ears by its angle, and back from the fence"""
    a = where(t) + ahead
    g = [np.cos(np.pi / 4 + .9 * a), np.sin(np.pi / 4 + .9 * a)]
    i = int(t * R)
    e = lp(x, 2600) * db(-13)
    for s in (0, 1):
        for y, dl, k in ((x, 0, g[s]), (e, int(.0255 * R) + 7 * s, .72)) if fence else ((x, 0, g[s]),):
            j = i + dl
            m = min(len(y), len(out) - j)
            out[j:j + m, s] += y[:m] * gain * k if m > 0 else 0


def ting(size=1.0):
    t = np.arange(int(.16 * R)) / R
    f = np.array([4300, 6900, 9400, 12300]) * size * (1 + .02 * rng.normal(size=4))
    return sum(np.sin(2 * np.pi * q * t + 6 * rng.random()) * np.exp(-t / d) * a for q, d, a in zip(f,
            (.045, .030, .020, .012), (1, .8, .5, .3))) * np.minimum(1, t / .0006)

b0 = opt('--from', 0.0)
bed = load(opt('--bed', W + 'morning.wav'))[int(b0 * R):int(b0 * R) + n]
bed = hp(bed if bed.ndim == 2 else np.stack([bed, bed], 1), 230)
bed = bed + 2.2 * hp(bed, 2000)
f = int(.4 * R)
bed[:f] *= np.linspace(0, 1, f)[:, None] ** 1.5
bed[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.5
bed *= db(opt('--quiet', -34.0) - level(bed))
steps, claws, tag = np.zeros((n, 2)), np.zeros((n, 2)), np.zeros((n, 2))
T = [t for t, _ in D['woman'] if .05 < t < WALK - .06]
x = hp(load(opt('--steps', W + 'steps.wav')), 90)
for t in T:  # every step cut out on its own, with a soft end, so that nothing of the made background comes along
    a = x[max(0, int((t - .025) * R)):int((t + .34) * R)].copy()
    w = np.ones(len(a))
    w[:int(.006 * R)] = np.linspace(0, 1, int(.006 * R))
    k = int(.16 * R)
    w[-k:] = np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    put(steps, a * w / (np.abs(a).max() + 1e-9), max(0, t - .025), db(-13 + rng.uniform(-2, 2)))
B = []
for t in sorted((q - 1) / 24 for r in D['dog'].values() for q, _ in r):
    B.append(t) if not B or t - B[-1] > .1 else None
B = [t for t in B if .05 < t < WALK - .05]
c = hp(load(opt('--claws', W + 'claws.wav')), 700)
for t in B:
    a = c[max(0, int((t - .012) * R)):int((t + .12) * R)].copy()
    w = np.ones(len(a))
    w[:int(.004 * R)] = np.linspace(0, 1, int(.004 * R))
    k = int(.06 * R)
    w[-k:] = np.cos(np.linspace(0, np.pi / 2, k)) ** 2
    put(claws, a * w / (np.abs(a).max() + 1e-9), max(0, t - .012), db(-25 + rng.uniform(-3, 2)), ahead=.13)
    if rng.random() < .42:
        put(tag, ting(1 + .05 * rng.normal()), t + rng.uniform(.01, .06), db(-42 + rng.uniform(-5, 3)), ahead=.15)
# the sitting dog turns its head
for t, g in ((.55, -41), (.62, -44), (.98, -46), (2.9, -43), (2.97, -47), (3.6, -48)):
    y = ting()
    i = int((WALK + t) * R)
    m = min(len(y), n - i)
    tag[i:i + m] += (y[:m] * db(g + 5))[:, None] * [1.05, .95]
mix = bed + steps + claws + tag
mix = mix * db(opt('--louder', 6.0))
top = np.abs(mix).max()
mix = mix * min(1, db(-3) / top)
sf.write(W + 'mix.wav', mix.astype(np.float32), R, subtype='PCM_24')
print(
    'SOUND %.2f s; bed %.0f dB, steps %d (loudest %.0f dB), claws %d (%.0f dB), tag %.0f dB; whole %.0f dB, top %.1f dB' % (
        n / R, level(bed), len(T), 20 * np.log10(np.abs(steps).max()), len(B),
        20 * np.log10(np.abs(claws).max() + 1e-9), 20 * np.log10(np.abs(tag).max()), level(mix),
        20 * np.log10(np.abs(mix).max())))
