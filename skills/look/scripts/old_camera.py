"""Turns finished pictures or a clip into a passage "filmed by an old camera", a home video of the 1990s or a newsreel
of the 1920s.

For a memory, a flashback, "how it was done before": such a passage is soft ON PURPOSE, never a whole film. Show your
user a clip with and without it first. Real 4K with black at the sides; processor only, 1.2 to 1.6 s a picture in 4K.

    python kit.py run old_camera tape IN OUT [--stamp "OCT 12 1994"] [--clock "8:31 AM"]
            home video on tape. IN and OUT: a picture, a folder of numbered pictures, or a clip (its sound is not
            carried over)
    python kit.py run old_camera news IN OUT [--film pan|ortho] [--rate 18] [--ev 0]
            black-and-white newsreel
    python kit.py run old_camera sound tape|news IN.wav OUT.wav
            the sound that belongs to it: narrow, pressed, a little unsteady. Voices and steps, not music
    python kit.py run old_camera --test    15 s, ends with ALL RIGHT

    --rate 18                  pictures a second the old camera took; in between the last one is shown again, as in
                               every old film one sees today
    --film ortho               film before about 1926 hardly sees red: lips and bricks go black, blue sky white
    --ev -1                    newsreel a stop darker (rooms with lamps)
    --at .5 --zoom 1.0         which part of the wide picture becomes the 4:3 one: 0 left, 1 right
    --height 2160              1080 for a preview
    --strength 1.0 --seed 5    another seed for every shot, otherwise the same scratches come again

Give it pictures WITHOUT the camera look of `develop`: it brings its own corners and grain.

What makes it believable, in this order: 1. it is SOFT: real frames of 1924 and 1927 are as soft as a sharp 1080
picture blurred by 2 pixels, in 4K by 4 (measured); 2. few tones, shadows and lights run full; 3. it stands unsteadily
in its window and flickers; 4. scratches and dust, the least of all. A clean sharp picture with scratches on it is a
filter. On tape colour is four times coarser than light and lies a little to the right, edges carry a bright line,
black is grey.

How near may computed people come (judged by eye)? A whole figure half as high as the picture passes on both; a face
of 40 % of the height is still a doll on tape. Newsreel: dress them dark, light clothes and white hair melt into a
statue. A tape was held in a hand: `handheld` with strength 1.5 to 2 in the shot itself. Real tape has 60 half
pictures a second, so 30 is truer than 24 (general knowledge, not tried).
"""

# Numbers and order of the steps after lemo-opuscar by Lemomo (LemoLab), code MIT,
# https://github.com/lemomo-ai/lemo-opuscar: styles/backrooms/demo/vhs.js, styles/newsreel/demo,
# styles/silent-film/demo/engine/film.js. Own code. Own are also: the sensitivity of old film to colours, the softness
# after real frames, one exposure for the whole clip, the upright smear of a 1990s chip instead of the comet tail of
# older tubes, the straight picture edge, the sound.

# kit: runs=python card=no test=self:--test from=lemo-opuscar

import sys, os, re, math, argparse, subprocess, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, cv2
cv2.setNumThreads(4)
FF = moviekit.tool("ffmpeg")
Y = np.float32([.299, .587, .114])
IQ = np.float32([[.299, .596, .211], [.587, -.274, -.523], [.114, -.322, .312]])
RGB = np.float32([[1, 1, 1], [.956, -.272, -1.106], [.621, -.647, 1.703]])
# what the film sees of red, green, blue. Until about 1926 most film was blind to red: lips and bricks go black, blue
# sky goes white (general knowledge, not measured)
SENS = dict(ortho=(.03, .42, .55), pan=(.27, .40, .33))


def rnd(*k):
    return np.random.default_rng([int(q) & 0xffffffff for q in k])


def wave(x, seed):  # a slow random curve, -1 to 1
    i = np.floor(x).astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    v = np.random.default_rng(seed).uniform(-1, 1, 4096)
    return v[i % 4096] * (1 - f) + v[(i + 1) % 4096] * f


