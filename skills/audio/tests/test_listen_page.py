"""Does the page for the user's ears hold every sound whole, under the right number and equally loud?

    python kit.py test test_listen_page            5 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=python

import base64
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import listen_page
import my_sounds
import numpy as np
import soundfile as sf

bad, SR = [], 48000
D = tempfile.mkdtemp(dir=moviekit.temp()).replace("\\", "/")
g = np.random.default_rng(5)


def ok(name, good, what=""):
    print("TEST", "ok " if good else "BAD", name, "" if good else what)
    good or bad.append(name)


def tone(hz, seconds, level):
    """a tone that swells and dies, so that one can tell the sounds apart afterwards"""
    t = np.arange(int(seconds * SR)) / SR
    return np.sin(2 * np.pi * hz * t) * np.sin(np.pi * t / seconds) ** 2 * level + g.normal(size=len(t)) * 1e-4


def heard(page):
    """[(seconds, strongest tone, loudness)] of every sound in the page"""
    text = open(page, encoding="utf-8").read()
    out = []
    S = json.loads(re.search(r"const S=(\{.*?\})", text)[1])
    for k in sorted(S, key=int):
        r = subprocess.run([moviekit.tool("ffmpeg"), "-v", "error", "-i", "-", "-f", "f32le", "-ac", "2", "-ar",
                            str(SR), "-"], input=base64.b64decode(S[k]), capture_output=True)
        x = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(float)
        f = np.abs(np.fft.rfft(x.mean(1) * np.hanning(len(x))))
        out.append((len(x) / SR, float(np.argmax(f) * SR / len(x)), float(my_sounds.loud(x))))
    return text, out


my_sounds.use(D + "/shelf")
with contextlib.redirect_stdout(io.StringIO()):
    for n, hz, level, shelf, licence in (("low", 300, .5, "house", "own"), ("high", 1500, .02, "my room", "cc0")):
        sf.write(D + "/%s.wav" % n, tone(hz, 3, level), SR)
        my_sounds.add(D + "/%s.wav" % n, n, shelf, "%s tone: <made> here" % n, part={"all": (0, 3, 1.5)},
                      licence=licence, source="test")
    L = listen_page.page(list(my_sounds.table().values()), D + "/a.html", "Two & more")
text, A = heard(D + "/a.html")
ok("both sounds under their numbers", L == [(1, "low"), (2, "high")] and len(A) == 2, L)
ok("the right ones, and whole", [round(q[1] / 50) * 50 for q in A] == [300, 1500] and all(3 < q[0] < 3.3 for q in A), A)
ok("equally loud, although one was recorded 28 dB softer", abs(A[0][2] - A[1][2]) < 1.5, A)
ok("words of the table cannot become part of the page",
    "&lt;made&gt;" in text and "<made>" not in text and "Two &amp; more" in text)
ok("a room of one's own gets its heading", "My room" in text)
ok("nothing about handing on when all is free", "only for you" not in text)
my_sounds.table()["low"]["licence"] = "sonniss"
with contextlib.redirect_stdout(io.StringIO()):
    listen_page.page(list(my_sounds.table().values()), D + "/b.html", "x")
text = open(D + "/b.html", encoding="utf-8").read()
ok("with a sound of Sonniss the page says that it is private", "only for you" in text)
sys.argv = [listen_page.__file__, D + "/c.html", "--files", D + "/high.wav", D + "/low.wav", "--seconds", "2"]
with contextlib.redirect_stdout(io.StringIO()):
    import runpy
    runpy.run_path(listen_page.__file__, run_name="__main__")
text, C = heard(D + "/c.html")
ok("--files: any sounds, in the order given, cut to the length asked for",
    [round(q[1] / 50) * 50 for q in C] == [1500, 300] and all(1.9 < q[0] < 2.3 for q in C), C)
ok("and a list of the numbers", json.load(open(D + "/c_numbers.json")) == {"1": "high.wav", "2": "low.wav"})
shutil.rmtree(D)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
