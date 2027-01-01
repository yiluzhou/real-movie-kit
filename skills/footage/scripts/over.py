"""Learns the light from a clip and lays the rendered 3D things over it with shadow and grain, steps 4, 6 and 8.

    python kit.py run over env PLACE.json ENV.exr [--far 3] [--bright 6]
          what the film has seen of the place, sewn together all around (360 degrees): the soft light of the place and
          the reflections in metal and glass. What was never filmed is filled softly; it says how much was filmed
          --far     how far away the things around usually are, metres
          --bright  how much brighter than white the burnt-out places (window, lamp, sky) really are
    python kit.py run over learn PLACE.json FOLDER LIGHT.json --frame 100 --lit u,v,w,h --shade u,v,w,h
                                 [--z .78 | --plane nx,ny,nz,d] [--once] [--neutral]
          after shot.light() and shot.grey(): compares two patches of ONE material of the film, in the sun and in the
          shade, with the same surface in the grey pictures: how strong and which colour the sun is, how strong the soft
          light is. No sun: only --shade
          --z, --plane  the height of the floor or table, or the wall (printed by place wall), on which the patches lie:
                        then both are followed through the whole clip, and a passing cloud or a phone that changes its
                        exposure is learned too (--once: only this picture)
          --neutral     this material has no colour of its own (asphalt, concrete, white or grey paint): then the COLOUR
                        of the soft light is learned too. Needed when the clip has seen little of the sky or the room,
                        otherwise a grey thing comes out tan
    python kit.py run over lay PLACE.json FOLDER OUT.mp4 [--still 120 OUT.png] [--frames 1-240] [--width 1920]
                               [--crf 14] [--soft .6] [--grain 1] [--gain 1] [--twice LIGHT.json]
                               [--haze .12 --haze_at u,v,w,h]
          FOLDER = what shot.render() wrote. Shadows darken the film, the 3D things cover it, bent like the lens, with
          the grain of the film. The sound of the clip is kept. Begin with --still
          --soft    blurs the laid-in thing (pixels) when it is crisper than the film
          --grain   .2 when it looks speckled like a sponge: a clip full of fine detail hides its true grain
          --haze    foggy city, wide valley: the share of haze in front of the thing; --haze_at = a far, hazy place of
                    the film that shows its colour
          --twice   our shadow falls onto ground where cars, trees or people throw shadows of their own: what lies in
                    the shade already is not darkened a second time. Only if --lit and --shade of learn lay on this same
                    kind of ground

Pixels as follow used them. Everything is added as light, not as picture values. About 1 s a picture at 1080p, processor
only. Look at a piece at full size: edge, grain, darkness of the new shadow against a real one beside it.
"""

# kit: runs=python card=no test=test_footage from=blender-anything

import sys, os, json, math, argparse, subprocess
import numpy as np, cv2, OpenEXR

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

from camfile import Cam
from follow import pictures
Y = np.float32([.2126, .7152, .0722])
L = lambda s: [float(q) for q in s.split(',')]
lin = lambda d: np.where(d <= .04045, d / 12.92, ((np.maximum(d, 0) + .055) / 1.055) ** 2.4).astype(np.float32)
dis = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-8) ** (1 / 2.4) - .055).astype(np.float32)


def exr(path):
    """{layer: (h, w, c) float32}, R G B (A)"""
    with OpenEXR.File(path) as f:
        out = {}
        for part in f.parts:
            for n, c in part.channels.items():
                a = np.asarray(c.pixels, np.float32)
                if a.ndim == 3:
                    out[n] = a
                else:
                    q, _, k = n.rpartition('.')
                    out.setdefault(q or 'image', {})[k] = a
        return {q: v if isinstance(v, np.ndarray) else np.stack([v[k] for k in 'RGBA' if k in v] or list(v.values()),
                -1) for q, v in out.items()}


def layer(E, *names):
    return next((v for k, v in E.items() for n in names if k.split('.')[-1] == n), None)


def film(C, k, width=None):
    """picture k (0 = first solved) as amounts of light, R G B"""
    J = C.J
    j = k + J['first']
    im = next((p for q, p in pictures(J['clip'], (j - .5) / C.fps, None, J['crop'] or None, width or C.W) if q == j),
        None)
    if im is None:
        sys.exit('no picture %d in the clip' % k)
    return lin(im[..., ::-1].astype(np.float32) / 255)


