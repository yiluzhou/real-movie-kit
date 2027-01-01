"""Prepares three viewings of a finished shot or preview, each with one job, and a table for what you see.

Stills hide what goes wrong in time, and one look at everything misses half.

    python kit.py run viewings SHOT.mp4 OUT [--subject 0.40,0.35,0.15,0.30@0:02] [--from 0:00 --to 0:20] [--sounds 5]

    OUT_1_subject.jpg      only the main subject, followed through the shot, with its speed: does it move as if it had
                           weight? Slides, jumps, floats? (--subject = left, top, width, height as shares of the
                           picture @ a time at which it is there)
    OUT_2_background.jpg   without the subject: the places that blink, pop or crawl, as three neighbouring pictures in
                           full size
    OUT_3_sound.jpg        the loudest sudden sounds with the picture just before, at and after each: what in the
                           picture causes it?
    OUT_REVIEW.md          a table that already holds what was measured; you add what you saw, the cause, and in which
                           version it is corrected

Also found by numbers: parts that move only every second or third picture (24 pictures a second in a film of 60), light
that blinks, a sudden movement without a sound. Look at the pages, one viewing at a time, and write every fault as a
line. Correct only what a first-time viewer would notice, render those seconds again, then the whole shot, and run this
again with the same OUT: it adds a new round to the table. Stop when a round brings no new line, or after four rounds:
"make it better" has no end. Up to 90 seconds at once (--from, --to), best one shot at a time.
"""

# kit: runs=python card=no test=test_viewings from=zero-crew-studio,dkundel

import argparse
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor


import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF, W = moviekit.tool("ffmpeg"), 480
font = lambda k: ImageFont.truetype(moviekit.font(), k)


def info(film):
    t = subprocess.run([FF, '-hide_banner', '-i', film], capture_output=True, text=True, encoding='utf-8',
        errors='replace').stderr
    if 'Duration' not in t:
        sys.exit('cannot read ' + film)
    h, m, s = re.search(r'Duration: (\d+):(\d+):([\d.]+)', t).groups()
    w, hh = map(int, re.search(r'Video:.*?(\d{3,5})x(\d{3,5})', t).groups())
    return dict(fps=float(re.search(r'([\d.]+) fps', t)[1]), sec=int(h) * 3600 + int(m) * 60 + float(s), w=w, h=hh,
        sound='Audio:' in t)


def seconds(t):
    return sum(float(x) * 60 ** i for i, x in enumerate(reversed(t.split(':'))))


