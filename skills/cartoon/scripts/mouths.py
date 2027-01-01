"""Gives a figure the mouth shapes for what it says or sings, picture by picture, out of the words, their times and the sound.

    python kit.py run mouths WORDS.json SOUND.wav OUT.json [--fps 24]         the shape of every picture
    python kit.py run mouths WORDS.json SOUND.wav OUT.json --sung             singing: vowels are held, consonants short
    python kit.py run mouths WORDS.json SOUND.wav OUT.json --look OUT.mp4     with a simple drawn face and the sound: watch it first
    python kit.py run mouths --test                                           own check, 3 s, ends with ALL RIGHT

WORDS.json comes from `talk_words`, or {"words": [["hello", 0.4, 0.9], ...]}. English spelling; other languages: write the word as an
English reader would say it, in a third place: ["Wasser", 1.0, 1.5, "vasser"].

The nine shapes (draw or model them once; the six with * are enough, the others fall back to what stands behind them):

    rest*     lips together, loose: pauses          closed*  lips pressed: m b p
    teeth*    nearly shut, teeth seen: s t d k ee   open*    eh, a in cat                   wide*    ah, a in father
    round     oh, er  (open)                        pucker*  oo, w
    lip       upper teeth on the lip: f v (teeth)   tongue   l, th (teeth)

OUT.json: {"fps": 24, "shapes": ["rest", ...], "open": [0 to 1, ...]}: open says how loud, for the jaw.
In Blender, on a head with shape keys of these names:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, mouths; mouths.drive(head, "OUT.json", first=1)

The shape stands .05 s before its sound: the mouth gets ready first. m, b and p are never skipped, however short; every other shape stays
two pictures or longer, otherwise the mouth flutters. Times inside a word are shared out by rule, not heard: exact to about .05 s
when the words are. For close-ups with hearing of single sounds: Rhubarb Lip Sync (catalogue).
"""

# The set of nine shapes is the old one of the cartoon studios, as Rhubarb Lip Sync by Daniel S. Wolf (MIT) describes it. Own code.

# kit: runs=module card=no test=test_mouths from=rhubarb-lip-sync

import json
import os
import re
import subprocess
import sys

SHAPES = ["rest", "closed", "teeth", "open", "wide", "round", "pucker", "lip", "tongue"]
LESS = dict(round="open", lip="teeth", tongue="teeth")
EARLY = .05
# spelling -> shape, v = vowel; the longest spelling first
RULES = [(a, s, v) for L, s, v in (
    ("eau ough oa ow oe", "round", True), ("oo ou ew ue ui", "pucker", True), ("igh", "wide", True), ("ee ea ey ie ei", "teeth", True),
    ("ai ay", "open", True), ("au aw", "round", True), ("er ir ur or ar", "round", True), ("a", "open", True), ("e", "open", True),
    ("i", "teeth", True), ("y", "teeth", True), ("o", "wide", True), ("u", "open", True),
    ("ph f v gh", "lip", False), ("th l", "tongue", False), ("m b p", "closed", False), ("w wh", "pucker", False), ("qu", "pucker", False),
    ("sh ch j r", "round", False), ("s z x c t d n k g q ck ng", "teeth", False), ("h", None, False)) for a in L.split()]
RULES.sort(key=lambda r: -len(r[0]))
WORDS = dict(you="pucker", to="teeth pucker", do="teeth pucker", who="pucker", two="teeth pucker", one="pucker wide teeth", of="wide lip", the="tongue open",
             are="wide round", eye="wide teeth", i="wide teeth", my="closed wide teeth", by="closed wide teeth", so="teeth round", no="teeth round",
             go="teeth round", oh="round", ah="wide", la="tongue wide", a="open", me="closed teeth", we="pucker teeth", he="teeth", she="round teeth",
             be="closed teeth", mother="closed wide tongue round", father="lip wide tongue round", people="closed teeth closed tongue", was="pucker wide teeth",
             what="pucker wide teeth", love="tongue wide lip", come="teeth wide closed", some="teeth wide closed")
VOWELS = {"open", "wide", "round", "pucker"}


