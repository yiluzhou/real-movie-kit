"""Makes the cover (thumbnail) of a film: puts a title on a still and says whether it can be read at the size of a stamp.

    python kit.py run cover STILL.png OUT.jpg --title "WHY ICE|FLOATS"                   finds the calm side by itself
    python kit.py run cover STILL.png OUT.jpg --title "WHY ICE|FLOATS" --side left --colors "#ffffff,#ffd84a"
    python kit.py run cover --sheet OUT.jpg A.jpg B.jpg C.jpg                            three ideas side by side, as lists show them

    --title "A|B"      | = new line. Two to four words, never the same as the title of the film
    --side             left, right, top or bottom; without it: where the still has the least detail
    --share 0.45       how much of the picture the words may fill (width at the sides, height at top and bottom)
    --colors           one colour for each line; one colour per word at most, never one per letter
    --font FILE        another bold font
    --size 1920x1080   1080x1920 for an upright film
    --test             own check, 4 s, ends with ALL RIGHT

Beside OUT.jpg lies OUT_stamps.jpg: the picture 336 and 168 pixels wide on white and on black, in grey, with the black field for the
running time in the lower right corner. LOOK AT IT: the tool measures words, not faces, and not whether anybody would be curious.
It names: letters too small at 168 pixels, little contrast with the ground, too many words, words under the running time, a picture that
is dark as a whole, a file above 2 MB (the limit of YouTube; the picture is then saved smaller).
"""

# Choosing the moment before the words, several ideas instead of one idea in several colours, looking at 168 pixels: after the page on
# covers of explainer-video by doorlessai (MIT). Own code.

# kit: runs=python card=no test=self:--test from=explainer-video

import argparse
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

STAMP = 168


