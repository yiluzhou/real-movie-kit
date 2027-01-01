"""Makes pages for looking at a finished film, with both sides of every cut, every shot in a row or pieces in full size.

No Blender, no graphics card; the film is only read. An agent cannot watch a film, but it can go through these pages.

    python kit.py run film_pages FILM.mp4 OUT cuts           both sides of every cut, eight cuts a page: left the last
                                                             picture before it, right the first one after it. The first
                                                             line names all cuts
    python kit.py run film_pages FILM.mp4 OUT shots          every shot as a row of four pictures, four shots a page
    python kit.py run film_pages FILM.mp4 OUT shot --at 0:34,p900 [--n 6]       six large pictures of the shot that runs
                                                             at this time (more: --n 12)
    python kit.py run film_pages FILM.mp4 OUT piece --at "0:52.3,0:57.2@0.30,0.68,0.33,0.32; p965@0.45,0.70,0.20,0.30"
                                                             pieces in full size: times @ left, top, width, height as
                                                             shares of the picture; several places with ; between them
    python kit.py run film_pages FILM.mp4 OUT every --step 4     one picture every 4 seconds, sixteen a page: for films
                                                             without hard cuts

    OUT                     folder and beginning of the file names: look/film -> look/film_cuts_1.jpg. Pages with pieces
                            are never overwritten, the others are
    times                   m:ss.s, seconds, or picture numbers with p in front (p895; the first picture is p0): right
                            at a cut take numbers. Every picture carries its number and its time
    --from 0:28 --to 1:05   only this part (cuts, shots, every)
    --cuts CUTS.json        a list of the picture numbers at which a new shot begins. Without it the cuts are found in
                            the film (4K, four minutes: about a minute) and kept in OUT_cuts.json for the next pages

Soft transitions are not found. Pages stay below 3.7 million pixels; a larger one is scaled down before one sees it.
How to go through them: skill check, references/find-glitches.md.
"""

# kit: runs=python card=no test=test_shots

import sys, os, re, json, argparse, subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")
DARK = (24, 26, 30)
# an agent sees a page of up to 3.7 million pixels as it is, a larger one is scaled down: the pages stay below it
SEEN = 3.7e6
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
A = ap.add_argument
A('film')
A('out')
A('what', choices=('cuts', 'shots', 'shot', 'piece', 'every'))
A('--from', dest='t0', default='0')
A('--to', dest='t1', default='')
A('--cuts', default='')
A('--at', default='')
A('--n', type=int, default=6)
A('--step', type=float, default=4)
A('--box', default='0.33,0.66,0.33,0.32')
a = ap.parse_args()
info = subprocess.run([FF, '-hide_banner', '-i', a.film], capture_output=True, text=True, encoding='utf-8',
    errors='replace').stderr
if 'Duration' not in info:
    sys.exit('cannot read ' + a.film)
