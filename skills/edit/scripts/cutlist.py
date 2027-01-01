"""Makes a film out of one list in plain text: shots, stills, titles, voice, music and sounds, each with its seconds.

The list is the film: an agent and a person can both read and change it, the files themselves stay untouched, and the same
list gives the small version, the 4K version and the upright one.

    python kit.py run cutlist FILM.txt --check                     only says how long everything is and what does not fit
    python kit.py run cutlist FILM.txt OUT.mp4 --small             960 pixels wide, for looking
    python kit.py run cutlist FILM.txt OUT.mp4                     the film
    python kit.py run cutlist FILM.txt OUT.mp4 --size 1080x1920    the same film upright: "look" says what stays in the picture
    python kit.py run cutlist FILM.txt --sheet OUT.jpg             first, middle and last picture of every shot

FILM.txt (files are looked for beside it, names with spaces in quotes, "# " begins a remark):

    film 3840x2160 24                             size and pictures a second, first line
    shot kitchen.mp4 2-5.5                        seconds 2 to 5.5 of this file; 2- = from 2 to its end
    shot street.mp4 0-4 dissolve .5 look .3,.5    grows out of the shot before for .5 s; kept in view: left third
    shot run.mp4 1-3 speed .5 look .2,.5>.7,.5    half speed; the frame glides from left to right (only if it is narrower)
    shot talk.mp4 10-16 own -3                    with the sound of the file, 3 dB lower; without "own" a shot is silent
    still map.png 4 push 1.05                     a picture for 4 s, slowly 5 % nearer
    title "The river|comes back" 1-4 at .5,.85 size 6       | = new line; at = middle of the words; size in % of the height; color #16324a
    voice line1.wav 1.5                           second of the film; or @2+.4 = .4 s after shot 2 begins
    music bed.mp3 0 db -18 fade 1,2 from 12       starts with second 12 of the file; steps back by 10 dB under a voice (duck 10)
    sound door.wav @3+.8 db -6
    loud -14                                      loudness of the whole film in LUFS, one gain for all; "loud no" leaves it

A sound that hangs on a shot (@) moves with it when a shot before it is cut. Shots follow each other without a gap; lengths are
rounded to whole pictures, and the sounds follow the rounded ones.

It stops when a file is too short, instead of letting the last picture stand. It names voices that lie over each other, titles that
are gone too soon, sounds behind the end, clips that are enlarged. Measured: 1920x1080 about 60 pictures a second, 4K about 12.
"""

# One readable list for agent and person, untouched files, sounds that hang on their shot: ideas of OpenFilm (MIT). Own code.

# kit: runs=python card=no test=test_cutlist from=openfilm

import argparse
import os
import re
import shlex
import subprocess
import sys

import cv2
import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import titles

SR = 48000
FF = moviekit.tool("ffmpeg")
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp")
OPTIONS = dict(shot="dissolve look speed own", still="dissolve look push", title="at size color", voice="db fade from",
               music="db fade from duck to", sound="db fade from")


class Fault(Exception):
    pass


def number(text, what):
    try:
        return float(text)
    except ValueError:
        raise Fault("%s: %r is no number" % (what, text))


def two(text, what):
    v = [number(q, what) for q in text.split(",")]
    if len(v) != 2:
        raise Fault("%s needs two numbers with a comma, not %r" % (what, text))
    return v


def span(text):
    m = re.fullmatch(r"([\d.]+)-([\d.]*)", text)
    if not m:
        raise Fault("from-to in seconds expected, like 2-5.5, not %r" % text)
    a, b = number(m[1], "from"), number(m[2], "to") if m[2] else None
    if b is not None and b <= a:
        raise Fault("%s ends before it begins" % text)
    return a, b


def info(path):
    """seconds, size (None for a sound), has sound, how its colours have to be read"""
    r = subprocess.run([FF, "-hide_banner", "-nostdin", "-i", path], capture_output=True, text=True, encoding="utf-8",
            errors="replace").stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r)
    long = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None
    size, matrix, v = None, "", re.search(r"Stream #.*Video:.*", r)
    if v:
        c = cv2.VideoCapture(path)
        good, a = c.read()
        c.release()
        size = (a.shape[1], a.shape[0]) if good else None
        if re.search(r"smpte2084|arib-std-b67", v[0]):
            matrix = "HDR"
        elif size and size[1] >= 720 and not re.search(r"bt709|bt2020|smpte170m|bt470|gbr", v[0]):
            matrix = "in_color_matrix=bt709:"                  # without a label ffmpeg takes the colours of old television
    return long, size, bool(re.search(r"Stream #.*Audio:", r)), matrix


