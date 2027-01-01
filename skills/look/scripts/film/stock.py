"""Computes what a colour film does to light, step by step as in the laboratory; exact and slow, the fast way is
`film`.

The chain: light, spectrum, three layers of the negative, dyes (with the couplers that hold each other back), lamp of
the printer through the orange negative, three layers of the print, dyes, projector lamp, eye, screen. Every curve and
every dye comes from the makers' data sheets, collected by Andrea Volpato.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, stock as S         # KIT = folder of this kit
    S.whole(rgb, "kodak_vision3_250d", "kodak_2383")      # linear light, a grey card = .184 -> values for the screen
    S.names()                                             # all profiles

numpy and scipy only. The test compares with the numbers of the original program: largest difference .00002 in five
cases.
"""

# GPL-3.0 (LICENSE-GPL-3.0.txt and NOTICE.md beside this file). Own Python after SOLBE by shibten (Swift, GPL-3.0,
# https://github.com/shibten/SOLBE) and spektrafilm 0.3.3 by Andrea Volpato (Python, GPL-3.0,
# https://github.com/andreavolpato/spektrafilm).

# kit: runs=module-python needs=film-profiles card=no test=test_film from=spektrafilm,solbe

import os, json, struct, functools
import numpy as np
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

GREY = .184  # a grey card, what the meter aims at


def data(*name):
    """a file of the download film-profiles; if it is missing, the error says how to get it"""
    return moviekit.store('film-profiles', 'data', *name)


@functools.lru_cache(None)
def tables():
    t = json.load(open(data('spectral_tables.json'), encoding='utf-8'))
    q = {'wl': np.array(t['wavelengths']), 'cmf': np.array(t['cmfs_cie1931_2deg']),
        'light': {k: np.array(v) for k, v in t['illuminants'].items()},
        'space': {k: {a: np.array(b) for a, b in v.items() if a != 'whitepoint_name'}
            for k, v in t['color_spaces'].items()}}
    b = open(data('hanatos2025_spectra.bin'), 'rb').read()
    assert b[:4] == b'HS25'
    w, h, c = struct.unpack('<III', b[4:16])
    q['spectra'] = np.frombuffer(b, '<f2', offset=16).reshape(w, h, c).astype(np.float64)
    q['neutral'] = json.load(open(data('neutral_print_filters.json'), encoding='utf-8'))
    return q


@functools.lru_cache(None)
def stock(name):
    j = json.load(open(data('profiles', name + '.json'), encoding='utf-8'))
    f = lambda v: np.array(json.loads(json.dumps(v).replace('null', 'NaN')), float)
    d = j['data']
    return dict(info=j['info'], sens=np.nan_to_num(10 ** f(d['log_sensitivity'])),
        window=f(d['hanatos2025_adaptation_window_params']), surface=f(d['hanatos2025_adaptation_surface_params']),
        dye=f(d['channel_density']), base=f(d['base_density']), loge=f(d['log_exposure']),
        curves=f(d['density_curves']), layers=f(d['density_curves_layers']),
        model={k: f(d['density_curves_model'][k]) for k in ('centers', 'amplitudes', 'sigmas')})


def names():
    return sorted(p[:-5] for p in os.listdir(data('profiles')) if p.endswith('.json'))


# ---- colour spaces
CAT = {'cat02': np.array([[.7328, .4296, -.1624], [-.7036, 1.6975, .0061], [.0030, .0136, .9834]]),
    'cat16': np.array([[.401288, .650173, -.051461], [-.250268, 1.204414, .045854], [-.002079, .048952, .953127]])}
xy_xyz = lambda xy: np.array([xy[0] / xy[1], 1., (1 - xy[0] - xy[1]) / xy[1]])


