"""Makes a recap and a card with the key points for the end of a film out of pictures that already exist, without
rendering anything.

It takes stretches out of the finished film, joins them with dissolves, writes one line under each and adds the card.

    python kit.py run recap PLAN.json OUT.mp4 [--h 2160] [--fps 60] [--crf 14] [--threads 6]

PLAN.json:

    {"film": "FILM.mp4", "rate": 60,
     "shots": [{"from": 92.0, "to": 97.5, "text": "One line of the story."}, ...],
     "card": {"behind": 371.0, "seconds": 18, "title": "Remember", "points": [{"at": 1.5, "text": "..."}, ...]},
     "dissolve": 0.45, "font": "FONT.ttf", "opacity": 0.62}

    film     the finished film, or better the folder with its clean pieces, named by their first picture (00240.mkv)
    shots    5 to 7 shots of 4 to 7 seconds; seconds of the film
    card     optional. behind = the moment of the film that stands dark behind it; at = the second of the card in
             which the voice says the point; "blur": true makes the background soft
    rate     pictures a second of the pieces; only needed for a folder

The film comes out silent and as long as printed: record the sentences first, set from, to and at by the voice, mix
afterwards. Take pictures without captions, otherwise two lines of text lie over each other. Try with --h 540 first
(28 s of film in 13 s).

A trap it avoids: ffmpeg's -ss on a list of pieces delivers pictures from the wrong piece without a warning; it reads
the pieces from their beginning and cuts with a filter.
"""

# The recap of five to seven sentences and the three points at the end: method of guwen-cinema-studio by DDJCXX (MIT).
# Own code.

# kit: runs=python card=no test=test_recap from=guwen-cinema-studio

import sys, json, subprocess, argparse, tempfile, os, glob
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

ap = argparse.ArgumentParser()
A = ap.add_argument
A('plan')
A('out')
A('--h', type=int, default=2160)
A('--fps', type=int, default=60)
A('--crf', type=int, default=14)
A('--threads', type=int, default=6)
a = ap.parse_args()
P = json.load(open(a.plan, encoding='utf-8'))
H = a.h
W = H * 16 // 9
S = P['shots']
X = P.get('dissolve', .45)
C = P.get('card')
FF = moviekit.tool("ffmpeg")
FONT = lambda k: ImageFont.truetype(P.get('font', moviekit.font(bold=True)), round(H * k))
T = tempfile.TemporaryDirectory()
n_ = [0]


def stretch(t0, t1):
    """ffmpeg input and first filter for t0..t1. From a folder only the pieces it needs are read, from their beginning,
    and cut by the filter: -ss on a list of pieces lands in the wrong piece without a warning."""
    if not os.path.isdir(P['film']):
        return ['-ss', f'{t0:.4f}', '-t', f'{t1 - t0:.4f}', '-i', P['film']], ''
    f = sorted(x for x in os.listdir(P['film']) if x[0].isdigit() and x.endswith(('.mkv', '.mp4')))
    b = [int(x.split('.')[0]) / P['rate'] for x in f] + [1e9]
    k = [i for i in range(len(f)) if b[i] < t1 - 1e-6 and b[i + 1] > t0 + 1e-6]
    n_[0] += 1
    q = os.path.join(T.name, f'{n_[0]}.ffconcat')
    open(q, 'w',
        encoding='utf-8').write('ffconcat version 1.0\n'
        + ''.join("file '%s'\n" % os.path.abspath(os.path.join(P['film'], f[i])).replace(os.sep, '/') for i in k))
    return ['-safe', '0', '-i', q], f'trim=start={t0 - b[k[0]]:.4f}:end={t1 - b[k[0]]:.4f},setpts=PTS-STARTPTS,'


def text(lines, alpha):
    """lines: (text, size as a share of the height, x, y, anchor). Letters with a soft shadow, cut out to their real
    size; returns file, x, y."""
    im = Image.new('RGBA', (W, H))
    sh = Image.new('L', (W, H))
    d, e = ImageDraw.Draw(im), ImageDraw.Draw(sh)
    for t, k, x, y, an in lines:
        f = FONT(k)
        b = d.textbbox((x * W, y * H), t, font=f, anchor=an)
        if b[0] < .04 * W or b[2] > .96 * W:
            raise SystemExit('too long for one line, please shorten: ' + t)
        e.text((x * W, y * H + H * .002), t, font=f, anchor=an, fill=round(230 * alpha))
        d.text((x * W, y * H), t, font=f, anchor=an, fill=(255, 255, 255, round(255 * alpha)))
    out = Image.new('RGBA', (W, H))
    out.putalpha(sh.filter(ImageFilter.GaussianBlur(H * .004)))
    out.alpha_composite(im)
    x0, y0, x1, y1 = out.getbbox()
    x0 -= x0 % 2
    y0 -= y0 % 2
    x1 += x1 % 2
    y1 += y1 % 2
    n_[0] += 1
    p = os.path.join(T.name, f'{n_[0]}.png')
    out.crop((x0, y0, x1, y1)).save(p)
    return p, x0, y0