# the brightest places roll off as in a camera
def roll(y):
    return np.where(y > .7, .7 + .3 * (1 - np.exp(-(np.minimum(y, 60) - .7) / .3)), y).astype(np.float32)


def mean(im, p):
    x, y, w, h = [int(round(q)) for q in p[:4]]
    q = im[max(0, y):y + h, max(0, x):x + w].reshape(-1, 3)
    return np.median(q, 0) if len(q) > 3 else np.full(3, np.nan)


def learn(A):
    C = Cam(A.place)
    k0 = A.frame - 1
    f = film(C, k0)
    G = {}
    st = json.load(open(os.path.join(A.a, 'stage.json')))
    for n in ('env', 'sun'):
        q = os.path.join(A.a, 'grey_%s.exr' % n)
        if os.path.exists(q):
            g = layer(exr(q), 'Combined', 'image')[..., :3]
            g = cv2.resize(g, (round(st['w'] * C.W / st['W']), round(st['h'] * C.W / st['W'])),
                interpolation=cv2.INTER_LINEAR)
            G[n] = cv2.remap(g, *bend_map(C, C.W, g.shape[1], g.shape[0]), cv2.INTER_LINEAR)
    sh = mean(f, A.shade)
    e_sh = mean(G['env'], A.shade)
    if e_sh @ Y < 1e-6:
        sys.exit('grey_env.exr is black at --shade: no floor or wall of the stage lies there')
    ke = float(sh @ Y) / float(e_sh @ Y)
    tint = (sh / np.maximum(e_sh, 1e-9) / ke) if A.neutral else np.ones(3)
    sun = np.zeros(3)
    say = 'soft light x %.3f' % ke
    li = None
    if A.lit:
        li, e_li, s_li = mean(f, A.lit), mean(G['env'], A.lit), mean(G['sun'], A.lit)
        if s_li @ Y < 1e-6:
            sys.exit(
                'grey_sun.exr is black at --lit: the sun of the stage does not reach this surface. Wrong azimuth?')
        r = li / np.maximum(sh, 1e-5)
        sun = ke * tint * e_li / s_li * np.maximum(r - 1, 0)
        say += '; lit is %.2f times as bright as shade; sun %s (colour %s)' % (li @ Y / (sh @ Y), (sun @ Y).round(3),
            (sun / max(sun @ Y, 1e-9)).round(2))
        print('the material as the film shows it: %s (stage says %s)' % ((sh / ke / np.maximum(e_sh, 1e-9)).round(3),
                'x its grey'))
    print(say)
    E, S = np.full(C.n, ke), np.repeat(sun[None], C.n, 0)
    fact = ((0, 0, 1), A.z) if A.z is not None else (A.plane[:3], A.plane[3]) if A.plane else None
    if fact and not A.once:  # the two patches through the whole clip
        T = {}
        Q = {}
        for n, p in (('sh', A.shade), ('li', A.lit)):
            if p:
                T[n] = C.on(np.array(p[0] + p[2] / 2), np.array(p[1] + p[3] / 2), k0, *fact)
                Q[n] = np.full((C.n, 3), np.nan)
                T[n + 's'] = p[2:4]
        for j, im in pictures(C.J['clip'], (C.J['first'] - .5) / C.fps, None, C.J['crop'] or None, C.W):
            k = j - C.J['first']
            if k >= C.n:
                break
            if k < 0:
                continue
            d = None
            for n in Q:
                uv, z = C.project(T[n], k)
                u, v = uv[0]
                w, h = T[n + 's']
                if z[0] > 0 and w / 2 < u < C.W - w / 2 and h / 2 < v < C.H - h / 2:
                    d = lin(im[..., ::-1].astype(np.float32) / 255) if d is None else d
                    Q[n][k] = mean(d, (u - w / 2, v - h / 2, w, h))
        def calm(a):
            i = np.isfinite(a[:, 0])
            a = np.stack([np.interp(np.arange(C.n), np.arange(C.n)[i], a[i, c]) for c in range(3)],
                1) if i.any() else np.ones_like(a)
            w = 5
            b = np.pad(a, ((w, w), (0, 0)), mode='edge')
            return np.stack([np.median(np.lib.stride_tricks.sliding_window_view(b[:, c], 2 * w + 1),
                        1) for c in range(3)], 1)
        q = calm(Q['sh'])
        E = ke * (q @ Y) / (q[k0] @ Y)
        if 'li' in Q:
            r = calm(Q['li']) / np.maximum(q, 1e-5)
            S = E[:, None] * (tint * e_li / s_li)[None] * np.maximum(r - 1, 0)
        print('through the clip: soft light %.3f to %.3f, sun %.3f to %.3f' % (E.min(), E.max(), (S @ Y).min(),
                (S @ Y).max()))
    if A.neutral:
        print('soft light has the colour', tint.round(2))
    json.dump(dict(env=[round(float(q), 5) for q in E], sun=[[round(float(v), 5) for v in q] for q in S],
            tint=[round(float(v), 4) for v in tint], at=k0,
            ground=[float(li @ Y) if li is not None else None, float(sh @ Y)]), open(A.b, 'w'))
    print('->', A.b)