def adapt(a, b, kind='cat02'):
    """matrix that makes the white a (x, y) look like the white b"""
    if np.hypot(*(np.asarray(a) - np.asarray(b))) < 1e-15:
        return np.eye(3)
    m = CAT[kind]
    return np.linalg.inv(m) @ np.diag((m @ xy_xyz(b)) / (m @ xy_xyz(a))) @ m


def white(light):
    v = tables()['cmf'].T @ light
    return v[:2] / v.sum()


def srgb(x):
    return np.where(x <= .0031308, x * 12.92, 1.055 * np.sign(x) * np.abs(x) ** (1 / 2.4) - .055)


def unsrgb(x):
    return np.where(x <= .0031308 * 12.92, x / 12.92, ((np.maximum(x, 0) + .055) / 1.055) ** 2.4)


# ---- colours that no screen or no eye knows are pulled in softly
def knee(d, t, lim, p):
    x = np.maximum(d - t, 0) / (lim - t)
    return np.where(d > t, t + (lim - t) * x / (1 + x ** p) ** (1 / p), d)


OK1 = np.array([[.8189330101, .3618667424, -.1288597137], [.0329845436, .9293118715, .0361456387],
        [.0482003018, .2643662691, .633851707]])
OK2 = np.array([[.2104542553, .793617785, -.0040720468], [1.9779984951, -2.428592205, .4505937099],
        [.0259040371, .7827717662, -.808675766]])
OK1i, OK2i = np.linalg.inv(OK1), np.linalg.inv(OK2)
lab_of = lambda xyz: np.cbrt(xyz @ OK1.T) @ OK2.T
of_lab = lambda lab: (lab @ OK2i.T) ** 3 @ OK1i.T


@functools.lru_cache(None)
def most_chroma(space='sRGB', nl=64, nh=720):
    """how colourful a screen can be at each lightness and hue (table)"""
    L = np.linspace(.02, 1, nl)[:, None]
    h = -np.pi + np.arange(nh) * 2 * np.pi / nh
    lo = np.zeros((nl, nh))
    hi = np.full((nl, nh), .5)
    M = tables()['space'][space]['matrix_XYZ_to_RGB']
    for _ in range(18):
        mid = (lo + hi) / 2
        rgb = of_lab(np.stack([np.broadcast_to(L, mid.shape), mid * np.cos(h), mid * np.sin(h)], -1)) @ M.T
        ok = ((rgb >= -1e-6) & (rgb <= 1 + 1e-6)).all(-1)
        lo = np.where(ok, mid, lo)
        hi = np.where(ok, hi, mid)
    return lo


def into_screen(rgb, space='sRGB', light=(.7, 1., 2.2), k=(0., 1., 6.)):
    """linear screen colours, some outside 0..1 -> all inside, same hue. light: how the brightest places are bent (None
    = not)"""
    S = tables()['space'][space]
    T = most_chroma(space)
    lab = lab_of(rgb @ S['matrix_RGB_to_XYZ'].T)
    L = lab[..., 0]
    if light is not None:
        L = knee(L, *light)
    C = np.hypot(lab[..., 1], lab[..., 2])
    h = np.arctan2(lab[..., 2], lab[..., 1])
    nl, nh = T.shape
    hi = (h + np.pi) / (2 * np.pi) * nh
    h0 = np.floor(hi).astype(int)
    hf = hi - h0
    li = (np.clip(L, .02, 1) - .02) / .98 * (nl - 1)
    l0 = np.clip(np.floor(li).astype(int), 0, nl - 2)
    lf = li - l0
    a, b = h0 % nh, (h0 + 1) % nh
    m = np.maximum(T[l0, a] * (1 - lf) * (1 - hf) + T[l0, b] * (1 - lf) * hf + T[l0 + 1,
            a] * lf * (1 - hf) + T[l0 + 1, b] * lf * hf, 1e-9)
    c = knee(C / m, *k) * m
    return of_lab(np.stack([L, c * np.cos(h), c * np.sin(h)], -1)) @ S['matrix_XYZ_to_RGB'].T