# one picture, read once, shown for sec seconds
STILL = lambda sec: f'loop=loop=-1:size=1:start=0,trim=end_frame={round(sec * a.fps)},setpts=N/({a.fps}*TB)'


ins, fl, t, spans = [], [], 0.0, []
for i, s in enumerate(S):
    L = s['to'] - s['from']
    assert L > 2 * X + .5, ('shot too short', s)
    src, cut = stretch(s['from'], s['to'])
    ins += src
    fl.append(
        f'[{i}:v]{cut}fps={a.fps},scale={W}:{H}:flags=lanczos,setsar=1,format=yuv420p,settb=AVTB,'
        f'setpts=PTS-STARTPTS[v{i}]')
    spans.append((t, t + L))
    t += L - X
N = len(S)
# the picture behind the card: one moment of the film, dark but sharp; "blur": true in the card makes it soft
if C:
    bg = os.path.join(T.name, 'bg.png')
    src, cut = stretch(C['behind'], C['behind'] + .5)
    subprocess.run([FF, '-y', '-v', 'error', *src, '-vf', f'{cut}scale={W}:{H}', '-frames:v', '1', bg], check=True)
    b = Image.open(bg).convert('RGB')
    soft = C.get('blur')
    b = b.filter(ImageFilter.GaussianBlur(H / 90)) if soft else b
    Image.blend(b, Image.new('RGB', b.size, (8, 14, 26)), .66 if soft else .76).save(bg)
    ins += ['-framerate', str(a.fps), '-i', bg]
    fl.append(f"[{N}:v]format=yuv420p,{STILL(C['seconds'])},fps={a.fps},setsar=1,settb=AVTB[v{N}]")
    spans.append((t, t + C['seconds']))
    t += C['seconds'] - X
    N += 1
total = t + X
cur = 'v0'
for i in range(1, N):
    fl.append(f'[{cur}][v{i}]xfade=transition=fade:duration={X}:offset={spans[i][0]:.4f}[x{i}]')
    cur = f'x{i}'
over = [(text([(s['text'], .036, .5, .915, 'mm')], P.get('opacity', .62)), a_ + X, b_ - X) for s, (a_, b_) in zip(S,
        spans) if s.get('text')]
if C:
    t0, t1 = spans[-1]
    m = len(C['points'])
    over.append((text([(C['title'], .058, .5, .20, 'mm')], .95), t0 + X, t1))
    over += [(text([(p['text'], .042, .16, .37 + .40 * k / max(m - 1, 1), 'lm')], .92), t0 + p['at'],
            t1) for k, p in enumerate(C['points'])]
for k, ((p, x, y), a_, b_) in enumerate(over):
    j = N + k
    L = b_ - a_
    ins += ['-framerate', str(a.fps), '-i', p]
    end = '' if b_ >= total - 1e-6 else f',fade=t=out:st={L - .35:.3f}:d=0.35:alpha=1'
    fl.append(f'[{j}:v]format=yuva420p,{STILL(L)},fade=t=in:st=0:d=0.35:alpha=1{end},setpts=PTS+{a_:.4f}/TB[t{k}]')
    fl.append(f"[{cur}][t{k}]overlay={x}:{y}:eof_action=pass[o{k}]")
    cur = f'o{k}'
fl.append(f'[{cur}]fade=t=out:st={total - .8:.3f}:d=0.8,format=yuv420p[end]')
subprocess.run([FF, '-y', '-v', 'error', '-filter_complex_threads', str(a.threads), *ins, '-filter_complex',
        ';'.join(fl), '-map', '[end]', '-an', '-t', f'{total:.4f}', '-c:v', 'libx264', '-preset', 'medium', '-crf',
        str(a.crf), '-threads', str(a.threads), '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace',
        'bt709', '-movflags', '+faststart', a.out], check=True)
print(f'{a.out}: {total:.2f} s, {W} x {H}, {a.fps} pictures a second')
for s, (a_, b_) in zip(S + ([dict(text='card: ' + C['title'])] if C else []), spans):
    print(f'  {a_:6.2f} - {b_:6.2f} s  {s.get("text", "")}')
if C:
    print('  points appear at', ', '.join(f"{spans[-1][0] + p['at']:.2f} s" for p in C['points']))