def read(path):
    """the list as dictionaries; every fault with its line"""
    here = os.path.dirname(os.path.abspath(path))
    film = dict(size=None, fps=24.0, shots=[], titles=[], sounds=[], loud=-14.0)
    bad, known = [], {}
    for n, line in enumerate(open(path, encoding="utf-8-sig"), 1):
        try:
            w = [] if line.lstrip().startswith("#") else shlex.split(line) if "\\" not in line else \
                [q.strip('"') for q in shlex.split(line, posix=False)]
            w = w[:w.index("#")] if "#" in w else w                # a remark; "#ffd84a" is a colour
            if not w:
                continue
            kind, w = w[0].lower(), w[1:]
            if kind == "film":
                m = re.fullmatch(r"(\d+)x(\d+)", w[0]) if w else None
                if not m or int(m[1]) % 2 or int(m[2]) % 2:
                    raise Fault("film needs a size of even numbers, like 3840x2160")
                film["size"] = (int(m[1]), int(m[2]))
                film["fps"] = number(w[1], "pictures a second") if len(w) > 1 else 24.0
                continue
            if kind == "loud":
                film["loud"] = None if w[0] == "no" else number(w[0], "loud")
                continue
            if kind not in OPTIONS:
                raise Fault("unknown word %r: film, shot, still, title, voice, music, sound, loud" % kind)
            need = 2
            if len(w) < need or len(w) % 2:
                raise Fault("%s needs a file or words, a time, and options in pairs" % kind)
            e = dict(kind=kind, line=n, name=w[0])
            opts = dict(zip(w[2::2], w[3::2]))
            for k in opts:
                if k not in OPTIONS[kind].split():
                    raise Fault("%s does not know %r, only: %s" % (kind, k, OPTIONS[kind]))
            if kind != "title":
                e["path"] = os.path.join(here, w[0])
                if not os.path.isfile(e["path"]):
                    raise Fault("there is no file %s" % w[0])
                if e["path"] not in known:
                    still = w[0].lower().endswith(PICTURES)
                    a = cv2.imdecode(np.fromfile(e["path"], np.uint8), cv2.IMREAD_COLOR) if still else None
                    known[e["path"]] = (None, a.shape[1::-1] if a is not None else None, False, "") if still else info(e["path"])
                e["long"], e["size"], e["has"], e["matrix"] = known[e["path"]]
            if kind in ("shot", "still"):
                if not e["size"]:
                    raise Fault("no picture in %s" % w[0])
                if kind == "shot":
                    if e["long"] is None:
                        raise Fault("%s is a picture: write still" % w[0])
                    e["a"], e["b"] = span(w[1])
                    e["b"] = e["long"] if e["b"] is None else e["b"]
                else:
                    e["a"], e["b"] = 0.0, number(w[1], "seconds")
                if e["matrix"] == "HDR":
                    raise Fault("%s is HDR: make a normal (SDR, bt709) copy first, otherwise it comes out grey" % w[0])
                e["speed"] = number(opts.get("speed", "1"), "speed")
                e["dissolve"] = number(opts.get("dissolve", "0"), "dissolve")
                e["push"] = number(opts.get("push", "1"), "push")
                e["own"] = number(opts["own"], "own") if "own" in opts else None
                L = [two(q, "look") for q in opts.get("look", ".5,.5").split(">")]
                e["look"] = (L[0], L[-1])
                if e["speed"] <= 0 or e["push"] < 1 or e["b"] <= e["a"]:
                    raise Fault("speed must be above 0, push 1 or more, and the time above 0")
                film["shots"].append(e)
            elif kind == "title":
                e["a"], e["b"] = span(w[1])
                if e["b"] is None:
                    raise Fault("a title needs an end")
                e["at"] = two(opts.get("at", ".5,.88"), "at")
                e["high"] = number(opts.get("size", "5"), "size")
                e["color"] = opts.get("color", "#ffffff")
                film["titles"].append(e)
            else:
                if not e["has"]:
                    raise Fault("no sound in %s" % w[0])
                e["at"] = w[1]
                e["db"] = number(opts.get("db", "-18" if kind == "music" else "0"), "db")
                e["fade"] = two(opts.get("fade", "0,0"), "fade")
                e["from"] = number(opts.get("from", "0"), "from")
                e["duck"] = number(opts.get("duck", "10"), "duck")
                e["to"] = number(opts["to"], "to") if "to" in opts else None
                film["sounds"].append(e)
        except (Fault, ValueError) as q:
            bad.append("line %d: %s" % (n, q))
    if not film["size"]:
        bad.append("the first line must be: film 3840x2160 24")
    if not film["shots"]:
        bad.append("there is no shot and no still")
    return film, bad


