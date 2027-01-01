"""Finds how many samples are enough, by rendering small pieces of ONE picture twice with different noise.

What is left after the noise filter crawls over the walls when the film runs. A still never shows it.

    python kit.py run enough SCENE.blend -- [--frame 120] [--at .25,.3 --at .7,.6] [--samples 16,32,64,128]
        [--piece 224] [--gpu]
    python kit.py run enough -P build.py -- ...              a scene that is built by a script

    --at       middle of a piece as shares of the picture from its top left: a plain wall in the shade, the darkest
               corner, a shiny floor. Left out: six places are looked at quickly and the two worst are taken
    --gpu      on the graphics card (OptiX); otherwise the scene's own device

    soft       crawling patches (coarser than 5 pixels at 1080p), of 255: below 0.35 nobody sees it, 0.5 was fine in a
               finished kitchen shot, above 0.8 walls boil. develop --calm 4 (skill look) halves it
    fine       shiver of single pixels, of 255: below 1.5 it passes as film grain

Time grows with the samples; the piece costs the same share of a picture as its area. Nothing is saved into the scene.
"""

# kit: runs=blender card=optional test=test_enough from=cinematic-city

import math
import os
import sys
import tempfile
import time

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

av = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
opt = lambda k, d=None: av[av.index(k) + 1] if k in av else d
allof = lambda k: [av[i + 1] for i, a in enumerate(av) if a == k]


def blur(a, s):
    r = max(1, int(3 * s))
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    for ax in (0, 1):
        p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(a.ndim)], mode='edge')
        a = np.apply_along_axis(lambda q: np.convolve(q, k, 'valid'), ax, p)
    return a


def main():
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    W, H = r.resolution_x * r.resolution_percentage // 100, r.resolution_y * r.resolution_percentage // 100
    n = int(opt('--piece', 224))
    f = int(opt('--frame', sc.frame_current))
    S = [int(q) for q in opt('--samples', '16,32,64,128').split(',')]
    tmp = os.path.join(tempfile.gettempdir(), 'enough_%d.png' % os.getpid())
    sc.frame_set(f)
    i = r.image_settings
    i.file_format, i.color_mode, i.color_depth = 'PNG', 'RGB', '16'
    r.dither_intensity = 0
    r.use_border = r.use_crop_to_border = True
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    if '--gpu' in av:
        p = bpy.context.preferences.addons['cycles'].preferences
        p.compute_device_type = 'OPTIX'
        p.get_devices()
        [setattr(d, 'use', d.type == 'OPTIX') for d in p.devices]
        c.device = 'GPU'
    def piece(x, y, s, seed, n=n):
        r.border_min_x, r.border_max_x = max(0, x - n / 2 / W), min(1, x + n / 2 / W)
        r.border_max_y, r.border_min_y = min(1, 1 - y + n / 2 / H), max(0, 1 - y - n / 2 / H)
        c.samples = s
        c.seed = seed
        r.filepath = tmp
        t = time.time()
        bpy.ops.render.render(write_still=True)
        t = time.time() - t
        im = bpy.data.images.load(tmp)
        im.colorspace_settings.name = 'Non-Color'
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(im.size[1], im.size[0], 4)[..., :3] * 255
        bpy.data.images.remove(im)
        return a, t
    k = W / 1920
    m = int(8 * k)
    def two(x, y, s, n=n):
        a, t = piece(x, y, s, 101, n)
        b, _ = piece(x, y, s, 202, n)
        d = a - b
        q = blur(d, 5 * k)
        e = d - q
        z = (slice(m, -m), slice(m, -m))
        return float(np.abs(q[z]).mean()), float(np.abs(e[z]).mean()), t, float(a.mean())
    P = [tuple(float(v) for v in q.split(',')) for q in allof('--at')]
    if not P:
        G = [(x, y) for y in (.3, .7) for x in (.2, .5, .8)]
        Q = sorted(((two(x, y, min(S), 128)[0], (x, y)) for x, y in G), reverse=True)
        P = [q for _, q in Q[:2]]
        print('ENOUGH looked at 6 places, crawling most: '
            + ', '.join('%.2f,%.2f (%.2f)' % (*q, v) for v, q in Q[:2]))
    best = None
    print('ENOUGH samples |' + ' |'.join('  piece at %.2f,%.2f: soft  fine   time' % p for p in P))
    for s in S:
        R = [two(x, y, s) for x, y in P]
        worst = max(q[0] for q in R)
        print('ENOUGH %7d |' % s + ' |'.join('                       %5.2f %5.2f %5.1fs' % q[:3] for q in R),
            flush=True)
        if best is None and worst < .5 and max(q[1] for q in R) < 1.5:
            best = s
    print('ENOUGH: %s' % ('%d samples are enough (soft below 0.5, fine below 1.5)' % best if best
            else 'none of these is enough: more samples, or develop.py --calm, or find what makes the noise (a small bright lamp, a window without a portal)'))
    os.path.exists(tmp) and os.remove(tmp)


if __name__ == '__main__':
    main()
