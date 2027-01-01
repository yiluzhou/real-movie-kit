"""Lists every difference between two versions of the same film of equal length, in the picture and in the sound.

The approved small version beside the finished 4K film; the film before and after a correction. It prints every
stretch that is not the same, with second, place in the picture and kind; everything it does not name is the same.

    python kit.py run two_versions OLD.mp4 NEW.mp4 OUT [--from 0 --to 60]
            OUT_1.jpg ... show old and new side by side, a frame round the spot
    python kit.py run two_versions --test    40 s, ends with ALL RIGHT

    other picture    more than a third of the picture is something else (another shot, another camera)
    spot             something is there, gone or somewhere else, only here
    light            the same picture, darker, brighter or in another tone
    late, early      the same pictures, some pictures too late or too early
    sound            louder, quieter, later, or another sound

After a correction only the places that were ordered may stand in the list. Before a film goes out: nothing that was
not asked for since the version that was approved. After a new sound or new captions the pictures must be the same
everywhere. Both films must begin at the same moment; size, compression, noise and pictures a second may differ.

Processor only, about as long as it takes to read the larger film (40 s of 4K in 29 s). Seconds put in or taken out:
first `same_film`, which reads 4 pictures a second and is 3 times faster.

Limits: smaller than about .1 % of the picture (4K: 90 x 90 pixels, a small word) is not seen, nor what lasts one
picture only when one version has fewer pictures a second. A film that was drawn anew in other quality (rough preview
against final) differs everywhere: the tool says so, and then only the pages help.
"""

# Why fields and not one number for the picture: a wrong box over an eighth of the picture still gives .94 of 1 in the
# usual measure (SSIM), found by HyperFrames (HeyGen, Apache 2.0, https://github.com/heygen-com/hyperframes,
# packages/cli/src/measure/diff.ts). The idea is from there, measuring and code are own.

# kit: runs=python card=no test=self:--test from=hyperframes

import math, os, re, subprocess, sys
import numpy as np, cv2
from scipy import ndimage as nd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")
W, H, GW, GH = 256, 144, 64, 36
cv2.setNumThreads(2)


def facts(p):
    e = subprocess.run([FF, '-hide_banner', '-i', p], capture_output=True).stderr.decode('utf8', 'replace')
    d = re.search(r'Duration: (\d+):(\d+):([\d.]+)', e)
    if not d:
        sys.exit('cannot read ' + p)
    f = re.search(r'([\d.]+) fps', e)
    return int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]), float(f[1]) if f else 24.0, 'Audio:' in e


def pictures(p, fps, a, b, w=W, h=H, at=None):
    """fps None: every picture as it stands in the file, whatever its time says (pieces joined from .mkv drift by .7 ms
    each)"""
    v = ('fps=%g:round=near,' % fps if fps else '') + 'scale=%d:%d:flags=area' % (w, h)
    q = subprocess.Popen([FF, '-v', 'fatal', '-nostdin', '-threads', '2', *(['-ss', str(a)] if a else []), '-i', p,
            *(['-t', str(b - a)] if b else []), *(['-frames:v', str(at)] if at else []), '-an', '-vf', v,
            *([] if fps else ['-fps_mode', 'passthrough']), '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'],
        stdout=subprocess.PIPE, bufsize=w * h * 12)
    while True:
        d = q.stdout.read(w * h * 3)
        if len(d) < w * h * 3:
            break
        yield np.frombuffer(d, np.uint8).reshape(h, w, 3)
    q.stdout.close()
    q.wait()


K = np.ones((3, 3), np.uint8)


def lab(im):
    return cv2.GaussianBlur(cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2Lab), (0, 0), 1.0)


def tone(A, B):
    """B with the brightness and tone of A (gain and shift of L, shift of a, b), and what was needed"""
    m, s = A.reshape(-1, 3).mean(0), A[..., 0].std() + 2
    n, t = B.reshape(-1, 3).mean(0), B[..., 0].std() + 2
    g = float(np.clip(s / t, .6, 1.6))
    C = B - n + m
    C[..., 0] = (B[..., 0] - n[0]) * g + m[0]
    return C, n - m


