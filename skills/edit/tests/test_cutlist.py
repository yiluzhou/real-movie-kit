"""Does cutlist show the right second at the right moment, and put every sound on its place?

    python kit.py test test_cutlist             about 20 s, no graphics card; must end with ALL RIGHT

Every second of two made-up clips has a grey of its own, a white stripe says which part of the frame was kept.
"""

# kit: runs=python

import os
import shutil
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")
TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "cutlist.py")
D = moviekit.temp("test_cutlist")
RATE, W, H, SR = 24, 640, 360, 48000
bad = []


def ok(name, good, more=""):
    print("TEST %-4s %s  %s" % ("ok" if good else "BAD", name, more))
    good or bad.append(name)


def clip(name, first, long, rate=RATE):
    """every second is 8 steps brighter; a white stripe at a quarter of the width"""
    q = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(rate), "-i", "-",
            "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p", "-c:v", "libx264", "-crf", "6",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", D + "/" + name], stdin=subprocess.PIPE)
    for i in range(int(long * rate)):
        a = np.full((H, W), first + 8 * (i // rate), np.uint8)
        a[:60, 150:170] = 255
        q.stdin.write(np.repeat(a[..., None], 3, 2).tobytes())
    q.stdin.close()
    assert q.wait() == 0


def wav(name, x):
    subprocess.run([FF, "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", D + "/" + name],
            input=np.asarray(x, np.float32).tobytes(), check=True)


def run(text, *more):
    open(D + "/film.txt", "w", encoding="utf-8").write(text)
    return subprocess.run([sys.executable, TOOL, D + "/film.txt", *more], capture_output=True, text=True, encoding="utf-8")


def frames(path):
    c, out = cv2.VideoCapture(path), []
    while True:
        good, a = c.read()
        if not good:
            return np.array(out)
        out.append(a[..., 1])


def sound(path):
    r = subprocess.run([FF, "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32)


shutil.rmtree(D, ignore_errors=True)
os.makedirs(D)
clip("a one.mp4", 20, 6)
clip("b.mp4", 120, 6, 30)
t = np.arange(SR * 2) / SR
click = np.zeros(SR // 2)
click[:240] = .5 * np.sin(2 * np.pi * 1000 * t[:240])
wav("click.wav", click)
wav("voice.wav", .3 * np.sin(2 * np.pi * 300 * t))
wav("bed.wav", .3 * np.sin(2 * np.pi * 3000 * np.arange(SR * 12) / SR))
im = np.full((1080, 1920, 3), 60, np.uint8)
im[:, 480:484] = 255
cv2.imwrite(D + "/still.png", im)

r = run('''film 640x360 24          # a remark
shot "a one.mp4" 2-4.5
shot b.mp4 1-3 dissolve .5
shot "a one.mp4" 0-1 speed .5
still still.png 2
sound click.wav @3+.25
loud no
''', D + "/one.mp4")
p = frames(D + "/one.mp4")
mid = p[:, 200:300, 400:600].reshape(len(p), -1).mean(1)
ok("number of pictures", len(p) == 60 + 48 - 12 + 48 + 48, len(p))
for name, i, want in (("first picture", 0, 36), ("one second later", 24, 44), ("last before the dissolve", 47, 44), ("clip with 30 a second", 60, 128),
                      ("its last picture", 95, 136), ("half speed", 96, 20), ("half speed, end", 143, 20), ("still", 150, 60)):
    ok(name, abs(mid[i] - want) < 2.5, "%.1f, should be %d" % (mid[i], want))
u = (6 + 1) / 13
ok("middle of the dissolve", abs(mid[54] - ((1 - u) * 52 + u * 128)) < 3, "%.1f" % mid[54])
x = sound(D + "/one.mp4")
at = np.argmax(np.abs(x) > .1) / SR
ok("a sound that hangs on shot 3", abs(at - (96 / 24 + .25)) < .004, "%.3f s, should be 4.250" % at)

r = run('''film 360x640 24
shot "a one.mp4" 0-1 look .25,.5
shot "a one.mp4" 0-1 look .75,.5
''', D + "/two.mp4")
p = frames(D + "/two.mp4")
top = p[:, 30, :].astype(float)
col = np.nonzero(top[5] > 200)[0]
ok("upright: what one looks at is in the middle", len(col) and abs(col.mean() - 180) < 6, col.mean() if len(col) else "not seen")
ok("upright: looking to the other side", top[30].max() < 60)

r = run('''film 640x360 24
still still.png 12
voice voice.wav 5
music bed.wav 0 db -6
title "Words|in two lines" 1-4 at .5,.5 size 10 color #ffd84a     # a colour and a remark
''', D + "/three.mp4")
x = sound(D + "/three.mp4")
f = np.fft.rfftfreq(SR, 1 / SR)
part = lambda s: np.abs(np.fft.rfft(x[int(s * SR):int(s * SR) + SR]))[(f > 2900) & (f < 3100)].max()
ok("music steps back by 10 dB under the voice", abs(20 * np.log10(part(5.5) / part(2)) + 10) < .6, "%.1f dB" % (20 * np.log10(part(5.5) / part(2))))
ok("and comes back", abs(20 * np.log10(part(9) / part(2))) < .3)
q = subprocess.run([FF, "-hide_banner", "-i", D + "/three.mp4", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
loud = float(q[q.rfind("I:") + 2:].split()[0])
ok("loudness", abs(loud + 14) < .6, "%.1f LUFS" % loud)
p = frames(D + "/three.mp4")
ok("the title is there, in its time only", p[60, 140:220].max() > 205 and abs(p[10, 140:220, 200:600].max() - p[110, 140:220, 200:600].max()) < 6)
ok("colours are labelled", "bt709" in q)

r = run('film 640x360 24\nshot "a one.mp4" 2-9\n', "--check")
ok("a clip that is too short is refused", r.returncode == 1 and "WRONG line 2" in r.stdout)
r = run('film 640x360 24\nshot nothing.mp4 2-9\nshot b.mp4 1-2 wobble 3\nfoo\n', "--check")
ok("every fault with its line", r.returncode == 1 and all("line %d" % n in r.stdout for n in (2, 3, 4)), r.stdout.count("WRONG"))
r = run('film 640x360 24\nshot b.mp4 0-5\nvoice voice.wav 1\nvoice voice.wav 2\ntitle "much too many words to be read" 1-1.5\n', "--check")
ok("voices over each other and a short title are named", "still speaking" in r.stdout and "to read it" in r.stdout)
if not bad:
    shutil.rmtree(D, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: %s" % ", ".join(bad))
sys.exit(1 if bad else 0)
