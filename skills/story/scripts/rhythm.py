"""Shows what the first seconds of a film say without sound, where it stands still, and where viewers leave.

Run it on the preview, before the long render.

    python kit.py run rhythm FILM.mp4 OUT [--calm 8] [--audience audience.csv] [--cuts cuts.json] [--fast]

    OUT_opening.jpg    the first six seconds as a silent viewer sees them, and as small as in a list of suggestions on
                       a phone
    OUT_curve.png      how much the picture changes, how loud it is, the cuts, stretches in which nothing new happens,
                       and the audience

    --calm 8           seconds without a cut, with little movement and level sound that count as standing still (8 for
                       quick films, 14 for calm explaining ones)
    --audience FILE    two columns as YouTube Studio shows them: second (or mm:ss), share of viewers still there (0..1
                       or 0..100). Then it names the moments in which more people leave than usual
    --cuts FILE        picture numbers of the cuts as a JSON list; otherwise they are found in the picture
    --fast             leaves out pictures that no other picture is built on: nearly the same numbers in half the
                       time, for long 4K films

Processor only. A 4K film of three minutes takes about a minute, a small preview some seconds. The limits for "nothing
new" are our choice, not a law.
"""

# kit: runs=python card=no test=test_rhythm from=guwen-cinema-studio,ai-video-prompting

import sys, os, re, json, argparse, subprocess, csv
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")
W, H, RATE = 96, 54, 6
ap = argparse.ArgumentParser()
A = ap.add_argument
A('film')
A('out')
A('--calm', type=float, default=8)
A('--cuts', default='')
A('--audience', default='')
A('--fast', action='store_true')
A('--threads', type=int, default=2)
a = ap.parse_args()
info = subprocess.run([FF, '-hide_banner', '-i', a.film], capture_output=True, text=True, encoding='utf-8',
    errors='replace').stderr