def fill(a, W, H):
    """the still, cut to the shape of the cover"""
    h, w = a.shape[:2]
    k = max(W / w, H / h)
    a = cv2.resize(a, (max(W, round(w * k)), max(H, round(h * k))), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    y, x = (a.shape[0] - H) // 2, (a.shape[1] - W) // 2
    return a[y:y + H, x:x + W]


def places(W, H, share):
    m = round(.045 * min(W, H))
    low = round(.16 * H) if W > H else round(.22 * H)             # running time; upright: the buttons of the apps
    up = m if W > H else round(.06 * H)
    w, h = round(share * W), round(share * H)
    return dict(left=(m, m, w, H - m), right=(W - w, m, W - m, H - low), top=(m, up, W - m, up + h), bottom=(m, H - h, W - m, H - low))


def calm(a, box):
    """how much detail lies under the words"""
    g = cv2.cvtColor(cv2.resize(a, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
    e = np.hypot(cv2.Sobel(g, 5, 1, 0), cv2.Sobel(g, 5, 0, 1))
    x0, y0, x1, y1 = (q // 4 for q in box)
    return float(e[y0:y1, x0:x1].mean())


def words(a, lines, box, colors, path, side):
    """draws the words as large as the box allows -> picture, mask of the letters, box of the words, height of a capital"""
    x0, y0, x1, y1 = box
    size = 400
    probe = ImageFont.truetype(path, 400)
    wide = max(probe.getlength(q) for q in lines) / 400
    cap = -probe.getbbox("H", anchor="ls")[1] / 400
    size = int(min((x1 - x0) / (wide + .12), (y1 - y0) / (len(lines) * 1.02), .34 * min(a.shape[:2])))
    f = ImageFont.truetype(path, size)
    step, rim = 1.02 * size, max(3, round(.055 * size))
    high = step * (len(lines) - 1) + cap * size
    top = y0 if side == "top" else y1 - high - rim if side == "bottom" else (y0 + y1 - high) / 2
    im = Image.fromarray(a[..., ::-1])
    m = Image.new("L", im.size, 0)
    shade = Image.new("L", im.size, 0)
    put, B = [], []
    for i, q in enumerate(lines):
        w = f.getlength(q)
        x = (x0 + x1 - w) / 2 if side in ("top", "bottom") else x0 + rim if side == "left" else x1 - w - rim
        put.append((x, top + cap * size + i * step))
        ImageDraw.Draw(shade).text(put[-1], q, 255, f, anchor="ls", stroke_width=rim)
        ImageDraw.Draw(m).text(put[-1], q, 255, f, anchor="ls")
        B.append(ImageDraw.Draw(m).textbbox(put[-1], q, f, anchor="ls", stroke_width=rim))
    soft = cv2.GaussianBlur(np.asarray(shade, np.float32) / 255, (0, 0), .11 * size)
    b = np.asarray(im, np.float32) * (1 - .55 * np.clip(soft * 1.5, 0, 1))[..., None]
    im = Image.fromarray(b.astype(np.uint8))
    d = ImageDraw.Draw(im)
    for i, (q, p) in enumerate(zip(lines, put)):
        d.text(p, q, colors[i % len(colors)], f, anchor="ls", stroke_width=rim, stroke_fill="#10131a")
    B = np.array(B)
    return np.asarray(im)[..., ::-1].copy(), np.asarray(m), (*B[:, :2].min(0), *B[:, 2:].max(0)), cap * size


def light(a):
    """brightness as the eye counts it, 0 to 1"""
    v = a[..., ::-1].astype(np.float32) / 255
    v = np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)
    return v @ np.float32([.2126, .7152, .0722])


def judge(a, m, box, cap, text):
    """-> remarks, numbers"""
    H, W = a.shape[:2]
    say = []
    k = STAMP / W
    small = cv2.resize(a, (STAMP, round(H * k)), interpolation=cv2.INTER_AREA)
    sm = cv2.resize(m, (STAMP, round(H * k)), interpolation=cv2.INTER_AREA)
    L = light(small)
    near = cv2.dilate((sm > 20).astype(np.uint8), np.ones((3, 3))) > 0
    on, off = L[sm > 200 if (sm > 200).sum() > 30 else sm > 120], L[near & (sm < 40)]
    ratio = (max(np.median(on), np.median(off)) + .05) / (min(np.median(on), np.median(off)) + .05) if len(on) and len(off) else 1
    n = len(text.replace("|", " ").split())
    if cap * k < 9:
        say.append("the capitals are %.1f pixels high on a stamp of %d: fewer words or larger (9 and more)" % (cap * k, STAMP))
    if ratio < 3:
        say.append("little contrast between letters and ground on the stamp: %.1f to 1 (3 and more)" % ratio)
    if n > 5:
        say.append("%d words: nobody reads them in a list (2 to 4)" % n)
    if W > H and box[2] > .82 * W and box[3] > .86 * H:
        say.append("the words lie under the running time in the lower right corner")
    if H > W and (box[3] > .78 * H or box[1] < .04 * H):
        say.append("upright: the words lie under the buttons of the apps")
    bright = float(np.median(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)))
    if bright < 45:
        say.append("the picture is dark as a whole (median %d of 255): in a list it is a black field" % bright)
    return say, dict(cap=cap * k, ratio=ratio, words=n, bright=bright)


def stamps(pictures, out):
    """as lists show them: on white, on black, in grey"""
    cells = []
    for a in pictures:
        H, W = a.shape[:2]
        row = []
        for w, ground, grey in ((336, 255, 0), (168, 255, 0), (336, 24, 0), (168, 24, 0), (168, 255, 1)):
            h = round(w * H / W)
            b = cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)
            if W > H:
                t = round(.15 * h)
                cv2.rectangle(b, (w - round(.17 * w), h - t - 4), (w - 5, h - 5), (20, 20, 20), -1)
                cv2.putText(b, "8:42", (w - round(.155 * w), h - 4 - round(.3 * t)), 0, t / 34, (255, 255, 255), 1, cv2.LINE_AA)
            if grey:
                b = cv2.cvtColor(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
            c = np.full((round(336 * H / W) + 32, w + 32, 3), ground, np.uint8)
            c[16:16 + h, 16:16 + w] = b
            row.append(c)
        cells.append(np.hstack(row))
    cv2.imencode(".jpg", np.vstack(cells), [1, 92])[1].tofile(out)


def save(a, out):
    for q in (94, 90, 85, 80, 72, 60):
        b = cv2.imencode(".jpg", a, [1, q])[1]
        if len(b) < 2_000_000:
            break
    b.tofile(out)
    return q, len(b)


def make(a, text, side=None, share=.45, colors=("#ffffff",), path=None, W=1920, H=1080):
    a = fill(a, W, H)
    P = places(W, H, share if W > H or side in ("top", "bottom") else .9)
    if not side:
        side = min(("left", "right") if W > H else ("top", "bottom"), key=lambda q: calm(a, P[q]))
    b, m, box, cap = words(a, text.split("|"), P[side], list(colors), path or moviekit.font(bold=True), side)
    say, N = judge(b, m, box, cap, text)
    return b, say, dict(N, side=side, box=box)


def test():
    bad = []

    def ok(name, good, more=""):
        print("TEST %-4s %s  %s" % ("ok" if good else "BAD", name, more))
        good or bad.append(name)

    rng = np.random.default_rng(1)
    a = np.full((1080, 1920, 3), (150, 120, 90), np.uint8)
    a[:, 1000:] = rng.integers(0, 255, (1080, 920, 3), np.uint8)
    b, say, N = make(a, "WHY ICE|FLOATS")
    ok("the words go to the calm side", N["side"] == "left")
    ok("a good cover: nothing to say", not say, "%s capitals %.1f pixels, contrast %.1f" % (say, N["cap"], N["ratio"]))
    ok("the words stay in the picture", N["box"][0] > 0 and N["box"][1] > 0 and N["box"][2] < 1920 and N["box"][3] < 1080, "%d %d %d %d" % N["box"])
    ok("mirrored: the other side", make(a[:, ::-1], "WHY ICE|FLOATS")[2]["side"] == "right")
    say = make(a, "ALL THE MANY REASONS|WHY FROZEN WATER STAYS|ON TOP OF THE LAKE", share=.3)[1]
    ok("too many and too small words are named", any("words" in q for q in say) and any("capitals" in q for q in say))
    ok("dark letters on their dark rim are named", any("contrast" in q for q in make(a, "WHY ICE|FLOATS", colors=["#30343c"])[1]))
    ok("a dark picture is named", any("dark as a whole" in q for q in make(a // 12, "WHY", share=.25)[1]))
    b, say, N = make(a, "LOOK", side="top", W=1080, H=1920)
    ok("upright", b.shape[:2] == (1920, 1080) and not any("upright" in q for q in say), say)
    print("ALL RIGHT" if not bad else "WRONG: " + ", ".join(bad))
    return not bad


def main():
    ap = argparse.ArgumentParser()
    A = ap.add_argument
    A("files", nargs="*")
    A("--title")
    A("--side", choices=["left", "right", "top", "bottom"])
    A("--share", type=float, default=.45)
    A("--colors", default="#ffffff")
    A("--font")
    A("--size", default="1920x1080")
    A("--sheet")
    A("--test", action="store_true")
    a = ap.parse_args()
    if a.test:
        sys.exit(0 if test() else 1)

    def picture(p):
        b = cv2.imdecode(np.fromfile(p, np.uint8), cv2.IMREAD_COLOR) if os.path.exists(p) else None
        if b is None:
            sys.exit("no picture: " + p)
        return b

    if a.sheet:
        stamps([picture(p) for p in a.files], a.sheet)
        print("SHEET", a.sheet)
        return
    if len(a.files) != 2 or not a.title:
        sys.exit('cover STILL.png OUT.jpg --title "TWO|WORDS"    (python kit.py show cover)')
    W, H = (int(q) for q in a.size.split("x"))
    still = picture(a.files[0])
    b, say, N = make(still, a.title, a.side, a.share, a.colors.split(","), a.font, W, H)
    if max(W / still.shape[1], H / still.shape[0]) > 1.3:
        say.append("the still is enlarged %.1f times" % max(W / still.shape[1], H / still.shape[0]))
    q, n = save(b, a.files[1])
    s = os.path.splitext(a.files[1])[0] + "_stamps.jpg"
    stamps([b], s)
    for t in say:
        print("LOOK  " + t)
    print("COVER %s: words %s, capitals %.0f pixels on the stamp, contrast %.1f to 1, %d KB. Now look at %s" %
          (a.files[1], N["side"], N["cap"], N["ratio"], n // 1000, s))


if __name__ == "__main__":
    main()
