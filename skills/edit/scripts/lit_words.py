"""Writes spoken or sung words under a film and lights each one up while it is heard: sing-along songs, upright films, clips without sound.

    python kit.py run lit_words FILM.mp4 WORDS.json OUT.mp4                         lines of at most 6 words, thin and half see-through
    python kit.py run lit_words FILM.mp4 WORDS.json OUT.mp4 --solid .9 --size 7     more solid, larger
    python kit.py run lit_words FILM.mp4 WORDS.json --look OUT.jpg                  one picture from the middle of six lines
    python kit.py run lit_words WORDS.json OUT.srt                                  only a file with subtitles for the platform

WORDS.json is what `talk_words` writes, or {"lines": [[["Row", 1.0, 1.4], ["your", 1.4, 1.7]], ...]} when the lines are known (a song):
word, begin, end in seconds. A word with * in front keeps the second colour.

    --place .9         height of the line in the picture (upright: .68, above the buttons of the apps)
    --size 5           height of the letters in percent of the picture (upright: of the width)
    --solid .55        how solid the words are; the word being heard is always fully there
    --ink auto         light letters, or dark ones when the ground under most lines is bright; light or dark decides it by hand
    --light "#ffe08a"  colour of the word being heard; --second "#8fe6f4" for words with * (dark letters: "#b4410e", "#0b6b86")
    --most 6           words in a line; a line also ends at a pause of .6 s and at . ! ?
    --font FILE        another font

Nothing hops from word to word and no box lies behind the words: both were disturbing when people watched. A line comes .3 s before its
first word. The sound is copied untouched. Measured: 1920x1080 about 80 pictures a second.
"""

# kit: runs=python card=no test=test_lit_words

import argparse
import json
import os
import re
import subprocess
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import titles

FF = moviekit.tool("ffmpeg")


def lines(J, most):
    """-> [[(word, begin, end, second colour)]]"""
    if "lines" in J:
        L = [[(str(w[0]), float(w[1]), float(w[2])) for w in q] for q in J["lines"] if q]
    else:
        L, now = [], []
        for w in J["words"]:
            w = (str(w[0]).strip(), float(w[1]), float(w[2]))
            if not w[0]:
                continue
            if now and (len(now) >= most or w[1] - now[-1][2] > .6 or re.search(r"[.!?]$", now[-1][0])):
                L.append(now)
                now = []
            now.append(w)
        if now:
            L.append(now)
    out = [[(w.lstrip("*"), a, b, w.startswith("*")) for w, a, b in q] for q in L]
    for q in out:
        for (_, a, b, _), (w, c, _, _) in zip(q, q[1:]):
            if c < a - 1e-6 or b < a:
                sys.exit("WRONG the times of %r run backwards" % w)
    return out


def spans(L):
    """when each line is there: from .3 s before its first word to .4 s after its last one, never two at once"""
    out = []
    for i, q in enumerate(L):
        a = max(0.0, q[0][1] - .3)
        if out:
            a = max(a, min(out[-1][1], q[0][1] - .05))
            out[-1][1] = min(out[-1][1], a)
        out.append([a, q[-1][2] + .4])
    return out


