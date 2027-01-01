"""Puts recorded light on real cinema film, computed from the makers' data sheets, fast enough for whole films in 4K.

Negative, print and projector as in a laboratory (`stock`), and what happens in space: soft halo, layers that sharpen
each other, grain as strong as measured. No filter somebody liked: dark colours get richer, bright ones paler, as when
light goes through three layers of dye. Processor only, 1 s a picture at 1080p, 3 s in 4K. It does not turn a bad 3D
picture into a photograph.

    python kit.py run develop FOLDER OUT.mp4 --film 250d --greens .9 --camera --calm 4
            a whole film kept as light by `record`: this is the setting to start with. The options below go into
            --stock name=value,...
    python kit.py run film choose FOLDER 96 OUT.jpg [--films now,250d,500t] [--crop x,y,w,h]
            one picture of such a film on several films side by side; now = Blender's own look
    python kit.py run film one IN.exr OUT.png [--film 250d] [--print 2383] [--ev 0]
            a single linear picture; a grey card must be .184 after --ev
    python kit.py run film cube OUT.cube [--film 250d] [--size 65]
            the colours only, as a table for ffmpeg, Blender or a cutting program: input = log2 of the light, from 10
            stops below grey to 8 above
    python kit.py run film names    all films and papers

    --film                  250d (default: daylight), 50d (finest grain, bright sun), 200t, 500t (lamps, night),
                            verita (softer, yellower), portra400, portra800, ektar, gold, c200, xtra400, pro400h
                            (photos); slides, shown as they are: ektachrome, kodachrome, provia, velvia
    --print                 2383 (default: what cinemas showed), 2393 (more contrast), endura, crystal (paper: an
                            album, paler blacks), none
    --wide                  how much film the picture is spread over, in millimetres: 52.6 (default: large format,
                            finest grain and crispest), 24.9 ordinary cinema film, 36 a photo camera, 12.5 Super 16,
                            5.8 Super 8
    --room                  1 = as measured in a dark cinema; .85 (default) = the same picture on a screen in a room
                            that is not dark (steered with 2.2 instead of 2.6, as studios do it); smaller = softer
                            shadows
    --colour                1 = as strong as on film; .9 (default) a little paler, closer to photos
    --tint                  film gives grey things a colour: dark ones a little blue-green, bright ones a little
                            yellow. 1 all of it, 0 none, .25 (default) a trace
    --grain                 1 = as strong as on the data sheet; .4 (default) very fine; 0 none
    --halo --soft --edge    1 = as in reality (default), 0 = none. halo: light thrown back by the film base, red
                            first; soft: light that spreads in the layers; edge: the layers sharpen each other
    --over 1                the film got a stop more light than needed and the print makes up for it: finer grain,
                            richer colours

A dark evening room needs --ev .8 and room=.72, otherwise the shadows close. Grain of the photo films is partly a
guess; scratches, dust, a trembling gate and ageing are not in it (`old_camera`).
"""

# GPL-3.0 (LICENSE-GPL-3.0.txt and NOTICE.md beside this file). Own Python after SOLBE by shibten (Swift, GPL-3.0,
# https://github.com/shibten/SOLBE) and spektrafilm 0.3.3 by Andrea Volpato (Python, GPL-3.0,
# https://github.com/andreavolpato/spektrafilm).

# kit: runs=python needs=film-profiles card=no test=test_film from=spektrafilm,solbe

import os, sys, math, functools

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, cv2
from numba import get_num_threads, njit, prange, set_num_threads
import stock as S
FILMS = {'50d': 'kodak_vision3_50d', '250d': 'kodak_vision3_250d', '200t': 'kodak_vision3_200t',
    '500t': 'kodak_vision3_500t', 'verita': 'kodak_verita_200d', 'portra160': 'kodak_portra_160',
    'portra400': 'kodak_portra_400', 'portra800': 'kodak_portra_800', 'ektar': 'kodak_ektar_100',
    'gold': 'kodak_gold_200', 'ultramax': 'kodak_ultramax_400', 'c200': 'fujifilm_c200',
    'xtra400': 'fujifilm_xtra_400', 'pro400h': 'fujifilm_pro_400h', 'ektachrome': 'kodak_ektachrome_100',
    'kodachrome': 'kodak_kodachrome_64', 'provia': 'fujifilm_provia_100f', 'velvia': 'fujifilm_velvia_100'}