def bend_map(C, W, w, h):
    """for every pixel of the film (width W): where it lies in the straight render (w x h)"""
    H = round(W * C.H / C.W / 2) * 2
    k = W / C.W
    u, v = np.meshgrid((np.arange(W) + .5) / k, (np.arange(H) + .5) * C.H / H)
    x, y = C.straight((u - C.W / 2) / C.f, (C.H / 2 - v) / C.f)
    return (w / 2 + x * C.f * k - .5).astype(np.float32), (h / 2 - y * C.f * k - .5).astype(np.float32)


def noise_of(C, W):
    """how strong the grain of the film is, for six steps of brightness: spread of the finest detail in the calmest
    places. Grain is the same everywhere, detail is not: so the calmest 2 % count (20 % took the windows of a city
    for grain)"""
    S = []
    for k in np.linspace(0, C.n - 1, 7).astype(int):
        d = dis(film(C, int(k), W))
        y = d @ Y
        e = y - cv2.GaussianBlur(y, (0, 0), 1.5)
        t = 24
        H_, W_ = y.shape[0] // t, y.shape[1] // t
        q = e[:H_ * t, :W_ * t].reshape(H_, t, W_, t).swapaxes(1, 2).reshape(-1, t * t)
        m = y[:H_ * t, :W_ * t].reshape(H_, t, W_, t).swapaxes(1, 2).reshape(-1, t * t).mean(1)
        S += list(zip(m, q.std(1)))
    S = np.array(S)
    out = []
    for a in np.linspace(0, 1, 7)[:-1]:
        z = S[(S[:, 0] >= a) & (S[:, 0] < a + 1 / 6)]
        out.append(1.05 * float(np.percentile(z[:, 1], 2)) if len(z) > 40 else np.nan)
    out = np.array(out)
    i = np.isfinite(out)
    out = np.interp(np.arange(6), np.arange(6)[i], out[i]) if i.any() else np.zeros(6)
    # grain changes slowly with brightness: a step without any calm place borrows from the calmest one
    out = np.minimum(out, 1.6 * out[1:5].min())
    if out.max() > 5 / 255:
        print(
            'the film seems to have strong grain (%.1f of 255): is that grain or fine detail? Compare at full size, '
            '--grain 0.3' % (
                255 * out.max()))
    return np.minimum(out, 9 / 255)