def clock(s):
    return '%d:%05.2f' % (s // 60, s % 60)


class Film:
    def __init__(self, path, t0, t1):
        self.path, self.i = path, info(path)
        self.fps, self.t0 = self.i['fps'], t0
        self.H = int(round(W * self.i['h'] / self.i['w'] / 2) * 2)
        r = subprocess.run([FF, '-v', 'error', '-ss', '%.4f' % t0, '-i', path, '-t', '%.4f' % (t1 - t0), '-an', '-vf', 'scale=%d:%d:flags=area,format=gray' % (W, self.H), '-f', 'rawvideo', '-'],
                           capture_output=True).stdout
        self.g = np.frombuffer(r, np.uint8).reshape(-1, self.H, W)
        self.n = len(self.g)

    def time(self, f):
        return self.t0 + f / self.fps

    def crop(self, f, box, wide):
        """Piece of picture f (box in shares), `wide` pixels wide."""
        x, y, w, h = box
        iw, ih = self.i['w'], self.i['h']
        bw, bh = max(8, int(w * iw)), max(8, int(h * ih))
        bx, by = int(min(max(x * iw, 0), iw - bw)), int(min(max(y * ih, 0), ih - bh))
        ow, oh = wide, max(8, int(round(wide * bh / bw)))
        f = min(max(int(f), 0), self.n - 1)
        r = subprocess.run([FF, '-v', 'error', '-ss', '%.4f' % max(self.time(f) - .4 / self.fps, 0), '-i', self.path, '-frames:v', '1', '-vf',
                            'crop=%d:%d:%d:%d,scale=%d:%d:flags=area' % (bw, bh, bx, by, ow, oh), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
        return Image.frombytes('RGB', (ow, oh), r) if len(r) == ow * oh * 3 else Image.new('RGB', (ow, oh),
            (90, 0, 90))


    def crops(self, jobs):
        """[(picture, box, width, text)] -> [(picture, text)], six at a time."""
        with ThreadPoolExecutor(6) as pool:
            return list(zip(pool.map(lambda j: self.crop(*j[:3]), jobs), [j[3] for j in jobs]))


# ------------------------------------------------------------------ measuring
def cuts(F):
    d = np.r_[0, np.abs(np.diff(F.g[:, ::6, ::6].astype(np.float32), axis=0)).mean((1, 2))]
    return [f for f in range(1,
            F.n) if d[f] > 14 and d[f] > 4 * np.median(np.r_[1, d[max(f - 6, 0):f], d[f + 1:f + 7]])]


def follow(F, box, f0, cs):
    """Follows a box with corner points (Lucas-Kanade), forwards and backwards from picture f0. Returns {f: (x, y, w, h)} in shares."""
    out = {f0: box}
    for way in (1, -1):
        b, f, pts = np.array(box) * [W, F.H, W, F.H], f0, None
        while 0 <= f + way < F.n and not ((f + way in cs) if way > 0 else (f in cs)):
            if pts is None or len(pts) < 12:
                m = np.zeros((F.H, W), np.uint8)
                m[int(max(b[1], 0)):int(b[1] + b[3]), int(max(b[0], 0)):int(b[0] + b[2])] = 255
                pts = cv2.goodFeaturesToTrack(F.g[f], 80, .01, 3, mask=m)
                if pts is None:
                    break
            q, ok, _ = cv2.calcOpticalFlowPyrLK(F.g[f], F.g[f + way], pts, None, winSize=(21, 21), maxLevel=3)
            ok = ok.ravel() == 1
            if ok.sum() < 5:
                break
            a, c = pts[ok].reshape(-1, 2), q[ok].reshape(-1, 2)
            mv = np.median(c - a, 0)
            s = 1.0
            if len(a) > 8:
                da, dc = np.linalg.norm(a - np.median(a, 0), axis=1), np.linalg.norm(c - np.median(c, 0), axis=1)
                s = float(np.clip(np.median(dc[da > 2] / da[da > 2]) if (da > 2).any() else 1, .95, 1.05))
            near = np.linalg.norm(c - a - mv, axis=1) < 3 + .3 * np.linalg.norm(mv)
            b = np.r_[b[:2] + mv + b[2:] * (1 - s) / 2, b[2:] * s]
            pts, f = c[near].reshape(-1, 1, 2).astype(np.float32), f + way
            out[f] = tuple(b / [W, F.H, W, F.H])
            if b[0] > W or b[1] > F.H or b[0] + b[2] < 0 or b[1] + b[3] < 0:
                break
    return out


def subject(F, way):
    fs = sorted(way)
    P = np.array([[way[f][0] + way[f][2] / 2, (way[f][1] + way[f][3] / 2) * F.H / W] for f in fs])
    v = np.linalg.norm(np.diff(P, axis=0), axis=1) * F.fps  # picture widths a second
    rows = []
    for i in range(2, len(v) - 2):
        a = np.median(np.r_[v[max(i - 5, 0):i], v[i + 1:i + 6]])
        if v[i] > max(4 * a, .15) and v[i] / F.fps > .004:
            rows.append((fs[i + 1],
                    'the subject jumps by %.1f %% of the picture width from one picture to the next' % (
                        100 * v[i] / F.fps)))
    k = max(2, int(.1 * F.fps))
    for i in range(k, len(v) - k):
        before, after = v[i - k:i].mean(), v[i:i + k]
        if before > .12 and after.max() < .02 * 1 and v[i - 1] > .7 * before and (not rows
            or fs[i] - rows[-1][0] > k):
            rows.append((fs[i],
                    'the subject stops dead from %.2f widths a second: weight overshoots and settles' % before))
    return fs, v, rows


def held(F, cs):
    """Regions that move only in every second or third picture."""
    gx, gy = 16, 9
    bw, bh = W // gx, F.H // gy
    d = np.abs(np.diff(F.g.astype(np.int16), axis=0)).astype(np.float32)[:, :bh * gy, :bw * gx].reshape(F.n - 1, gy,
        bh, gx, bw).mean((2, 4))
    calm = np.percentile(d, 20)
    rows = []
    for y in range(gy):
        for x in range(gx):
            s = d[:, y, x]
            mov = s > max(1.2, 4 * calm)
            runs, i = [], 0
            while i < len(s):  # stretches of a second in which the block is busy
                j = min(i + int(F.fps), len(s))
                seg = s[i:j]
                if len(seg) >= 12 and mov[i:j].mean() > .25:
                    top = np.percentile(seg, 85)
                    low = seg < max(.15 * top, calm * 1.5)
                    share = low.mean() if top > 4 else 0  # only where something clearly moves
                    alone = sum(1 for q in range(1, len(seg) - 1) if low[q] and (not low[q - 1] or not low[q + 1]))
                    if .25 < share < .75 and alone > .15 * len(seg) and (
                        np.diff(low.astype(int)) != 0).sum() > .3 * len(seg):
                        gap = np.diff(np.nonzero(~low)[0])
                        runs.append((i, 1 / gap[gap <= 1.6 * np.median(gap)].mean(), top))
                i = j
            if runs:
                rows.append((runs[0][0], (x, y), F.fps * max(runs, key=lambda r: r[2])[1], max(r[2] for r in runs)))
    # as many as the film has: nothing wrong (it once named the leaves of a garden)
    rows = [r for r in rows if r[2] < .8 * F.fps]
    if not rows:
        return []
    xs, ys = [r[1][0] for r in rows], [r[1][1] for r in rows]
    w, h = max((max(xs) - min(xs) + 1) / gx, .2), max((max(ys) - min(ys) + 1) / gy, .3)
    box = (min((min(xs) + max(xs) + 1) / 2 / gx - w / 2, 1 - w), min((min(ys) + max(ys) + 1) / 2 / gy - h / 2, 1 - h),
        w, h)
    return [(min(r[0] for r in rows) + 2,
            'a part of the picture moves with only about %.0f pictures a second in a film of %.0f' % (max(rows,
                    key=lambda r: r[3])[2], F.fps), box)]


def blink(F, cs, skip=None, most=6):
    """Places that change for one or two pictures and change back, strongest first: (picture, text, box)."""
    g = F.g.astype(np.float32)
    small = np.stack([cv2.blur(p, (5, 5)) for p in g])
    out, lum = [], small.mean((1, 2))
    best, when = np.zeros((F.H, W), np.float32), np.zeros((F.H, W), np.int32)
    bad = {c + k for c in cs for k in (-1, 0, 1)}
    for f in range(2, F.n - 2):
        if f in bad:
            continue
        e = np.abs(small[f] - (small[f - 1] + small[f + 1]) / 2)
        # what really moves is different before and after
        n = np.maximum(np.abs(small[f - 1] - small[f + 1]), np.abs(small[f - 2] - small[f + 2]) * .5)
        # and it moves in the pictures around, too
        side = cv2.dilate(np.maximum(np.abs(small[f - 1] - small[f - 2]), np.abs(small[f + 2] - small[f + 1])),
            np.ones((9, 9)))
        gr = np.abs(cv2.Sobel(small[f], cv2.CV_32F, 1, 0, ksize=3)) / 8 + np.abs(cv2.Sobel(small[f], cv2.CV_32F, 0, 1,
                ksize=3)) / 8
        s = e - .7 * n - .35 * gr - side
        if skip and f in skip:
            x, y, w, h = skip[f]
            s[int(max(y, 0) * F.H):int(max(y + h, 0) * F.H), int(max(x, 0) * W):int(max(x + w, 0) * W)] = 0
        m = s > best
        best[m], when[m] = s[m], f
    b = best.copy()
    while len(out) < most:
        y, x = np.unravel_index(b.argmax(), b.shape)
        if b[y, x] < 2.5:
            break
        out.append((int(when[y, x]), 'blinks for one picture (%.0f of 255)' % best[y, x],
                (min(max(x / W - .08, 0), .84), min(max(y / F.H - .12, 0), .76), .16, .24)))
        b[max(y - F.H // 6, 0):y + F.H // 6, max(x - W // 8, 0):x + W // 8] = 0
    for f in range(3, F.n - 3):
        if f not in bad:
            step, near = abs(lum[f] - lum[f - 1]), np.median(np.abs(np.diff(lum[max(f - 8, 0):f + 9])))
            if step > max(1.2, 6 * near):
                out.append((f, 'the light of the whole picture jumps by %.1f %%' % (100 * step / max(lum[f - 1], 1)),
                        (0, 0, 1, 1)))
    return out


def sounds(F, t1, most):
    r = subprocess.run([FF, '-v', 'error', '-ss', '%.4f' % F.t0, '-i', F.path, '-t', '%.4f' % (t1 - F.t0), '-vn',
            '-ac', '1', '-ar', '24000', '-f', 'f32le', '-'], capture_output=True).stdout
    a = np.frombuffer(r, np.float32)
    if len(a) < 2400:
        return [], a
    hop = 120  # 5 ms
    e = np.sqrt((a[:len(a) // hop * hop].reshape(-1, hop) ** 2).mean(1) + 1e-12)
    peak = np.array([e[i:i + 8].max() for i in range(len(e))])
    old = np.array([np.median(e[max(i - 40, 0):max(i - 1, 1)]) for i in range(len(e))])
    s = 20 * np.log10(peak / np.maximum(old, 1e-4)) * (peak > .02) * peak ** .3
    out = []
    while len(out) < most * 3:
        i = int(s.argmax())
        if s[i] < 3:
            break
        out.append((i * hop / 24000, 20 * np.log10(peak[i])))
        s[max(i - 50, 0):i + 50] = 0
    return out, a


def sudden(F, cs):
    bw, bh = W // 16, F.H // 9
    d = np.abs(np.diff(F.g.astype(np.int16), axis=0)).astype(np.float32)[:, :bh * 9, :bw * 16].reshape(F.n - 1, 9, bh,
        16, bw).mean((2, 4)).reshape(F.n - 1, -1)
    d = np.concatenate([np.zeros((1, d.shape[1]), np.float32), d])
    bad = {c + k for c in cs for k in (-1, 0, 1)}
    # how many of the 144 fields of the picture change far more than in the quarter of a second before
    q = [(np.maximum(d[f] - np.percentile(d[max(f - 14, 0):f], 80, axis=0) - 8,
                0).sum() / 8 if f not in bad and f > 4 else 0) for f in range(F.n)]
    out = []
    for f in np.argsort(q)[::-1][:200]:
        if q[f] > 6 and all(abs(f - o) > .4 * F.fps for o in out):
            out.append(int(f))
        if len(out) >= 6:
            break
    return sorted(out)


# ------------------------------------------------------------------ pages
def page(name, cells, cols, title, extra=None):
    """cells = [(picture, text)]"""
    w, h = max(c[0].size[0] for c in cells), max(c[0].size[1] for c in cells) + 30
    rows = -(-len(cells) // cols)
    top = 44
    im = Image.new('RGB', (cols * (w + 8) + 8, top + rows * (h + 8) + (extra.size[1] + 8 if extra else 0)),
        (24, 26, 30))
    d = ImageDraw.Draw(im)
    d.text((12, 8), title, font=font(22), fill=(255, 240, 90))
    for i, (p, t) in enumerate(cells):
        x, y = 8 + i % cols * (w + 8), top + i // cols * (h + 8)
        im.paste(p, (x, y))
        d.text((x + 4, y + h - 28), t, font=font(18), fill=(235, 235, 235))
    if extra:
        im.paste(extra, (8, im.size[1] - extra.size[1] - 4))
    im.save(name, quality=90)
    print('look at', os.path.abspath(name).replace('\\', '/'), '%d x %d' % im.size)


def curve(F, fs, v, w, marks):
    h = 150
    im = Image.new('RGB', (w, h), (36, 38, 44))
    d = ImageDraw.Draw(im)
    top = max(float(v.max()) if len(v) else 1, .05)
    X = lambda f: 8 + (w - 16) * (f - fs[0]) / max(fs[-1] - fs[0], 1)
    d.line([(X(f), h - 24 - (h - 50) * x / top) for f, x in zip(fs[1:], v)], fill=(120, 220, 255), width=2)
    for f in marks:
        d.line([(X(f), 24), (X(f), h - 24)], fill=(255, 90, 90), width=2)
    d.text((10, 2), 'speed of the subject, highest %.2f picture widths a second; red = look there' % top,
        font=font(16), fill=(235, 235, 235))
    d.text((10, h - 22), clock(F.time(fs[0])), font=font(15), fill=(200, 200, 200))
    d.text((w - 70, h - 22), clock(F.time(fs[-1])), font=font(15), fill=(200, 200, 200))
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('film'), ap.add_argument('out'), ap.add_argument('--subject',
        default=''), ap.add_argument('--from', dest='t0', default='0')
    ap.add_argument('--to', dest='t1', default=''), ap.add_argument('--sounds', type=int, default=5)
    a = ap.parse_args()
    i = info(a.film)
    t0, t1 = seconds(a.t0), min(seconds(a.t1) if a.t1 else i['sec'], i['sec'])
    if t1 - t0 > 90:
        sys.exit(
            '%.0f seconds are too many for one viewing: give --from and --to, best one shot at a time' % (t1 - t0))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    F, rows = Film(a.film, t0, t1), []  # rows: (time, viewing, text)
    cs = cuts(F)
    way = {}
    # 1 the subject
    if a.subject:
        b, t = a.subject.split('@') if '@' in a.subject else (a.subject, a.t0)
        f0 = int(np.clip(round((seconds(t) - t0) * F.fps), 0, F.n - 1))
        way = follow(F, tuple(float(x) for x in b.split(',')), f0, cs)
        fs, v, r = subject(F, way)
        rows += [(F.time(f), 1, x) for f, x in r]
        marks = [f for f, _ in r]
        pick = sorted(set(np.linspace(fs[0], fs[-1],
                    12 if not marks else 9).round().astype(int)) | {min(max(m + k, fs[0]),
                    fs[-1]) for m in marks[:3] for k in (-1, 0)})[:16]
        big = max(max(way[f][2], way[f][3] * F.H / W) for f in fs) * 1.35
        cells = []
        for f in pick:
            x, y, w, h = way[f]
            bh = min(big * W / F.H, 1)
            cells.append((f, (x + w / 2 - big / 2, y + h / 2 - bh / 2, min(big, 1), bh), 400,
                    'p%d  %s' % (f + 1 + round(t0 * F.fps), clock(F.time(f)))))
        cols = 6
        page(a.out + '_1_subject.jpg', F.crops(cells), cols,
            'VIEWING 1, only the subject: does it move as if it had weight? Every slide, jump, float is a line.',
            curve(F, fs, v, cols * 408 - 8, marks))
    else:
        print('viewing 1 left out: name the subject with --subject left,top,width,height@time')
    # 2 the rest
    got = held(F, cs) + blink(F, cs, way)
    rows += [(F.time(f), 2, x) for f, x, _ in got]
    if got:
        cells = [(f + k, b, 420,
                'p%d  %s%s' % (f + k + 1 + round(t0 * F.fps), clock(F.time(f + k)),
                    ' <- ' + x.split(' (')[0][:26] if k == 0 else '')) for f, x, b in got[:7] for k in (-1, 0, 1)]
        page(a.out + '_2_background.jpg', F.crops(cells), 6,
            'VIEWING 2, not the subject: background, shadows, edges of the picture. Three neighbouring pictures of every place that blinks.')
    else:
        page(a.out + '_2_background.jpg', F.crops([(f, (0, 0, 1, 1), 600, clock(F.time(f))) for f in np.linspace(0, F.n - 1, 8).astype(int)]), 4,
             'VIEWING 2, not the subject: nothing blinks by numbers. Compare background, shadows and edges from picture to picture.')
    # 3 the sound
    if i['sound']:
        on, wave = sounds(F, t1, a.sounds)
        loud = sorted(on[:a.sounds])
        if loud:
            k = max(1, round(.08 * F.fps))
            cells = [(round(t * F.fps) + s, (0, 0, 1, 1), 480,
                    '%s %s' % (clock(t0 + t + s / F.fps), '<- sound %d, %.0f dB' % (n + 1, db) if s == 0 else ''))
                for n, (t, db) in enumerate(loud) for s in (-k, 0, k)]
            page(a.out + '_3_sound.jpg', F.crops(cells), 3,
                'VIEWING 3, the %d loudest sudden sounds: name what causes each one in the picture. No cause, or a cause at another moment, is a line.' % len(
                    loud))
        for f in sudden(F, cs):
            if all(abs(t - f / F.fps) > .14 for t, _ in on):
                rows.append((F.time(f), 3, 'something moves or appears suddenly, and nothing is heard'))
        rows += [(t0 + t, 3, 'loud sound, %.0f dB: cause in the picture?' % db) for t, db in loud]
    else:
        print('viewing 3 left out: the film has no sound')
    # the table
    name = a.out + '_REVIEW.md'
    old = open(name, encoding='utf8').read() if os.path.exists(name) else ''
    n = old.count('## Round ') + 1
    with open(name, 'a', encoding='utf8', newline='\n') as o:
        if not old:
            o.write(
                '# Review of %s\n\nThree viewings a round. Only what a first-time viewer would notice. Stop when a round brings no new line, or after four.\n' % os.path.basename(
                    a.film))
        o.write(
            '\n## Round %d\n\n| time | viewing | measured | what I saw | cause in the scene | corrected in |\n|---|---|---|---|---|---|\n' % n)
        for t, w, x in sorted(rows):
            o.write('| %s | %d | %s | | | |\n' % (clock(t), w, x))
    for t, w, x in sorted(rows):
        # p1 = the first picture, as in all other tools
        print('VIEW %d  %s  p%d  %s' % (w, clock(t), round(t * F.fps) + 1, x))
    print('round %d of at most 4: write what you saw into %s' % (n,
            os.path.abspath(name).replace('\\', '/'))
        + ('. This is the last round: hand over the strongest version and say what is still weak' if n >= 4 else ''))
    json.dump([dict(time=t, viewing=w, text=x) for t, w, x in sorted(rows)],
        open(a.out + '_viewings.json', 'w', encoding='utf8'), indent=1)


if __name__ == '__main__':
    main()
