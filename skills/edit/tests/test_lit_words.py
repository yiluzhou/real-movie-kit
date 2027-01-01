"""Are the words of lit_words there at their time, lit at their time, and is the rest of the film left alone?

    python kit.py test test_lit_words             about 8 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=python

import json
import os
import shutil
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")
TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "lit_words.py")
D = moviekit.temp("test_lit_words")
bad = []


def ok(name, good, more=""):
    print("TEST %-4s %s  %s" % ("ok" if good else "BAD", name, more))
    good or bad.append(name)


def run(*a):
    return subprocess.run([sys.executable, TOOL, *a], capture_output=True, text=True, encoding="utf-8")


shutil.rmtree(D, ignore_errors=True)
os.makedirs(D)
subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x304050:s=1280x720:r=24:d=6", "-f", "lavfi", "-i",
        "sine=frequency=440:duration=6", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-c:a", "aac", D + "/in.mp4"], check=True)
W = [["Row", 1.0, 1.5], ["row", 1.5, 2.0], ["row", 2.0, 2.5], ["your", 2.5, 3.0], ["*boat.", 3.0, 3.5], ["Gently", 4.5, 5.0], ["down", 5.0, 5.5]]
json.dump(dict(words=W), open(D + "/words.json", "w"))
r = run(D + "/in.mp4", D + "/words.json", D + "/out.mp4", "--size", "8")
ok("it runs", r.returncode == 0, r.stdout.strip()[-60:] + r.stderr[-200:])


def frames(p):
    c, out = cv2.VideoCapture(p), []
    while True:
        good, a = c.read()
        if not good:
            return np.array(out).astype(float)
        out.append(a)


a, b = frames(D + "/in.mp4"), frames(D + "/out.mp4")
ok("as many pictures as before", len(a) == len(b) == 144)
ok("the picture above the words is untouched", np.abs(a[:, :500] - b[:, :500]).mean() < 1.2, "%.2f" % np.abs(a[:, :500] - b[:, :500]).mean())
there = [b[int(t * 24), 560:].max() - a[0, 600, 600].max() > 40 for t in (.4, .9, 3.7, 4.05, 4.9, 5.97)]
ok("a line comes before its first word and goes after its last", there == [False, True, True, False, True, False], there)
line = b[60, 560:]                                                  # 2.5 s: where are the columns of the words?
on = np.nonzero((b[int(1.05 * 24) + 3, 560:].max(-1) - 80 > 60).any(0))[0]
gaps = np.nonzero(np.diff(on) > 12)[0]
words = np.split(on, gaps + 1)
ok("five words in the line", len(words) == 5, [int(w[0]) for w in words])
if len(words) == 5:
    yellow = lambda t, w: (b[int(t * 24), 560:, w[0]:w[-1], 2] - b[int(t * 24), 560:, w[0]:w[-1], 0]).max()
    lit = [int(np.argmax([yellow(t, w) for w in words[:4]])) for t in (1.3, 1.8, 2.3, 2.8)]
    ok("the word being heard is lit, one after the other", lit == [0, 1, 2, 3], lit)
    strong = [b[int(1.3 * 24), 560:, w[0]:w[-1]].max() for w in words[:4]]
    ok("the others are see-through", strong[0] - max(strong[1:]) > 30, [int(q) for q in strong])
sound = [subprocess.run([FF, "-v", "error", "-i", p, "-map", "0:a", "-c", "copy", "-f", "md5", "-"], capture_output=True).stdout for p in (D + "/in.mp4", D + "/out.mp4")]
ok("the sound is the same to the last bit", sound[0] == sound[1] and len(sound[0]) > 10)
subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0xf0f0f0:s=1280x720:r=24:d=6", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", D + "/bright.mp4"], check=True)
r = run(D + "/bright.mp4", D + "/words.json", D + "/bright_out.mp4", "--size", "8")
c = frames(D + "/bright_out.mp4")
ok("dark letters on bright ground", r.returncode == 0 and c[60, 560:].min() < 60 and "LOOK" not in r.stdout, "%.0f" % c[60, 560:].min())
r = run(D + "/bright.mp4", D + "/words.json", D + "/bright_out.mp4", "--ink", "light")
ok("light letters on bright ground are named", r.stdout.count("bright ground") == 2)
run(D + "/words.json", D + "/out.srt")
t = open(D + "/out.srt", encoding="utf-8").read()
ok("subtitles", t.startswith("1\n00:00:00,700 --> 00:00:03,900\nRow row row your boat.\n") and t.count("-->") == 2)
json.dump(dict(lines=[[["a", 1, 2], ["b", .5, 1]]]), open(D + "/bad.json", "w"))
ok("times that run backwards are refused", run(D + "/bad.json", D + "/x.srt").returncode == 1)
if not bad:
    shutil.rmtree(D, ignore_errors=True)
print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad))
sys.exit(1 if bad else 0)