h, m, s = re.search(r'Duration: (\d+):(\d+):([\d.]+)', info).groups()
T = int(h) * 3600 + int(m) * 60 + float(s)
FPS = float(re.search(r'([\d.]+) fps', info)[1])
font = lambda k: ImageFont.truetype(moviekit.font(), k)
clock = lambda t: '%d:%04.1f' % (t // 60, t % 60)


def pictures(t0, t1, w, h, pix, rate, extra=()):
    r = subprocess.run([FF, '-v', 'error', '-threads', str(a.threads), *extra, '-ss', '%.3f' % t0, '-t',
            '%.3f' % (t1 - t0), '-i', a.film, '-an', '-vf', 'fps=%g,scale=%d:%d:flags=area' % (rate, w, h), '-f',
            'rawvideo', '-pix_fmt', pix, '-'], capture_output=True).stdout
    c = 3 if pix == 'rgb24' else 1
    return np.frombuffer(r, np.uint8).reshape(-1, h, w, c)


# four stretches at the same time
rate = RATE
n = 4
edge = [round(T * i / n * rate) / rate for i in range(n)] + [T]
with ThreadPoolExecutor(n + 1) as ex:
    snd = ex.submit(
        lambda: np.frombuffer(subprocess.run([FF, '-v', 'error', '-i', a.film, '-vn', '-ac', '1', '-ar', '8000', '-f',
                    's16le', '-'], capture_output=True).stdout, np.int16).astype(np.float32) / 32768)
    V = np.concatenate(
        list(ex.map(lambda k: pictures(edge[k], edge[k + 1], W, H, 'gray', rate,
                    ('-skip_frame', 'noref') if a.fast else ()), range(n)))).astype(np.float32)[..., 0] / 255
    y = snd.result()
t = np.arange(len(V)) / rate
D = np.r_[0,
    np.abs((V[1:] - V[1:].mean((1, 2), keepdims=True)) - (V[:-1] - V[:-1].mean((1, 2), keepdims=True))).mean((1, 2))]
k = int(0.25 * 8000)
L = 20 * np.log10(np.sqrt((y[:len(y) // k * k].reshape(-1, k) ** 2).mean(1))
    + 1e-4) if len(y) else np.full(int(T * 4), -80.0)
tl = np.arange(len(L)) * 0.25
if a.cuts:
    C = [f / FPS for f in json.load(open(a.cuts))]
else:
    # also cuts between pictures that look alike
    near = np.array([np.median(D[max(0, i - 4):i + 5]) for i in range(len(D))])
    C = [float(t[i]) for i in range(1, len(D)) if D[i] > max(0.045,
            3.5 * near[i]) and D[i] == D[max(0, i - 2):i + 3].max()]
    import like_this
    C = sorted(C
        + [float(t[i]) for i, c in like_this.one_step(V * 255) if c >= .08 and all(abs(t[i] - q) > .45 for q in C)])
# 1 = as much movement as usual in this film
move = np.where(np.min(np.abs(t[:, None] - np.array(C or [-9])[None]), 1) < 0.6 / rate, np.nan, D)
usual = np.nanmedian(move[1:])
flow = np.array([np.nanmean(q) if np.isfinite(q := move[max(0, int(i - rate)):int(i + rate) + 1]).any() else usual
        for i in range(len(move))]) / usual
still, i = [], 0
while i < len(t):  # stretches without a cut in which picture and sound stay as they are
    j = i
    while j < len(t) and flow[j] < 0.55 and not any(t[i] < c <= t[j] for c in C):
        j += 1
    q = L[(tl >= t[i]) & (tl < t[min(j, len(t) - 1)])]
    if t[min(j, len(t) - 1)] - t[i] >= a.calm and (not len(q) or np.percentile(q, 90) - np.percentile(q, 10) < 12):
        still.append((float(t[i]), float(t[min(j, len(t) - 1)])))
    i = max(j, i + 1)
P = [0.0, *C, T]
long = sorted(((b - x, x) for x, b in zip(P, P[1:])), reverse=True)[:3]
voice = next((float(x) for x, l in zip(tl, L) if l > -38), None)
e = float(np.nanmean(flow[(t >= 0.2) & (t < 3)])) if (t < 3).any() else 0
print('%s: %s, %d cuts, a shot lasts %.1f s (middle), longest: %s' % (os.path.basename(a.film), clock(T), len(C),
        np.median(np.diff(P)), ', '.join('%.1f s from %s' % (d, clock(x)) for d, x in long)))
print(
    'opening: first cut at %s, first sound at %s, %.1f times as much movement in the first three seconds as usual' % (
        clock(C[0]) if C else 'none', clock(voice) if voice is not None else 'none', e))
print('nothing new for %g s or more: %s' % (a.calm,
        ', '.join('%s to %s' % (clock(x), clock(b)) for x, b in still) or 'nowhere'))
leave = []
if a.audience:
    sec = lambda x: sum(float(v) * 60 ** i for i, v in enumerate(reversed(x.strip().split(':'))))
    R = [(sec(r[0]),
            float(r[1].strip().rstrip('%'))) for r in csv.reader(open(a.audience, encoding='utf-8-sig')) if len(r) > 1
        and re.match(r'^\s*\d', r[0])]
    R = np.array(R)
    R[:, 1] /= 100 if R[:, 1].max() > 2 else 1
    g = np.arange(0, T, 1.0)
    w = np.interp(g, R[:, 0], R[:, 1])
    loss = -(np.r_[w[3:], [w[-1]] * 3] - w) / 3
    base = np.median(loss[15:-10]) if len(g) > 40 else np.median(loss)
    spread = np.median(np.abs(loss[15:-10] - base)) + 1e-4 if len(g) > 40 else 1e-3
    for i in np.argsort(-loss):
        if g[i] > 12 and g[i] < T - 8 and loss[i] > base + 4 * spread and all(abs(g[i] - q) > 8
            for q, _ in leave) and len(leave) < 6:
            leave.append((float(g[i]), float(loss[i] * 3)))
    print(
        'after 30 s %.0f %% are still there, at the end %.0f %%; more leave than usual at: %s' % (100 * np.interp(30,
                g, w), 100 * w[-1],
            ', '.join(
                '%s (%.1f %% in three seconds; %.0f s after the last cut, %.1f of the usual movement)' % (clock(q),
                    100 * d, q - max([c for c in C if c <= q] or [0]),
                    np.interp(q, t, flow)) for q, d in sorted(leave)) or 'nowhere'))
# ---------------- the opening as a silent viewer sees it
X = pictures(0, 6.2, 400, 225, 'rgb24', 2)
S = Image.new('RGB', (4 * 408 + 8, 3 * 252 + 250), (24, 26, 30))
d = ImageDraw.Draw(S)
for i, im in enumerate(X[:12]):
    x0, y0 = 8 + i % 4 * 408, 8 + i // 4 * 252
    S.paste(Image.fromarray(im), (x0, y0))
    d.text((x0 + 4, y0 + 226), '%.1f s' % (i / 2), font=font(15), fill=(235, 235, 235))
d.text((8, 768), 'As small as in a list on a phone (first picture, after 1, 2, 3 seconds):', font=font(16),
    fill=(170, 175, 182))
for i, q in enumerate((0, 2, 4, 6)):
    if q < len(X):
        S.paste(Image.fromarray(X[q]).resize((168, 94), Image.LANCZOS), (8 + i * 180, 794))
for i, q in enumerate(('Without sound: who or what is it about?  What does one want to know or see next?',
        'What does one see first?  Is it the thing the film is about?',
        'Would a stranger (a tired parent, somebody without any biology) stay?')):
    d.text((8, 900 + i * 26), '%d.  %s' % (i + 1, q), font=font(18), fill=(255, 214, 120))
S.save(a.out + '_opening.jpg', quality=90)
# ---------------- the curve
w0, h0, pad = max(1500, int(T * 5)), 420, 60
I = Image.new('RGB', (w0 + 2 * pad, h0 + 110), (250, 250, 248))
d = ImageDraw.Draw(I)
X = lambda q: pad + q / T * w0
for x, b in still:
    d.rectangle((X(x), 40, X(b), 40 + h0), fill=(255, 225, 205))
for c in C:
    d.line((X(c), 40, X(c), 40 + h0), fill=(205, 208, 214))
top = 40 + h0 * 0.62
line = lambda xs, ys, col, k: d.line([(X(p), q) for p, q in zip(xs, ys)], fill=col, width=k)
line(t, top - np.clip(flow, 0, 3) / 3 * h0 * 0.58, (38, 98, 196), 3)
d.line((pad, top - h0 * 0.58 / 3, pad + w0, top - h0 * 0.58 / 3), fill=(150, 175, 215))
line(tl, 40 + h0 - 6 - np.clip((L + 60) / 60, 0, 1) * h0 * 0.34, (196, 120, 30), 2)
if a.audience:
    line(g, 40 + h0 - w / max(w.max(), 1) * h0, (20, 140, 80), 4)
    [d.ellipse((X(q) - 7, 40 + h0 - np.interp(q, g, w) / max(w.max(), 1) * h0 - 7, X(q) + 7,
                40 + h0 - np.interp(q, g, w) / max(w.max(), 1) * h0 + 7), outline=(200, 30, 30),
            width=4) for q, _ in leave]
for q in range(0, int(T) + 1, 10 if T < 300 else 30):
    d.line((X(q), 40 + h0, X(q), 48 + h0), fill=(90, 90, 90))
    d.text((X(q) - 14, 50 + h0), '%d:%02d' % (q // 60, q % 60), font=font(15), fill=(60, 60, 60))
d.text((pad, 8),
    'blue: movement in the picture (thin line = usual for this film)     orange: loudness     grey lines: cuts     '
    'shaded: nothing new for %g s' % a.calm
    + ('     green: viewers still there, red rings: more leave than usual' if a.audience else ''), font=font(17),
    fill=(40, 40, 40))
I.save(a.out + '_curve.png')
print('look at %s_opening.jpg and %s_curve.png' % (a.out, a.out))
