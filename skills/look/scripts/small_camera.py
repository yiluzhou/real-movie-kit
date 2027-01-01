"""Makes a clean film look recorded by a small real camera: phone, action camera, drone, doorbell, dash camera.

Small cameras are not recognised by "noise and blur" but by what their little processor does: exposure that comes late,
noise that grows when light is short, a noise filter that smears flat areas like water colour and leaves edges alone,
lifted shadows, edges sharpened until they have a rim, and too few bits in the file. Here these steps follow each other
in the order in which a camera does them. Processor only, about 1 s a picture at 1080p.

    python kit.py run small_camera LIGHT_FOLDER OUT.mp4 [--kind phone]       pure light kept by record.py: best, because
                                                                             noise then follows the true light in lux
    python kit.py run small_camera FILM.mp4 OUT.mp4 --lux 300                a finished film; --lux: how bright the place was
    python kit.py run small_camera IN OUT.png --still 48 [--side PLAIN.png]  one picture, to choose by eye
    python kit.py run small_camera --test                                    20 s, ends with ALL RIGHT

    --kind     phone (default), action (wide, hard), drone, doorbell (bad), dash
    --strength 1    0 = clean, .6 = a good new phone by day, 1 = as built in, 1.4 = old phone
    --frames 1-240  --fps 24  --sound FILE.wav  --seed 7
    --lag .35       seconds until the exposure has followed a change of light (0 = fixed exposure)
    --ev 0          brighter (+) or darker (-) in stops than the automatic exposure chooses; -.7 saves a sunlit table
    --white auto    light folder: white balance of the scene, read from its look.npy; none = as the light is; or r,g,b
    --mbit 0        bit rate at 1080p; 0 = as the kind usually writes; 99 = no visible loss

Use it on the whole film or not at all, and only when the story says who holds this camera. It hides weaknesses of a
scene, so judge the scene first without it. What it does not do: shaking (skill camera: handheld, drone), rows that lean
in quick pans, a lens that hunts for focus.
"""

# kit: runs=python card=no test=self:--test from=night-train

# The order of the steps and the two-size noise filter are adapted from work/video.py of "night train"
# (https://github.com/lennystepn-hue/night-train, MIT License, Copyright (c) 2026 Lenny Enderle); rewritten, with light in
# lux, exposure over time, other camera kinds and a test.

import argparse
import glob
import json
import os
import re
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

Y = np.float32([.2126, .7152, .0722])
# bend: barrel distortion at the corner; fringe: colour seams, share of the radius; glare: light spilled round bright places;
# full: electrons of a pixel at white with base sensitivity (small pixels hold few); read: noise of reading, electrons;
# calm: strength of the noise filter; rim: sharpening; open: how much shadows are lifted; mbit: at 1080p and 24 to 30 pictures
KINDS = dict(
    phone=dict(bend=.00, fringe=.0003, glare=.05, corner=.10, full=6000, read=1.6, calm=.8, rim=.45, open=.28, colour=1.08, mbit=14),
    action=dict(bend=.10, fringe=.0008, glare=.09, corner=.22, full=3500, read=2.2, calm=.9, rim=.75, open=.22, colour=1.16, mbit=18),
    drone=dict(bend=.02, fringe=.0005, glare=.06, corner=.16, full=9000, read=1.8, calm=.6, rim=.50, open=.22, colour=1.06, mbit=22),
    doorbell=dict(bend=.22, fringe=.0016, glare=.14, corner=.35, full=1800, read=4.0, calm=1.4, rim=.95, open=.34, colour=.88, mbit=2.2),
    dash=dict(bend=.14, fringe=.0012, glare=.12, corner=.28, full=2600, read=3.0, calm=1.1, rim=.85, open=.30, colour=.95, mbit=8),
)
BASE_LUX = 1000.                                        # with this light on a scene a small camera works at its base sensitivity (f/1.8, 1/60 s)


def blur(a, s):
    return cv2.GaussianBlur(a, (0, 0), s, borderType=cv2.BORDER_REPLICATE)