def plan(film):
    """every shot gets its first picture and its number of pictures, every sound its second -> faults, remarks"""
    bad, say, fps, at = [], [], film["fps"], 0
    W, H = film["size"]
    S = film["shots"]
    for i, s in enumerate(S):
        s["n"] = max(1, int(round((s["b"] - s["a"]) / s["speed"] * fps)))
        s["d"] = int(round(s["dissolve"] * fps)) if i else 0
        s["first"] = at - s["d"]
        at = s["first"] + s["n"]
        if s["long"] and s["b"] > s["long"] + 1.01 / fps:
            bad.append("line %d: %s is %.2f s long, %.2f were asked for" % (s["line"], s["name"], s["long"], s["b"]))
        k = max(W / s["size"][0], H / s["size"][1]) * s["push"]
        if k > 1.5:
            say.append("line %d: %s is enlarged %.1f times: it will look soft" % (s["line"], s["name"], k))
        if s["kind"] == "shot" and s["has"] and s["own"] is None:
            say.append("line %d: %s has a sound of its own that is not used (own 0)" % (s["line"], s["name"]))
        if s["own"] is not None and s["kind"] == "shot" and (not s["has"] or s["speed"] != 1):
            bad.append("line %d: own works only for a clip with sound at speed 1" % s["line"])
    for i, s in enumerate(S):
        if s["d"] + (S[i + 1]["d"] if i + 1 < len(S) else 0) > s["n"]:
            bad.append("line %d: %s is shorter than its dissolves" % (s["line"], s["name"]))
    film["n"] = at
    long = at / fps
    for a, b, c in zip(S, S[1:], S[2:]):
        if a["n"] == b["n"] == c["n"]:
            say.append("line %d: three shots of the same length in a row" % b["line"])
    for e in film["sounds"]:
        m = re.fullmatch(r"@(\d+)(?:\+?(-?[\d.]+))?", e["at"])
        if m and not 1 <= int(m[1]) <= len(S):
            bad.append("line %d: there is no shot %s" % (e["line"], m[1]))
            e["start"] = 0.0
            continue
        try:
            e["start"] = S[int(m[1]) - 1]["first"] / fps + float(m[2] or 0) if m else float(e["at"])
        except ValueError:
            bad.append("line %d: %r is no moment: seconds, or @2+.4" % (e["line"], e["at"]))
            e["start"] = 0.0
            continue
        e["end"] = e["start"] + e["long"] - e["from"]
        if e["to"] is not None:
            e["end"] = min(e["end"], e["to"])
        if e["from"] >= e["long"] or e["end"] <= e["start"]:
            bad.append("line %d: nothing of %s is left to be heard" % (e["line"], e["name"]))
        if e["kind"] != "music" and e["end"] > long + .02:
            say.append("line %d: %s is cut off %.2f s before its end" % (e["line"], e["name"], e["end"] - long))
        if e["kind"] == "music" and e["end"] < long - .5:
            say.append("line %d: the music ends %.1f s before the film" % (e["line"], long - e["end"]))
    V = sorted((e for e in film["sounds"] if e["kind"] == "voice" and "end" in e), key=lambda e: e["start"])
    for a, b in zip(V, V[1:]):
        if b["start"] < a["end"] - .05:
            say.append("line %d: %s begins while %s is still speaking (%.2f s)" % (b["line"], b["name"], a["name"], a["end"] - b["start"]))
    for t in film["titles"]:
        need = .5 + .3 * len(t["name"].replace("|", " ").split())
        if t["b"] - t["a"] < need:
            say.append("line %d: the title stands %.1f s, one needs %.1f to read it" % (t["line"], t["b"] - t["a"], need))
        if t["b"] > long + .02:
            say.append("line %d: the title stands longer than the film" % t["line"])
        if t["high"] < 3:
            say.append("line %d: a title of %.1f %% of the height cannot be read on a phone" % (t["line"], t["high"]))
    return bad, say


