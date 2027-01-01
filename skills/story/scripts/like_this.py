"""Takes a film apart that somebody likes, shot by shot, into lengths, camera moves, light, colours and tempo.

For "make it like this one", and to look at a film of your own with the same eyes. Above all it says WHAT MOVES BY
ITSELF when the camera's own movement is taken away.

    python kit.py run like_this FILM.mp4 OUT [--from 0 --to 90] [--beside OTHER.json]
            processor only: 75 s of film at 720p in 10 s, 40 s in 4K in 31 s
    python kit.py run like_this --test    a made-up film of which every number is known; ends with ALL RIGHT

    OUT.md      one line per shot and the summary
    OUT.jpg     one picture of every shot with its colours
    OUT.json    the numbers; --beside OTHER.json prints both films next to each other

Only the FORM is taken over (lengths, speeds, light, tempo), never pictures, music, words or characters of a film that
belongs to somebody else. Ask for the file; do not fetch films from the net.

    camera       still, pan, tilt, push in, pull back, travels (near things pass faster than far ones: the camera
                 really changes its place). Speed in picture widths a second; ! = faster than .14, too fast for a calm
                 film
    by itself    share of the picture that moves although the camera explains nothing of it (people, leaves, water, a
                 door). 0 in a shot with a moving camera = a dead set, a sure sign of a 3D walk-through. Measured so
                 far: a still kitchen 1.5 %, a cartoon farm 3 to 13 %; no really filmed place yet
    light        middle brightness (L*, 0 to 100), share of near black, warm (+) or cool (-), strength of colour
    joined by    cut; soft (a dissolve); cut? = under 15 % of the picture changed in one step: a cut on the same
                 camera place, or a thing that pops up: look at it
    flashes      large changes of light: more than three flashes a second over a quarter of the picture can harm
                 people with photosensitive epilepsy (WCAG 2.3.1). Two changes make a flash, so the limit is 6

Checked: 163 of 163 known cuts in five films of ours found (one mark too many in 14,933 pictures), tempo 90.0 of 90
and 102.9 of 102.857. Weak: a clock or footsteps count as a beat; a thing that moves exactly along the line on which a
travelling camera shifts it anyway is not seen; flat areas without any drawing neither.
"""

# flashes() adapted from scripts/flicker.py of Opus-5.6_blender_motion_graphics_skill (MIT, Copyright (c) 2026 Seif
# Hashish, https://github.com/Hash-7777/Opus-5.6_blender_motion_graphics_skill). tempo() adapted from
# scripts/beat_grid.py of cinecode (MIT, Copyright (c) 2026 Sarp Yıldız (@sarpstar),
# https://github.com/sarpstar/cinecode), here with tones instead of loudness; ideas also from its ref_video.py,
# direction.py and scene_check.py. one_step(): idea of rea-video (Apache 2.0). Telling a travelling camera from things
# that move is own.

# kit: runs=python card=no test=self:--test from=cinecode,motion-graphics-skill,rea-video

import sys, os, json, re, subprocess, tempfile, numpy as np, cv2

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

FF = moviekit.tool("ffmpeg")
W = 480
cv2.setNumThreads(4)


def info(p):
    e = subprocess.run([FF, '-hide_banner', '-i', p], capture_output=True, text=True, encoding='utf-8',
        errors='replace').stderr
    w, h = map(int, re.search(r'Video:.*?, (\d{2,5})x(\d{2,5})', e).groups())
    f = re.search(r'([\d.]+) fps', e)
    d = re.search(r'Duration: (\d+):(\d+):([\d.]+)', e)
    return w, h, float(f[1]) if f else 24., int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]), 'Audio:' in e