def sounds(word):
    """the shapes of one word: [(shape, is it held)]"""
    w = re.sub(r"[^a-z]", "", word.lower())
    if w in WORDS:
        L = WORDS[w].split()
        held = [s in VOWELS for s in L]
        return list(zip(L, held if any(held) else [False] * (len(L) - 1) + [True]))
    w = re.sub(r"(.)\1", r"\1", w) if not re.search(r"oo|ee", w) else w
    magic = re.fullmatch(r"(.*[^aeiou])?([aiou])([^aeiouwxy])e(s|d)?", w)       # cake, time, home: the e is silent, the vowel long
    out, i = [], 0
    end = len(w) - 1 if magic or (len(w) > 2 and w.endswith("e") and not w.endswith("ee")) else len(w)
    while i < end:
        for a, s, v in RULES:
            if w.startswith(a, i) and i + len(a) <= end:
                if magic and v and i == len(magic[1] or ""):
                    s = dict(a="open", i="wide", o="round", u="pucker")[magic[2]]
                if a == "y" and i == 0:
                    v = False
                if s and out and out[-1][0] == s:
                    out[-1] = (s, v or out[-1][1])                  # twice the same shape is one, held if one of them is a vowel
                elif s:
                    out.append((s, v))
                i += len(a)
                break
        else:
            i += 1
    return out or [("open", True)]


def shapes(words, loud, fps, n, sung=False, less=False):
    """-> n shapes and n openings. loud: 0 to 1 for every picture"""
    T = []                                                          # (begin, end, shape, must stay)
    for w in words:
        a, b = float(w[1]), float(w[2])
        L = sounds(w[3] if len(w) > 3 else w[0])
        held = 6.0 if sung else 2.2
        g = [held if v else 1.0 for _, v in L]
        long = b - a
        if sung:                                                    # a consonant does not get longer when the note does
            short = min(.09, .5 * long / max(1, sum(not v for _, v in L)))
            free = long - short * sum(not v for _, v in L)
            k = max(1, sum(v for _, v in L))
            D = [free / k if v else short for _, v in L] if any(v for _, v in L) else [long / len(L)] * len(L)
        else:
            D = [long * q / sum(g) for q in g]
        t = a
        for (s, _), d in zip(L, D):
            T.append((t, t + d, s))
            t += d
    out = ["rest"] * n
    for i in range(n):
        t = (i + .5) / fps + EARLY
        for a, b, s in T:
            if a <= t < b:
                out[i] = s
                break
    # no fluttering: a shape of a single picture gives way
    for i in range(1, n - 1):
        if out[i] != out[i - 1] and out[i] != out[i + 1] and out[i] != "closed":
            out[i] = out[i - 1] if out[i - 1] not in ("closed", "rest") else out[i + 1]
    # but lips that have to meet do meet, and the pause between two lines is seen
    for a, b, s in T:
        if s == "closed":
            i = int(((a + b) / 2 - EARLY) * fps)
            j = [q for q in range(int((a - EARLY) * fps), int((b - EARLY) * fps) + 1) if 0 <= q < n and out[q] == "closed"]
            if not j and 0 <= i < n:
                out[i] = "closed"
    opening = [0.0 if s in ("rest", "closed") else float(min(1, max(.15, l))) for s, l in zip(out, loud)]
    for i in range(n):                                              # a word is written there, but nobody is to be heard for long
        if loud[max(0, i - 2):i + 3].max() < .03 if hasattr(loud, "max") else False:
            out[i], opening[i] = "rest", 0.0
    return [LESS.get(s, s) if less else s for s in out], opening


def drive(obj, path, first=1, names=None, soft=1):
    """Blender: keys on the shape keys of obj. names: {"wide": "MyAah", ...}; soft: pictures from shape to shape"""
    J = json.load(open(path, encoding="utf-8")) if isinstance(path, str) else path
    K = obj.data.shape_keys.key_blocks
    have = {s: (names or {}).get(s, s) for s in SHAPES}
    use = lambda s: next((have[q] for q in (s, LESS.get(s), "rest") if q and have[q] in K), None)
    row = [use(s) for s in J["shapes"]]
    for k in sorted({q for q in row if q}):
        last = None
        for i, (r, o) in enumerate(zip(row, J["open"])):
            v = 0.0 if r != k else 1.0 if J["shapes"][i] in ("rest", "closed", "teeth", "lip") else .55 + .45 * o
            if last is None or abs(v - last) > .04 or i == len(row) - 1:
                if last is not None and i:
                    K[k].value = last
                    K[k].keyframe_insert("value", frame=first + i - soft)
                K[k].value = v
                K[k].keyframe_insert("value", frame=first + i)
                last = v
    return sorted({q for q in row if q})