def guided(x, r, e):
    """noise filter that keeps edges: every colour is a straight line of the brightness in its little window"""
    l = np.log1p(np.maximum(x, 0) * 24)
    g = l @ np.float32([.3, .59, .11])
    box = lambda q: cv2.blur(q, (r, r), borderType=cv2.BORDER_REPLICATE)
    m = box(g)
    v = box(g * g) - m * m
    out = np.empty_like(x)
    for c in range(3):
        p = l[..., c]
        q = box(p)
        a = (box(g * p) - m * q) / (v + e)
        out[..., c] = np.expm1(box(a) * g + box(q - a * m)) / 24
    return out


def meter(x):
    """what the camera thinks how bright the picture is: the middle counts twice, lamps and sun hardly"""
    g = cv2.resize(x, (64, 36), interpolation=cv2.INTER_AREA) @ Y
    yy, xx = np.mgrid[-1:1:36j, -1:1:64j]
    w = 1 + np.exp(-3 * (xx ** 2 + yy ** 2))
    return float(np.exp((np.log(np.clip(g, 1e-5, 4 * np.median(g) + 1e-4)) * w).sum() / w.sum()))


def follow(levels, fps, lag):
    """exposure over time: aims at middle grey, starts a little late, closes the gap softly"""
    want = np.log(.16 / np.maximum(levels, 1e-6))
    if lag <= 0:
        return np.exp(np.full(len(want), want.mean()))
    e, out = want[0], []
    late = max(0, int(round(.12 * fps)))
    for i in range(len(want)):
        d = want[max(0, i - late)] - e
        if abs(d) > .05:                                # small changes are left alone, otherwise the picture would breathe
            e += d * (1 - np.exp(-1 / (lag * fps)))
        out.append(e)
    return np.exp(np.array(out))