def srt(L, S, path):
    def t(x):
        n = int(round(x * 1000))
        return "%02d:%02d:%02d,%03d" % (n // 3600000, n // 60000 % 60, n // 1000 % 60, n % 1000)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for i, (q, (a, b)) in enumerate(zip(L, S), 1):
            f.write("%d\n%s --> %s\n%s\n\n" % (i, t(a), t(b), " ".join(w[0] for w in q)))


class Painter:
    def __init__(self, L, W, H, size, place, solid, light, second, font, dark=False):
        self.L, self.S, self.W, self.H = L, spans(L), W, H
        self.solid, self.light, self.second, self.font = solid, titles.hexc(light), titles.hexc(second), font
        self.dark, self.ink = dark, titles.hexc("#101820" if dark else "#ffffff")
        self.px = size / 100 * min(W, H)
        self.base = place * H
        self.set = [self.lay(q) for q in L]
        self.top, self.low = int(max(0, self.base - 2.2 * self.px)), int(min(H, self.base + 1.2 * self.px))

    def lay(self, q):
        """size and place of every word; a line that is too long gets smaller"""
        size = self.px
        for _ in range(3):
            w = [titles.mask(x[0], self.font, round(size, 2))[2] for x in q]
            gap = .3 * size
            long = sum(w) + gap * (len(w) - 1)
            if long <= .9 * self.W:
                break
            size *= .9 * self.W / long
        x, out = (self.W - long) / 2, []
        for k in w:
            out.append(x)
            x += k + gap
        return size, out

    def paint(self, a, t):
        """a: uint8 rows x columns x 3, red green blue; only the strip with the words is touched"""
        on = [i for i, (b, e) in enumerate(self.S) if b <= t < e]
        if not on:
            return False
        r = a[self.top:self.low].astype(np.float32) / 255
        for i in on:
            b, e = self.S[i]
            there = float(np.clip((t - b) / .15, 0, 1) * np.clip((e - t) / .15, 0, 1))
            size, X = self.set[i]
            for (w, p, q, star), x in zip(self.L[i], X):
                lit = float(titles.S(p - .06, p + .04, t) * (1 - titles.S(q, q + .12, t)))
                col = self.second if star else self.ink
                col = col + (self.light - col) * lit * (0 if star else 1)
                titles.write(r, w, self.font, size, x, self.base - self.top, col, a=there * (self.solid + (1 - self.solid) * lit),
                        dark=0 if self.dark else .75, k=self.H / 1440, wide=0)
        a[self.top:self.low] = (np.clip(r, 0, 1) * 255 + .5).astype(np.uint8)
        return True


def main():
    ap = argparse.ArgumentParser()
    A = ap.add_argument
    A("files", nargs="+")
    A("--look")
    A("--place", type=float)
    A("--size", type=float, default=5)
    A("--solid", type=float, default=.55)
    A("--ink", choices=["auto", "light", "dark"], default="auto")
    A("--light")
    A("--second")
    A("--most", type=int, default=6)
    A("--font", default=titles.F_SB)
    A("--crf", type=int, default=14)
    a = ap.parse_args()
    if a.files[0].lower().endswith(".json"):
        L = lines(json.load(open(a.files[0], encoding="utf-8")), a.most)
        srt(L, spans(L), a.files[1])
        print("WORDS %d lines in %s" % (len(L), a.files[1]))
        return
    film = a.files[0]
    L = lines(json.load(open(a.files[1], encoding="utf-8")), a.most)
    c = cv2.VideoCapture(film)
    fps, n = c.get(5), int(c.get(7))
    good, p = c.read()
    if not good:
        sys.exit("WRONG no pictures in " + film)
    H, W = p.shape[:2]
    place = a.place or (.68 if H > W else .9)
    ground = []                                                     # how bright is it under each line, 0 to 1
    for q in L:
        c.set(1, min(int((q[0][1] + q[-1][2]) / 2 * fps), n - 1))
        good, p = c.read()
        y = int(place * H)
        ground.append(float(np.median(p[max(0, y - H // 20):y + H // 50, W // 5:-W // 5])) / 255 if good else .3)
    dark = a.ink == "dark" or a.ink == "auto" and np.mean([g > .62 for g in ground]) > .5
    for i, g in enumerate(ground):
        if g > .62 and not dark or g < .38 and dark:
            print("LOOK  line %d: %s letters on %s ground: %s" % (i + 1, *(("dark", "dark") if dark else ("light", "bright")), " ".join(w[0] for w in L[i])))
    light, second = ("#b4410e", "#0b6b86") if dark else ("#ffe08a", "#8fe6f4")
    P = Painter(L, W, H, a.size, place, a.solid, a.light or light, a.second or second, a.font, dark)
    late = [q for q in L if q[0][1] > n / fps]
    for i, (q, (size, _)) in enumerate(zip(L, P.set)):
        if size < .8 * P.px:
            print("LOOK  line %d is long and %d %% smaller than the others: %s" % (i + 1, 100 - 100 * size / P.px, " ".join(w[0] for w in q)))
        if size < .03 * min(W, H):
            print("LOOK  line %d is too small for a phone" % (i + 1))
    if late:
        print("LOOK  %d lines begin after the end of the film" % len(late))
    if a.look:
        cells = []
        for i in np.unique(np.linspace(0, len(L) - 1, 6).round().astype(int)):
            q = L[i][len(L[i]) // 2]
            t = (q[1] + q[2]) / 2
            c.set(1, int(t * fps))
            good, p = c.read()
            if good:
                p = p[..., ::-1].copy()
                P.paint(p, t)
                cells.append(cv2.resize(p[..., ::-1], None, fx=900 / max(W, H), fy=900 / max(W, H), interpolation=cv2.INTER_AREA))
        wide = 2 if W > H else 3
        cells += [np.zeros_like(cells[0])] * (-len(cells) % wide)
        cv2.imencode(".jpg", np.vstack([np.hstack(cells[i:i + wide]) for i in range(0, len(cells), wide)]))[1].tofile(a.look)
        print("LOOK at", a.look)
        return
    c.release()
    out = a.files[2]
    label = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    dec = subprocess.Popen([FF, "-v", "error", "-nostdin", "-i", film, "-vf", "scale=flags=accurate_rnd+full_chroma_int", "-fps_mode", "cfr",
            "-r", "%.6f" % fps, "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", "%.6f" % fps, "-i", "-",
            "-i", film, "-map", "0:v", "-map", "1:a?", "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,"
            "format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv", "-c:v", "libx264", "-preset", "medium",
            "-crf", str(a.crf), *label, "-c:a", "copy", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    i = 0
    while True:
        b = dec.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        p = np.frombuffer(b, np.uint8).reshape(H, W, 3).copy()
        P.paint(p, (i + .5) / fps)
        enc.stdin.write(p.tobytes())
        i += 1
    enc.stdin.close()
    if enc.wait() or dec.wait() or abs(i - n) > 1:
        sys.exit("WRONG only %d of %d pictures were written" % (i, n))
    print("DONE  %s: %d lines, %d pictures" % (out, len(L), i))


if __name__ == "__main__":
    main()