h, m, s = re.search(r'Duration: (\d+):(\d+):([\d.]+)', info).groups()
FPS = float(re.search(r'([\d.]+) fps', info)[1])
N = int(round((int(h) * 3600 + int(m) * 60 + float(s)) * FPS))
W, H = map(int, re.search(r'Video:.*?, (\d{2,5})x(\d{2,5})', info).groups())
WIDE, HIGH = 604, round(604 * H / W)
clock = lambda f: '%d:%04.1f' % (f / FPS // 60, f / FPS % 60)
font = lambda k: ImageFont.truetype(moviekit.font(), k)


def number(t):
    """A time or p895 -> the number of the picture."""
    t = t.strip()
    f = int(t[1:]) if t.startswith('p') else int(sum(float(x) * 60 ** i
            for i, x in enumerate(reversed(t.split(':')))) * FPS + 1e-6)
    return min(max(f, 0), N - 1)


# ffmpeg takes the first picture at or after this time: aim a little before the wanted one, never behind it
def seek(f):
    return ['-ss', '%.4f' % max((f - 0.4) / FPS, 0)]


def picture(f, w=0, box=None):
    """Picture number f, w wide (0: as it is), or a piece of it."""
    x, y, bw, bh = box or (0, 0, W, H)
    ow, oh = (w, round(w * bh / bw)) if w else (bw, bh)
    r = subprocess.run([FF, '-v', 'error', '-threads', '2', *seek(f), '-i', a.film, '-frames:v', '1', '-vf',
            'crop=%d:%d:%d:%d,scale=%d:%d:flags=area' % (bw, bh, x, y, ow, oh), '-f', 'rawvideo', '-pix_fmt', 'rgb24',
            '-'], capture_output=True).stdout
    # violet: there is no such picture
    return Image.frombytes('RGB', (ow, oh), r) if len(r) == ow * oh * 3 else Image.new('RGB', (ow, oh), (90, 0, 90))


def strip(f0, f1):
    """The pictures f0 to f1 - 1 in the size of the page with the cuts."""
    r = subprocess.run([FF, '-v', 'error', '-threads', '2', *seek(f0), '-i', a.film, '-frames:v', str(f1 - f0), '-an',
            '-vf', 'scale=%d:%d:flags=area' % (WIDE, HIGH), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
        capture_output=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, HIGH, WIDE, 3)


def peaks(V, least, times, r):
    """Pictures that have next to nothing in common with the one before, much less than their neighbours have (brightness left aside)."""
    V = V - V.mean((1, 2), keepdims=True)
    D = np.r_[0, np.abs(V[1:] - V[:-1]).mean((1, 2))]
    near = lambda i: np.median(np.r_[0, D[max(i - r, 0):i], D[i + 1:i + r + 1]])
    return [i for i in range(1, len(D)) if D[i] > max(least,
            times * near(i)) and D[i] == D[max(i - 2, 0):i + 3].max()]


def find_cuts(f0, f1):
    """{first picture of a new shot: (the last one before it, this one)}. First pass: eight pictures a second, only those on which others are built (half the work). Second pass: exactly, round the places found."""
    q = FPS / 8
    n = int(np.clip((f1 - f0) / FPS // 8, 1, 10))
    e = np.linspace(f0 / q, f1 / q, n + 1).round().astype(int)

    def rough(k):
        b0, b1 = max(e[k] - 6, e[0]), min(e[k + 1] + 6, e[-1])
        r = subprocess.run([FF, '-v', 'error', '-threads', '2', '-skip_frame', 'noref', '-skip_loop_filter', 'all',
                '-ss', '%.4f' % (b0 / 8), '-t', '%.4f' % ((b1 - b0) / 8), '-i', a.film, '-an', '-vf',
                'fps=8,scale=96:54:flags=area', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
            capture_output=True).stdout
        return [int(round((b0 + i) * q))
            for i in peaks(np.frombuffer(r, np.uint8).reshape(-1, 54, 96).astype(np.float32) / 255, 0.03, 2, 6)]

    def exact(k):
        b0, b1 = max(k - 9, f0), min(k + 10, f1)
        V = strip(b0, b1)
        h_, w_ = HIGH // 6, WIDE // 6
        g = V[:, :h_ * 6, :w_ * 6].reshape(len(V), h_, 6, w_ * 18).mean(2).reshape(len(V), h_, w_, 18).mean(3) / 255
        return {b0 + i: (V[i - 1], V[i]) for i in peaks(g, 0.035, 4, 12)}
    with ThreadPoolExecutor(10) as ex:
        return {c: v for part in ex.map(exact,
                sorted({k for part in ex.map(rough, range(n)) for k in part})) for c, v in part.items()}


def cuts_near(want):
    """The cuts round some moments, each stretch of the film read once."""
    C, open_ = set(), set(want)
    for r in (8, 25):  # a shot that goes on for more than 25 seconds before or after its time is shown in part
        E = []
        for f in sorted(open_):
            lo_, hi_ = max(f - int(r * FPS), 0), min(f + int(r * FPS), N)
            E[-1:] = [(E[-1][0], hi_)] if E and lo_ <= E[-1][1] else [*E[-1:], (lo_, hi_)]
        for e in E:
            C |= set(find_cuts(*e))
        open_ = {f for f in open_
            if not ((f < r * FPS or any(f - r * FPS <= c <= f for c in C))
                and (f + r * FPS > N or any(f < c <= f + r * FPS for c in C)))}
    return sorted(C)


def near(f, least):
    """(number, picture) of the key picture just before f, which can be read at once, if it is not before `least`; else exactly f, which takes longer."""
    r = subprocess.run([FF, '-hide_banner', '-threads', '1', '-noaccurate_seek', '-ss', '%.4f' % ((f + 0.4) / FPS),
            '-copyts', '-i', a.film, '-an', '-frames:v', '1', '-vf', 'showinfo,scale=%d:%d:flags=area' % (WIDE, HIGH),
            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True)
    m = re.search(rb'pts_time:([\d.]+)', r.stderr)
    g = round(float(m[1]) * FPS) if m else -10 ** 9
    return (g,
        Image.frombytes('RGB', (WIDE, HIGH),
            r.stdout)) if len(r.stdout) == WIDE * HIGH * 3 and least <= g <= f else (f, picture(f, WIDE))


def save(im, name):
    im.save(name, quality=90)
    print('look at', os.path.abspath(name).replace('\\', '/'), '%d x %d' % im.size)


def grid(name, cells):
    """Sixteen pictures of one size a page, four in a row, number and time above each."""
    for p in range(0, len(cells), 16):
        Q = cells[p:p + 16]
        S = Image.new('RGB', (4 * (WIDE + 8), -(-len(Q) // 4) * (HIGH + 34)), DARK)
        d = ImageDraw.Draw(S)
        for i, (text, im) in enumerate(Q):
            x, y = i % 4 * (WIDE + 8), i // 4 * (HIGH + 34)
            d.text((x + 4, y + 2), text, font=font(21), fill=(235, 235, 235))
            S.paste(im, (x, y + 30))
        save(S, '%s_%s_%d.jpg' % (a.out, name, p // 16 + 1))


def label(im, text):
    ImageDraw.Draw(im).text((12, 6), text, font=font(30), fill=(255, 240, 90), stroke_width=3, stroke_fill=(0, 0, 0))
    return im


lo, hi = number(a.t0), number(a.t1) + 1 if a.t1 else N
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
kept = a.out + '_cuts.json'
known = a.cuts or (kept if a.what != 'cuts' and os.path.exists(kept)
    and os.path.getmtime(kept) > os.path.getmtime(a.film) else '')
if a.what == 'cuts':
    if known:
        C = [int(c) for c in json.load(open(known)) if lo < c < hi]
        with ThreadPoolExecutor(8) as ex:
            P = dict(zip(C, ex.map(lambda c: strip(c - 1, c + 1), C)))
    else:
        P = find_cuts(lo, hi)
    C = sorted(P)
    print('%d cuts from %s to %s: %s' % (len(C), clock(lo), clock(hi - 1),
            ', '.join('p%d (%s)' % (c, clock(c)) for c in C)))
    (lo, hi) == (0, N) and json.dump(C, open(kept, 'w'))
    if len(C) < (hi - lo) / FPS / 30:
        print(
            'Hardly any hard cuts: this film changes softly. Take one picture every few seconds instead:  every --step 4')
    for p in range(0, len(C), 8):
        Q = C[p:p + 8]
        S = Image.new('RGB', (2 * (2 * WIDE + 4) + 24, -(-len(Q) // 2) * (HIGH + 38)), DARK)
        for j, c in enumerate(Q):
            x, y = j % 2 * (2 * WIDE + 28), j // 2 * (HIGH + 38)
            ImageDraw.Draw(S).text((x + 4, y + 3), 'cut %d:  p%d  |  p%d   at %s' % (p + j + 1, c - 1, c, clock(c)),
                font=font(22), fill=(235, 235, 235))
            [S.paste(Image.fromarray(im), (x + k * (WIDE + 4), y + 34)) for k, im in enumerate(P[c])]
        save(S, '%s_cuts_%d.jpg' % (a.out, p // 8 + 1))
elif a.what == 'shots':
    C = [int(c) for c in json.load(open(known)) if lo < c < hi] if known else sorted(find_cuts(lo, hi))
    F = [(k, int(f), f if i in (0, 3) else max(b, f - (e - b) / 4)) for k, (b,
            e) in enumerate(zip([lo, *C], [*C, hi])) for i, f in enumerate(np.linspace(b, e - 1, 4).round())]
    # the first and the last picture exactly, the two between them as they come quickest
    with ThreadPoolExecutor(10) as ex:
        P = list(ex.map(lambda q: near(q[1], q[2]) if q[2] < q[1] else (q[1], picture(q[1], WIDE)), F))
    grid('shots',
        [('%sp%d   %s' % ('shot %d:   ' % (k + 1) if i % 4 == 0 else '', f, clock(f)), im) for i, ((k, *_),
                (f, im)) in enumerate(zip(F, P))])
elif a.what == 'every':
    with ThreadPoolExecutor(8) as ex:
        grid('every',
            [('p%d   %s' % (f, clock(f)), im) for f, im in ex.map(lambda f: near(f, f - 0.6 * a.step * FPS),
                    range(lo, hi, max(1, round(a.step * FPS))))])
elif a.what == 'shot':
    want = [number(t) for t in a.at.split(',') if t.strip()] or sys.exit('--at is missing: a time inside the shot')
    C = [int(c) for c in json.load(open(known))] if known else cuts_near(want)
    w, hh = 1030, round(1030 * H / W)
    for f0, f1 in sorted({(max([c for c in C if c <= f], default=max(f - int(25 * FPS), 0)),
                min([c for c in C if c > f], default=min(f + int(25 * FPS), N))) for f in want}):
        F = np.linspace(f0, f1 - 1, max(a.n, 2)).round().astype(int)
        with ThreadPoolExecutor(5) as ex:
            P = list(ex.map(lambda q: label(picture(int(q), w), 'p%d  %s' % (q, clock(q))), F))
        for p in range(0, len(F), 6):
            Q = P[p:p + 6]
            S = Image.new('RGB', (2 * w + 10, -(-len(Q) // 2) * (hh + 10)), DARK)
            [S.paste(im, (i % 2 * (w + 10), i // 2 * (hh + 10))) for i, im in enumerate(Q)]
            save(S, '%s_shot_p%d%s.jpg' % (a.out, f0, '_%d' % (p // 6 + 1) if len(F) > 6 else ''))
else:
    J = []
    for part in a.at.split(';'):
        times, _, box = part.partition('@')
        bx, by, bw, bh = (float(v) for v in (box or a.box).split(','))
        w, hh = min(max(int(bw * W), 16), W) // 2 * 2, min(max(int(bh * H), 16), H) // 2 * 2
        J += [(number(t),
                (min(int(bx * W), W - w), min(int(by * H), H - hh), w, hh)) for t in times.split(',') if t.strip()]
    if not J:
        sys.exit('--at is missing: one or more times, for example 0:52.3@0.30,0.68,0.33,0.32')
    with ThreadPoolExecutor(5) as ex:
        P = list(ex.map(lambda j: label(picture(j[0], 0, j[1]), 'p%d  %s' % (j[0], clock(j[0]))), J))
    pages, x, y, row = [[]], 0, 0, 0
    for im in P:  # side by side in rows, as many as can be seen in full size
        if x and x + im.width > 2576:
            x, y, row = 0, y + row, 0
        wide = max([q[0] + q[2].width for q in pages[-1]] + [x + im.width])
        if pages[-1] and wide * (y + max(row, im.height)) > SEEN:
            pages.append([])
            x = y = row = 0
        pages[-1].append((x, y, im))
        x += im.width + 10
        row = max(row, im.height + 10)
    k = 1
    for Q in pages:
        while True:  # the next free number: a page with pieces is never overwritten
            name = '%s_piece_%d.jpg' % (a.out, k)
            try:
                open(name, 'xb').close()
                break
            except FileExistsError:
                k += 1
        S = Image.new('RGB', (max(x + im.width for x, _, im in Q), max(y + im.height for _, y, im in Q)), DARK)
        [S.paste(im, (x, y)) for x, y, im in Q]
        save(S, name)