def lens(x, K):
    h, w = x.shape[:2]
    if K["bend"] < 1e-4 and K["fringe"] < 1e-5:
        return x
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = (xx - (w - 1) / 2) / (w / 2), (yy - (h - 1) / 2) / (w / 2)
    far = 1 + (h / w) ** 2
    k = (1 + K["bend"] * (u * u + v * v) / far) / (1 + K["bend"])          # the corner stays the corner: nothing outside is needed
    out = np.empty_like(x)
    for c, m in enumerate((1 + K["fringe"], 1., 1 - K["fringe"])):
        out[..., c] = cv2.remap(x[..., c], u * k * m * w / 2 + (w - 1) / 2, v * k * m * w / 2 + (h - 1) / 2, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return np.maximum(out, 0)


def record(x, expose, K, rng, strength=1.0, lux=None):
    """one picture of light (1 = 1000 lux on white) -> picture values 0..1. lux: light of the place if x has no true units"""
    s = strength
    x = np.ascontiguousarray(x, np.float32) * np.float32(expose)
    gain = max(1., expose / .55 if lux is None else BASE_LUX / max(lux, 1e-2))          # how far the sensor has to be turned up
    x = lens(x, dict(K, bend=K["bend"], fringe=K["fringe"] * s))
    h, w = x.shape[:2]
    # light spills inside the little lens
    hot = np.minimum(np.maximum(x - 1, 0), 30)
    if hot.max() > 0:
        q = cv2.resize(hot, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
        spill = .5 * blur(hot, w / 480) + cv2.resize(.3 * blur(q, w / 700) + .2 * blur(q, w / 140), (w, h), interpolation=cv2.INTER_LINEAR)
        x = np.minimum(x, 30) * (1 - .5 * K["glare"]) + K["glare"] * s * spill
    yy, xx = np.ogrid[0:h, 0:w]
    r2 = (((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (w / 2)) ** 2) / (1 + (h / w) ** 2)
    x = x * (1 - K["corner"] * s * r2.astype(np.float32) ** 1.3)[..., None]
    # electrons: few of them in short light, and some that the electronics add
    full = K["full"] / gain
    e = np.minimum(x, 1.6) * full
    sd = np.sqrt(np.maximum(e, 0) + K["read"] ** 2) / full * s
    fine = rng.standard_normal(x.shape, np.float32)
    shared = rng.standard_normal((h, w, 1), np.float32)
    x = np.minimum(x, 1.6) + sd * (.62 * fine + .78 * shared)
    # the noise filter: small windows everywhere, large ones where nothing is going on
    dirty = float(np.sqrt(.18 * full + K["read"] ** 2) / (.18 * full))                  # noise in middle grey, share
    c = min(1.6, K["calm"] * s * min(1.6, .35 + 6 * dirty))
    if c > .02:
        g = np.log1p(np.maximum(x, 0) @ Y * 24)
        m = cv2.blur(g, (31, 31))
        v = cv2.blur(g * g, (31, 31)) - m * m
        flat = np.clip(1 - cv2.blur(v, (25, 25)) / (.006 + 3 * dirty ** 2), 0, 1)[..., None]
        k = max(3, int(round(w / 1920 * 7)) | 1)
        a = min(.9, .62 * c)
        x = (1 - a) * x + a * guided(x, k, .003 + 2 * dirty ** 2)
        b = min(.92, .62 * c) * flat
        x = x * (1 - b) + guided(x, 4 * k + 3, .004 + 3 * dirty ** 2) * b
    # shadows are lifted where the surroundings are dark, as phones do
    x = np.maximum(x, 0)
    if K["open"] > 0:
        g = cv2.resize(np.log(x @ Y + 2e-3), (w // 8, h // 8), interpolation=cv2.INTER_AREA)
        b = cv2.resize(blur(g, w / 260), (w, h), interpolation=cv2.INTER_LINEAR)
        x = x * np.exp(np.clip(np.log(.18) - b, -1.2, 2.2) * K["open"] * s)[..., None]
    t = np.clip(x * (2.51 * x + .03) / (x * (2.43 * x + .59) + .14), 0, 1) ** np.float32(1 / 2.2)
    l = (t @ Y)[..., None]
    t = l + (t - l) * (1 + (K["colour"] - 1) * s)
    f = w / 1920
    t = t + K["rim"] * s * ((t - blur(t, 1.5 * f)) + .15 * (t - blur(t, 8 * f)))
    return np.clip(t, 0, 1)


# ---- what comes in and goes out


def light_folder(p):
    return sorted(glob.glob(glob.escape(p) + "/*.exr")) if os.path.isdir(p) else []


def read_light(p):
    """the light of one picture out of an EXR file, whatever its channels are called"""
    import OpenEXR

    single = {}
    with OpenEXR.File(p) as f:
        for n, c in f.channels().items():
            a = np.asarray(c.pixels)
            if a.ndim == 3 and ("Combined" in n or n in ("RGB", "RGBA")):
                return np.maximum(np.nan_to_num(a[..., :3].astype(np.float32), posinf=6e4), 0)
            if a.ndim == 2 and n.split(".")[-1] in "RGB":
                single.setdefault(n.split(".")[-1], a.astype(np.float32))
    return np.maximum(np.nan_to_num(np.dstack([single[q] for q in "RGB"]), posinf=6e4), 0)


def white(what, folder):
    """the colour of light that shall look white, brightness 1. auto: from look.npy beside the pictures (record.py keeps it)"""
    if what not in ("auto", "none"):
        w = np.float32([float(q) for q in what.split(",")])
    elif what == "none" or not os.path.exists(folder + "/look.npy"):
        return np.ones(3, np.float32)
    else:
        from scipy.ndimage import map_coordinates

        T = np.load(folder + "/look.npy")                                    # stops from -14 to 10 along r, g, b -> picture values
        show = lambda x: np.array([map_coordinates(T[..., c], (x[:, None] + 14) / 24 * (T.shape[0] - 1), order=1, mode="nearest")[0] for c in range(3)])
        x = np.full(3, -2.5)
        for _ in range(200):                                                 # until this light comes out as an even middle grey
            x = x + np.clip((.46 - show(x)) * 4, -1, 1)
        w = (2. ** x).astype(np.float32)
    return w / float(w @ Y)


def film_pictures(p, first, last):
    """a finished film as light: its tone curve is turned round roughly, so that noise and glare fall where they should"""
    c = cv2.VideoCapture(p)
    fps = c.get(cv2.CAP_PROP_FPS) or 24
    i = 0
    while True:
        ok, b = c.read()
        i += 1
        if not ok or last and i > last:
            break
        if i >= first:
            v = np.clip(b[:, :, ::-1].astype(np.float32) / 255, 0, .995) ** 2.2
            yield i, v * (1 + 1.6 * v ** 3), fps


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], usage=__doc__)
    ap.add_argument("src", nargs="?")
    ap.add_argument("out", nargs="?")
    for n, d in dict(kind="phone", strength=1., frames="", fps=0., sound="", seed=7, lag=.35, mbit=0., still=0, side="", lux=0., ev=0., white="auto").items():
        ap.add_argument("--" + n, default=d, type=type(d))
    ap.add_argument("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        return test()
    if not a.src or not a.out or a.kind not in KINDS:
        sys.exit(__doc__)
    K = KINDS[a.kind]
    L = light_folder(a.src)
    first, last = ([int(q) for q in (a.frames.split("-") * 2)[:2]] if a.frames else [1, 0]) if not a.still else [a.still, a.still]
    if L:
        num = lambda p: int(re.findall(r"\d+", os.path.basename(p))[-1])
        L = [p for p in L if num(p) >= first and (not last or num(p) <= last)]
        W = white(a.white, a.src)
        levels = np.array([meter(read_light(p) / W) for p in L])
        fps = a.fps or 24
        pictures = ((i, read_light(p) / W, fps) for i, p in enumerate(L))
    else:
        levels = []
        for i, x, fps in film_pictures(a.src, first, last):
            levels.append(meter(x))
        levels = np.array(levels)
        fps = a.fps or fps
        pictures = film_pictures(a.src, first, last)
    if not len(levels):
        sys.exit("no pictures found in " + a.src)
    lux = None if L else a.lux or 500.
    E = follow(levels, fps, a.lag) * 2 ** a.ev
    pipe = None
    for n, (i, x, _) in enumerate(pictures):
        t = record(x, E[min(n, len(E) - 1)], K, np.random.default_rng([a.seed, i]), a.strength, a.lux or lux)
        b = (t[:, :, ::-1] * 255 + np.random.default_rng([a.seed, i, 1]).random(t.shape, np.float32)).clip(0, 255).astype(np.uint8)
        if a.still:
            if a.side:
                s = cv2.imread(a.side)
                b = np.hstack([cv2.resize(s, (b.shape[1], b.shape[0]), interpolation=cv2.INTER_AREA), b])
            cv2.imwrite(a.out, b)
            break
        if pipe is None:
            h, w = b.shape[:2]
            rate = (a.mbit or K["mbit"]) * (w * h / 2073600) ** .75
            sound = ["-i", a.sound, "-c:a", "aac", "-b:a", "160k", "-shortest"] if a.sound else []
            quality = ["-crf", "12"] if a.mbit >= 99 else ["-b:v", "%.2fM" % rate, "-maxrate", "%.2fM" % (1.3 * rate), "-bufsize", "%.2fM" % rate]
            pipe = subprocess.Popen([moviekit.tool("ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (w, h), "-r", str(fps), "-i", "-", *sound, "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                                     "-c:v", "libx264", "-preset", "fast", *quality, "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
        pipe.stdin.write(b.tobytes())
    if pipe:
        pipe.stdin.close()
        pipe.wait()
    print("SMALL CAMERA %s, %d pictures, exposure from %.2f to %.2f stops: %s" % (a.kind, 1 if a.still else n + 1, np.log2(E.min()), np.log2(E.max()), a.out))


def test():
    bad = []

    def say(what, ok, more=""):
        print("TEST %s  %s %s" % ("ok " if ok else "BAD", what, more))
        bad.extend([] if ok else [what])

    K = dict(KINDS["phone"], calm=0, rim=0, open=0, glare=0, corner=0, fringe=0)
    grey = np.full((360, 640, 3), .18, np.float32)

    def noise(lux):
        t = record(grey, 1., K, np.random.default_rng(1), 1., lux)
        return t.std() / t.mean(), t.mean()

    a, b = noise(1000), noise(100)
    want = lambda lux: np.sqrt(.18 * 6000 * min(1, lux / 1000) + 1.6 ** 2) / (.18 * 6000 * min(1, lux / 1000))
    say("noise grows as physics says when light gets short", abs(b[0] / a[0] / (want(100) / want(1000)) - 1) < .05, "%.2f times at a tenth of the light, expected %.2f" % (b[0] / a[0], want(100) / want(1000)))
    say("middle grey stays middle grey", .40 < a[1] < .56 and abs(a[1] - b[1]) < .03, "%.2f and %.2f" % (a[1], b[1]))
    lv = np.r_[np.full(48, .2), np.full(96, .8)]
    e = np.log2(follow(lv, 24, .35))
    gone = (e[48:] - e[0]) / (-2)
    t63 = np.argmax(gone > .632) / 24
    say("exposure follows late and softly", .3 < t63 < .65 and abs(gone[-1] - 1) < .06 and gone[1] == 0, "63 %% after %.2f s" % t63)
    wall = np.zeros((360, 640, 3), np.float32)
    wall[:, 320:] = .5
    wall[:, :320] = .15
    N = KINDS["phone"]
    q = record(wall, 1., dict(N, rim=0, open=0, glare=0, corner=0, fringe=0), np.random.default_rng(2), 1., 20)
    r = record(wall, 1., dict(N, calm=0, rim=0, open=0, glare=0, corner=0, fringe=0), np.random.default_rng(2), 1., 20)
    step = lambda z: z[:, 324:330].mean() - z[:, 310:316].mean()
    say("the noise filter smears flat areas and leaves the edge", q[:, 40:280].std() < .45 * r[:, 40:280].std() and step(q) > .88 * step(r), "noise %.3f to %.3f, edge %.2f to %.2f" % (r[:, 40:280].std(), q[:, 40:280].std(), step(r), step(q)))
    s = record(wall, 1., dict(N, calm=0, open=0, glare=0, corner=0, fringe=0), np.random.default_rng(2), 1., 1e5)
    say("sharpening leaves a rim", s[:, 320:322].mean() > s[:, 340:600].mean() + .01, "%.3f beside the edge, %.3f elsewhere" % (s[:, 320:322].mean(), s[:, 340:600].mean()))
    line = np.zeros((360, 640, 3), np.float32)
    line[70:73] = 1
    z = lens(line, dict(bend=.2, fringe=0))[..., 1]
    at = lambda x: (z[:110, x] * np.arange(110)).sum() / z[:110, x].sum()
    say("straight lines bend outwards in the middle of the edge", at(320) < at(20) - 2, "%.1f in the middle, %.1f at the side" % (at(320), at(20)))
    say("the same number gives the same picture", np.array_equal(record(wall, 1., N, np.random.default_rng([7, 3])), record(wall, 1., N, np.random.default_rng([7, 3]))))
    d = moviekit.temp("test_small_camera")
    p = subprocess.run([moviekit.tool("ffmpeg"), "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=24:d=1", "-pix_fmt", "yuv420p", d + "/in.mp4"])
    sys.argv = ["x", d + "/in.mp4", d + "/out.mp4", "--kind", "doorbell", "--lux", "30"]
    main()
    c = cv2.VideoCapture(d + "/out.mp4")
    say("a whole film goes through", int(c.get(cv2.CAP_PROP_FRAME_COUNT)) == 24 and c.get(cv2.CAP_PROP_FPS) == 24)
    g = np.linspace(-14, 10, 33)
    sun = np.float32([1.5, .95, .45])
    T = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1)                    # a look whose camera was balanced for warm light
    np.save(d + "/look.npy", np.clip((T - np.log2(sun) + 9) / 14, 0, 1))
    w = white("auto", d)
    say("the white balance of the scene is found again", np.abs(w / w[1] / (sun / sun[1]) - 1).max() < .03, str(np.round(w / w[1], 2)))
    print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))


if __name__ == "__main__":
    main()