def face(shape, o, size=540):
    """a simple face for looking"""
    import cv2
    import numpy as np
    a = np.full((size, size, 3), (225, 235, 240), np.uint8)
    c = size // 2
    p = lambda x, y: (int(c + x * size), int(c + y * size))
    r = lambda x, y: (max(1, int(x * size)), max(1, int(y * size)))
    E = lambda m, ax, col, t=-1, a0=0, a1=360: cv2.ellipse(a, p(*m), r(*ax), 0, a0, a1, col, t, cv2.LINE_AA)
    E((0, 0), (.4, .42), (150, 205, 250))
    for x in (-.15, .15):
        E((x, -.1), (.045, .065), (40, 40, 40))
        E((x + .012, -.125), (.013, .016), (255, 255, 255))
    lips, dark, tooth, tongue = (70, 70, 190), (40, 20, 70), (250, 250, 250), (130, 120, 230)
    m = (0, .19)
    w, h = dict(rest=(.1, 0), closed=(.085, 0), teeth=(.12, .03), open=(.11, .05 + .03 * o), wide=(.11, .075 + .05 * o), round=(.08, .05 + .025 * o),
            pucker=(.045, .035), lip=(.1, .022), tongue=(.11, .055))[shape]
    if h == 0:
        cv2.line(a, p(-w, m[1]), p(w, m[1]), lips, int(size * (.022 if shape == "closed" else .012)), cv2.LINE_AA)
        return a
    E(m, (w + .014, h + .014), lips)
    E(m, (w, h), tooth if shape in ("teeth", "lip") else dark)
    if shape in ("open", "wide"):
        E((0, m[1] - h * .72), (w * .62, h * .22), tooth)
        E((0, m[1] + h * .62), (w * .55, h * .3), tongue)
    if shape == "tongue":
        E((0, m[1] - h * .15), (w * .4, h * .6), tongue)
    if shape == "lip":
        E((0, m[1] + h), (w * .9, h * .8), lips)
    return a


def main():
    import numpy as np
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
    import moviekit
    A = sys.argv[1:]
    opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
    F = [q for i, q in enumerate(A) if not q.startswith("--") and (i == 0 or A[i - 1] not in ("--fps", "--look"))]
    if len(F) != 3:
        sys.exit("mouths WORDS.json SOUND.wav OUT.json    (python kit.py show mouths)")
    fps, ff = float(opt("--fps", 24)), moviekit.tool("ffmpeg")
    r = subprocess.run([ff, "-v", "error", "-nostdin", "-i", F[1], "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32)
    if not len(x):
        sys.exit("no sound in " + F[1])
    J = json.load(open(F[0], encoding="utf-8"))
    words = J["words"] if "words" in J else [w for q in J["lines"] for w in q]
    n = int(np.ceil(len(x) / 16000 * fps))
    e = np.array([np.sqrt((x[int(i / fps * 16000):int((i + 1) / fps * 16000) + 1] ** 2).mean()) for i in range(n)])
    loud = np.clip(e / max(np.percentile(e, 95), 1e-6), 0, 1)
    S, O = shapes(words, loud, fps, n, "--sung" in A, "--six" in A)
    with open(F[2], "w", encoding="utf-8") as f:
        json.dump(dict(fps=fps, shapes=S, open=[round(float(o), 2) for o in O]), f)
    print("MOUTHS %d pictures, %d changes, %s" % (n, sum(a != b for a, b in zip(S, S[1:])), ", ".join("%s %d" % (s, S.count(s)) for s in SHAPES if s in S)))
    if opt("--look"):
        p = subprocess.Popen([ff, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "540x540", "-r", str(fps), "-i", "-", "-i", F[1],
                "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", opt("--look")], stdin=subprocess.PIPE)
        for s, o in zip(S, O):
            p.stdin.write(face(s, o).tobytes())
        p.stdin.close()
        p.wait()
        print("LOOK at", opt("--look"))


if __name__ == "__main__":
    main()