# ---- 1. light -> exposure of the three layers
def tri_quad(p):
    return np.stack([np.clip((1 - p[..., 0]) ** 2, 0, 1),
            np.clip(p[..., 1] / np.maximum(1 - p[..., 0], 1e-10), 0, 1)], -1)


def quad_tri(q):
    s = np.sqrt(np.maximum(q[..., 0], 0))
    return np.stack([1 - s, q[..., 1] * s], -1)


@functools.lru_cache(None)
def edge_of_eye():
    c = tables()['cmf'][:65]
    p = c[:, :2] / np.maximum(c.sum(1, keepdims=True), 1e-12)
    return np.vstack([p, p[:1]])


def into_eye(xy, w, k=(0., 1., 6.)):
    """impossible colours of a strong lamp back into what the eye can see, on the line to white"""
    P = edge_of_eye()
    d = xy - w
    dist = np.hypot(d[..., 0], d[..., 1])
    u = d / np.maximum(dist, 1e-12)[..., None]
    best = np.full(dist.shape, np.inf)
    for a, b in zip(P[:-1], P[1:]):
        e = b - a
        o = w - a
        den = u[..., 0] * e[1] - u[..., 1] * e[0]
        ok = np.abs(den) > 1e-12
        q = np.where(ok, den, 1)
        t = (-o[0] * e[1] + o[1] * e[0]) / q
        s = (-o[0] * u[..., 1] + o[1] * u[..., 0]) / q
        best = np.where(ok & (t > 1e-9) & (s >= 0) & (s <= 1) & (t < best), t, best)
    return np.where((dist < 1e-9)[..., None], xy,
        w + u * (knee(dist / np.maximum(best, 1e-12), *k) * best)[..., None])


@functools.lru_cache(None)
def exposure_table(film, surface=True):
    """for every colour (as a square table) how strongly it exposes the three layers. surface = the profile's
    correction for strong colours (measured on real surfaces: skin, leaves, paints)"""
    from scipy.special import erf
    from scipy.ndimage import map_coordinates
    T, F = tables(), stock(film)
    wl, L = T['wl'], T['light'][F['info']['reference_illuminant']]
    s = F['sens']
    p = F['window']
    if len(p) and np.isfinite(p).all():
        if len(p) >= 8:
            raise SystemExit('profile with an unknown window: ' + film)
        r2 = np.sqrt(2)
        win = (.5 * (1 + erf((wl - p[0]) / (p[1] * r2))) * .5 * (1 - erf((wl - p[2]) / (p[3] * r2))))[:, None]
        s = s * win / ((s * L[:, None] * win).sum(0) / (s * L[:, None]).sum(0))
    A = T['spectra'] @ s
    n = A.shape[0]
    w = white(L)
    g = np.stack(np.meshgrid(np.arange(n) / (n - 1), np.arange(n) / (n - 1), indexing='ij'), -1)
    S = F['surface']
    if S.size and surface:
        c0 = tri_quad(w)
        for c in range(3):
            q = S[c]
            tc = g
            if len(q) >= 16:
                xy = quad_tri(g)
                d = xy - w
                tc = tri_quad(w + d / (1 + q[-1] * np.hypot(d[..., 0], d[..., 1]))[..., None])
                q = q[:-1]
            x, y = tc[..., 0] - c0[0], tc[..., 1] - c0[1]
            z = q[1] * x + q[2] * y + q[3] * x * x + q[4] * y * y + q[5] * x * y + q[6] * x ** 3 + q[7] * y ** 3 + q[
                8] * x * x * y + q[9] * x * y * y + q[10] * x ** 4 + q[11] * y ** 4 + q[12] * x ** 3 * y + q[
                13] * x * x * y * y + q[14] * x * y ** 3
            A[..., c] *= 2 ** (z / np.sqrt(1 + (z / 2) ** 2))
    q = tri_quad(into_eye(quad_tri(g), w)) * (n - 1)
    return np.stack([map_coordinates(A[..., c], [q[..., 0], q[..., 1]], order=1, mode='nearest') for c in range(3)],
        -1)