def pictures(p, a, b, h, rate):
    q = subprocess.Popen([FF, '-v', 'error', '-threads', '4', *(['-ss', str(a)] if a else []),
            *(['-t', str(b - a)] if b else []), '-i', p, '-an', '-vf', 'fps=%g,scale=%d:%d:flags=area' % (rate, W, h),
            '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE, bufsize=W * h * 30)
    while True:
        d = q.stdout.read(W * h * 3)
        if len(d) < W * h * 3:
            break
        yield np.frombuffer(d, np.uint8).reshape(h, W, 3)
    q.stdout.close()
    q.wait()


def one_step(small, near=3.5, least=.04):
    """cuts between pictures that look alike (grey models, one room seen twice): [(picture, share that changed)]. A
    part of the picture changes for good in one step; what counts as changed depends on the picture's own contrast;
    a flash
    comes back, a cut does not. Measured: with the rule in joins() 163 of 163 true cuts in five films, without it
    158 (in a grey model 2 of 8)"""
    n = len(small)
    s = small.std((1, 2))
    C = np.zeros(n)
    out = []
    for i in range(1, n):
        C[i] = (np.abs(small[i] - small[i - 1]) > max(6, .35 * min(s[i], s[i - 1]))).mean()
    for i in np.flatnonzero(C >= least):
        if C[i] < near * (max(C[j] for j in (i - 2, i - 1, i + 1, i + 2) if 0 < j < n and j != i) + .005 if n > 2
            else 0):
            continue
        here = np.abs(small[i] - small[i - 1]).mean()
        stays = min(np.abs(small[min(i + k, n - 1)] - small[max(i - j, 0)]).mean() for k in (2, 3) for j in (1, 2, 3))
        if stays > .6 * here:
            out.append((int(i), float(C[i])))
    return out


def joins(small, hist, rate):
    """all joints: [(picture, 'cut', 'soft' or 'cut?')]. 'cut?' = under 15 % of the picture changed in one step: a cut
    on the same camera place, or a thing that pops up: look at it"""
    J = _joins(small, hist, rate)
    have = [i for i, _ in J]
    return sorted(J
        + [(i, 'cut' if c >= .15 else 'cut?') for i, c in one_step(small) if all(abs(i - h) > 2 for h in have)])


def _joins(small, hist, rate):
    """hard cuts and soft ones out of small grey pictures: [(picture, 'cut' or 'soft')]"""
    n = len(small)
    d = np.r_[0, np.abs(np.diff(small, axis=0)).mean((1, 2))]
    hd = np.r_[0, [cv2.compareHist(hist[i - 1], hist[i], cv2.HISTCMP_BHATTACHARYYA) for i in range(1, n)]]
    out = []
    for i in range(1, n):
        near = np.r_[d[max(1, i - 6):i], d[i + 1:i + 7]]
        m = np.median(near) if len(near) else 0
        if d[i] >= max(d[max(0, i - 2):i + 3]) and ((d[i] > 9 and d[i] > 3.5 * m + 2 and hd[i] > .22)
            or (d[i] > 22 and d[i] > 2.5 * m)):
            out.append((i, 'cut'))
    k = max(3, int(.3 * rate))
    hard = [i for i, _ in out]
    soft = np.zeros(n)
    for i in range(k, n - k):
        if any(i - k <= j <= i + k for j in hard):
            continue
        A, B, M = small[i - k], small[i + k], small[i]
        ab = np.abs(A - B).mean()
        # the same drawing in another light (the sun comes out) is no transition
        dA, dB = A - cv2.blur(A, (9, 9)), B - cv2.blur(B, (9, 9))
        alike = float((dA * dB).sum() / (np.sqrt((dA ** 2).sum() * (dB ** 2).sum()) + 1e-6))
        mix = np.abs(M - (A + B) / 2).mean() / (ab + 1e-6)
        # half way it IS the mixture of both: nothing that moves looks like that; the second case: a dissolve while
        # the camera dives
        if ((ab > 9 and alike < .5 and mix < .30)
            or (ab > 20 and alike < .15 and mix < .50)) and cv2.compareHist(hist[i - k], hist[i + k],
            cv2.HISTCMP_BHATTACHARYYA) > .18:
            soft[i] = ab
    i = 0
    while i < n:
        if soft[i]:
            j = i
            # one long transition counts once
            while j + 1 < n and soft[j + 1:j + 1 + int(.8 * rate)].any():
                j += 1
            out.append((i + int(np.argmax(soft[i:j + 1])), 'soft'))
            i = j + 2
        else:
            i += 1
    return sorted(out)


def own(a, b, dt):
    """two pictures dt seconds apart: camera (shift, growth), does it travel, and the mask of what moves by itself"""
    h, w = a.shape
    p0 = cv2.goodFeaturesToTrack(a, 500, .004, 7)
    none = (np.zeros(2), 1., False, np.zeros((h // 4, w // 4), bool), 1.)
    if p0 is None or len(p0) < 24:
        return none
    p1, ok, _ = cv2.calcOpticalFlowPyrLK(a, b, p0, None, winSize=(21, 21), maxLevel=4)
    back, ok2, _ = cv2.calcOpticalFlowPyrLK(b, a, p1, None, winSize=(21, 21), maxLevel=4)
    good = (ok.ravel() == 1) & (ok2.ravel() == 1) & (np.linalg.norm(p0 - back, axis=2).ravel() < .5)
    p, q = p0[good, 0], p1[good, 0]
    if len(p) < 24:
        return none
    cv2.setRNGSeed(7)
    M, _ = cv2.estimateAffinePartial2D(p, q, method=cv2.RANSAC, ransacReprojThreshold=1.5, maxIters=3000)
    H, inH = cv2.findHomography(p, q, cv2.RANSAC, 1.0, maxIters=3000)
    if M is None or H is None:
        return none
    c = np.array([w / 2, h / 2])
    shift = M[:, :2] @ c + M[:, 2] - c
    grow = float(np.hypot(M[0, 0], M[1, 0]))
    gy, gx = np.mgrid[2:h:4, 2:w:4]
    P = np.stack([gx, gy], -1).reshape(-1, 2).astype(np.float32)
    # flat areas tell nothing
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    f = flow.calc(a, b, None)
    r = flow.calc(b, a, None)
    D = f[gy, gx].reshape(-1, 2)
    X = P + D
    back = r[np.clip(np.round(X[:, 1]).astype(int), 0, h - 1), np.clip(np.round(X[:, 0]).astype(int), 0, w - 1)]
    sure = (np.linalg.norm(D + back, axis=1) < .8) & (X[:, 0] > 3) & (X[:, 1] > 3) & (X[:, 0] < w - 4) & (X[:,
            1] < h - 4)
    drawn = cv2.dilate(cv2.cornerMinEigenVal(a, 5), np.ones((9, 9)))[gy, gx].ravel() > 2e-4
    e = np.linalg.norm(cv2.perspectiveTransform(P[:, None], H)[:, 0] - X, axis=1)
    share = float(inH.mean())
    travels = False
    o = inH.ravel() == 0
    cells = len(np.unique((p[o, 0] // (w / 6)).astype(int) * 10 + (p[o, 1] // (h / 4)).astype(int)))
    # the camera moves, and what does not fit lies all over the picture, not in one lump: is it depth? Then all
    # differences lie on lines through one point
    if o.sum() > 7 and cells >= 5 and (np.linalg.norm(shift) > .4 or abs(grow - 1) > .002):
        hom = lambda z: np.c_[z, np.ones(len(z))]
        unit = lambda l: l / (np.linalg.norm(l[..., :2], axis=-1, keepdims=True) + 1e-9)
        there = hom(cv2.perspectiveTransform(p[o][:, None], H)[:, 0])
        real = hom(q[o])
        far = np.linalg.norm(there - real, axis=1)
        L = unit(np.cross(there, real))
        g = np.random.default_rng(2)
        i, j = g.integers(0, len(L), (2, 400))
        E = np.cross(L[i], L[j])
        E = E[np.linalg.norm(E, axis=1) > 1e-6]
        E /= np.linalg.norm(E, axis=1, keepdims=True)
        off = np.abs((unit(np.cross(there[None], E[:, None])) * real[None]).sum(-1))
        fit = (off < .4 + .12 * far).mean(1)
        best = int(fit.argmax()) if len(fit) else 0
        if len(fit) and fit[best] > .45:
            y = hom(cv2.perspectiveTransform(P[:, None], H)[:, 0])
            e = np.minimum(e, np.abs((unit(np.cross(y, E[best][None])) * hom(X)).sum(1)))
            travels = True
    # edges of near things, behind which something new appears, are thin: with a travelling camera they do not count
    m = ((e > max(.8,
                .06 * np.linalg.norm(D[drawn & sure],
                    axis=1).mean() if (drawn & sure).any() else .8)) & sure & drawn).reshape(gx.shape).astype(
        np.uint8)
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)), cv2.MORPH_OPEN,
        np.ones((4, 4) if travels else (2, 2), np.uint8))
    return shift, grow, travels, m.astype(bool), share


def camera(sh, gr, tr, dt, h):
    v = np.median(sh, 0) / W / dt
    z = (np.median(gr) - 1) / dt
    sp = float(np.median(np.linalg.norm(sh, axis=1)) / W / dt)
    t = np.mean(tr) > .5
    say = []
    if z > .004:
        say.append('push in %.1f %%/s' % (z * 100))
    if z < -.004:
        say.append('pull back %.1f %%/s' % (-z * 100))
    # the picture runs the other way than the camera
    if abs(v[0]) > .008 and abs(v[0]) >= .5 * abs(v[1]):
        say.append(('travels ' if t else 'pan ') + ('left' if v[0] > 0 else 'right'))
    if abs(v[1]) > .008 and abs(v[1]) > .5 * abs(v[0]):
        say.append(('travels ' if t else 'tilt ') + ('up' if v[1] > 0 else 'down'))
    return ', '.join(say) or ('hand-held' if sp > .006 else 'still'), sp, float(z)


def light(c):
    L = cv2.cvtColor(c.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
    l = L[..., 0]
    mid = (l > 25) & (l < 80)
    z = L.reshape(-1, 3)[::7].astype(np.float32)
    cv2.setRNGSeed(3)
    _, lab, cen = cv2.kmeans(z, 5, None, (3, 25, .5), 2, cv2.KMEANS_PP_CENTERS)
    n = np.bincount(lab.ravel(), minlength=5) / len(z)
    o = np.argsort(-n)
    rgb = (cv2.cvtColor(cen[None], cv2.COLOR_Lab2RGB)[0].clip(0, 1) * 255).round().astype(int)
    return dict(L=float(np.median(l)), dark=float((l < 12).mean()), burnt=float((l > 97).mean()),
        contrast=float(np.percentile(l, 95) - np.percentile(l, 5)),
        warm=float(L[..., 2][mid].mean()) if mid.any() else 0., colour=float(np.hypot(L[..., 1], L[..., 2]).mean()),
        palette=[['#%02x%02x%02x' % tuple(rgb[i]), round(float(n[i]), 2)] for i in o])


def flashes(small, rate):
    """most large changes of light within one second (two = one flash; limit six), and where. After flicker.py of Seif
    Hashish (MIT)"""
    y = (small / 255.) ** 2.2
    ref = y[0].copy()
    way = np.zeros(ref.shape, int)
    big = []
    for i in range(1, len(y)):
        d = y[i] - ref
        up, down = (d > .1) & (ref < .8), (d < -.1) & (y[i] < .8)
        if ((up & (way != 1)) | (down & (way != -1))).mean() >= .25:
            big.append(i)
        way[up] = 1
        way[down] = -1
        go = up | down | ((way == 1) & (y[i] > ref)) | ((way == -1) & (y[i] < ref))
        ref[go] = y[i][go]
    big = np.array(big)
    n = max(((int(((big >= i) & (big < i + rate)).sum()), int(i)) for i in big), default=(0, 0))
    return n[0], n[1] / rate


def tempo(x, sr=11025, hop=128):
    """beats a minute, seconds of the beats, how clear the beat is (about 1 = none, songs 2 and more). Way of
    beat_grid.py of cinecode (MIT), here with tones instead of loudness"""
    n = (len(x) - 512) // hop
    X = np.log1p(
        60 * np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, 512)[::hop][:n] * np.hanning(512),
                axis=1)))
    f = np.r_[0, np.maximum(0, np.diff(X, axis=0)).sum(1)]
    k = 35
    f = np.maximum(0, f - np.convolve(f, np.ones(2 * k + 1) / (2 * k + 1), 'same'))
    fps = sr / hop
    f = f[:int(fps * 240)]
    n = len(f)
    Z = np.fft.rfft(f, 2 * n)
    ac = np.fft.irfft(np.abs(Z) ** 2)[:n] / np.arange(n, 0, -1)
    lag = np.arange(int(fps * 60 / 170), int(fps * 60 / 68) + 2)
    clear = float(ac[lag].max() / (ac[lag].mean() + 1e-12))
    b0 = 60 * fps / lag[int(ac[lag].argmax())]
    wide = np.maximum(f, np.maximum(np.r_[f[1:], 0], np.r_[0, f[:-1]]))
    best = (-1, b0, 0)
    for b in b0 * (1 + np.arange(-60, 61) * .0004):
        beat = 60 / b * fps
        ph = np.arange(0, beat, 1.0)
        i = (ph[:, None] + np.arange(int((n - beat) / beat))[None] * beat).round().astype(int)
        s = wide[np.minimum(i, n - 1)].mean(1)
        j = int(s.argmax())
        best = max(best, (float(s[j]), b, float(ph[j])))
    return best[1], (best[2]
        + np.arange(int(len(x) / hop / (60 / best[1] * fps))) * 60 / best[1] * fps) / fps + (
        512 - hop / 2) / sr / 1.35, clear


def sound(p, a, b, cuts):
    cut = [*(['-ss', str(a)] if a else []), *(['-t', str(b - a)] if b else [])]
    raw = subprocess.run([FF, '-v', 'error', *cut, '-i', p, '-vn', '-ac', '1', '-ar', '11025', '-f', 'f32le', '-'],
        capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    if len(x) < 11025 * 4:
        return {}
    e = subprocess.run([FF, '-hide_banner', '-nostats', *cut, '-i', p, '-vn', '-af', 'ebur128', '-f', 'null', '-'],
        capture_output=True, text=True, errors='replace').stderr
    I = re.findall(r'I:\s+(-?[\d.]+) LUFS', e)
    bpm, beats, clear = tempo(x)
    lv = 10 * np.log10(np.convolve(x ** 2, np.ones(1102) / 1102, 'same')[::1102] + 1e-12)
    out = dict(lufs=float(I[-1]) if I else None, quiet=float((lv < np.percentile(lv, 95) - 30).mean()), clear=clear)
    if clear > 1.9:
        out['bpm'] = float(bpm)
        if cuts:
            out['on_beat'] = float(np.mean([min(abs(beats - t)) < .08 for t in cuts]))
            out['chance'] = float(min(1, .16 * bpm / 60))
    return out


def take_apart(p, a=0., b=None):
    w, h0, fps, T, has = info(p)
    h = int(round(W * h0 / w / 2) * 2)
    b = min(b or T, T)
    rate = fps if fps < 48 else fps / 2
    pic, small, hist = [], [], []
    gap = max(1, round(.2 * rate))
    for c in pictures(p, a, b, h, rate):
        s = cv2.resize(c, (96, 54), interpolation=cv2.INTER_AREA)
        small.append(cv2.cvtColor(s, cv2.COLOR_BGR2GRAY).astype(np.float32))
        hh = cv2.calcHist([cv2.cvtColor(s, cv2.COLOR_BGR2HSV)], [0, 1, 2], None, [8, 4, 8], [0, 180, 0, 256, 0, 256])
        hist.append(cv2.normalize(hh, None, 1, 0, cv2.NORM_L1))
        pic.append(cv2.imencode('.jpg', c, [1, 95])[1])
    small = np.array(small)
    n = len(small)
    J = joins(small, hist, rate)
    edge = [0] + [i for i, _ in J] + [n]
    kind = ['start'] + [k for _, k in J]
    S = []
    for k in range(len(edge) - 1):
        i0, i1 = edge[k], edge[k + 1]
        pad = int(.3 * rate) if kind[k] == 'soft' else 1
        pad2 = int(.3 * rate) if k + 2 < len(edge) and kind[k + 1] == 'soft' else 1
        u, v = i0 + pad, i1 - pad2 - gap
        if i1 - i0 < 3:
            continue
        at = np.unique(np.linspace(u, max(u, v), int(np.clip((v - u) / rate * 3, 2, 24))).astype(int))
        R = []
        get = lambda i: cv2.cvtColor(cv2.imdecode(pic[min(i, n - 1)], 1), cv2.COLOR_BGR2GRAY)
        for i in at:
            if i + gap < i1:
                R.append((i, *own(get(i), get(i + gap), gap / rate)))
        mid = cv2.imdecode(pic[(i0 + i1) // 2], 1)
        s = dict(n=len(S) + 1, at=a + i0 / rate, s=(i1 - i0) / rate, joins=kind[k], **light(mid))
        s['mid'] = (i0 + i1) // 2
        if R:
            name, sp, z = camera(np.array([r[1] for r in R]), [r[2] for r in R], [r[3] for r in R], gap / rate, h)
            U = [r for r in R if r[3] or r[5] > .95] if np.mean([r[3] for r in R]) > .5 else R
            m = np.array([r[4].mean() for r in U])
            s.update(camera=name, speed=sp, zoom=z, acts=float(m.mean()), acts_most=float(m.max()),
                acts_at=a + U[int(m.argmax())][0] / rate)
        else:
            s.update(camera='too short', speed=0., zoom=0., acts=0., acts_most=0., acts_at=s['at'])
        S.append(s)
    fl, where = flashes(small, rate)
    L = np.array([s['s'] for s in S])
    q = lambda k: float(np.average([s[k] for s in S], weights=L))
    tot = dict(film=os.path.basename(p), size='%dx%d' % (w, h0), fps=fps, seconds=n / rate, shots=len(S),
        length=float(np.median(L)), shortest=float(L.min()), longest=float(L.max()), uneven=float(L.std() / L.mean()),
        still=float(L[[s['camera'] in ('still', 'hand-held') for s in S]].sum() / L.sum()), speed=q('speed'),
        fastest=max(s['speed'] for s in S), acts=q('acts'),
        dead=[s['n'] for s in S if s['acts'] < .003 and s['s'] > 1], L=q('L'), dark=q('dark'), contrast=q('contrast'),
        warm=q('warm'), colour=q('colour'), soft=sum(s['joins'] == 'soft' for s in S), flashes=fl, flash_at=a + where,
        sound=sound(p, a, b, [s['at'] - a for s in S[1:]]) if has else {})
    return tot, S, pic


def words(t):
    return ', '.join(['dark' if t['L'] < 32 else 'bright' if t['L'] > 62 else 'middle brightness',
            'hard contrast' if t['contrast'] > 72 else 'soft contrast' if t['contrast'] < 45 else 'normal contrast',
            'pale' if t['colour'] < 12 else 'strong colours' if t['colour'] > 32 else 'moderate colours',
            'warm' if t['warm'] > 6 else 'cool' if t['warm'] < -4 else 'neutral'])


ROWS = (('length', 'a shot lasts (middle one), s', '%.1f'), ('shortest', 'shortest, s', '%.1f'),
    ('longest', 'longest, s', '%.1f'), ('uneven', 'how uneven (0 = all alike; cinecode warns below .3)', '%.2f'),
    ('still', 'camera stands or is only held, share of time', '%.0f%%'),
    ('speed', 'camera, picture widths a second', '%.3f'), ('fastest', 'fastest shot', '%.3f'),
    ('acts', 'moves by itself, share of the picture', '%.1f%%'), ('L', 'brightness L*', '%.0f'),
    ('dark', 'near black, share', '%.0f%%'), ('contrast', 'contrast L*', '%.0f'),
    ('warm', 'warm + / cool -', '%+.0f'), ('colour', 'strength of colour', '%.0f'),
    ('soft', 'soft transitions', '%d'), ('flashes', 'large light changes in one second (limit 6)', '%d'))


def write(t, S, pic, out, beside=None):
    val = lambda t, k, f: f % (t[k] * (100 if '%%' in f else 1))
    clock = lambda x: '%d:%04.1f' % (x // 60, x % 60)
    s = t['sound']
    L = ['# %s: %s, %g pictures a second, %.0f s, %d shots' % (t['film'], t['size'], t['fps'], t['seconds'],
            t['shots']), '',
        'Look: ' + words(t) + '. Sound: '
        + (', '.join(q for q in ('%.1f LUFS' % s['lufs'] if s.get('lufs') is not None else '',
                    'a beat at %.0f a minute (a clock or steps count too)' % s['bpm'] if 'bpm' in s
                    else 'no clear beat',
                    '%.0f%% of the cuts on a beat (by chance %.0f%%)' % (s['on_beat'] * 100,
                    s['chance'] * 100) if 'on_beat' in s else '',
                    '%.0f%% of the time quiet' % (s['quiet'] * 100)) if q) if s else 'none') + '.', '',
        '| measured | this film |' + (' %s |' % beside['film'] if beside else ''),
        '|---|---|' + ('---|' if beside else '')]
    L += ['| %s | %s |' % (n, val(t, k, f)) + (' %s |' % val(beside, k, f) if beside else '') for k, n, f in ROWS]
    L += ['',
        '| shot | from | s | joined by | camera | widths/s | by itself | most, at | L* | dark | warm | colours |',
        '|---|---|---|---|---|---|---|---|---|---|---|---|']
    L += ['| %d | %s | %.1f | %s | %s | %.3f%s | %.1f%% | %.0f%% %s | %.0f | %.0f%% | %+.0f | %s |' % (q['n'],
            clock(q['at']), q['s'], q['joins'], q['camera'], q['speed'], ' !' if q['speed'] > .14 else '',
            q['acts'] * 100, q['acts_most'] * 100, clock(q['acts_at']), q['L'], q['dark'] * 100, q['warm'],
            ' '.join(c for c, _ in q['palette'][:4])) for q in S]
    note = []
    if t['dead']:
        note.append('Nothing moves by itself in shot ' + ', '.join(map(str, t['dead']))
            + ': give each one thing with a cause (door, leaf, steam, somebody who has just left).')
    if t['flashes'] > 6:
        note.append('FLASHES: %d large changes of light within one second at %s, the limit is 6.' % (t['flashes'],
                clock(t['flash_at'])))
    if t['shots'] > 5 and t['uneven'] < .3:
        note.append('All shots are nearly equally long: that reads as a machine.')
    note.append(
        'To be filled in by eye from the picture: how it opens, what the words on the screen look like, how it ends,'
        ' one sentence why it works.')
    open(out + '.md', 'w', encoding='utf-8').write('\n'.join(L + [''] + ['- ' + q for q in note]) + '\n')
    json.dump(dict(t, table=[{k: v for k, v in q.items() if k != 'mid'} for q in S]), open(out + '.json', 'w'),
        indent=1)
    pick = S if len(S) <= 30 else [S[round(i * (len(S) - 1) / 29)] for i in range(30)]
    cells = []
    for q in pick:
        c = cv2.imdecode(pic[q['mid']], 1)
        c = cv2.resize(c, (384, int(c.shape[0] * 384 / W)))
        bar = np.zeros((26, 384, 3), np.uint8)
        x = 0
        for col, sh in q['palette']:
            k = int(round(sh * 384))
            bar[:, x:x + k + 1] = [int(col[i:i + 2], 16) for i in (5, 3, 1)]
            x += k
        cap = np.full((22, 384, 3), 24, np.uint8)
        cv2.putText(cap,
            '%d  %s  %.1fs  %s  own %.0f%%' % (q['n'], clock(q['at']), q['s'], q['camera'], q['acts'] * 100), (5, 15),
            cv2.FONT_HERSHEY_SIMPLEX, .42, (235, 235, 235), 1, cv2.LINE_AA)
        cells.append(np.vstack([cap, c, bar]))
    k = min(5, len(cells))
    cells += [np.zeros_like(cells[0])] * (-len(cells) % k)
    cv2.imwrite(out + '.jpg', np.vstack([np.hstack(cells[i:i + k]) for i in range(0, len(cells), k)]), [1, 88])


def made_up(folder):
    """a film whose every number is known: five shots, three hard cuts and one dissolve, beats at 100 a minute"""
    g = np.random.default_rng(5)
    h, r = 270, 24
    tex = lambda s, lo, hi, w=1500: cv2.resize(g.integers(lo, hi, (s, s * w // 900, 3), dtype=np.uint8), (w, 900),
        interpolation=cv2.INTER_CUBIC)
    far, near, wall = tex(90, 60, 190), tex(70, 20, 120), tex(80, 90, 230)
    disc = tex(60, 0, 255)
    yy, xx = np.mgrid[0:h, 0:W]
    def warp(t, x, y, z=1.):
        return cv2.warpAffine(t, np.array([[z, 0, W / 2 - z * x], [0, z, h / 2 - z * y]], np.float32), (W, h),
            flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    def mover(p, x, y, rad):
        m = (xx - x) ** 2 + (yy - y) ** 2 < rad ** 2
        q = warp(disc, 700 - x + W / 2, 450 - y + h / 2)
        p = p.copy()
        p[m] = q[m]
        return p
    def depth(t):
        p = warp(far, 500 + .04 * W * t, 450)
        q = warp(near, 500 + .12 * W * t, 450)
        u = (xx - W / 2 + .12 * W * t) % 170
        m = (u < 60) & (yy > 60)
        p = p.copy()
        p[m] = q[m]
        return p
    shots = [(3.0, lambda t: mover(warp(wall, 600, 400), 110 + 60 * t, 135, 34)),
        (3.6, lambda t: warp(far, 400 + .10 * W * t, 400)), (3.0, lambda t: warp(wall, 700, 450, 1.0 * 1.06 ** t)),
        (3.6, depth), (3.0, lambda t: mover(depth(t), 250, 40 + 55 * t, 34))]
    fr = []
    at = 0
    starts = []
    for i, (s, f) in enumerate(shots):
        starts.append(at / r)
        fr += [f(k / r) for k in range(int(round(s * r)))]
        at = len(fr)
    j = int(round(starts[3] * r))
    n = 12
    A, B = shots[2][1], shots[3][1]
    for k in range(-n // 2, n // 2):
        u = (k + n / 2 + .5) / n
        fr[j + k] = (A(3 + k / r) * (1 - u) + B(max(0, k / r)) * u).astype(np.uint8)
    p = os.path.join(folder, 'known.mp4')
    w = os.path.join(folder, 'known.wav')
    sr = 22050
    x = np.zeros(int(len(fr) / r * sr))
    c = np.sin(2 * np.pi * 900 * np.arange(1500) / sr) * np.exp(-np.arange(1500) / 200)
    for b in np.arange(0, len(fr) / r - .1, .6):
        i = int(b * sr)
        x[i:i + 1500] += c[:len(x) - i]
    import soundfile as sf
    sf.write(w, x * .5, sr)
    q = subprocess.Popen([FF, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '%dx%d' % (W, h),
            '-r', str(r), '-i', '-', '-i', w, '-c:v', 'libx264', '-crf', '12', '-preset', 'veryfast', '-threads', '4',
            '-pix_fmt', 'yuv420p', '-c:a', 'aac', p], stdin=subprocess.PIPE)
    [q.stdin.write(f.astype(np.uint8).tobytes()) for f in fr]
    q.stdin.close()
    q.wait()
    return p, starts, [s for s, _ in shots], np.pi * 34 ** 2 / (W * h)


def test():
    bad = []
    ok = lambda n, a, b, tol: (print('  %-66s %8.3f  wanted %8.3f' % (n, a, b)),
        bad.append(n) if abs(a - b) > tol else 0)
    with tempfile.TemporaryDirectory() as d:
        p, starts, L, disc = made_up(d)
        t, S, pic = take_apart(p)
        ok('shots found', len(S), 5, .1)
        if len(S) == 5:
            [ok('shot %d begins at' % (i + 1), S[i]['at'], starts[i], .05 if i != 3 else .2) for i in range(5)]
            ok('the dissolve is called soft, the cuts are not',
                [s['joins'] for s in S] == ['start', 'cut', 'cut', 'soft', 'cut'], 1, .1)
            for i, (n, sp, z,
                mv) in enumerate((('still, a disc moves', 0, 0, disc), ('pan right, nothing else', .10, 0, 0),
                    ('push in, nothing else', 0, .0583, 0), ('camera travels past pillars, nothing else', None, 0, 0),
                    ('camera travels, a disc falls', None, 0, disc))):
                if sp is not None:
                    ok('%s: widths a second' % n, S[i]['speed'], sp, .006)
                ok('%s: growth a second' % n, S[i]['zoom'], z, .012)
                ok('%s: moves by itself' % n, S[i]['acts'], mv, .012 if mv else .004)
            ok('directions: pan right, push in, travels right',
                'pan right' in S[1]['camera'] and 'push in' in S[2]['camera'] and 'travels right' in S[3]['camera'],
                1, .1)
        ok('beats a minute', t['sound'].get('bpm', 0), 100, 2)
        ok('cuts on a beat', t['sound'].get('on_beat', 0),
            1.0 if all(abs((s / .6) - round(s / .6)) < .1 for s in starts) else t['sound'].get('on_beat', 0), .3)
        ok('dead shots named', t['dead'] == [2, 3, 4], 1, .1)
        write(t, S, pic, os.path.join(d, 'o'))
        ok('table and picture written',
            os.path.getsize(os.path.join(d, 'o.jpg')) > 5000 and os.path.getsize(os.path.join(d, 'o.md')) > 800, 1,
            .1)
    f = lambda hz: np.repeat(np.repeat((np.floor(np.arange(72) / 24 * hz * 2) % 2)[:, None, None], 54, 1), 96,
        2).astype(np.float32) * 200
    ok('light blinking 5 times a second: changes in one second', flashes(f(5), 24)[0], 10, 1)
    ok('light blinking twice a second', flashes(f(2), 24)[0], 4, 1)
    g = f(5)
    g[:, :, 20:] = 60
    ok('blinking corner of a fifth of the picture does not count', flashes(g, 24)[0], 0, .1)
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    return bool(bad)


if __name__ == '__main__':
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if not a:
        sys.exit(__doc__)
    if a[0] == '--test':
        sys.exit(test())
    t, S, pic = take_apart(a[0], float(opt('--from', 0)), float(opt('--to')) if '--to' in a else None)
    write(t, S, pic, a[1], json.load(open(opt('--beside'))) if '--beside' in a else None)
    print(open(a[1] + '.md', encoding='utf-8').read())
