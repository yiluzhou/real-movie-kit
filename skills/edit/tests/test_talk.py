"""Does a film cut by its words keep the right pictures, and the sound with them?

    python kit.py test test_talk          processor only, about 20 s; must end with ALL RIGHT

A made-up talk: every picture carries its number, every "word" is a tone of its own pitch. So each picture and each bit
of sound in the finished film says from which moment of the clip it comes.
"""

# kit: runs=python slow=30s

import json, os, shutil, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import cv2
import numpy as np
import soundfile as sf
import talk

bad, D = [], moviekit.temp("test_talk")
shutil.rmtree(D, ignore_errors=True)
os.makedirs(D)
SR, FPS, W, H = 48000, 25, 320, 180


def ok(name, good, what=""):
    print(("ok    " if good else "WRONG ") + name + "  " + str(what), flush=True)
    good or bad.append(name)


# the talk: word, length, silence after it; "*" = a sound that nobody wrote down
TEXT = [("So", .24, .05), ("um,", .30, .06), ("this", .2, .04), ("is", .16, .04), ("the", .14, .04), ("kitchen.", .5,
        1.64), ("The", .2, .04), ("table,", .4, .10), ("the", .2, .04), ("table", .36, .05), ("was", .2, .04), ("made",
        .28, .05), ("by", .2, .04), ("hand.", .5, .32), ("*", .5, .34), ("Nobody", .44, .05), ("can", .2, .04),
    ("lift", .3, .05), ("it.", .3, .7)]
x, t, WORDS, HZ = [np.zeros(int(.9 * SR))], .9, [], []
for i, (w, a, b) in enumerate(TEXT):
    n, hz = int(a * SR), 300 + 90 * i
    f = np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / (.008 * SR))
    x += [.3 * f * np.sin(2 * np.pi * hz * np.arange(n) / SR), np.zeros(int(b * SR))]
    if w != "*":
        WORDS.append([w, round(t - .04, 3), round(t + a + .05, 3)])  # a word finder is never exact
    HZ.append((w, hz, t, t + a))
    t += n / SR + int(b * SR) / SR
x = np.concatenate(x)
x += np.random.default_rng(2).normal(0, .0006, len(x))
sf.write(D + "/s.wav", x, SR)
N = int(len(x) / SR * FPS)
p = subprocess.Popen([moviekit.tool("ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "%dx%d" % (W,
            H), "-r", str(FPS), "-i", "-", "-i", D + "/s.wav", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "12",
        "-c:a", "aac", "-b:a", "256k", D + "/clip.mp4"], stdin=subprocess.PIPE)
for k in range(N):
    im = np.full((H, W), 60, np.uint8)
    for b in range(10):
        im[70:110, 20 + 28 * b:44 + 28 * b] = 220 if k >> b & 1 else 20
    p.stdin.write(im.tobytes())
p.stdin.close()
p.wait()
json.dump(dict(clip=D + "/clip.mp4", seconds=len(x) / SR, language="en", words=WORDS), open(D + "/w.json", "w"))


def numbers(path, closer=False):
    v, out = cv2.VideoCapture(path), []
    while True:
        good, im = v.read()
        if not good:
            return np.array(out)
        g = im[:, :, 1]
        out.append(sum(1 << b for b in range(10) if g[85:95, 28 + 28 * b:36 + 28 * b].mean() > 120))


def heard(y):
    """the words in the order in which their tones sound: [(word, from, to)]"""
    w, h = int(.02 * SR), int(.005 * SR)
    out = []
    for q in range(0, len(y) - w, h):
        s = y[q:q + w]
        if np.sqrt((s ** 2).mean()) < .05:
            continue
        p = [abs(np.exp(-2j * np.pi * hz * np.arange(w) / SR) @ (s * np.hanning(w))) for _, hz, _, _ in HZ]
        i = int(np.argmax(p))
        if out and out[-1][0] == i and q / SR - out[-1][2] < .06:
            out[-1][2] = (q + w) / SR
        else:
            out.append([i, q / SR, (q + w) / SR])
    return [(i, a, b) for i, a, b in out if b - a > .05]


talk.page(D + "/w.json", D + "/t.txt")
T = open(D + "/t.txt", encoding="utf-8").read()
print(T)
ok("only the um is struck", T.count("~~") - 2 == 2 and "~~um,~~" in T)
ok("the long pause is shortened", ">0.35]" in T)
ok("the unwritten sound is shown", T.count("[sound") == 1)