def _mitchell(t):
    x = np.abs(t)
    return np.where(x < 1, (7 * x ** 3 - 12 * x ** 2 + 16 / 3) / 6,
        np.where(x < 2, (-7 / 3 * x ** 3 + 12 * x ** 2 - 20 * x + 32 / 3) / 6, 0))


def look_up(A, u):
    """smooth look into the square table"""
    n = A.shape[0]
    p = np.clip(u * (n - 1), 0, n - 1)
    b = np.minimum(np.floor(p).astype(int), n - 2)
    f = p - b
    out = 0
    tot = 0
    fold = lambda i: np.where(i < 0, -i, np.where(i >= n, 2 * (n - 1) - i, i))
    for i in range(4):
        for j in range(4):
            w = _mitchell(f[..., 0] + 1 - i) * _mitchell(f[..., 1] + 1 - j)
            tot = tot + w
            out = out + w[..., None] * A[fold(b[..., 0] - 1 + i), fold(b[..., 1] - 1 + j)]
    return out / tot[..., None]


def expose(rgb, film, space='sRGB', surface=True):
    """linear light (a grey card = .184) -> exposure of the red, green and blue layer"""
    T = tables()
    S = T['space'][space]
    w = white(T['light'][stock(film)['info']['reference_illuminant']])
    xyz = np.asarray(rgb, float) @ (adapt(S['whitepoint_xy'], w, 'cat16') @ S['matrix_RGB_to_XYZ']).T
    b = xyz.sum(-1)
    q = xyz[..., :2] / np.maximum(b, 1e-10)[..., None]
    return look_up(exposure_table(film, surface), tri_quad(q)) * b[..., None]


# ---- 2. exposure -> dyes of the negative
COUPLERS = {'negative': ((.336, .319, .273), (.353, .302), (.154, .353), (.168, .226)),
    'positive': ((.12, .08, .06), (.12, .06), (.08, .06), (.06, .06)),
    'fujifilm_velvia_100': ((.108, .072, .054), (.108, .054), (.072, .054), (.054, .054)),
    'fujifilm_provia_100f': ((.156, .104, .078), (.156, .078), (.104, .078), (.078, .078))}


def curves(film):
    F = stock(film)
    return F['curves'] - np.nanmin(F['curves'], 0)


def coupler_matrix(film, amount=1.):
    a, r, g, b = COUPLERS.get(film) or COUPLERS[stock(film)['info']['type']]
    return amount * np.array([[a[0], r[0], r[1]], [g[0], a[1], g[1]], [b[0], b[1], a[2]]])


def interp3(x, xp, fp):
    return np.stack([np.interp(x[..., c], xp if xp.ndim == 1 else xp[:, c], fp[:, c]) for c in range(3)], -1)


def before_couplers(film, amount=1.):
    """the curves the film would have if its couplers did not hold each other back"""
    F, C = stock(film), curves(film)
    pos = F['info']['type'] == 'positive'
    M = coupler_matrix(film, amount)
    le = F['loge']
    x = le[:, None] - ((np.nanmax(C, 0) - C) if pos else C) @ M
    sg = -1 if pos else 1
    return np.stack([sg * np.interp(le, x[:, c], sg * C[:, c]) for c in range(3)], -1)


def develop(loge, film, amount=1., spread=None):
    """log10 exposure -> amount of the three dyes. spread(correction) = what the couplers do when they wander into the
    neighbourhood (film.py)"""
    F, C = stock(film), curves(film)
    pos = F['info']['type'] == 'positive'
    d = interp3(loge, F['loge'], C)
    if not amount:
        return d
    q = ((np.nanmax(C, 0) - d) if pos else d) @ coupler_matrix(film, amount)
    return interp3(loge - (spread(q) if spread else q), F['loge'], before_couplers(film, amount))