PRINTS = {'2383': 'kodak_2383', '2393': 'kodak_2393', 'endura': 'kodak_portra_endura',
    'crystal': 'fujifilm_crystal_archive_typeii', 'none': None}
# grain: 1000 x scatter of the density seen through a hole of 48 micrometres, for red, green, blue, at .1, .25, .5,
# .75, 1, 1.25, 1.5, 1.75 above the clear film (read off Kodak's data sheets H-1-5203, 5207, 5213, 5219, 5206 by
# shibten, SOLBE)
AT = np.array([.1, .25, .5, .75, 1, 1.25, 1.5, 1.75])
RMS = {
    'kodak_vision3_50d': (
        (6.39, 5.73, 4.76, 4.54, 4.57, 3.96, 3.39, 2.56),
        (5.64, 5.96, 4.77, 4.61, 4.56, 4.65, 4.81, 4.32),
        (11.72, 10.38, 10.27, 9.28, 8.33, 8.55, 7.95, 6.46)),
    'kodak_vision3_200t': (
        (9.04, 9.03, 6.46, 5.39, 5.20, 5.31, 4.97, 4.30),
        (8.90, 9.19, 7.71, 6.69, 6.37, 6.69, 6.36, 5.75),
        (20.0, 20.7, 15.54, 14.69, 15.39, 15.94, 15.36, 13.9)),
    'kodak_vision3_250d': (
        (10.15, 8.83, 7.33, 6.09, 5.39, 5.16, 4.58, 4.21),
        (9.81, 9.55, 7.98, 6.52, 6.32, 6.65, 6.87, 6.18),
        (15.33, 15.63, 13.13, 12.5, 14.34, 13.37, 12.1, 10.12)),
    'kodak_vision3_500t': (
        (8.97, 8.97, 7.07, 6.13, 6.39, 6.03, 5.67, 5.12),
        (9.42, 10.23, 9.47, 8.22, 7.12, 7.98, 8.22, 7.63),
        (30.71, 30.89, 24.4, 19.81, 19.26, 20.17, 19.94, 15.9)),
    'kodak_verita_200d': (
        (12.23, 13.81, 11.45, 7.64, 7.47, 7.81, 7.76, 7.24),
        (9.39, 9.49, 8.04, 7.01, 6.69, 6.77, 6.67, 6.2),
        (16.32, 19.21, 20.07, 18.76, 18.36, 17.47, 15.64, 14.4))}
# the others: 250D's curve times this (Kodak and Fuji give one number each, RMS 4 = .84; Portra, Gold: worked out from
# the print grain index, so a guess)
LOOSE = {'kodak_ektar_100': .73, 'kodak_portra_160': .80, 'kodak_gold_200': 1.05, 'kodak_portra_400': .93,
    'kodak_ultramax_400': 1.12, 'kodak_portra_800': 1.2, 'fujifilm_c200': .84, 'fujifilm_pro_400h': .84,
    'fujifilm_xtra_400': .84}
# light that goes through the layers, is thrown back by the film base and lands beside: red most. By the coating on
# the back
HALO = {'strong': (.015, .005, 0.), 'weak': (.08, .02, 0.), 'no': (.30, .10, .015)}
FINE = ((.1633, .5360), (.6496, 1.5236), (.1870, 2.7684))  # e^(-r/L) out of three soft discs


@njit(parallel=True, fastmath=True, cache=True)
def layers(im, M, T):
    """light -> exposure of the three layers (T: how strongly each colour exposes them)"""
    h, w, _ = im.shape
    n = T.shape[0]
    o = np.empty((h, w, 3), np.float32)
    for j in prange(h):
        for i in range(w):
            r, g, b = im[j, i, 0], im[j, i, 1], im[j, i, 2]
            X = M[0, 0] * r + M[0, 1] * g + M[0, 2] * b
            Y = M[1, 0] * r + M[1, 1] * g + M[1, 2] * b
            Z = M[2, 0] * r + M[2, 1] * g + M[2, 2] * b
            s = X + Y + Z
            if not s > 1e-9:
                o[j, i, 0] = o[j, i, 1] = o[j, i, 2] = 0.
                continue
            x = 1 - X / s
            u = min(max(x * x, 0.), 1.) * (n - 1)
            v = min(max(Y / s / max(x, 1e-6), 0.), 1.) * (n - 1)
            a = min(int(u), n - 2)
            c = min(int(v), n - 2)
            fu, fv = u - a, v - c
            for k in range(3):
                o[j, i,
                    k] = max(s * ((T[a, c, k] * (1 - fv) + T[a, c + 1, k] * fv) * (1 - fu)
                        + (T[a + 1, c, k] * (1 - fv) + T[a + 1, c + 1, k] * fv) * fu), 0.)
    return o


