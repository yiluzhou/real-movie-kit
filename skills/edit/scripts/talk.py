"""Cuts a filmed talk, interview or explanation by its words: strike them out in a text file, picture and sound follow.

    python kit.py run talk_words CLIP.mp4 WORDS.json                1. every word with its moment (about 4 GB of memory)
    python kit.py run talk page WORDS.json TALK.txt [--plain]       2. the talk as a text, one line a phrase
    (edit TALK.txt: put ~~ round what shall go)                     3. by you, with sense, after the page named below
    python kit.py run talk check TALK.txt                           4. what will be heard, how long, what was taken out
    python kit.py run talk cut TALK.txt OUT.mp4 [--closer 1.12] [--face .5,.38] [--crf 14]
          5. the film, and OUT_joins.jpg: the last picture before and the first after every join. LOOK AT IT
    python kit.py run talk_words OUT.mp4 AGAIN.json; python kit.py run talk proof TALK.txt AGAIN.json
          6. is every word that was kept still whole?

    12.34  So ~~um~~ this is the kitchen. [pause 1.60>0.35]           a struck word; a pause made shorter
    15.02  ~~The table,~~ the table was [sound 0.70] made by hand.    [sound]: something is heard that nobody wrote down:
                                                                      a laugh, a breath, a left out "um": listen, then
                                                                      keep it or strike it

`page` strikes only um, uh, er and the like and shortens pauses above .8 s (--plain: nothing). Words cannot be added,
changed or moved: the tool refuses, because nobody may be made to say what they did not say.
--closer: every second piece is shown a little larger round the --face, so that a join inside a sentence looks like a
second camera and not like a jump; the clip must be larger than the film, or it gets softer.
Cuts lie in the quietest moment beside a word, on whole pictures; the sound glides over in 20 ms.

Measured with a made-up film whose pictures carry numbers: the right pictures, sound at most half a picture off, no
click. The guide, what to keep and what to strike: skills/edit/references/filmed-talk.md
"""

# Rules of the guide after talking-head-guide of ChatCut's agent plugin (Apache 2.0) and the walkthroughs of Diffusion
# Studio's editor (MPL 2.0), in own words. Own code.

# kit: runs=python card=no test=test_talk from=chatcut,diffusion-editor

import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np

SR = 48000
SOFT = .020
STUCK = re.compile(r"^\W*(u+h*m+|u+h+|e+r+m*|a+h+m*|h+m+|m+h*m+|e+h+|ä+h+m*)\W*$", re.I)
MARK = re.compile(r"\[(pause|sound) ([\d.]+)(?:>([\d.]+))?\]")