def across(a, s):
    return cv2.GaussianBlur(a, (0, 0), sigmaX=s, sigmaY=1e-6) if s > .1 else a


def window(im, at, zoom, w, h):  # the 4:3 piece of our wide picture
    H, W = im.shape[:2]
    ch = H / zoom
    cw = ch * w / h
    x = (W - cw) * at
    y = (H - ch) / 2
    return cv2.resize(im[int(round(y)):int(round(y + ch)), int(round(x)):int(round(x + cw))], (w, h),
        interpolation=cv2.INTER_AREA if cw > w else cv2.INTER_CUBIC)


FONT = dict(zip('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ:.- ',
        '3E5149453E 00427F4000 4261514946 2141454B31 1814127F10 2745454539 3C4A494930 0171090503 3649494936 '
        '064949291E 7E1111117E 7F49494936 3E41414122 7F4141221C 7F49494941 7F09090901 3E41495A 7F0808087F '
        '00417F4100 2040413F01 7F08142241 7F40404040 7F020C027F 7F0408107F 3E4141413E 7F09090906 3E4151215E '
        '7F09192946 4649494931 01017F0101 3F4040403F 1F2040201F 3F4038403F 6314081463 0708700807 6151494543 '
        '0036360000 0060600000 0808080808 0000000000'.split()))


def stamp(a, text, x, y, s=3):
    """the date a camcorder writes into the picture, before the tape: it bleeds like everything else"""
    for dx, dy, c in [(p, q, .02) for p in (-1, 0, 1) for q in (-1, 0, 1)] + [(0, 0, .96)]:
        for i, ch in enumerate(text.upper()):
            b = bytes.fromhex(FONT.get(ch, '0000000000').ljust(10, '0'))
            for q in range(5):
                for r in range(7):
                    if b[q] >> r & 1:
                        u, v = x + (i * 6 + q) * s + dx, y + r * s + dy
                        a[v:v + s, u:u + s] = c