@njit(parallel=True, fastmath=True, cache=True)
def first(e, C, K, lo, st, top, pos):
    """exposure -> its logarithm (written over e) and how strongly the couplers of this place hold back"""
    h, w, _ = e.shape
    q = np.empty((h, w, 3), np.float32)
    n = C.shape[0]
    for j in prange(h):
        for i in range(w):
            d = [0., 0., 0.]
            for c in range(3):
                l = math.log10(e[j, i, c] + 1e-10)
                e[j, i, c] = l
                u = min(max((l - lo) * st, 0.), n - 1.001)
                a = int(u)
                v = C[a, c] + (C[a + 1, c] - C[a, c]) * (u - a)
                d[c] = top[c] - v if pos else v
            for c in range(3):
                q[j, i, c] = d[0] * K[0, c] + d[1] * K[1, c] + d[2] * K[2, c]
    return q


@njit(parallel=True, fastmath=True, cache=True)
def last(e, q, C, lo, st, G, R, amount, A, B, D, a0, a1, L):
    """logarithm, couplers, grain -> dyes -> colour on the screen. G, A, B, D: a sheet of grain, shifted and turned"""
    h, w, _ = e.shape
    o = np.empty((h, w, 3), np.float32)
    n = C.shape[0]
    m = L.shape[0]
    gh, gw = G.shape[0], G.shape[1]
    nr = R.shape[0]
    for j in prange(h):
        gj = (j * D[0] + A) % gh
        for i in range(w):
            p = [0, 0, 0]
            f = [0., 0., 0.]
            gi = (i * D[1] + B) % gw
            for c in range(3):
                u = min(max((e[j, i, c] - q[j, i, c] - lo) * st, 0.), n - 1.001)
                a = int(u)
                d = C[a, c] + (C[a + 1, c] - C[a, c]) * (u - a)
                if amount > 0:
                    t = min(max(d * (nr - 1) / 2.5, 0.), nr - 1.001)
                    b = int(t)
                    d += amount * G[gj, gi, c] * (R[b, c] + (R[b + 1, c] - R[b, c]) * (t - b))
                t = min(max((d - a0) / (a1 - a0) * (m - 1), 0.), m - 1.001)
                p[c] = int(t)
                f[c] = t - p[c]
            x, y, z = p[0], p[1], p[2]
            fx, fy, fz = f[0], f[1], f[2]
            for c in range(3):  # four corners of a pyramid: grey stays grey
                v0 = L[x, y, z, c]
                v7 = L[x + 1, y + 1, z + 1, c]
                if fx > fy:
                    if fy > fz:
                        r = (1 - fx) * v0 + (fx - fy) * L[x + 1, y, z, c] + (fy - fz) * L[x + 1, y + 1, z,
                            c] + fz * v7
                    elif fx > fz:
                        r = (1 - fx) * v0 + (fx - fz) * L[x + 1, y, z, c] + (fz - fy) * L[x + 1, y, z + 1,
                            c] + fy * v7
                    else:
                        r = (1 - fz) * v0 + (fz - fx) * L[x, y, z + 1, c] + (fx - fy) * L[x + 1, y, z + 1,
                            c] + fy * v7
                elif fz > fy:
                    r = (1 - fz) * v0 + (fz - fy) * L[x, y, z + 1, c] + (fy - fx) * L[x, y + 1, z + 1, c] + fx * v7
                elif fz > fx:
                    r = (1 - fy) * v0 + (fy - fz) * L[x, y + 1, z, c] + (fz - fx) * L[x, y + 1, z + 1, c] + fx * v7
                else:
                    r = (1 - fy) * v0 + (fy - fx) * L[x, y + 1, z, c] + (fx - fz) * L[x + 1, y + 1, z, c] + fz * v7
                o[j, i, c] = r
    return o