# ---- 3. through the negative onto the print
@functools.lru_cache(None)
def printer_lamp(film, paper, dm=0., dy=0., lamp='TH-KG3'):
    """lamp of the printer behind its colour filters; dm, dy: turn the magenta and yellow filter (in the laboratory's
    units, 100 = a tenth of the light)"""
    from scipy.special import erf
    T = tables()
    wl = T['wl']
    c = T['neutral'][paper][lamp][film]
    c = (c[0], c[1] + dm, c[2] + dy)
    F = np.stack([.5 * -erf((wl - 607) / 8) + .5,
            .5 * np.where(wl <= 550, -erf((wl - 500) / 8), erf((wl - 610) / 8)) + .5, .5 * erf((wl - 516) / 12) + .5],
        -1)
    t = 1 - 10 ** (-np.array(c) / 100)
    return T['light'][lamp] * (1 - (1 - F) * t).prod(1)


def through(dye, film):
    F = stock(film)
    return np.nan_to_num(10 ** -(dye @ F['dye'].T + F['base']))


def grey_dyes(film, ev=0.):
    """dyes of a grey card, without couplers: what the printer is set to"""
    F = stock(film)
    return interp3(np.log10(expose(np.full((1, 3), GREY * 2 ** ev), film) + 1e-10), F['loge'], F['curves'])


def onto_print(dye, film, paper, ev=0., stops=0., dm=0., dy=0.):
    """dyes of the negative -> log10 exposure of the print. ev = how far the negative was overexposed (the printer
    makes up for it), stops = the print brighter (+) or darker (-)"""
    Q = printer_lamp(film, paper, dm, dy)[:, None] * stock(paper)['sens']
    r = np.maximum(through(grey_dyes(film, ev), film) @ Q, 1e-10)
    return np.log10(np.maximum(through(dye, film) @ Q, 0) / np.exp(np.log(r).mean()) * 2 ** -stops + 1e-10)


@functools.lru_cache(None)
def print_curves(paper, gamma=1.):
    from scipy.special import erfc
    P = stock(paper)
    m, sg = P['model'], (-1 if P['info']['type'] == 'positive' else 1)
    x = P['loge'] * gamma
    return np.stack(
        [sum(a * .5 * erfc(-sg * (x - c) / s / np.sqrt(2)) for c, a, s in zip(m['centers'][k], m['amplitudes'][k],
                    m['sigmas'][k])) for k in range(3)], -1)


# ---- 4. the print, or the film itself, seen in the light of the projector
def look_at(dye, name):
    """dyes -> X, Y, Z as the eye sees them (Y = 1: the bare lamp)"""
    T = tables()
    L = T['light'][stock(name)['info']['viewing_illuminant']]
    return through(dye, name) @ (L[:, None] * T['cmf']) / (L @ T['cmf'][:, 1])


def to_screen(xyz, name, space='sRGB', light=(.7, 1., 2.2)):
    T = tables()
    S = T['space'][space]
    M = S['matrix_XYZ_to_RGB'] @ adapt(white(T['light'][stock(name)['info']['viewing_illuminant']]),
        S['whitepoint_xy'])
    return into_screen(xyz @ M.T, space, light)


def whole(rgb, film='kodak_vision3_250d', paper='kodak_2383', space='sRGB', out='sRGB', light=(.7, 1., 2.2),
    amount=1.):
    """a picture through the whole chain, exact, without halo and grain. Linear in, values for the screen out"""
    d = develop(np.log10(np.maximum(expose(rgb, film, space), 0) + 1e-10), film, amount)
    last = film
    if paper:
        d = interp3(onto_print(d, film, paper), stock(paper)['loge'], print_curves(paper))
        last = paper
    return srgb(to_screen(look_at(d, last), last, out, light))
