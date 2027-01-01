"""The mixing desk: lays recordings on the seconds of a film, puts them into one place, and writes a finished
soundtrack.

Everything is 48 kHz stereo, times are seconds of the film. A mix is a small script of its own:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, mixlib as M, my_sounds
    END = 48.0; fx = M.track(END)
    M.recorded(fx, "door_bedroom", 12.40, "shut", lufs=-24)           # from the shelf; its HIT meets second 12.40
    x, hit = my_sounds.sound("steps_wood", "1", lufs=-30)
    x = M.place(x, at=(2, 3, .1), ears=(0, 0, 1.6), look=(.5, 1, 0), room=((-2, 3), (-1, 4), (0, 2.4)))
    M.put(fx, x, 14.1, hit=hit, what="step", why="left heel, shot 3")
    bed = my_sounds.bed("kitchen_quiet", END, lufs=-50)               # the room under everything, one for each place
    music = M.load("music.wav")[:len(fx)] * M.auto([(0, 0), (12, -8), (20, 0)], len(fx))     # steps back by 8 dB
    M.table(dict(effects=fx, music=music, room=bed), bed="room")      # who is how loud, also on a phone
    M.finish(music + bed, fx, "OUT/mix.wav", target=-23)              # writes mix_plan.json, mix_effects.wav for owners

    put(bus, x, t, g=0, pan=0)        x at second t, g dB louder; hit: this second INSIDE x meets t. Notes the sound in
                                      the plan for owners unless note=False
    place(x, at, ears, look, room)    the dry recording x as the two microphones of a camera hear it: later and quieter
                                      with the distance, from its side, with the reflections of a room of this size.
                                      Places in metres of the scene. room=None: outdoors. through="door": a closed door
                                      in between
    small_room(x), hall(x)            a little common echo for effects that have no place; the echo alone of a small
                                      hall
    heard(x)                          what the ear gets of a short sound: dB(A) of its loudest .05 s
    master(x, -14)                    loudness for the net (-14 LUFS), limiter that looks ahead, true peak below -1 dB.
                                      A calm film that looks filmed: -23 LUFS, as on television
    safe_for_aac(file)                the encoder of a film can make a single spot louder than the mix (measured: 0.0
                                      instead of -1.1 dB); finds such spots and lowers them softly

Limits of place: still sources and a still camera (a passing car: several pieces, or auto for the volume); the walls are
the estimates of voice_place.
"""

# kit: runs=module-python card=no test=test_mixlib

import json
import os
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import owners

SR = 48000


def db(x):
    """decibels to a factor"""
    return 10 ** (x / 20)


def st(x):
    return np.stack([x, x], 1) if x.ndim == 1 else x


def track(seconds):
    """an empty stereo track"""
    return np.zeros((int(round(seconds * SR)), 2))