def sound(path, sr=SR, ch=2):
    r = subprocess.run([moviekit.tool("ffmpeg"), "-v", "error", "-nostdin", "-i", path, "-vn", "-ac", str(ch), "-ar",
            str(sr), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not len(r.stdout):
        sys.exit("no sound in %s: %s" % (path, r.stderr.decode("utf-8", "replace")[-300:]))
    return np.frombuffer(r.stdout, np.float32).reshape(-1, ch).copy()


class Loud:
    """how loud it is every 10 ms, and where nobody speaks"""
    def __init__(s, x):
        n = len(x) // (SR // 100)
        e = (x[:n * SR // 100].mean(1).reshape(n, -1) ** 2).mean(1)
        s.db = 10 * np.log10(np.convolve(e, np.ones(3) / 3, "same") + 1e-10)
        quiet, loud = np.percentile(s.db, (8, 95))
        s.line = quiet + min(12., .35 * (loud - quiet)) if loud - quiet > 12 else -200.
        s.calm = s.db < s.line

    def part(s, a, b):
        i = max(0, int(round(a * 100)))
        return i, max(i + 1, min(len(s.db), int(round(b * 100))))

    def quietest(s, a, b):
        i, j = s.part(a, b)
        k = np.arange(i, j)
        return (i + int(np.argmin(s.db[i:j] + .02 * np.abs(k - (i + j) / 2)))) / 100 + .005 if j > i else (a + b) / 2

    def runs(s, a, b, rest=.18):
        """the stretches in which something sounds; quiet moments shorter than `rest` belong to them"""
        i, j = s.part(a, b)
        k = i + np.flatnonzero(~s.calm[i:j])
        if not len(k):
            return []
        q = np.flatnonzero(np.diff(k) > rest * 100)
        return [(u / 100, (v + 1) / 100) for u, v in zip(k[np.r_[0, q + 1]], k[np.r_[q, len(k) - 1]])]

    def fit(s, W, end):
        """the word finder gives the silence after a word to that word. Here each word gets the first stretch of
        sound in it that is more than a crumb; crumbs at its edges go to the neighbour they hang together with"""
        out, W = [], [list(q) for q in W]
        for p, q in zip(W, W[1:]):  # inside a sentence: the quietest moment near the edge
            if q[1] - p[2] < .05:
                p[2] = q[1] = min(max(s.quietest(q[1] - .11, q[1] + .11), p[1] + .02), q[2] - .02)
        for p, q in zip(W, W[1:]):  # a word without any sound (often the very first): it shares with the next one
            R = s.runs(p[1], q[2])
            if R and sum(v - u for u, v in s.runs(p[1], p[2])) < .06:
                a, b = R[0][0], R[0][1] if len(R) > 1 and R[0][1] - R[0][0] > .1 else q[2]
                c = a + (b - a) * len(p[0]) / (len(p[0]) + len(q[0]))
                p[1], p[2] = a, s.quietest(c - .08, c + .08) if b == q[2] else b
                q[1] = p[2]
        for w, a, b in W:
            R = s.runs(a, b)
            most = max((v - u for u, v in R), default=0)
            out.append([w, *(next(q for q in R if q[1] - q[0] >= min(.08, .7 * most)) if R else (a, b))])
        for i, (w, a, b) in enumerate(out):
            lo, hi = out[i - 1][2] if i else 0., out[i + 1][1] if i < len(out) - 1 else end
            for u, v in s.runs(max(lo, a - .3), a + .02):
                if v > a - .03:
                    out[i][1] = max(lo, u)
            for u, v in s.runs(b - .02, min(hi, b + .3)):
                if u < b + .03:
                    out[i][2] = min(hi, v)
        return [tuple(q) for q in out]

    def sounding(s, a, b):
        i, j = s.part(a + .06, b - .06)
        return float((~s.calm[i:j]).sum()) / 100 if b - a > .2 else 0.


def parts(J, L):
    """words and the gaps between them, in order: (kind, text, from, to)"""
    W, last = [], 0.
    for w, a, b in J["words"]:
        W.append((w, max(a, last), max(b, a + .02, last + .02)))
        last = W[-1][2]
    out, t, W = [], 0., L.fit(W, J["seconds"])
    for w, a, b in W + [(None, J["seconds"], J["seconds"])]:
        loud = L.sounding(t, a)
        if loud > .18:
            out.append(("sound", "", t, a))
        elif a - t > .45 or t == 0 or w is None:
            out.append(("pause", "", t, a))
        if w:
            out.append(("word", w, a, b))
        t = b
    return out


def page(words, out, plain=False):
    J = json.load(open(words, encoding="utf-8"))
    P = parts(J, Loud(sound(J["clip"])))
    lines, row, n = [], [], 0
    first = P[0][2]
    for i, (k, w, a, b) in enumerate(P):
        edge = i == 0 or i == len(P) - 1
        if not row:
            first = a
        if k == "word":
            row.append("~~%s~~" % w if STUCK.match(w) and not plain else w)
            n += 1
        elif k == "sound":
            row.append("[sound %.2f]" % (b - a))
        else:
            to = .2 if i == 0 else .6 if edge else .35
            row.append("[pause %.2f%s]" % (b - a, ">%.2f" % to if b - a > (to if edge else .8) and not plain else ""))
        if k == "pause" and i or k == "word" and P[i + 1][0] != "pause" and (w[-1] in ".?!" or n >= 14 and w[-1] in ",;:"):
            lines.append("%7.2f  %s" % (first, " ".join(row)))
            row, n = [], 0
    if row:
        lines.append("%7.2f  %s" % (first, " ".join(row)))
    with open(out, "w", encoding="utf-8") as f:
        f.write("# words: %s\n# Strike with ~~ ~~, shorten pauses with [pause 1.60>0.35]. Nothing else may change.\n" %
            os.path.abspath(words).replace("\\", "/") + "\n".join(lines) + "\n")
    print("%s: %d words, %d lines, %d places where something sounds that is not written" % (out, len(J["words"]),
            len(lines), sum(p[0] == "sound" for p in P)))


def read(path):
    """the edited page: parts with [kind, text, from, to, stays, new length of a pause]"""
    T = open(path, encoding="utf-8-sig").read().split("\n")
    m = re.match(r"# words: (.+)", T[0])
    if not m:
        sys.exit("the first line of %s must name the words: # words: FILE.json" % path)
    J = json.load(open(m.group(1).strip(), encoding="utf-8"))
    L = Loud(sound(J["clip"]))
    P, out, i, off = parts(J, L), [], 0, False
    for nr, line in enumerate(T[1:], 2):
        if not line.strip() or line[0] == "#":
            continue
        line = re.sub(r"^\s*[\d.]+\s\s", "", line)
        for q in re.findall(r"~~|\[(?:pause|sound) [^\]]*\]|(?:(?!~~)\S)+", line):
            if q == "~~":
                off = not off
                continue
            if i >= len(P):
                sys.exit("line %d: nothing of this is left in the clip: %s" % (nr, q))
            k, w, a, b = P[i]
            z = MARK.fullmatch(q)
            new = None
            if z and z.group(1) == k and abs(float(z.group(2)) - (b - a)) < .011:
                new = float(z.group(3)) if z.group(3) else None
                if new is not None and (k == "sound" or new > b - a + .005):
                    sys.exit("line %d: %s: only a pause can be changed, and only made shorter" % (nr, q))
            elif z or k != "word" or q != w:
                sys.exit("line %d: here stands %s, in the clip follows %s at %.2f s. Words can only be struck with ~~, "
                    "not changed, added, moved or deleted" % (nr, q, w or "[%s %.2f]" % (k, b - a), a))
            out.append([k, w, a, b, not off, new])
            i += 1
        if off:
            sys.exit("line %d: ~~ is opened and not closed" % nr)
    if i < len(P):
        sys.exit("%d words or pauses at the end are missing on the page: strike them with ~~, do not delete them" % (
                len(P) - i))
    return J, L, out


def pieces(P, L):
    """what stays, as stretches of the clip in seconds, and the words round every join"""
    K, a = [], None
    n = len(P)
    P = [list(p) for p in P]
    for i in range(1, n - 1):  # a sentence struck between two pauses: one of them is enough
        if P[i][0] == "pause" and P[i][4] and not P[i - 1][4]:
            j = i - 1
            while j >= 0 and not P[j][4]:
                j -= 1
            if j >= 0 and P[j][0] == "pause":
                P[i][4] = False
    said = lambda i, step: next((P[j][1] for j in range(i, n if step > 0 else -1, step) if P[j][0] == "word" and P[j][4]),
        "")
    i = 0
    while i < n:
        k, w, s, e, stays, new = P[i]
        if not stays:  # a struck stretch: everything to the next thing that stays
            j = i
            while j < n and not P[j][4]:
                j += 1
            lo = P[i - 1][3] if i else 0.
            hi = P[j][2] if j < n else P[-1][3]
            if a is not None:
                # a breath stays where a sentence ends, hardly any inside one
                room = .15 if re.search(r"[.?!]$", said(i - 1, -1)) else .04
                c = L.quietest(lo - .03, min(P[i][2] + .03, P[i][3], lo + .5)) if i else lo
                K.append([a, min(max(c, lo - .03), max(lo, min(lo + room, P[i][2])) + .03), i])
                a = None
            if j < n:
                rest = i and P[i - 1][0] == "pause" and P[i - 1][4]
                room = .15 if not K or re.search(r"[.?!]$", said(i - 1, -1)) and not rest else .04
                c = L.quietest(max(P[j - 1][3] - .03, hi - .5), hi + .03)
                a = max(min(c, hi + .03), min(hi, max(hi - room, P[j - 1][3])) - .03)
            i = j
            continue
        if k == "pause" and new is not None and e - s - new > .04:
            left = new / 2 if i and i < n - 1 else (0 if not i else new)
            if i < n - 1 and not P[i + 1][4]:  # the next thing is struck: one join, not two
                left = new
            right = new - left
            if a is not None or i:
                K.append([a if a is not None else s, s + left, i])
            a = e - right if right else None
        elif a is None:
            a = s
        i += 1
    if a is not None:
        K.append([a, P[-1][3], n - 1])
    return [(q[0], q[1], said(q[2], -1), said(q[2] + 1, 1)) for q in K if q[1] - q[0] > .03]


def about(path):
    import cv2
    v = cv2.VideoCapture(path)
    W, H, fps, n = (v.get(q) for q in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT, cv2.CAP_PROP_FPS,
            cv2.CAP_PROP_FRAME_COUNT))
    v.release()
    t = subprocess.run([moviekit.tool("ffmpeg"), "-hide_banner", "-i", path], capture_output=True).stderr.decode("utf-8",
        "replace")
    m = re.search(r"Video:.*?([\d.]+) fps.*?([\d.]+) tbr", t)
    if W and m and abs(float(m.group(1)) / float(m.group(2)) - 1) > .02:
        sys.exit("the clip has an uneven picture rate (%s, %s): first python kit.py run phone CLIP OUT.mp4" % m.groups())
    if re.search(r"rotat\w* of -?(90|180|270)|arib-std-b67|smpte2084", t):
        sys.exit("the clip lies on its side or is HDR: first python kit.py run phone CLIP OUT.mp4")
    return int(W), int(H), fps or 25., int(n)


def joined(x, S, fps):
    """the sound of the pieces; each comes in and goes out over 20 ms round the join"""
    g, at = int(SOFT / 2 * SR), 0
    total = int(round(sum(b - a for a, b in S) / fps * SR))
    out = np.zeros((total + 2 * g, x.shape[1]))
    r = np.sin(np.linspace(0, np.pi / 2, 2 * g))[:, None]
    done = 0
    for i, (a, b) in enumerate(S):
        p, q = int(round(a / fps * SR)), int(round(a / fps * SR)) + int(round((done + b - a) / fps * SR)) - at
        idx = np.arange(p - g, q + g)
        y = np.where(((idx >= 0) & (idx < len(x)))[:, None], x[np.clip(idx, 0, len(x) - 1)], 0.)
        y[:2 * g] *= r
        y[-2 * g:] *= r[::-1]
        out[at:at + len(y)] += y
        at += q - p
        done += b - a
    return out[g:g + total]


def cut(path, out, closer=1., face=(.5, .38), crf=14):
    import cv2, soundfile as sf
    J, L, P = read(path)
    K = pieces(P, L)
    if not K:
        sys.exit("everything is struck out")
    W, H, fps, n = about(J["clip"])
    film = W > 0 and n > 1
    rate = fps if film else 100.
    S = []
    for a, b, _, _ in K:
        a, b = int(round(a * rate)), int(round(b * rate))
        a, b = max(a, S[-1][1] if S else 0), min(b, n if film else b)
        S.append((a, max(b, a + 1)))
    y = joined(sound(J["clip"]), S, rate)
    wav = moviekit.temp("talk_%d" % os.getpid()) + "/sound.wav"
    sf.write(wav, y, SR, "PCM_24")
    if not film:
        sf.write(out, y, SR, "PCM_24")
    else:
        FF = moviekit.tool("ffmpeg")
        get = subprocess.Popen([FF, "-v", "error", "-nostdin", "-i", J["clip"], "-an", "-f", "rawvideo", "-pix_fmt",
                "yuv420p", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        put = subprocess.Popen([FF, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "%dx%d" % (W, H),
                "-r", "%.6f" % fps, "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf",
                str(crf), "-preset", "medium", "-threads", "6", "-colorspace", "bt709", "-color_primaries", "bt709",
                "-color_trc", "bt709", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out],
            stdin=subprocess.PIPE)
        size, k, i, near, sheet = W * H * 3 // 2, 0, 0, False, []

        def larger(f):
            o = []
            for p, w, h in ((f[:W * H], W, H), (f[W * H:W * H * 5 // 4], W // 2, H // 2), (f[W * H * 5 // 4:], W // 2,
                        H // 2)):
                cw, ch = w / closer, h / closer
                x0, y0 = min(max(face[0] * w - cw / 2, 0), w - cw), min(max(face[1] * h - ch / 2, 0), h - ch)
                M = np.float32([[1 / closer, 0, x0 + .5 / closer - .5], [0, 1 / closer, y0 + .5 / closer - .5]])
                o.append(cv2.warpAffine(p.reshape(h, w), M, (w, h), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                        borderMode=cv2.BORDER_REPLICATE).ravel())
            return np.concatenate(o)

        while i < len(S):
            b = get.stdout.read(size)
            if len(b) < size:
                break
            if S[i][0] <= k < S[i][1]:
                f = np.frombuffer(b, np.uint8)
                f = larger(f) if near and closer > 1 else f
                put.stdin.write(f.tobytes())
                if k == S[i][0] and i or k == S[i][1] - 1 and i < len(S) - 1:
                    im = cv2.cvtColor(f.reshape(H * 3 // 2, W), cv2.COLOR_YUV2BGR_I420)
                    sheet.append(cv2.resize(im, (480, round(480 * H / W)), interpolation=cv2.INTER_AREA))
                last = f.tobytes()
            k += 1
            while i < len(S) and k >= S[i][1]:
                i += 1
                near = not near
        get.stdout.close()
        get.terminate()
        wrote = sum(b - a for a, b in S)
        short = wrote - sum(min(b, k) - min(a, k) for a, b in S)
        [put.stdin.write(last) for _ in range(short)]  # the clip ended a little before its sound
        put.stdin.close()
        if put.wait():
            sys.exit("ffmpeg could not write " + out)
        rows = [np.hstack(sheet[q:q + 2]) for q in range(0, len(sheet) - 1, 2)]
        for q, (r_, j) in enumerate(zip(rows, K)):
            t = sum(b - a for a, b in S[:q + 1]) / fps
            cv2.putText(r_, "%d  %.2f s" % (q + 1, t), (10, 28), 0, .8, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.putText(r_, "%d  %.2f s" % (q + 1, t), (10, 28), 0, .8, (255, 255, 255), 2, cv2.LINE_AA)
        if rows:
            most = max(1, 30000 // (rows[0].shape[0] * 2))
            side = [np.vstack(rows[q:q + 20]) for q in range(0, min(len(rows), 20 * 6), 20)]
            h = max(q.shape[0] for q in side)
            cv2.imwrite(out.rsplit(".", 1)[0] + "_joins.jpg", np.hstack([cv2.copyMakeBorder(q, 0, h - q.shape[0], 0, 12,
                            cv2.BORDER_CONSTANT) for q in side]), [1, 88])
    os.remove(wav)
    t = 0
    for q, (a, b) in enumerate(S):
        t += (b - a) / rate
        if q < len(S) - 1:
            print("join %d at %7.2f s: %s | %s" % (q + 1, t, K[q][2] or "...", K[q][3] or "..."))
    print("%s: %.1f s of %.1f, %d pieces" % (out, t, J["seconds"], len(S)))


def check(path):
    J, L, P = read(path)
    K = pieces(P, L)
    print(" ".join(w if k == "word" else "[sound]" if k == "sound" else "/" for k, w, a, b, s, n in P if s))
    gone = [w for k, w, a, b, s, n in P if not s and k == "word"]
    print("\n%.1f s of %.1f stay, %d joins. Struck (%d words): %s" % (sum(q[1] - q[0] for q in K), J["seconds"],
            len(K) - 1, len(gone), " ".join(gone) or "-"))


def proof(path, again):
    import difflib
    J, L, P = read(path)
    bare = lambda w: re.sub(r"\W", "", w).lower()
    A = [bare(w) for k, w, a, b, s, n in P if k == "word" and s]
    B = [bare(w) for w, a, b in json.load(open(again, encoding="utf-8"))["words"]]
    A, B = [q for q in A if q], [q for q in B if q]
    bad = [(" ".join(A[max(0, i - 2):i]), " ".join(A[i:j]), " ".join(B[k:l])) for o, i, j, k, l in difflib.SequenceMatcher(
            None, A, B, False).get_opcodes() if o != "equal"]
    for before, a, b in bad:
        print('after "%s": should be "%s", heard "%s"' % (before, a, b))
    print("%d words kept, %d places to listen to" % (len(A), len(bad)) if bad else "%d words kept, all heard again" % len(A))
    return len(bad)


if __name__ == "__main__":
    A = sys.argv[1:]
    opt = lambda n, d: A[A.index(n) + 1] if n in A else d
    if len(A) < 2 or A[0] not in ("page", "check", "cut", "proof"):
        sys.exit(__doc__)
    if A[0] == "page":
        page(A[1], A[2], "--plain" in A)
    elif A[0] == "check":
        check(A[1])
    elif A[0] == "proof":
        proof(A[1], A[2])
    else:
        cut(A[1], A[2], float(opt("--closer", 1)), [float(q) for q in opt("--face", ".5,.38").split(",")],
            int(opt("--crf", 14)))