def lay(A):
    C = Cam(A.place)
    W = int(A.width or C.W)
    H = round(W * C.H / C.W / 2) * 2
    a, _, b = (A.frames or '1-%d' % C.n).partition('-')
    F = range(int(a), int(b or a) + 1)
    g = np.random.default_rng(5)
    N = noise_of(C, W) * A.grain
    M = None
    q = None
    J = C.J
    st = json.load(open(os.path.join(A.a, 'stage.json')))
    tw = json.load(open(A.twice)) if A.twice else None
    hz = mean(film(C, A.frame - 1), A.haze_at) if A.haze and A.haze_at else None
    if tw and not tw.get('ground', [None])[0]:
        sys.exit('--twice needs a LIGHT.json that was learned with --lit and --shade')
    if A.haze and hz is None:
        sys.exit(
            '--haze needs --haze_at u,v,w,h: a far, hazy place of the film (picture --frame) that shows the colour '
            'of the haze')
    if A.still:
        F = [int(A.still[0])]
    else:
        cmd = [moviekit.tool("ffmpeg"), '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr48le', '-s',
            '%dx%d' % (W, H), '-r', '%.6f' % C.fps, '-i', '-', '-ss', '%.4f' % ((J['first'] + F[0] - 1) / C.fps),
            '-i', J['clip'], '-map',
            '0:v', '-map', '1:a?', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v',
            'libx264', '-crf', str(A.crf), '-threads', '4', '-colorspace', 'bt709', '-color_primaries', 'bt709',
            '-color_trc', 'bt709', '-c:a', 'aac', '-b:a', '256k', '-shortest', '-movflags', '+faststart', A.b]
        q = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    src = ((k - J['first'] + 1, im) for k, im in pictures(J['clip'], (J['first'] + F[0] - 1.5) / C.fps, None,
            J['crop'] or None, W))
    # only the touched piece is computed, the rest of the film stays as it is
    z = W / C.W
    R = [int(max(0, st['box'][0] * z - 8)), int(max(0, st['box'][1] * z - 8)), int(min(W, st['box'][2] * z + 8)),
        int(min(H, st['box'][3] * z + 8))] if st.get('box') else [0, 0, W, H]
    x0, y0, x1, y1 = R
    seen = 0
    for f in F:
        im = next(p for k, p in src if k == f)
        o = im.astype(np.uint16) * 257
        p = os.path.join(A.a, 'c%04d.exr' % f)
        if os.path.exists(p):
            seen += 1
            E = exr(p)
            c = layer(E, 'Combined')
            s = layer(E, 'Shadow Catcher')
            M = M if M is not None else [m[y0:y1, x0:x1] for m in bend_map(C, W, c.shape[1], c.shape[0])]
            al = np.clip(c[..., 3:4], 0, 1)
            col = roll(c[..., :3] / np.maximum(al, 1e-4) * A.gain) * al
            r = np.dstack([col, al])
            s = np.clip(s[..., :3], 0, 4) if s is not None else np.ones_like(col)
            s = np.where((s.max(-1, keepdims=True) <= 0) & (al <= 0), 1, s).astype(np.float32) if st.get('box') else s
            r = cv2.remap(r, *M, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            s = cv2.remap(s, *M, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            r = cv2.GaussianBlur(r, (0, 0), A.soft) if A.soft else r
            d = lin(im[y0:y1, x0:x1, ::-1].astype(np.float32) / 255)
            if hz is not None:
                r[..., :3] = r[..., :3] * (1 - A.haze) + hz * A.haze * np.clip(r[..., 3:4], 0, 1)
            # which ground lies in the shade already: there only the darkening close to the thing counts, not the
            # missing sun
            if tw:
                e = [np.array(tw['env'])[i] for i in (f - 1, tw['at'])]
                u = [float(np.dot(tw['sun'][i], Y)) for i in (f - 1, tw['at'])]
                sh = tw['ground'][1] * e[0] / e[1]
                li = sh + (tw['ground'][0] - tw['ground'][1]) * u[0] / max(u[1], 1e-9)
                t = np.clip(((d @ Y) - 1.15 * sh) / max(.75 * li - 1.15 * sh, 1e-6), 0, 1)[..., None]
                s = np.minimum(1, s * li / sh) * (1 - t) + s * t
            al = np.clip(r[..., 3:4], 0, 1)
            y = dis(np.clip(d * s * (1 - al) + np.maximum(r[..., :3], 0), 0, 1))
            if N.max() > 0:
                n = g.standard_normal(d.shape, np.float32) * .35 + g.standard_normal((*d.shape[:2], 1),
                    np.float32) * .94
                n = cv2.GaussianBlur(n, (0, 0), .6)
                n /= n.std()
                y = y + n * np.interp(y @ Y, (np.arange(6) + .5) / 6, N).astype(np.float32)[..., None] * al * 1.25
            o[y0:y1, x0:x1] = (np.clip(y, 0, 1) * 65535 + .5).astype(np.uint16)[..., ::-1]
        if A.still:
            cv2.imwrite(A.still[1], o)
            print('look at', A.still[1], '| grain of the film %s of 255' % (N * 255).round(2))
            return
        q.stdin.write(o.tobytes())
    if not seen:
        print('NO RENDERED PICTURE was found in', A.a, ': the film is unchanged')
    elif seen < len(F):
        print('only %d of %d pictures had a rendered part' % (seen, len(F)))
    q.stdin.close()
    print(A.b, 'done' if q.wait() == 0 else 'FFMPEG FAILED', '| grain of the film %s of 255' % (N * 255).round(2))


def env(A):
    # Blender: the middle of the picture looks along -y ... u = atan2(y, -x) / 2pi + .5
    C = Cam(A.place)
    w, h = 1024, 512
    az = (np.arange(w) + .5) / w * 2 * math.pi - math.pi
    el = math.pi / 2 - (np.arange(h) + .5) / h * math.pi
    a, e = np.meshgrid(az, el)
    D = np.stack([-np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)], -1).reshape(-1, 3)
    c0 = C.M[:, :3, 3].mean(0)
    S = np.zeros((h * w, 3))
    Q = np.zeros(h * w)
    for k in np.linspace(0, C.n - 1, 24).astype(int):
        f = film(C, int(k), C.W)
        f = np.where(f.max(-1, keepdims=True) > .93, f * A.bright, f)
        uv, z = C.project(c0 + D * A.far, int(k))
        uv = np.clip(uv, -1e4, 1e4)
        ok = (z > 0) & (uv[:, 0] > 2) & (uv[:, 0] < C.W - 3) & (uv[:, 1] > 2) & (uv[:, 1] < C.H - 3)
        s = cv2.remap(f.astype(np.float32), uv[:, 0].reshape(h, w).astype(np.float32),
            uv[:, 1].reshape(h, w).astype(np.float32), cv2.INTER_LINEAR).reshape(-1, 3)
        r = np.hypot((uv[:, 0] / C.W - .5) * 2, (uv[:, 1] / C.H - .5) * 2)
        wt = ok * np.clip(1.45 - r, .02, 1)
        S += s * wt[:, None]
        Q += wt
    # what was never filmed: from coarse to fine, with the seam closed
    im = (S / np.maximum(Q, 1e-9)[:, None]).reshape(h, w, 3).astype(np.float32)
    m = (Q > 0).reshape(h, w).astype(np.float32)
    P = [(im * m[..., None], m)]
    half = lambda x: (x[0::2, 0::2] + x[1::2, 0::2] + x[0::2, 1::2] + x[1::2, 1::2]) / 4
    while P[-1][1].shape[0] > 1:
        P.append((half(P[-1][0]), half(P[-1][1])))
    p, q = P[-1]
    mid = p.sum((0, 1)) / max(q.sum(), 1e-9)
    o = np.where(q[..., None] > 0, p / np.maximum(q, 1e-9)[..., None], mid)
    for p, q in P[-2::-1]:
        up = np.pad(o, ((1, 1), (0, 0), (0, 0)), mode='edge')
        up = np.concatenate([up[:, -1:], up, up[:, :1]], 1)
        up = cv2.resize(up, (up.shape[1] * 2, up.shape[0] * 2), interpolation=cv2.INTER_LINEAR)[2:-2, 2:-2]
        t = np.clip(q * 1.0, 0, 1)[..., None]
        o = np.where(q[..., None] > 1e-6, p / np.maximum(q, 1e-6)[..., None], 0) * t + up * (1 - t)
    o = o.astype(np.float32)
    OpenEXR.File({'compression': OpenEXR.ZIP_COMPRESSION, 'type': OpenEXR.scanlineimage},
        {'RGB': np.ascontiguousarray(o)}).write(A.a)
    print('%s: %.0f %% of the surroundings were filmed, the rest is filled softly%s' % (A.a, 100 * m.mean(),
            '' if m.mean() > .35
            else ': little, so its colour is a guess. learn with --neutral on asphalt, concrete, white or grey '
                'paint; for shiny things film the place once all around'))


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ('learn', 'env', 'lay'):
        print(__doc__)
        sys.exit(1)
    P = argparse.ArgumentParser()
    P.add_argument('place')
    P.add_argument('a')
    P.add_argument('b', nargs='?')
    P.add_argument('--frame', type=int, default=1)
    P.add_argument('--once', action='store_true')
    P.add_argument('--neutral', action='store_true')
    P.add_argument('--twice')
    P.add_argument('--haze', type=float, default=0.0)
    P.add_argument('--frames')
    P.add_argument('--still', nargs=2)
    P.add_argument('--width', type=int)
    for k in ('lit', 'shade', 'plane', 'haze_at'):
        P.add_argument('--' + k, type=L)
    P.add_argument('--z', type=float)
    for k, v in (('far', 3.), ('bright', 6.), ('soft', 0.), ('grain', 1.), ('gain', 1.)):
        P.add_argument('--' + k, type=float, default=v)
    P.add_argument('--crf', type=int, default=14)
    A = P.parse_args([' ' + q if q[:1] == '-' and q[1:2] in '0123456789.' and len(q) > 1 else q
            for q in sys.argv[2:]])
    dict(learn=learn, env=env, lay=lay)[sys.argv[1]](A)


if __name__ == '__main__':
    main()