def load(p):
    """any sound file as 48 kHz stereo"""
    x, sr = sf.read(p, always_2d=True)
    x = x[:, :2] if x.shape[1] > 1 else np.repeat(x, 2, 1)
    k = np.gcd(SR, sr)
    return x if sr == SR else resample_poly(x, SR // k, sr // k, axis=0)


def auto(pts, n, t0=0.0, w=0.05):
    """volume over time as a factor for n samples: list of (second, dB) steps with a short glide of about w seconds"""
    t = np.arange(0, n, 48) / SR + t0
    g = np.full(len(t), float(pts[0][1]))
    for a, v in pts[1:]:
        g[t >= a] = v
    g = gaussian_filter1d(db(g), w / 2.5 * 1000, mode="nearest")
    return np.interp(np.arange(n), np.arange(0, n, 48), g)[:, None]


def loud(x):
    """loudness of the whole, LUFS (ITU-R BS.1770)"""
    import pyloudnorm
    return pyloudnorm.Meter(SR).integrated_loudness(x)


def level(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


def heard(x):
    """what the ear gets of a sound: dB(A) of its loudest .05 s. For setting quiet single sounds against each other"""
    x = np.pad(x if x.ndim == 1 else x.mean(1), 4800)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    w = 1.2589 * 12194 ** 2 * f ** 4 / ((f ** 2 + 20.6 ** 2) * np.sqrt((f ** 2 + 107.7 ** 2) * (f ** 2 + 737.9 ** 2))
                                        * (f ** 2 + 12194 ** 2) + 1e-30)
    y = np.fft.irfft(np.fft.rfft(x) * w, len(x)) ** 2
    return float(10 * np.log10(2 * fftconvolve(y, np.ones(2400) / 2400, "same").max() + 1e-14))


def put(bus, x, t, g=0.0, pan=0.0, what=None, why="", note=True, hit=0.0):
    """adds x to the track so that its second `hit` meets second t of the film. pan: -1 left to 1 right. what, why:
    for the plan; without words the line of code that called stands there"""
    meet, t = t, t - hit
    if note:
        owners.note(max(t, 0), (len(x) / SR + min(t, 0)), what, why, meet)
    i = int(round(t * SR))
    x = st(x) * db(g)
    if pan:
        x = x * np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * 2 ** .5
    if i < 0:
        x = x[-i:]
        i = 0
    x = x[:max(len(bus) - i, 0)]
    bus[i:i + len(x)] += x


def recorded(bus, name, t, part=None, lufs=-24.0, pan=0.0, rate=1.0, span=None, echo=None, why=""):
    """a sound of the shelf (my_sounds find ...): its hit meets second t. echo: dB of a small hall behind it, e.g. -8"""
    import my_sounds
    x, hit = my_sounds.sound(name, part, lufs, rate, span=span)
    if echo is not None:
        x = np.r_[x, np.zeros((SR, 2))]
        x = x + hall(x) * db(echo)
    put(bus, x, t, 0, pan, "%s %s" % (name, part or ""), why, hit=hit)


def place(x, at, ears=(0, 0, 1.6), look=(0, 1, 0), room=None, walls="home", through=None, seed=1):
    """a dry recording at a point of the scene, as two microphones 17 cm apart at `ears`, pointing along `look`, hear
    it. room: ((x0, x1), (y0, y1), (z0, z1)) in metres, both inside; None = outdoors. walls: home, bare, tiles, hall,
    stone, car. through: door, solid or glass between both. As loud as x at 1 m; the way through the air is in the
    result"""
    import voice_place as V
    at, ears, look = (np.array(q, float) for q in (at, ears, look))
    x = x if x.ndim == 1 else x.mean(1)
    right = np.cross(look, [0, 0, 1])
    right /= np.linalg.norm(right)
    way = at - ears
    far = max(np.linalg.norm(way), .1)
    if room is None:
        h = np.zeros((int((far + 2 * abs(ears[2]) + 2) / V.C * SR) + 400, 2))
        for p, k in ((at, 1.0), (at * [1, 1, -1], .45)):
            for s in (0, 1):
                d = max(np.linalg.norm(p - ears - (-.085, .085)[s] * right), .1)
                h[int(round(d / V.C * SR)), s] += k / d
    else:
        lo, hi = np.array(room, float).T
        for q, name in ((at, "the sound"), (ears, "the camera")):
            if (q < lo).any() or (q > hi).any():
                raise ValueError("%s at %s is not inside the room %s" % (name, tuple(q), room))
        h = V.between(hi - lo, walls, at - lo, ears - lo, right, seed)
    # the two microphones of a camera look a little to the sides
    side = way @ right / far
    i = int(far / V.C * SR)
    h[max(0, i - 40):i + 60] *= db(3.0 * side * np.array([-1, 1]))
    if through:
        x = fftconvolve(x, V.fir(V.LOSS[through]))
    return np.stack([fftconvolve(x, h[:, s]) for s in (0, 1)], 1)


def hall(x, sec=1.1, seed=3):
    """only the echo of a small hall"""
    k = int(sec * SR)
    t = np.arange(k) / SR
    h = np.random.default_rng(seed).normal(size=(k, 2)) * np.exp(-t * 6.9 / 0.95)[:, None]
    return _echo(x, h * np.clip((t - 0.012) / 0.02, 0, 1)[:, None], (220, 5200))


def small_room(x):
    """puts dry effects into the same small room, quietly (-15 dB)"""
    k = int(0.32 * SR)
    h = np.random.default_rng(2).normal(size=(k, 2)) * np.exp(-np.arange(k) / SR * 17)[:, None]
    return x + _echo(x, h, (300, 5200)) * db(-15)


def _echo(x, h, band):
    h = sosfilt(butter(1, band, "band", fs=SR, output="sos"), h, axis=0)
    h /= np.sqrt((h ** 2).sum(0))
    return np.stack([fftconvolve(x[:, c], h[:, c])[:len(x)] for c in (0, 1)], 1)


def table(tracks, bed=None):
    """prints for {name: track} the middle level, the loudest 50 ms and its second; with bed = name of the room sound
    also how far each stands above it, in full and on a phone (420 Hz to 9 kHz: steps behind a door or a fridge are
    gone there)"""
    def peak(x):
        e = np.sqrt(np.maximum(np.convolve((x ** 2).mean(1), np.ones(2400) / 2400, "same")[::240], 1e-18))
        return 20 * np.log10(e.max()), e.argmax() * 240 / SR

    phone = lambda x: sosfilt(butter(4, (420, 9000), "band", fs=SR, output="sos"), x, axis=0)
    under = (level(tracks[bed]), level(phone(tracks[bed]))) if bed else None
    out = {}
    for k, x in tracks.items():
        p, t = peak(x)
        q = (p, t, p - under[0], peak(phone(x))[0] - under[1]) if bed else (p, t)
        out[k] = q
        above = "; above %s %+.0f dB, on a phone %+.0f dB" % (bed, *q[2:]) if bed and k != bed else ""
        print("%-14s middle %6.1f dB, loudest 50 ms %6.1f dB at %6.2f s%s" % (k, level(x), p, t, above))
    return out


def true_peak(x):
    """dB, looked at between the samples too"""
    return float(20 * np.log10(np.abs(resample_poly(x, 4, 1, axis=0)).max() + 1e-12))


def master(x, target=-14.0, ceil=-1.2):
    """loudness to `target` LUFS with a limiter that looks ahead (checked at four times the sample rate)"""
    x = x * db(target - loud(x))
    for _ in range(3):
        up = np.abs(resample_poly(x, 4, 1, axis=0)).max(1).reshape(-1, 4).max(1)[:len(x)]
        need = np.minimum(1, db(ceil) / (maximum_filter1d(up, int(0.006 * SR)) + 1e-9))
        y = x * np.minimum(gaussian_filter1d(need, 0.0016 * SR), 1)[:, None]
        d = target - loud(y)
        if abs(d) < 0.15:
            break
        x = x * db(d)
    return y * min(1, db(ceil + 0.2 - true_peak(y)))


def safe_for_aac(path, limit=-1.0, kbps="320k"):
    """encodes the mix as the film does (AAC), and where it comes out above `limit` dB the mix itself is lowered,
    softly over 0.2 s. Returns [(second, dB found)]"""
    x, sr = sf.read(path, always_2d=True)
    sub, found, tmp, ff = sf.info(path).subtype, [], os.path.splitext(path)[0] + "_aac_test", moviekit.tool("ffmpeg")
    for _ in range(5):
        sf.write(tmp + ".wav", x, sr, subtype=sub)
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", tmp + ".wav", "-c:a", "aac", "-b:a", kbps, "-ar", "48000",
                        tmp + ".m4a"], check=True)
        raw = subprocess.run([ff, "-loglevel", "error", "-i", tmp + ".m4a", "-f", "f32le", "-ac", "2", "-ar", str(sr),
                              "-"], capture_output=True, check=True).stdout
        a = np.abs(np.frombuffer(raw, np.float32).reshape(-1, 2)).max(1)
        hot = np.nonzero(a > db(limit))[0]
        if not len(hot):
            break
        for g in np.split(hot, np.nonzero(np.diff(hot) > 0.1 * sr)[0] + 1):
            m = g[a[g].argmax()]
            found.append((round(float(m / sr), 3), round(float(20 * np.log10(a[m])), 2)))
            h = int(0.1 * sr)
            i = np.arange(max(m - h, 0), min(m + h, len(x)))
            w = 0.5 + 0.5 * np.cos(np.pi * (i - m) / h)
            x[i] *= (1 - (1 - db(limit - 0.15) / a[m]) * w)[:, None]
    for e in (".wav", ".m4a"):
        os.path.exists(tmp + e) and os.remove(tmp + e)
    if found:
        sf.write(path, x, sr, subtype=sub)
    return found