def soft(im, s):
    """soft disc of s pixels (three numbers: red, green, blue); wide ones on a smaller copy"""
    s = np.broadcast_to(np.asarray(s, float), 3)
    if s.max() < .08:
        return im
    k = 1
    while s.max() / k > 9 and min(im.shape[:2]) / k > 40:
        k *= 2
    a = im if k == 1 else cv2.resize(im, (max(im.shape[1] // k, 1), max(im.shape[0] // k, 1)),
        interpolation=cv2.INTER_AREA)
    f = lambda x, g: cv2.GaussianBlur(x, (0, 0), g, borderType=cv2.BORDER_REFLECT) if g >= .08 else x
    b = f(a, s[0] / k) if np.ptp(s) < 1e-9 else np.dstack([f(a[..., c], s[c] / k) for c in range(3)])
    return b if k == 1 else cv2.resize(b, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_LINEAR)


def _hole(um, blur):
    """how much is left of the scatter of single pixels when one looks through a round hole of 48 micrometres (a data
    sheet does that)"""
    if um > 40:
        return um / math.sqrt(math.pi * 24 ** 2)
    r = 24 / um
    k = int(math.ceil(r + 4 * blur + 1))
    q = (np.arange(-(2 * k + 1) * 8, (2 * k + 1) * 8) + .5) / 16
    X, Y = np.meshgrid(q, q)
    K = (X ** 2 + Y ** 2 < r * r).astype(np.float32).reshape(2 * k + 1, 16, 2 * k + 1, 16).mean((1, 3))
    K /= K.sum()
    K = cv2.GaussianBlur(K, (0, 0), blur, borderType=cv2.BORDER_CONSTANT) if blur > .08 else K
    return math.sqrt(float((K ** 2).sum()))


def white_of(T, lo=-14., hi=10.):
    """from the table that record.py keeps (light -> what Blender would show): which light comes out as a neutral
    middle grey, so also the scene's white balance and exposure"""
    from scipy.ndimage import map_coordinates
    n = T.shape[0]
    want = np.full(3, .4605)
    x = np.full(3, math.log2(.18))
    f = lambda x: np.array([map_coordinates(T[..., c], [[(v - lo) / (hi - lo) * (n - 1)] for v in x], order=1,
                mode='nearest')[0] for c in range(3)])
    g = np.linspace(lo, hi, 600)
    x[:] = np.interp(.4605, [f(np.full(3, v)).mean() for v in g], g)
    for _ in range(30):  # Newton
        y = f(x)
        J = np.stack([(f(x + np.eye(3)[k] * .05) - y) / .05 for k in range(3)], 1)
        d = np.linalg.lstsq(J, want - y, rcond=None)[0]
        x = x + np.clip(d, -1, 1)
        if np.abs(d).max() < 1e-4:
            break
    return 2. ** x


class Film:
    def __init__(s, film='250d', paper='2383', wide=52.6, room=.85, tint=.25, grain=.4, halo=1., soft=1., edge=1.,
        over=0., ev=0., colour=.9, white=None, seed=12, table=49, light=None):
        """white: the light (linear, r g b) that shall come out as a neutral middle grey; without it: .184 of every
        colour"""
        s.film, s.paper = FILMS.get(film, film), PRINTS.get(paper, paper) if paper else None
        s.wide, s.room, s.tint, s.grain = wide, room, tint, grain
        s.halo, s.soft, s.edge, s.over, s.ev = halo, soft, edge, over, ev
        F = S.stock(s.film)
        s.pos = F['info']['type'] == 'positive'
        if s.pos:
            s.paper = None
        T = S.tables()
        sp = T['space']['sRGB']
        ref = S.white(T['light'][F['info']['reference_illuminant']])
        w = np.full(3, S.GREY) if white is None else np.asarray(white, float)
        xyz = sp['matrix_RGB_to_XYZ'] @ w
        s.gain = S.GREY / xyz[1] * 2 ** (ev + over)
        s.M = (S.adapt(xyz[:2] / xyz.sum(), ref, 'cat16') @ sp['matrix_RGB_to_XYZ'] * s.gain).astype(np.float64)
        s.T = _exposure(s.film)
        s.lo, s.hi = -4.5, 4.5
        g = np.linspace(s.lo, s.hi, 8193)
        s.st = 8192 / (s.hi - s.lo)
        G3 = np.repeat(g[:, None], 3, 1)
        s.K = S.coupler_matrix(s.film).astype(np.float64)
        s.C = S.interp3(G3, F['loge'], S.curves(s.film)).astype(np.float32)
        s.C0 = S.interp3(G3, F['loge'], S.before_couplers(s.film)).astype(np.float32)
        s.top = np.nanmax(S.curves(s.film), 0).astype(np.float64)
        s.a0, s.a1 = -.12, float(s.top.max()) + .12
        s.L = _seen(s.film, s.paper, s.a0, s.a1, table, over, room, tint, colour, light)
        r = RMS.get(s.film)
        r = np.array(r if r else RMS['kodak_vision3_250d']) * (1 if r else LOOSE.get(s.film, .9))
        x = np.linspace(0, 2.5, 64)
        s.R = np.stack([np.interp(x, np.r_[0, AT], np.r_[r[c][0] * .75, r[c]]) for c in range(3)],
            -1).astype(np.float32) / 1000
        s.g = np.random.default_rng(seed)
        s.sheets = {}

    def sheet(s, w):
        """grain is made once, eight sheets of it, and laid on shifted and turned: new in every picture. Strength: the
        same scatter through a hole of 48 micrometres as on the data sheet"""
        if w not in s.sheets:
            um = s.wide * 1000 / w
            b = min(max(3.4 / um, 0), 2.)
            k = 1 / _hole(um, b)
            out = []
            g = np.random.default_rng(77)
            for _ in range(8):
                # dye clouds and the printer's lens: 3.4 micrometres of softness
                n = g.standard_normal((1187, 1621, 3), np.float32)
                n = cv2.GaussianBlur(np.pad(n, ((9, 9), (9, 9), (0, 0)), 'wrap'), (0, 0), b)[9:-9,
                    9:-9] if b > .08 else n
                out.append((n * k).astype(np.float32))
            s.sheets[w] = out
        return s.sheets[w]

    def __call__(s, im, frame=None):
        """linear light (h, w, 3) float32 -> picture for the screen, 0..1"""
        im = np.ascontiguousarray(im, np.float32)
        h, w = im.shape[:2]
        um = s.wide * 1000 / w
        e = layers(im, s.M, s.T)
        F = S.stock(s.film)['info']
        g = np.random.default_rng((s.g.integers(1 << 30) if frame is None else 1000 + int(frame),))
        if s.soft and um < 60:  # light that is scattered in the layers themselves
            core, tail, wt = np.array([2.2, 2.0, 1.6]) / um, np.array([9.3, 9.7, 9.1]) / um, np.array([.78, .65, .67],
                np.float32) * s.soft
            t = sum(a * soft(e, tail * r) for a, r in FINE)
            e = e * (1 - s.soft) + soft(e, core) * (s.soft - wt) + t.astype(np.float32) * wt
        if s.halo:
            a = np.array(HALO[F['antihalation']], np.float32) * s.halo
            c = (50 if F['use'] == 'cine' else 65) / um
            b = sum(v / 1.75 * soft(e, c * math.sqrt(k)) for k, v in ((1, 1.), (2, .5), (3, .25)))
            e = (e + a * b.astype(np.float32)) / (1 + a)
        e = np.ascontiguousarray(e, np.float32)
        q = first(e, s.C, s.K, s.lo, s.st, s.top, s.pos)
        if s.edge:
            r = .94 * soft(q, 20 / um) + .06 * sum(a * soft(q, 200 / um * v) for a, v in FINE)
            q = (q * (1 - s.edge) + r * s.edge).astype(np.float32)
        G = s.sheet(w)[g.integers(8)] if s.grain else np.zeros((2, 2, 3), np.float32)
        return last(e, np.ascontiguousarray(q, np.float32), s.C0, s.lo, s.st, G, s.R, float(s.grain),
            int(g.integers(4000)) + 100000, int(g.integers(4000)) + 100000,
            np.array([g.choice((-1, 1)), g.choice((-1, 1))]), s.a0, s.a1, s.L)

    def say(s):
        return '%s%s, picture %g mm wide on the film' % (S.stock(s.film)['info']['name'],
            ' printed on ' + S.stock(s.paper)['info']['name'] if s.paper else ' (slide)', s.wide)


@functools.lru_cache(None)
def _exposure(film, n=768):
    g = np.linspace(0, 1, n)
    return S.look_up(S.exposure_table(film), np.stack(np.meshgrid(g, g, indexing='ij'), -1)).astype(np.float32)


@functools.lru_cache(None)
def _seen(film, paper, a0, a1, n, over, room, tint, colour, light):
    """every mixture of the three dyes of the negative -> what stands on the screen in the end"""
    name = paper or film
    T = S.tables()
    L = T['light'][S.stock(name)['info']['viewing_illuminant']]
    sp = T['space']['sRGB']
    M = (sp['matrix_XYZ_to_RGB'] @ S.adapt(S.white(L), sp['whitepoint_xy'])).T
    Y = np.array([.2126, .7152, .0722])
    grey = None
    def light_of(d, stops):
        if paper:
            d = S.interp3(S.onto_print(d, film, paper, ev=over, stops=stops), S.stock(paper)['loge'],
                S.print_curves(paper))
        return S.look_at(d, name) @ M
    def screen(d, stops):
        rgb = light_of(d, stops)
        if grey is not None and tint < 1:
            y = np.clip(rgb @ Y, grey[0][0], None)
            rgb = rgb * np.stack([np.interp(np.log(y), np.log(grey[0]), grey[1][:, c]) for c in range(3)],
                -1) ** (tint - 1)
        if colour != 1:
            q = S.lab_of(rgb @ sp['matrix_RGB_to_XYZ'].T)
            q[:, 1:] *= colour
            rgb = S.of_lab(q) @ sp['matrix_XYZ_to_RGB'].T
        # a screen in a lit room is steered with less contrast than a projector in the dark (2.2 instead of 2.6), each
        # colour by itself
        return np.clip(S.into_screen(rgb * fix, 'sRGB', light), 0, 1) ** room
    dyes = lambda ev: S.develop(
        np.log10(
            np.maximum(S.expose(np.repeat(np.atleast_1d(S.GREY * 2. ** (np.asarray(ev, float) + over))[:, None], 3,
                    1), film), 1e-10)), film)
    stops = 0.
    fix = np.ones(3)
    C = dyes(0.)
    if paper:  # the laboratory exposes the print until the grey card looks like a grey card
        lo, hi = -2., 2.
        for _ in range(24):
            stops = (lo + hi) / 2
            lo, hi = (stops, hi) if float(screen(C, stops)[0] @ Y) < .19 else (lo, stops)
    # which colour the film gives to grey things, dark and bright
    q = light_of(dyes(np.linspace(-9, 9, 145)), stops)
    y = np.maximum.accumulate(q @ Y)
    keep = np.r_[True, np.diff(y) > 1e-7]
    grey = (y[keep], (q / (q @ Y)[:, None])[keep])
    # the last hundredth, with the finest filters
    q = screen(C, stops)[0]
    fix = (q @ Y / q) ** (1 / room)
    g = np.linspace(a0, a1, n)
    d = np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(-1, 3)
    return S.srgb(screen(d, stops)).reshape(n, n, n, 3).astype(np.float32)


def options(P):
    for k, v in (('--film', '250d'), ('--print', '2383')):
        P.add_argument(k, default=v, dest={'--print': 'paper'}.get(k, k[2:]))
    for k, v in (('--wide', 52.6), ('--room', .85), ('--tint', .25), ('--grain', .4), ('--halo', 1.), ('--soft', 1.),
        ('--edge', 1.), ('--over', 0.), ('--colour', .9)):
        P.add_argument(k, type=float, default=v)


def read_light(folder, f):
    import OpenEXR
    with OpenEXR.File(os.path.join(folder, 'f%04d.exr' % f)) as q:
        for part in q.parts:
            for n, c in part.channels.items():
                a = np.asarray(c.pixels)
                if a.ndim == 3 and 'Combined' in n:
                    return np.nan_to_num(a[..., :3].astype(np.float32), nan=0, posinf=6e4, neginf=0)
    raise SystemExit('no light in the picture')


if __name__ == '__main__':
    import argparse
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    P.add_argument('what', choices=('names', 'choose', 'one', 'cube'))
    P.add_argument('files', nargs='*')
    options(P)
    P.add_argument('--films', default='now,250d,50d,500t,verita,portra400')
    P.add_argument('--ev', type=float, default=0.)
    P.add_argument('--crop')
    P.add_argument('--size', type=int, default=65)
    P.add_argument('--threads', type=int, default=6)
    A = P.parse_args()
    set_num_threads(min(A.threads, get_num_threads()))
    cv2.setNumThreads(A.threads)
    kw = dict(paper=A.paper, wide=A.wide, room=A.room, tint=A.tint, grain=A.grain, halo=A.halo, soft=A.soft,
        edge=A.edge, over=A.over, ev=A.ev, colour=A.colour)
    if A.what == 'names':
        [print('%-11s %s' % (k, S.stock(v)['info']['name'] if v else 'nothing: the film itself is looked at'))
            for d in (FILMS, PRINTS) for k, v in d.items()]
    elif A.what == 'one':
        os.environ['OPENCV_IO_ENABLE_OPENEXR'] = '1'
        im = cv2.imread(A.files[0], cv2.IMREAD_UNCHANGED)[..., 2::-1].astype(np.float32)
        F = Film(A.film, **kw)
        print(F.say())
        cv2.imwrite(A.files[1], (np.clip(F(im, 1), 0, 1) * 65535 + .5).astype(np.uint16)[..., ::-1])
    elif A.what == 'cube':
        F = Film(A.film, **dict(kw, grain=0, halo=0, soft=0, edge=0))
        n = A.size
        g = S.GREY * 2 ** np.linspace(-10, 8, n)
        d = np.stack(np.meshgrid(g, g, g, indexing='ij'), -1).reshape(n, n * n, 3).astype(np.float32)
        o = np.clip(F(d), 0, 1).reshape(n, n, n, 3)
        with open(A.files[0], 'w') as h:
            h.write('# %s. Input: (log2(light / .184) + 10) / 18, linear Rec.709 light; output: sRGB values\n'
                '# Derived from spektrafilm by Andrea Volpato, https://github.com/andreavolpato/spektrafilm\n'
                '# Licensed CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/ (keep these lines). '
                'Turned into a table by the Real Movie Kit\n'
                'TITLE "%s"\nLUT_3D_SIZE %d\n' % (F.say(), A.film + ' ' + A.paper, n))
            [h.write('%.6f %.6f %.6f\n' % tuple(o[r, gg, b])) for b in range(n) for gg in range(n) for r in range(n)]
        print(A.files[0], F.say())
    else:
        import develop
        im = read_light(A.files[0], int(A.files[1]))
        T = np.load(os.path.join(A.files[0], 'look.npy'))
        W = white_of(T)
        out = []
        crop = [int(v) for v in A.crop.split(',')] if A.crop else None
        for n in A.films.split(','):
            o = develop.table(im, T, A.ev) if n == 'now' else Film(n, white=W,
                **dict(kw,
                    paper=None if n in ('ektachrome', 'kodachrome', 'provia',
                        'velvia') else 'endura' if n.startswith(('portra', 'gold', 'ektar', 'ultra'))
                    and A.paper == '2383' else A.paper))(im, 1)
            o = (np.clip(o, 0, 1) * 255 + .5).astype(np.uint8)[..., ::-1]
            if crop:
                o = o[crop[1]:crop[1] + crop[3], crop[0]:crop[0] + crop[2]]
            else:
                o = cv2.resize(o, (960, round(960 * o.shape[0] / o.shape[1])), interpolation=cv2.INTER_AREA)
            o = o.copy()
            cv2.rectangle(o, (0, 0), (16 + 13 * len(n), 34), (0, 0, 0), -1)
            cv2.putText(o, n, (8, 25), cv2.FONT_HERSHEY_SIMPLEX, .75, (255, 255, 255), 2, cv2.LINE_AA)
            out.append(o)
        k = 1 if len(out) < 2 else 2
        out += [np.zeros_like(out[0])] * (-len(out) % k)
        cv2.imwrite(A.files[2], np.vstack([np.hstack(out[i:i + k]) for i in range(0, len(out), k)]),
            [cv2.IMWRITE_JPEG_QUALITY, 92])
        print(A.files[2], 'white', np.round(W, 4))