class Tape:
    W, H = 720, 540
    def __init__(s, A):
        s.A = A
        s.gain = {}
        yy, xx = np.mgrid[0:s.H, 0:s.W].astype(np.float32)
        s.xx, s.yy = xx, yy
        p, q = (xx - 359.5) / 540, (yy - 269.5) / 540
        # a cheap zoom bends lines a little; the picture stays filled
        r = p * p + q * q
        k = .035
        z = (1 + k * r) / (1 + k * .69)
        s.lens = (p * z * 540 + 359.5, q * z * 540 + 269.5)
        s.corner = (1 - .16 * np.clip((np.sqrt(r) - .3) / .55, 0, 1) ** 2)[..., None]
    def meter(s, means, fps):  # the camera sets its own exposure, half a second late
        q = means[0]
        k = 1 - math.exp(-1 / (.45 * fps))
        for f, m in enumerate(means):
            q += (m - q) * k
            s.gain[f] = float(np.clip((.42 / max(q, .02)) ** .5, .85, 1.3))
    def __call__(s, im, f):
        A, W, H, n = s.A, s.W, s.H, s.A.strength
        g = rnd(A.seed, f, 1)
        a = window(im, A.at, A.zoom, W, H)
        a = cv2.remap(a, *s.lens, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) * 1.04 * s.gain.get(f, 1.0)
        # a light that is too bright leaves a pale upright stripe
        hot = np.clip(a @ Y - 1.0, 0, .3)
        a = np.clip(a, 0, 1) + (hot.mean(0)[None, :, None] * .9 * n)
        if A.stamp:
            stamp(a, A.stamp, W - 34 - 18 * len(A.stamp), H - 66)
        if A.clock:
            stamp(a, A.clock, W - 34 - 18 * len(A.clock), H - 96)
        q = a.astype(np.float32) @ IQ
        # every line sits a little elsewhere; the last seven are torn, where the heads change over
        line = np.arange(H)
        d = .3 * n * ((g.random(H) - .5) + .8 * wave(line * .012 + f * .7, 3) * .5)
        low = np.clip((line - 530) / 7, 0, 1)
        d = d + low * (8 + 18 * g.random(H))
        mx = (s.xx - d[:, None]).astype(np.float32)
        q = cv2.remap(q, mx, s.yy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        l = across(q[..., 0], 1.25)
        l = l + .75 * (l - across(q[..., 0], 3.46))
        l = l + .22 * (l - cv2.GaussianBlur(l, (0, 0), sigmaX=1e-6, sigmaY=1.3))
        c = cv2.GaussianBlur(q[..., 1:], (0, 0), sigmaX=4.9, sigmaY=.9)
        c = cv2.warpAffine(c, np.float32([[1, 0, 1.6], [0, 1, 1]]), (W, H), borderMode=cv2.BORDER_REPLICATE)
        z = lambda w, h=H, ch=1: cv2.resize(g.standard_normal((h, w) if ch == 1 else (h, w, ch)).astype(np.float32),
            (W, H), interpolation=cv2.INTER_LINEAR)
        l = l + .0105 * n * (z(480) + .6 * z(160)) * (1.45 - .9 * np.clip(l, 0, 1))
        c = c + .0075 * n * z(40, H // 2, 2)
        o = np.dstack([l, c * 1.06]).astype(np.float32) @ RGB
        o = o + (g.random((H, W, 1)).astype(np.float32) - o) * (.35 * low)[:, None, None]
        for k in range(3):  # places where the tape has lost its coat
            if g.random() < .5 * n:
                v, u, e = int(g.integers(H - 12)), int(g.integers(W)), int(W * g.uniform(.02, .12))
                t = np.arange(min(e, W - u)) / e
                o[v, u:u + len(t)] += (.92 - o[v, u:u + len(t)]) * (1 - t)[:, None]
        o = o * np.float32([1 + .012 * math.sin(f * .011), 1, .97 + .03 * math.sin(f * .0103 + 1)]) * s.corner
        o = o * (1 - .045) + .045
        o = np.where(o > .8, .8 + .17 * (1 - np.exp(-(o - .8) / .17)), o)
        return np.clip(o, 0, 1)


class News:
    W, H = 1440, 1080
    def __init__(s, A):
        s.A = A
        s.ev = None
        yy, xx = np.mgrid[0:s.H, 0:s.W].astype(np.float32)
        r = np.hypot(xx - 719.5, yy - 539.5) / 900
        s.r2 = r * r
        s.corner = 1 - .34 * np.clip((r - .35) / .65, 0, 1) ** 2
        m = np.zeros((s.H * 2, s.W * 2), np.uint8)
        cv2.rectangle(m, (52, 0), (s.W * 2 - 53, s.H * 2 - 1), 255, -1)
        cv2.rectangle(m, (0, 52), (s.W * 2 - 1, s.H * 2 - 53), 255, -1)
        [cv2.circle(m, (x, y), 52, 255, -1) for x in (52, s.W * 2 - 53) for y in (52, s.H * 2 - 53)]
        s.gate = cv2.GaussianBlur(cv2.resize(m, (s.W, s.H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255,
            (0, 0), 1.2)
    def grey(s, im):
        return window(im, s.A.at, s.A.zoom, s.W, s.H).clip(0, 1) ** 2.2 @ np.float32(SENS[s.A.film])
    def meter(s, means, fps):
        # one exposure for the whole clip: set anew for every picture it would pump
        s.ev = float(np.exp(np.mean(np.log(np.maximum(means, 1e-4)))))
    def __call__(s, im, f):
        A, n = s.A, s.A.strength
        g = rnd(A.seed, f, 2)
        a = s.grey(im)
        a = a * 2 ** A.ev / (s.ev or float(np.exp(np.log(np.maximum(a, 1e-4)).mean())))
        # old lens: soft, softer outside, a veil of stray light; bright places glow through the film
        c = cv2.GaussianBlur(a, (0, 0), 1.9)
        a = c + (cv2.GaussianBlur(a, (0, 0), 3.4) - c) * s.r2
        a = .94 * a + .06 * cv2.GaussianBlur(np.minimum(a, 12), (0, 0),
            70) + .10 * cv2.GaussianBlur(np.clip(a - 3, 0, 6), (0, 0), 11)
        dens = cv2.resize(rnd(A.seed, f // 5, 3).standard_normal((4, 5)).astype(np.float32), (s.W, s.H),
            interpolation=cv2.INTER_CUBIC) * .016
        flick = 1 + n * (.035 * g.uniform(-1, 1) + .022 * float(wave(np.array([f * .125]), 4)[0]))
        # few tones
        v = 1 / (1 + np.maximum(a * .62, 1e-4) ** -1.45)
        v = v * flick + dens * n
        wx, wy = 1.6 * n * float(wave(np.array([f * .21]), 5)[0]), 2.2 * n * float(wave(np.array([f * .17]),
                6)[0]) + (4 * n if rnd(A.seed, f // 2, 7).random() < .02 else 0)
        v = cv2.warpAffine(v, np.float32([[1, 0, wx], [0, 1, wy]]), (s.W, s.H), flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE) * s.corner
        for k in range(3):  # scratches: a few pictures long, broken, bright (layer scraped off) or dark (dirt)
            q = rnd(A.seed, (f + 5 * k) // 9, 11 + k)
            if q.random() < .5 * n:
                x = q.uniform(0, s.W) + (f % 9) * q.uniform(-3, 3)
                t = q.random() > .5
                y0, y1 = q.uniform(0, .4) * s.H, s.H * (1 - q.uniform(0, .3))
                wd = q.uniform(.7, 1.6)
                X = np.arange(max(int(x) - 3, 0), min(int(x) + 5, s.W))
                cov = np.clip(wd / 2 + .5 - np.abs(X - x), 0, 1)
                yy = np.arange(int(y0), int(y1))
                on = np.clip(wave(yy * .012, int(q.integers(1e6))) * 2 + 1.1, 0, 1)
                v[int(y0):int(y1),
                    X] += ((.9 if t else .06) - v[int(y0):int(y1), X]) * (cov[None] * on[:,
                        None] * (.34 if t else .42))
        for k in range(int(g.integers(0, 5) * n)):  # dust: one picture long
            x, y, r = g.uniform(0, s.W), g.uniform(0, s.H), 1 + 3.5 * g.random() ** 2
            m = np.zeros((40, 40), np.float32)
            cv2.fillPoly(m,
                [
                    np.int32([[(20 + r * g.uniform(.6, 1.3) * math.cos(t)) * 16,
                            (20 + r * g.uniform(.6, 1.3) * math.sin(t)) * 16] for t in np.linspace(0, 6.28,
                            9)[:-1]])], 1.0, cv2.LINE_8, 4)
            m = cv2.GaussianBlur(m, (0, 0), .7)
            x0, y0 = int(x) - 20, int(y) - 20
            if 0 <= x0 < s.W - 40 and 0 <= y0 < s.H - 40:
                v[y0:y0 + 40,
                    x0:x0 + 40] += ((.05 if g.random() < .65 else .92) - v[y0:y0 + 40, x0:x0 + 40]) * m * .75
        gr = cv2.GaussianBlur(g.standard_normal((s.H, s.W)).astype(np.float32), (0, 0),
            .75) * 2.6 * .024 + cv2.resize(g.standard_normal((s.H // 3, s.W // 3)).astype(np.float32), (s.W, s.H),
            interpolation=cv2.INTER_CUBIC) * .016
        v = v + gr * n * (1.25 - 1.5 * np.abs(v - .45))
        v = .055 + .875 * np.clip(v, 0, 1)
        o = v[..., None] * np.float32([1.0, .982, .945])
        return np.clip(o * s.gate[..., None], 0, 1)


def sound(x, sr, kind, seed=5, strength=1.0):
    """x: mono or stereo, -1 to 1; gives back mono"""
    from scipy import signal as S
    x = np.asarray(x, float)
    x = x.mean(1) if x.ndim > 1 else x
    lo, hi = (120, 7500) if kind == 'tape' else (260, 3700)
    x = S.sosfilt(S.butter(2, lo, 'hp', fs=sr, output='sos'), x)
    x = S.sosfilt(S.butter(3, min(hi, .45 * sr), 'lp', fs=sr, output='sos'), x)
    # horn loudspeaker, amplifier at its limit
    if kind == 'news':
        x = x + .55 * S.sosfilt(S.butter(2, (1500, 2300), 'bp', fs=sr, output='sos'), x)
        x = x / (np.abs(x).max() + 1e-9)
        x = np.tanh(2 * x) / np.tanh(2)
    # the camera turns quiet things up by itself: between words the room comes up
    e = np.sqrt(S.sosfiltfilt(S.butter(1, 4 if kind == 'tape' else 9, 'lp', fs=sr, output='sos'), x * x).clip(1e-9))
    top = np.percentile(e, 95) + 1e-9
    g = (np.maximum(e / top, .02 if kind == 'tape' else .06)) ** (-.45 if kind == 'tape' else -.55)
    x = x * g
    # tape and film do not run evenly
    k = np.arange(len(x))
    slow, fast = ((.0008, .8), (.0005, 7.)) if kind == 'tape' else ((.0022, .55), (.0007, 6.3))
    d = np.cumsum(slow[0] * np.sin(2 * np.pi * slow[1] * k / sr)
        + fast[0] * np.sin(2 * np.pi * fast[1] * k / sr)) * strength
    x = np.interp(k + d, k, x)
    n = np.random.default_rng(seed).standard_normal(len(x))
    n = S.sosfilt(S.butter(1, (400, hi), 'bp', fs=sr, output='sos'), n)
    x = x / (np.abs(x).max() + 1e-9) * .8
    return x + n / n.std() * (.0022 if kind == 'tape' else .006) * strength


def deliver(o, H):  # onto a wide black picture
    h, w = o.shape[:2]
    W = H * 16 // 9
    q = cv2.resize(o.astype(np.float32), (round(H * 4 / 3), H), interpolation=cv2.INTER_CUBIC)
    c = np.zeros((H, W, 3), np.float32)
    x = (W - q.shape[1]) // 2
    c[:, x:x + q.shape[1]] = q
    return np.clip(c, 0, 1)


def pictures(p):
    if os.path.isdir(p):
        return [os.path.join(p, n) for n in sorted(os.listdir(p),
                key=lambda n: [int(q) if q.isdigit() else q for q in re.split(r'(\d+)', n)])
            if n.lower().endswith(('.png', '.jpg', '.jpeg', '.tif'))]
    return [p]


def read(p):
    a = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    assert a is not None, 'cannot read ' + p
    return a[..., 2::-1].astype(np.float32) / (65535 if a.dtype == np.uint16 else 255)


def source(p):
    """gives (number of pictures, function that yields them in order)"""
    if p.lower().endswith(('.mp4', '.mov', '.mkv', '.webm')):
        c = cv2.VideoCapture(p)
        n = int(c.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = c.get(cv2.CAP_PROP_FPS)
        c.release()
        def run():
            c = cv2.VideoCapture(p)
            while True:
                ok, a = c.read()
                if not ok:
                    return
                yield a[..., ::-1].astype(np.float32) / 255
        return n, fps, run
    L = pictures(p)
    return len(L), None, lambda: (read(q) for q in L)


def main():
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    P.add_argument('kind', nargs='?', choices=('tape', 'news'))
    P.add_argument('inp', nargs='?')
    P.add_argument('out', nargs='?')
    P.add_argument('--stamp', default='')
    P.add_argument('--clock', default='')
    P.add_argument('--film', choices=tuple(SENS), default='pan')
    P.add_argument('--test', action='store_true')
    for k, v in (('rate', 18.), ('at', .5), ('zoom', 1.), ('strength', 1.), ('height', 2160), ('seed', 5),
        ('fps', 0.), ('crf', 15), ('ev', 0.)):
        P.add_argument('--' + k, type=type(v), default=v)
    if sys.argv[1:2] == ['sound']:
        import soundfile as sf
        x, sr = sf.read(sys.argv[3])
        sf.write(sys.argv[4], sound(x, sr, sys.argv[2]), sr)
        print(sys.argv[4])
        return
    A = P.parse_args()
    if A.test:
        sys.exit(0 if test(A) else 1)
    K = (Tape if A.kind == 'tape' else News)(A)
    n, fps, run = source(A.inp)
    fps = A.fps or fps or 24.
    t0 = time.time()
    one = n == 1 and not os.path.isdir(A.inp)
    if not one or A.kind == 'news':
        means = [float(np.exp(np.log(np.maximum(K.grey(a), 1e-4)).mean())) if A.kind == 'news'
            else float((cv2.resize(a, (64, 36), interpolation=cv2.INTER_AREA) @ Y)[6:32, 14:50].mean())
            for i, a in enumerate(run()) if A.kind == 'tape' or i % 8 == 0]
        K.meter(means, fps)
    film = A.out.lower().endswith(('.mp4', '.mov'))
    W = A.height * 16 // 9
    pipe = subprocess.Popen([FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s',
            '%dx%d' % (W, A.height), '-r', '%g' % fps, '-i', '-', '-vf',
            'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p,'
            'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv',
            '-c:v', 'libx264', '-preset', 'medium', '-crf', str(A.crf), '-threads', '4', '-movflags', '+faststart',
            A.out], stdin=subprocess.PIPE) if film else None
    if not film and not one:
        os.makedirs(A.out, exist_ok=True)
    old, last = -1, None
    for f, a in enumerate(run()):
        if A.kind == 'news' and not one:
            # the old camera took fewer pictures: in between the last one is shown again, but it trembles and flickers
            # anew
            k = int(f / fps * A.rate + 1e-6)
            if k != old:
                old, last = k, a
            a = last
        o = deliver(K(a, f), A.height)
        o = (o * 255 + rnd(A.seed, f, 9).random(o.shape[:2])[..., None]).astype(np.uint8)[..., ::-1]
        if pipe:
            pipe.stdin.write(o.tobytes())
        else:
            cv2.imwrite(A.out if one else os.path.join(A.out, '%04d.png' % (f + 1)), o)
    if pipe:
        pipe.stdin.close()
        assert pipe.wait() == 0
    print('%s: %d pictures, %.2f s each' % (A.out, n, (time.time() - t0) / max(n, 1)))


def test(A):
    bad = []
    say = lambda ok, t: (print('  ok   ' if ok else '  WRONG', t), ok or bad.append(t))
    g = np.random.default_rng(2)
    A.strength, A.stamp, A.clock = 1., '', ''
    im = np.full((1080, 1920, 3), .45, np.float32)
    im[:, 1000:1040] = (.75, .30, .30)
    im[300:340] += .25
    im[700:860, 400:560] = (.8, .15, .1)
    im[700:860, 1200:1360] = (.1, .3, .85)
    T, N = Tape(A), News(A)
    a, b, c = T(im, 3), T(im, 3), T(im, 4)
    say(np.array_equal(a, b) and not np.array_equal(a, c),
        'tape: the same picture number gives the same picture, the next one another')
    q = np.mean([T(im, f) for f in range(40, 80)], 0) @ IQ
    row = q[60:130].mean(0)
    mid = (1020 - 240) / 1440 * 720
    m = lambda v: (np.abs(v - np.median(v)) * np.arange(720))[mid_ - 45:mid_
        + 45].sum() / np.abs(v - np.median(v))[mid_ - 45:mid_ + 45].sum()
    mid_ = int(mid)
    wid = lambda v: (np.abs(v - np.median(v))[mid_ - 45:mid_ + 45] > .5 * np.abs(v - np.median(v))[mid_ - 45:mid_
            + 45].max()).sum()
    say(1.0 < m(row[:, 1]) - mid < 3.0, 'tape: colour lies %.1f of 720 pixels to the right' % (m(row[:, 1]) - mid))
    s = np.zeros((540, 720), np.float32)
    s[:, 360] = 1
    say(across(s, 4.9)[9].max() < .3 * across(s, 1.25)[9].max(), 'tape: colour much coarser than light')
    v = np.array([T(im, f)[100:120, 60:120].mean() for f in range(60)])
    say(v.std() < .004, 'tape: no flicker (%.4f)' % v.std())
    say(.03 < T(np.zeros_like(im), 1)[100:400, 100:600].mean() < .07, 'tape: black is grey')
    N.meter([float(np.exp(np.log(np.maximum(N.grey(im), 1e-4)).mean()))], 24)
    v = np.array([N(im, f)[500:560, 300:380].mean() for f in range(96)])
    say(.012 < v.std() / v.mean() < .06 and abs(v[:48].mean() / v[48:].mean() - 1) < .03,
        'news: flickers by %.1f %%, but does not drift' % (100 * v.std() / v.mean()))
    d = np.array([N(im, f)[..., 1] for f in range(0, 60, 2)])
    top = [np.argmax(np.abs(np.diff(cv2.GaussianBlur(q[268:326, 700:900].mean(1)[:, None], (0, 0), 1.5).ravel())))
        for q in d]
    say(1 <= np.ptp(top) <= 12, 'news: the picture wanders %d pixels up and down' % np.ptp(top))
    p = News(argparse.Namespace(**dict(vars(A), film='ortho')))
    red, blue = (.8, .15, .1), (.1, .3, .85)
    f = lambda K, c: float((np.float32(c) ** 2.2) @ np.float32(SENS[K.A.film]))
    say(f(p, red) < .2 * f(p, blue),
        'news: to old film red is dark (%.3f) and blue is bright (%.3f)' % (f(p, red), f(p, blue)))
    x = cv2.resize(g.random((1080 // 2, 1920 // 2, 3)).astype(np.float32), (1920, 1080),
        interpolation=cv2.INTER_NEAREST) * .5 + .2
    N2 = News(argparse.Namespace(**dict(vars(A), strength=0.)))
    o = N2(x, 1)[200:880, 300:1140, 1]
    r = window(x, .5, 1, 1440, 1080)[200:880, 300:1140] @ Y
    e = lambda a: np.std(np.diff(a, axis=1)) / a.std()
    say(e(o) < .45 * e(r), 'news: soft (finest detail %.2f of what it was)' % (e(o) / e(r)))
    o = deliver(N(im, 1), 2160)
    say(o.shape == (2160, 3840, 3) and o[:, :470].max() == 0 and o[1080, 700].max() > .1 and o[3, 484].max() < .06,
        'real 4K, black at the sides, round corners')
    a = np.full((60, 200, 3), .5, np.float32)
    stamp(a, 'OCT 12', 10, 10)
    say(a.max() > .9 and a.min() < .05, 'date can be read')
    x = g.standard_normal(48000 * 2) * .1
    q = [np.abs(np.fft.rfft(sound(x, 48000, k, strength=0.))) for k in ('tape', 'news')]
    fr = np.fft.rfftfreq(96000, 1 / 48000)
    b = lambda a, lo, hi: 20 * np.log10(a[(fr > lo) & (fr < hi)].mean())
    say(b(q[0], 1000, 3000) - b(q[0], 11000, 16000) > 9 and b(q[1], 1000, 3000) - b(q[1], 6000, 9000) > 12 and b(q[1],
            1000, 3000) - b(q[1], 40, 120) > 12, 'sound: nothing high on tape, nothing high or low in the newsreel')
    t = np.arange(48000 * 4) / 48000
    w = sound(np.sin(2 * np.pi * 1000 * t), 48000, 'news')
    z = np.flatnonzero((w[:-1] < 0) & (w[1:] >= 0))
    f_ = 48000 / np.diff(z)
    f_ = np.convolve(f_, np.ones(50) / 50, 'valid')
    say(3 < np.ptp(f_) < 9, 'sound: a tone of 1000 Hz wanders by %.1f Hz' % np.ptp(f_))
    print('ALL RIGHT' if not bad else 'WRONG: %s' % bad)
    return not bad


if __name__ == '__main__':
    main()