def pictures(s, W, H, fps):
    """the n pictures of one shot, filling the frame"""
    w, h = s["size"]
    k = max(W / w, H / h)
    w2, h2 = max(W, int(round(w * k / 2)) * 2), max(H, int(round(h * k / 2)) * 2)
    (x0, y0), (x1, y1) = s["look"]
    q = None
    if s["kind"] == "still":
        a = cv2.imdecode(np.fromfile(s["path"], np.uint8), cv2.IMREAD_COLOR)
        # room for the push: drawn from the larger picture, so that it gets nearer and not only bigger
        k2 = min(k * s["push"], 1.0) if k < 1 else k
        big = cv2.resize(a, None, fx=k2, fy=k2, interpolation=cv2.INTER_AREA if k2 < 1 else cv2.INTER_CUBIC)[..., ::-1]
    else:
        q = subprocess.Popen([FF, "-v", "error", "-nostdin", "-ss", "%.6f" % s["a"], "-i", s["path"], "-an", "-vf",
                "setpts=(PTS-STARTPTS)/%.6f,fps=%.6f:round=near,scale=%d:%d:%sflags=lanczos+accurate_rnd+full_chroma_int" %
                (s["speed"], fps, w2, h2, s["matrix"]),
                "-frames:v", str(s["n"]), "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    last = None
    for i in range(s["n"]):
        u = i / max(s["n"] - 1, 1)
        u = u * u * (3 - 2 * u)
        x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        if q:
            b = q.stdout.read(w2 * h2 * 3)
            if len(b) < w2 * h2 * 3:
                if last is None or i < s["n"] - 2:
                    q.kill()
                    raise Fault("%s ended after %d of %d pictures" % (s["name"], i, s["n"]))
                yield last                                       # the very last one may be missing by rounding
                continue
            a = np.frombuffer(b, np.uint8).reshape(h2, w2, 3)
            # the point to look at comes to the middle, as far as the picture reaches
            X, Y = np.clip(x * w2 - W / 2, 0, w2 - W), np.clip(y * h2 - H / 2, 0, h2 - H)
            if s["look"][0] == s["look"][1]:
                X, Y = int(round(X)), int(round(Y))
                last = a[Y:Y + H, X:X + W]
            else:
                last = cv2.warpAffine(a, np.float32([[1, 0, -X], [0, 1, -Y]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        else:
            z = k * (1 + (s["push"] - 1) * u) / k2                # picture of the film per pixel of the large still
            B, A = big.shape[:2]
            X, Y = np.clip(x * A * z - W / 2, 0, max(A * z - W, 0)), np.clip(y * B * z - H / 2, 0, max(B * z - H, 0))
            last = cv2.warpAffine(big, np.float32([[z, 0, -X], [0, z, -Y]]), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        yield last
    if q:
        q.stdout.close()
        q.wait()


def joined(film, W, H):
    """all pictures of the film, dissolves included"""
    S, fps = film["shots"], film["fps"]
    tail = []
    for i, s in enumerate(S):
        stay = s["n"] - (S[i + 1]["d"] if i + 1 < len(S) else 0)
        rest = []
        for j, a in enumerate(pictures(s, W, H, fps)):
            if j < s["d"]:
                u = (j + 1) / (s["d"] + 1)
                a = cv2.addWeighted(tail[j], 1 - u, a, u, 0)
            if j < stay:
                yield a
            else:
                rest.append(np.array(a))
        tail = rest


def label(a, film, t, W, H):
    """the titles of this moment"""
    on = [e for e in film["titles"] if e["a"] <= t < e["b"]]
    if not on:
        return a
    im = a.astype(np.float32) / 255
    for e in on:
        v = float(titles.S(e["a"] - 1e-6, e["a"] + .35, t) * (1 - titles.S(e["b"] - .25, e["b"], t)))
        L, size = e["name"].split("|"), e["high"] / 100 * H
        wide = max(titles.mask(q, titles.F_SB, round(size, 2))[2] for q in L)
        size *= min(1, .92 * W / wide)
        for i, q in enumerate(L):
            base = e["at"][1] * H + (i - (len(L) - 1) / 2) * 1.2 * size + .35 * size
            titles.write(im, q, titles.F_SB, size, e["at"][0] * W, base, titles.hexc(e["color"]), a=v, side="C", k=H / 1440,
                    **(dict(dark=0, wide=0) if titles.hexc(e["color"]).mean() < .4 else dict(wide=.25)))      # dark letters need no shadow
    return (np.clip(im, 0, 1) * 255 + .5).astype(np.uint8)


def hear(path, a=0.0, long=None):
    r = subprocess.run([FF, "-v", "error", "-nostdin", "-ss", "%.6f" % a, "-i", path, *(["-t", "%.6f" % long] if long else []), "-vn",
            "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode:
        raise Fault("cannot hear %s: %s" % (path, r.stderr.decode("utf-8", "replace")[-200:]))
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def lufs(path):
    r = subprocess.run([FF, "-hide_banner", "-nostdin", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True,
            text=True, encoding="utf-8", errors="replace").stderr
    r = r[r.rfind("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", r)[1]), float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", r)[1])


def mix(film):
    """all sounds on their places -> samples x 2, or None"""
    N = int(round(film["n"] / film["fps"] * SR))
    L = [dict(e) for e in film["sounds"]]
    for s in film["shots"]:
        if s["own"] is not None:
            d = max(s["d"] / film["fps"], .01)
            L.append(dict(kind="own", path=s["path"], start=s["first"] / film["fps"], end=s["first"] / film["fps"] + s["n"] / film["fps"],
                    db=s["own"], fade=(d, d), **{"from": s["a"]}))
    if not L:
        return None
    voice, music, rest = (np.zeros((N, 2), np.float32) for _ in range(3))
    for e in sorted(L, key=lambda e: e["kind"] == "music"):       # the voices first: the music has to know them
        x = hear(e["path"], e["from"], e["end"] - e["start"]) * 10 ** (e["db"] / 20)
        for k, back in ((e["fade"][0], False), (e["fade"][1], True)):
            m = min(int(k * SR), len(x))
            if m:
                r = np.sin(np.linspace(0, np.pi / 2, m, dtype=np.float32))[:, None]
                x[len(x) - m:] *= r[::-1] if back else 1
                x[:m] *= 1 if back else r
        i = int(round(e["start"] * SR))
        x = x[max(-i, 0):]
        i = max(i, 0)
        x = x[:max(N - i, 0)]
        if e["kind"] == "music" and e["duck"]:
            loud = np.sqrt(uniform_filter1d((voice ** 2).mean(1), SR // 20))
            if loud.max() > 0:
                # down .25 s before a word, up again .4 s after the last one: a voice that only breathes does not open it
                on = maximum_filter1d((loud > max(loud.max() * .03, 1e-4)).astype(np.float32)[::48], int(.65 * 1000), origin=-75)
                g = uniform_filter1d(on, 250).repeat(48)[:N]
                g = np.pad(g, (0, N - len(g)), "edge")
                x = x * (10 ** (-e["duck"] / 20 * g[i:i + len(x)]))[:, None]
        (voice if e["kind"] == "voice" else music if e["kind"] == "music" else rest)[i:i + len(x)] += x
    return voice + music + rest


def table(film):
    print("  no  from     to       pictures  what")
    for i, s in enumerate(film["shots"], 1):
        print("  %-3d %-8.2f %-8.2f %-9d %s%s" % (i, s["first"] / film["fps"], (s["first"] + s["n"]) / film["fps"], s["n"], s["name"],
                ", dissolve %.2f s" % (s["d"] / film["fps"]) if s["d"] else ""))
    for e in film["titles"]:
        print("  title    %.2f-%.2f  %s" % (e["a"], e["b"], e["name"].replace("|", " / ")))
    for e in sorted(film["sounds"], key=lambda e: e.get("start", 0)):
        print("  %-8s %.2f-%.2f  %s" % (e["kind"], e["start"], e.get("end", 0), e["name"]))
    print("FILM %.2f s, %d pictures, %dx%d, %g a second" % (film["n"] / film["fps"], film["n"], *film["size"], film["fps"]))


def sheet(film, out):
    rows = []
    W, H = film["size"]
    w, h = (480, int(round(480 * H / W))) if W >= H else (int(round(480 * W / H)), 480)
    for i, s in enumerate(film["shots"], 1):
        want, row = {0, s["n"] // 2, s["n"] - 1}, []
        for j, a in enumerate(pictures(s, w // 2 * 2, h // 2 * 2, film["fps"])):
            if j in want:
                row.append(label(np.array(a), film, (s["first"] + j) / film["fps"], w // 2 * 2, h // 2 * 2)[..., ::-1])
        row = (row * 3)[:3]
        rows.append(np.hstack([np.pad(a, ((2, 2), (2, 2), (0, 0))) for a in row]))
        cv2.putText(rows[-1], "%d  %.1f s" % (i, s["first"] / film["fps"]), (10, 28), 0, .7, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(rows[-1], "%d  %.1f s" % (i, s["first"] / film["fps"]), (10, 28), 0, .7, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imencode(".jpg", np.vstack(rows))[1].tofile(out)
    print("SHEET", out)


def main():
    ap = argparse.ArgumentParser()
    A = ap.add_argument
    A("list")
    A("out", nargs="?")
    A("--check", action="store_true")
    A("--small", action="store_true")
    A("--size")
    A("--sheet")
    A("--crf", type=int)
    a = ap.parse_args()
    film, bad = read(a.list)
    if a.size and film["size"]:
        film["size"] = tuple(int(q) // 2 * 2 for q in a.size.split("x"))
    say = []
    if not bad:
        bad, say = plan(film)
        table(film)
    for q in say:
        print("LOOK  " + q)
    for q in bad:
        print("WRONG " + q)
    if bad:
        sys.exit(1)
    if a.sheet:
        sheet(film, a.sheet)
    if a.check or not a.out:
        return
    W, H = film["size"]
    if a.small:
        k = 960 / max(W, H)
        W, H = (int(round(q * min(k, 1) / 2)) * 2 for q in (W, H))
    T = moviekit.temp("cutlist")
    wav, x = os.path.join(T, "mix_%d.wav" % os.getpid()), mix(film)
    if x is not None:
        def write(x):
            subprocess.run([FF, "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_f32le", wav],
                    input=x.astype(np.float32).tobytes(), check=True)
        write(x)
        loud, peak = lufs(wav)
        gain = 0.0
        if film["loud"] is not None and loud > -69:
            gain = min(film["loud"] - loud, -1.5 - peak)
            write(x * 10 ** (gain / 20))
        print("SOUND %.1f LUFS, peak %.1f dB%s" % (loud + gain, peak + gain,
                "; the peaks do not allow more" if film["loud"] is not None and loud + gain < film["loud"] - .3 else ""))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", "%g" % film["fps"],
            "-i", "-", *(["-i", wav] if x is not None else []), "-vf",
            "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p,"
            "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv", "-c:v", "libx264", "-preset", "medium",
            "-crf", str(a.crf or (20 if a.small else 14)), "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
    n = 0
    try:
        for n, p in enumerate(joined(film, W, H), 1):
            enc.stdin.write(label(p, film, (n - 1) / film["fps"], W, H).tobytes())
    except Fault as q:
        enc.stdin.close()
        enc.wait()
        os.remove(a.out)
        sys.exit("WRONG " + str(q))
    enc.stdin.close()
    if enc.wait() or n != film["n"]:
        sys.exit("WRONG the film could not be written (%d of %d pictures)" % (n, film["n"]))
    if x is not None:
        os.remove(wav)
    print("DONE  %s: %dx%d, %d pictures" % (a.out, W, H, n))


if __name__ == "__main__":
    main()