def finish(rest, effects, out, target=-14.0, fade=0.7, end=None, limit=-1.0):
    """masters rest + effects, fades out before second `end` (default: the end of the track), writes OUT.wav,
    OUT_effects.wav (as loud as in the mix) and OUT_plan.json for owners, prints the numbers"""
    mix = rest + effects
    y = master(mix, target)
    e, k = len(y) if end is None else int(end * SR), int(fade * SR)
    f = np.ones(len(y))
    f[e - k:e] = np.cos(np.linspace(0, np.pi / 2, k)) ** 1.2
    f[e:] = 0
    y = y * f[:, None]
    sf.write(out, y, SR, subtype="PCM_24")
    stem = os.path.splitext(out)[0]
    # what the desk did to the whole, moment by moment, done to the effects alone
    a, b = (np.sqrt(gaussian_filter1d((q ** 2).sum(1), 96) + 1e-16) for q in (y, mix))
    sf.write(stem + "_effects.wav", effects * np.clip(a / b, 0, db(60))[:, None], SR, subtype="PCM_24")
    sounds = owners.save(stem + "_plan.json")
    hot = safe_for_aac(out, limit)
    if hot:
        print("lowered for the AAC encoder (second, dB):", hot)
        y = load(out)
    r = dict(LUFS=round(loud(y), 2), true_peak=round(true_peak(y), 2), seconds=round(len(y) / SR, 3), sounds=sounds)
    print(json.dumps(r))
    return y