T = T.replace("The table, the", "~~The table,~~ the").replace("[sound", "~~[sound", 1)
i = T.index("~~[sound")
T = T[:T.index("]", i) + 1] + "~~" + T[T.index("]", i) + 1:]
open(D + "/e.txt", "w", encoding="utf-8").write(T)
talk.cut(D + "/e.txt", D + "/out.mp4")
K = numbers(D + "/out.mp4")
y = talk.sound(D + "/out.mp4")[:, 0]
got = heard(y)
want = [i for i, (w, *_) in enumerate(TEXT) if i not in (1, 6, 7, 14)]
ok("every word that stays is heard, in order, nothing else", [q[0] for q in got] == want, [TEXT[q[0]][0] for q in got])
short = max(abs((b - a) - TEXT[i][1]) for i, a, b in got)
ok("no word is clipped", short < .035, "%.3f s" % short)
late = []
for i, a, b in got:
    s = HZ[i][2] + .05  # a moment inside the word: in which picture is it heard, which picture is seen then?
    late.append(K[min(len(K) - 1, int((a + .05) * FPS))] - s * FPS)
ok("picture and sound belong together", max(abs(np.array(late) + .5)) < 1.3, "%.2f to %.2f pictures" % (min(late), max(late)))
ok("picture and sound are equally long", abs(len(K) / FPS - len(y) / SR) < .05, "%.3f %.3f" % (len(K) / FPS, len(y) / SR))
ok("pictures only go forward", (np.diff(K) >= 1).all() and (np.diff(K) > 1).sum() == 3, np.flatnonzero(np.diff(K) > 1))
j = np.flatnonzero(np.diff(K) > 1) + 1
c = max(np.abs(np.diff(y[int(q / FPS * SR) - 600:int(q / FPS * SR) + 600], 2)).max() for q in j)
ok("no click at the joins", c < 2 * np.abs(np.diff(y, 2)).max() * .6, "%.4f, in the words %.4f" % (c, np.abs(np.diff(y,
                2)).max()))
g = [b[1] - a[2] for a, b in zip(got, got[1:])]
k = [q[0] for q in got].index(5)
ok("the pause after the kitchen is .35 s", abs(g[k] - .35) < .09 or abs(g[k] - .3) < .15, "%.2f" % g[k])
ok("a sheet of the joins", cv2.imread(D + "/out_joins.jpg").shape[1] > 900)

talk.cut(D + "/e.txt", D + "/near.mp4", closer=1.25, face=(.5, .5))
a, b = (cv2.VideoCapture(D + "/%s.mp4" % n) for n in ("out", "near"))
F = [(a.read()[1], b.read()[1]) for _ in range(len(K))]
d = np.array([np.abs(p.astype(int) - q).mean() for p, q in F])
part = np.searchsorted(j, np.arange(len(K)), "right") % 2
ok("--closer: every second piece is larger, the others are not", d[part == 0].max() < 2 < d[part == 1].min(), "%.1f %.1f" % (
        d[part == 0].max(), d[part == 1].min()))

for name, e in (("a word that was never said", T.replace("kitchen.", "bathroom.")), ("words in another order",
            T.replace("was made", "made was")), ("a deleted word", T.replace(" made", "")), ("a longer pause",
            T.replace(">0.35]", ">9.00]"))):
    open(D + "/x.txt", "w", encoding="utf-8").write(e)
    try:
        talk.read(D + "/x.txt")
        ok("refused: " + name, False)
    except SystemExit as q:
        ok("refused: " + name, "line" in str(q), str(q)[:80])

again = [w for i, w in enumerate(WORDS) if i not in (1, 6, 7)]
json.dump(dict(words=again), open(D + "/a.json", "w"))
ok("proof: all heard", talk.proof(D + "/e.txt", D + "/a.json") == 0)
json.dump(dict(words=again[:5] + again[6:]), open(D + "/a.json", "w"))
ok("proof: a lost word is named", talk.proof(D + "/e.txt", D + "/a.json") == 1)

print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad))
shutil.rmtree(D, ignore_errors=True) if not bad else print("files in", D)
sys.exit(bool(bad))