def apart(A, B):
    """how far B lies outside of what stands within one pixel round the same place in A, and the other way round: edges
    a little softer or a pixel aside do not count"""
    def one(P, Q):
        return np.maximum(0, np.maximum(Q - cv2.dilate(P, K), cv2.erode(P, K) - Q))
    d = np.maximum(one(A, B), one(B, A))
    return d[..., 0] + .6 * (d[..., 1] + d[..., 2])


def clock(t):
    return '%d:%05.2f' % (t // 60, t % 60)


def place(x0, y0, x1, y1):
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    return '%s%s, %d x %d %% of the picture' % ('top ' if y < 1 / 3 else 'bottom ' if y > 2 / 3 else '',
        'left' if x < 1 / 3 else 'right' if x > 2 / 3 else 'middle', round(100 * (x1 - x0)), round(100 * (y1 - y0)))


def runs(on, gap):
    i = np.where(on)[0]
    if not len(i):
        return []
    c = np.where(np.diff(i) > gap)[0]
    return list(zip(i[np.r_[0, c + 1]], i[np.r_[c, len(i) - 1]]))


def sound(p, a, b):
    r = subprocess.run([FF, '-v', 'error', '-nostdin', *(['-ss', str(a)] if a else []), '-i', p,
            *(['-t', str(b - a)] if b else []), '-vn', '-ac', '1', '-ar', '8000', '-f', 'f32le', '-'],
        capture_output=True).stdout
    return np.frombuffer(r, np.float32).astype(float)


def compare_sound(p, q, a, b, win=6.0):
    x, y = sound(p, a, b), sound(q, a, b)
    n = min(len(x), len(y))
    R = 8000
    w = int(win * R)
    out = []
    for s in range(0, max(1, n - w // 2), w):
        u, v = x[s:s + w], y[s:s + w]
        m = min(len(u), len(v))
        u, v = u[:m], v[:m]
        lu, lv = (10 * math.log10((z ** 2).mean() + 1e-9) for z in (u, v))
        if max(lu, lv) < -55:
            continue
        if min(lu, lv) < -60:
            out.append((s / R, (s + m) / R, 'one of the two is silent', 0))
            continue
        N = 1 << (2 * m - 1).bit_length()
        c = np.fft.irfft(np.conj(np.fft.rfft(u, N)) * np.fft.rfft(v, N), N)
        lim = R // 2
        c = np.r_[c[-lim:], c[:lim + 1]] / math.sqrt((u @ u) * (v @ v))
        k = int(np.abs(c).argmax())
        late = 1000 * (k - lim) / R
        kind = 'another sound or another mix' if abs(c[k]) < .6 else ('%+.0f ms %s' % (late,
                'late' if late > 0 else 'early') if abs(late) > 12 else '') + (', ' if abs(late) > 12
            and abs(lv - lu) > 1.2 else '') + ('%+.1f dB' % (lv - lu) if abs(lv - lu) > 1.2 else '')
        if kind:
            out.append((s / R, (s + m) / R, kind, 0))
    J = []
    for r in out:
        word = re.sub(r'[-+\d.]+', '', r[2])
        if J and r[0] - J[-1][1] < .01 and re.sub(r'[-+\d.]+', '', J[-1][2]) == word:
            J[-1] = (J[-1][0], r[1], J[-1][2], 0)
        else:
            J.append(r)
    return J


def compare(p, q, out, a=0.0, b=None, say=True):
    (da, fa, sa), (db, fb, sb) = facts(p), facts(q)
    fps = min(fa, fb)
    by = None if abs(fa - fb) < .02 and not a else fps
    L = []
    D, T = [], []
    sm = [[], []]
    n = 0
    if say and abs(da - db) > 1.5 / fps and not b:
        print('LENGTH: old %s, new %s' % (clock(da), clock(db)))
    for A, B in zip(pictures(p, by, a, b), pictures(q, by, a, b)):
        la, lb = lab(A), lab(B)
        c, shift = tone(la, lb)
        d = apart(la, c)
        D.append(np.minimum(255, cv2.resize(d, (GW, GH), interpolation=cv2.INTER_AREA) * 6).astype(np.uint8))
        T.append(shift)
        n += 1
        for s, z in zip(sm, (la, lb)):
            s.append(cv2.resize(z[..., 0], (80, 45), interpolation=cv2.INTER_AREA).astype(np.float16))
    if not n:
        sys.exit('no pictures to compare')
    D = np.array(D)
    T = np.array(T)
    X, Y = (np.array(s) for s in sm)
    del sm
    some = slice(None, None, max(1, n // 400))
    shade = cv2.resize(np.median(Y[some].astype(np.float32) - X[some], 0), (5, 5), interpolation=cv2.INTER_AREA)
    lim = float(np.clip(.5 * np.percentile([np.percentile(z, 99) for z in D], 10), 4, 14))
    sec = lambda i: a + i / fps
    # ---- the same pictures at another moment: which shift of up to 6 pictures fits best, second by second, only
    # where something moves
    m = 6
    E = np.full((2 * m + 1, n), np.nan)
    level = lambda z: (lambda f: f - f.mean((1, 2), keepdims=True))(z.astype(np.float32))
    for s in range(0, n, 1000):  # in blocks: ten minutes at 60 pictures a second would fill 3 GB otherwise
        i = np.arange(s, min(n, s + 1000))
        x = level(X[i])
        w = np.abs(X[np.minimum(i + 1, n - 1)].astype(np.float32) - X[np.maximum(i - 1, 0)]) > 1.5
        ws = w.sum((1, 2))
        for k in range(-m, m + 1):
            ok = (i + k >= 0) & (i + k < n)
            E[k + m, i[ok]] = np.where(ws[ok] > 12,
                (w[ok] * np.abs(x[ok] - level(Y[i[ok] + k]))).sum((1, 2)) / np.maximum(ws[ok], 1), 0)
    r = max(3, round(.5 * fps))
    mean = lambda z: nd.uniform_filter1d(np.nan_to_num(z, nan=99.0), r, mode='nearest')
    M = np.array([mean(z) for z in E])
    best = M.argmin(0) - m
    moved = (best != 0) & (M.min(0) < .6 * M[m]) & (M[m] - M.min(0) > .5)
    late = np.zeros(n, bool)
    for i, j in runs(moved, round(.4 * fps)):
        if j - i < .3 * fps:
            continue
        k = int(np.median(best[i:j + 1][best[i:j + 1] != 0]))
        late[max(0, i - r):j + r + 1] = True
        L.append((sec(i), sec(j + 1),
                '%d picture%s %s' % (abs(k), '' if abs(k) == 1 else 's', 'late' if k > 0 else 'early'), None))
    # ---- light: gain and tone of the whole picture against the film's own usual difference
    usual = np.median(T, 0)
    t = T - usual
    dark = np.abs(t[:, 0]) > 2.0
    tint = np.hypot(t[:, 1], t[:, 2]) > 2.0
    hot = D > 6 * lim
    big = hot.mean((1, 2))
    other = big > .33
    for i, j in runs((dark | tint) & ~other, round(.3 * fps)):
        if j - i + 1 >= max(2, .15 * fps):
            v = t[i:j + 1].mean(0)
            L.append((sec(i), sec(j + 1),
                    'light: '
                    + ', '.join([w
                            for w in ('%s by %.1f of 100' % ('darker' if v[0] < 0 else 'brighter',
                            abs(v[0])) if abs(v[0]) > 1.5 else '',
                            'other tone (%+.1f green to red, %+.1f blue to yellow)' % (v[1], v[2]) if np.hypot(v[1],
                            v[2]) > 1.5 else '') if w] or ['changes']), None))
    # ---- something else in the picture
    for i, j in runs(other, 1):
        L.append((sec(i), sec(j + 1), 'other picture (%.0f %% of it)' % (100 * big[i:j + 1].max()), (0, 0, 1, 1)))
    # one lump in place and time = one finding
    lab3, k = nd.label(hot & ~other[:, None, None], structure=np.ones((3, 3, 3)))
    for q_, s in enumerate(nd.find_objects(lab3), 1):
        z = lab3[s] == q_
        most = z.sum((1, 2)).max()
        i, j = s[0].start, s[0].stop - 1
        hard = float(D[s][z].mean()) / 6
        # a few pictures, small and faint: compression
        if j - i + 1 < .2 * fps and most < 25 and hard < 2 * lim:
            continue
        if most < (2 if j - i + 1 >= .5 * fps and hard > 1.25 * lim
            else 4) or late[(i + j) // 2] and most < .2 * GW * GH or any(x[2].startswith('light')
            and abs(x[0] - sec(i)) < 4 / fps and abs(x[1] - sec(j + 1)) < 4 / fps for x in L):
            continue
        L.append((sec(i), sec(j + 1),
                'spot %s' % place(s[2].start / GW, s[1].start / GH, s[2].stop / GW, s[1].stop / GH),
                (s[2].start / GW, s[1].start / GH, s[2].stop / GW, s[1].stop / GH), hard))
    L = [x if len(x) == 5 else (*x, 99.0) for x in L]
    spots = sorted([x for x in L if x[2].startswith('spot')])
    J = []
    for x in spots:  # spots that follow each other at the same place belong together
        for y in J:
            if x[0] - y[1] < .6 and x[3][0] < y[3][2] + .03 and y[3][0] < x[3][2] + .03 and x[3][1] < y[3][
                3] + .03 and y[3][1] < x[3][3] + .03:
                bx = (min(x[3][0], y[3][0]), min(x[3][1], y[3][1]), max(x[3][2], y[3][2]), max(x[3][3], y[3][3]))
                y[1] = max(y[1], x[1])
                y[3] = bx
                y[2] = 'spot ' + place(*bx)
                y[4] = max(x[4], y[4])
                break
        else:
            J.append(list(x))
    L = sorted([tuple(x) for x in J] + [x for x in L if not x[2].startswith('spot')])
    snd = compare_sound(p, q, a, b) if sa and sb else []
    off = np.zeros(n, bool)
    for x in L:
        off[max(0, round((x[0] - a) * fps)):round((x[1] - a) * fps)] = True
    if say:
        same = (~off).mean()
        print('%s of %s are the same picture; %d differences; threshold %.1f of 100%s' % (clock((~off).sum() / fps),
                clock(n / fps), len(L), lim,
                ' (two clean films: 4; here other noise or detail everywhere, small spots stay hidden)' if lim > 8
                else ''))
        if same < .5:
            print(
                'MORE THAN HALF IS DIFFERENT: this was drawn anew, a list of differences says little. Look at the '
                'pages, or compare two versions of the same quality')
        if abs(usual[0]) > .8 or np.hypot(*usual[1:]) > .8:
            print('  ALL THE WAY  new is %s by %.1f of 100, tone %+.1f green to red, %+.1f blue to yellow' % ('darker'
                    if usual[0] < 0 else 'brighter', abs(usual[0]), usual[1], usual[2]))
        cor = shade[[0, 0, -1, -1], [0, -1, 0, -1]].mean() - shade[1:-1, 1:-1].mean()
        if abs(cor) > .8:
            print('  ALL THE WAY  corners %s by %.1f of 100 against the middle' % ('darker' if cor < 0
                    else 'brighter', abs(cor)))
        for x in L:
            print('  %s to %s  %s' % (clock(x[0]), clock(x[1]), x[2]))
        print('SOUND: ' + ('the same' if not snd else '') if sa and sb else 'SOUND: only in one of them' if sa != sb
            else 'no sound')
        for x in snd:
            print('  %s to %s  %s' % (clock(a + x[0]), clock(a + x[1]), x[2]))
    if out and L:
        _sheet(p, q, out, L, fps)
    return L, snd, lim


def _sheet(p, q, out, L, fps, w=640, h=360, most=40):
    R = []
    for x in L[:most]:
        t = (x[0] + x[1]) / 2 if x[1] - x[0] > 2 / fps else x[0]
        r = []
        for f in (p, q):
            im = next(pictures(f, fps, max(0, t), None, w, h, 1), np.zeros((h, w, 3), np.uint8)).copy()
            r.append(im)
            x[3] and x[3] != (0, 0, 1, 1) and cv2.rectangle(im, (int(x[3][0] * w) - 4, int(x[3][1] * h) - 4),
                (int(x[3][2] * w) + 4, int(x[3][3] * h) + 4), (0, 220, 255), 2)
        r = np.vstack([np.full((32, 2 * w, 3), 25, np.uint8), np.hstack(r)])
        cv2.putText(r, '%s  %s' % (clock(t), x[2]), (10, 23), 0, .6, (255, 255, 255), 1, cv2.LINE_AA)
        R.append(r)
    for k in range(0, len(R), 5):
        cv2.imwrite('%s_%d.jpg' % (out, k // 5 + 1), np.vstack(R[k:k + 5]), [1, 88])
    print('look at %s_1.jpg%s (left old, right new)' % (out,
            ' to _%d.jpg' % math.ceil(len(R) / 5) if len(R) > 5 else ''))


def test():
    """a made-up film (things that move over a detailed ground) and a second version in another size, other
    compression, other noise, with nine known changes"""
    import tempfile, shutil, soundfile as sf
    tmp = tempfile.mkdtemp(dir=moviekit.temp())
    g = np.random.default_rng(3)
    fps, n = 24, 24 * 48
    bad = []
    w, h = 960, 540
    G = sum(cv2.GaussianBlur(g.standard_normal((h + 200, w + 700, 3)).astype(np.float32), (0, 0),
            s) * s * k for s, k in ((2, .6), (9, 1), (40, 1.6)))
    G = np.uint8(np.clip(118 + 26 * G, 0, 255))
    def film(new):
        for i in range(n):
            t = i / fps
            # two pictures late
            if new and 26 <= t < 30:
                t -= 2 / fps
            # another picture
            if new and 40 <= t < 41.5:
                t += 9
            x = int(300 + 250 * math.sin(.23 * t))
            im = G[60:60 + h, x:x + w].copy()
            cx, cy = int(200 + 11 * t), int(270 + 90 * math.sin(1.1 * t))
            cv2.circle(im, (cx, cy), 42, (40, 60, 210), -1, cv2.LINE_AA)
            # a box is gone
            if not (new and 5 <= t < 7):
                cv2.rectangle(im, (700, 380), (748, 440), (30, 190, 220), -1)
            # something new, small
            if new and 11 <= t < 12:
                cv2.circle(im, (120, 90), 20, (240, 240, 240), -1, cv2.LINE_AA)
            # another colour
            if new and 16 <= t < 18:
                cv2.rectangle(im, (700, 380), (748, 440), (200, 60, 40), -1)
            # darker
            if new and 21 <= t < 23:
                im = np.uint8(im * .88)
            # one black picture
            if new and i == 24 * 34:
                im[:] = 0
            yield im
    def write(name, new, size, crf, noise, snd):
        c = [FF, '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '%dx%d' % (w, h), '-r', str(fps),
            '-i', '-', '-i', snd, '-vf', 'scale=%s' % size, '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '3',
            '-crf', str(crf), '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', name]
        q = subprocess.Popen(c, stdin=subprocess.PIPE)
        r = np.random.default_rng(new)
        N = [r.normal(0, noise, (h, w, 3)).astype(np.float32) for _ in range(5)]
        for i, im in enumerate(film(new)):
            q.stdin.write(np.uint8(np.clip(im + N[i % 5], 0, 255)).tobytes())
        q.stdin.close()
        assert q.wait() == 0
    R = 48000
    t = np.arange(48 * R) / R
    x = sum(np.sin(2 * np.pi * f * t + g.uniform(0, 6)) * np.clip(np.sin(2 * np.pi * r * t + g.uniform(0, 6)), 0,
            1) ** 4 for f, r in zip(g.uniform(150, 2500, 14), g.uniform(.3, 1.7, 14))) * .05
    y = x.copy()
    a = 36 * R
    k = int(.045 * R)
    y[a:] = np.r_[np.zeros(k), x[a:-k]]
    y[12 * R:18 * R] *= 10 ** (-4 / 20)
    sf.write(tmp + '/x.wav', x, R)
    sf.write(tmp + '/y.wav', y, R)
    try:
        write(tmp + '/old.mp4', 0, '960:540', 20, 3, tmp + '/x.wav')
        write(tmp + '/new.mp4', 1, '1920:1080', 24, 5, tmp + '/y.wav')
        L, S, lim = compare(tmp + '/old.mp4', tmp + '/new.mp4', tmp + '/out')
        want = [(5, 7, 'spot', (.73, .70, .78, .82)), (11, 12, 'spot', (.10, .13, .15, .20)),
            (16, 18, 'spot', (.73, .70, .78, .82)), (21, 23, 'light', None), (26, 30, 'late', None),
            (34, 34 + 1 / 24, 'other', None), (40, 41.5, 'other', None)]
        for a, b, kind, box in want:
            hit = [l for l in L if kind in l[2] and abs(l[0] - a) < (.35 if kind == 'late' else .09)
                and abs(l[1] - b) < (.35 if kind == 'late' else .09)
                and (box is None or all(abs(u - v) < .035 for u, v in zip(l[3], box)))]
            print('%-5s %s at %s' % ('ok' if hit else 'WRONG', kind, clock(a)))
            bad += [] if hit else [kind + clock(a)]
        extra = [l for l in L if not any(l[0] > a - .4 and l[1] < b + .4 for a, b, _, _ in want)]
        print('%-5s nothing else named' % ('ok' if not extra else 'WRONG'))
        bad += ['extra'] if extra else []
        s1 = any('dB' in s[2] and abs(s[0] - 12) < .1 and abs(s[1] - 18) < .1 for s in S)
        s2 = any('late' in s[2] and abs(s[0] - 36) < .1 and abs(float(re.search(r'\+(\d+) ms', s[2])[1]) - 45) < 3
            for s in S if 'ms' in s[2])
        print('%-5s 4 dB quieter from 12 to 18 s' % ('ok' if s1 else 'WRONG'))
        print('%-5s 45 ms late from 36 s on' % ('ok' if s2 else 'WRONG'))
        bad += [] if s1 and s2 else ['sound']
        L, S, _ = compare(tmp + '/old.mp4', tmp + '/old.mp4', None, say=False)
        print('%-5s a film beside itself: no difference' % ('ok' if not L and not S else 'WRONG'))
        bad += ['itself'] if L or S else []
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print('ALL RIGHT' if not bad else 'WRONG: %s' % bad)
    return not bad


if __name__ == '__main__':
    A = sys.argv[1:]
    if '--test' in A:
        sys.exit(0 if test() else 1)
    if len(A) < 3:
        sys.exit(__doc__)
    opt = lambda n, d: float(A[A.index(n) + 1]) if n in A else d
    compare(A[0], A[1], A[2], opt('--from', 0.0), opt('--to', None))
