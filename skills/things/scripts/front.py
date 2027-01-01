"""Draws when every point of a surface changes, for concrete that dries, water that soaks in, frost, rust, fire.

No simulation, any second in any order, and the share is exact: at p = .43 exactly 43 of 100 points have changed (of
the points inside the mask), so the picture says the same number as a narrator. Also for breath on a pane, rust that
spreads, a tissue that is eaten away.

    python kit.py run front --show CONCRETE_COLOR.jpg OUT.jpg         a photo of concrete that dries, in six moments
    python kit.py run front --test                                    5 s, ends with ALL RIGHT

In a script (the map is made in plain Python, the material in Blender):

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, front
    F = front.make(2160, 3840, metres=3.0, start="edge")     # start: "edge" (from the border inwards), "middle", a
                                                             # list of points [(x, y), ...] in shares of the picture,
                                                             # or a mask (True = here it begins)
    F.when               # 0 to 1: the share that has changed when this point's turn comes. Threshold it: F.when < p
    F.apart(p)           # how far each point is from the front at this moment, in METRES (+ changed already, - not
                         # yet): paint bands of true width with it: a glowing seam of 1 mm, a brown rim of 6 mm, a wet
                         # edge of 4 cm
    F.soft(p, .2)        # 0 to 1: a slow change without a line (drying): every point needs a fifth of the whole time
    F.save(FOLDER, "dry")                                    # dry_when.png (16 bit), dry_scale.npy (float: 1 / slope)
    front.in_blender(material, "dry_when.png", [(1, 0), (96, 1)])       # puts it into a finished material: darker,
                                                             # stronger in colour, shinier where it is wet

rough= how ragged the front is, in metres, large tongues and small teeth: (.10, .015) for a slab of 3 m, burning paper
(.02, .003), a smooth stain (.01, .001). delay= makes dark grains or deep places wait: then drying looks real.

Processor only, 9 s for a 4K map. Good for slow changes. Burning paper drawn with it alone looks like a graphic, because
real paper curls: there it is only the mask.

The idea (a field that says when, noise in two sizes, divided by its own slope, so that the burning line is equally wide
everywhere) comes from "burn-away" in pixelfx by Patch (MIT); metres, exact shares, masks, soft change, Blender: own.
"""

# kit: runs=python card=no test=self:--test from=pixelfx

import sys, numpy as np
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

try:
    import cv2
except ImportError:
    # Blender's own Python has no OpenCV: there only in_blender() is needed; the map is made before, in the basic
    # environment
    cv2 = None


def noise(h, w, cell, seed, octaves=3):
    """smooth random hills, -1 to 1, `cell` points from hill to hill"""
    out = np.zeros((h, w), np.float32)
    a = 1.0
    s = 0
    for o in range(octaves):
        c = max(cell / 2 ** o, 1.5)
        g = np.random.default_rng([seed, o]).standard_normal((int(h / c) + 4, int(w / c) + 4)).astype(np.float32)
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        out += a * cv2.remap(g, x / c + 1, y / c + 1, cv2.INTER_CUBIC)
        s += a * a
        a *= .5
    return out / np.sqrt(s) / 1.6


class Front:
    def __init__(s, f, metre, mask):
        s.f, s.m, s.mask = f, metre, mask
        gy, gx = np.gradient(cv2.GaussianBlur(f, (0, 0), 1.2))
        # how fast the field grows, per metre: 1 where the front runs straight on. Without dividing by it a seam gets
        # fat where the front is slow
        s.slope = np.clip(np.hypot(gx, gy) * metre, .35, 2.5)
        v = np.sort(f[mask])
        s.sorted = v
        s.when = np.ones(f.shape, np.float32) * 2
        s.when[mask] = (np.searchsorted(v, f[mask], 'left') + .5) / len(v)

    def level(s, p):
        return float(np.interp(p * len(s.sorted), np.arange(len(s.sorted)) + .5,
                s.sorted)) if 0 < p < 1 else (s.sorted[0] - 1 if p <= 0 else s.sorted[-1] + 1)

    def apart(s, p):
        return (s.level(p) - s.f) / s.slope

    def soft(s, p, wide=.2):
        q = np.clip((p * (1 + wide) - s.when) / wide, 0, 1)
        return q * q * (3 - 2 * q)

    def save(s, folder, name):
        cv2.imwrite('%s/%s_when.png' % (folder, name), (np.clip(s.when, 0, 1) * 65535).astype(np.uint16))
        np.save('%s/%s_scale.npy' % (folder, name), (1 / s.slope).astype(np.float16))


def make(h, w, metres=3.0, start='edge', rough=None, seed=1, mask=None, climb=0.0, delay=None):
    """metres: width of the picture in reality. climb: fire and damp go up faster (.3 = by a third). delay: picture with
    extra metres of delay, for example deep places that stay wet longer"""
    k = w / metres
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    a, b = rough or (.035 * metres, .005 * metres)
    mask = np.ones((h, w), bool) if mask is None else mask.astype(bool)
    if isinstance(start, str) and start == 'edge':
        z = np.zeros((h + 2, w + 2), np.uint8)
        z[1:-1, 1:-1] = mask
        d = cv2.distanceTransform(z, cv2.DIST_L2, 5)[1:-1, 1:-1] / k
    elif isinstance(start, str):
        d = np.hypot(x - w / 2, (y - h / 2) * np.where(y < h / 2, 1 / (1 + climb), 1 + climb)) / k
    elif isinstance(start, np.ndarray):
        d = cv2.distanceTransform((~start.astype(bool)).astype(np.uint8), cv2.DIST_L2, 5) / k
    else:
        d = np.min([np.hypot(x - px * w,
                    (y - py * h) * np.where(y < py * h, 1 / (1 + climb), 1 + climb)) + 0 for px, py in start], 0) / k
    f = d + a * noise(h, w, .15 * metres * k, seed) + b * noise(h, w, .02 * metres * k, seed + 9, 2)
    f = f if delay is None else f + delay
    return Front(f.astype(np.float32), k, mask)


def in_blender(material, png, keys, wide=.45, dark=.42, colour=1.2, gloss=.25, dry=True, uv=None):
    """Puts the change into a finished material of Blender 4.5. keys: [(picture, share), ...], for example
    [(1, 0), (96, 1)]. dry=True: it begins wet and dries; False: it gets wet. wide: how much of the time one point
    needs. Works on the colour and the gloss that are there already"""
    import bpy
    nt = material.node_tree
    N, L = nt.nodes, nt.links
    b = next(n for n in N if n.type == 'BSDF_PRINCIPLED')
    new = lambda k, x, y: (lambda n: (setattr(n, 'location', (b.location.x - x, b.location.y + y)),
            n)[1])(N.new('ShaderNode' + k))
    t = new('TexImage', 1100, 500)
    t.image = bpy.data.images.load(png)
    t.image.colorspace_settings.name = 'Non-Color'
    t.extension = 'EXTEND'
    u = new('UVMap', 1300, 500)
    u.uv_map = uv or ''
    L.new(u.outputs[0], t.inputs[0])
    share = new('Value', 1100, 200)
    share.label = share.name = 'SHARE'
    for f, v in keys:
        share.outputs[0].default_value = v
        share.outputs[0].keyframe_insert('default_value', frame=f)
    k = new('Math', 900, 200)
    k.operation = 'MULTIPLY'
    k.inputs[1].default_value = 1 + wide
    L.new(share.outputs[0], k.inputs[0])
    d = new('Math', 750, 300)
    d.operation = 'SUBTRACT'
    L.new(k.outputs[0], d.inputs[0])
    L.new(t.outputs[0], d.inputs[1])
    r = new('MapRange', 600, 300)
    r.interpolation_type = 'SMOOTHSTEP'
    r.inputs['From Min'].default_value = 0
    r.inputs['From Max'].default_value = wide
    r.inputs['To Min'].default_value, r.inputs['To Max'].default_value = (1, 0) if dry else (0, 1)
    L.new(d.outputs[0], r.inputs['Value'])
    c = b.inputs['Base Color']
    old = c.links[0].from_socket if c.is_linked else None
    h = new('HueSaturation', 450, 100)
    h.inputs['Saturation'].default_value = colour
    h.inputs['Value'].default_value = dark
    m = new('Mix', 250, 100)
    m.data_type = 'RGBA'
    A, B = [i for i in m.inputs if i.type == 'RGBA'][:2]
    for q in (h.inputs['Color'], A):
        if old:
            L.new(old, q)
        else:
            q.default_value = c.default_value
    L.new(h.outputs[0], B)
    L.new(r.outputs['Result'], m.inputs[0])
    L.new(next(o for o in m.outputs if o.type == 'RGBA'), c)
    g = b.inputs['Roughness']
    old = g.links[0].from_socket if g.is_linked else None
    a = new('Math', 250, -200)
    a.operation = 'MULTIPLY_ADD'
    a.inputs[1].default_value = -gloss
    a.use_clamp = True
    L.new(r.outputs['Result'], a.inputs[0])
    if old:
        L.new(old, a.inputs[2])
    else:
        a.inputs[2].default_value = g.default_value
    L.new(a.outputs[0], g)
    return share


def wet(color, W):
    """the same surface with water in it: darker, a little stronger in colour (0 ... 1 in light, not in picture values)"""
    l = color.mean(2, keepdims=True)
    q = (l + (color - l) * 1.25) * .42
    return color + (np.clip(q, 0, 1) - color) * W[..., None]


def test():
    bad = []
    say = lambda ok, t: (print('  ok   ' if ok else '  WRONG', t), ok or bad.append(t))
    m = np.zeros((500, 800), bool)
    m[60:440, 80:720] = True
    for n, q in (('edge', dict(start='edge', mask=m)), ('middle', dict(start='middle')),
        ('points', dict(start=[(.2, .8), (.7, .6)], climb=.3))):
        F = make(500, 800, 2.0, **q)
        M = F.mask
        r = [((F.when < p) & M).sum() / M.sum() for p in (.1, .43, .9)]
        say(max(abs(a - b) for a, b in zip(r, (.1, .43, .9))) < 2e-3,
            '%s: asked for .10 .43 .90 of the area, got %s' % (n, ' '.join('%.3f' % a for a in r)))
        grown = [(F.when < p) & M for p in np.linspace(.05, .95, 19)]
        say(all((b | ~a).all() for a, b in zip(grown, grown[1:])), '%s: what has changed stays changed' % n)
        s = (np.abs(F.apart(.43)) < .01) & M
        e = (F.when < .43) & M
        long = sum(((np.diff(e.astype(int), axis=a) != 0) & np.take(M, range(1, M.shape[a]), a) & np.take(M,
                    range(M.shape[a] - 1), a)).sum() for a in (0, 1)) * np.pi / 4
        wide = s.sum() / max(long, 1) / F.m
        say(.012 < wide < .030, '%s: a seam meant to be 20 mm wide is %.0f mm on average' % (n, wide * 1000))
    a, b = make(300, 400, 1.0, seed=4).when, make(300, 400, 1.0, seed=4).when
    say(np.array_equal(a, b), 'the same every time')
    F = make(300, 400, 1.0)
    say(F.soft(0).max() == 0 and F.soft(1).min() == 1, 'nothing before the start, all done at the end')
    print('ALL RIGHT' if not bad else 'WRONG: %s' % bad)
    return not bad


def show(src, out):
    c = cv2.imread(src)[..., ::-1]
    c = cv2.resize(c, (1280, 1280), interpolation=cv2.INTER_AREA)[280:1000].astype(np.float32) / 255
    L = c ** 2.2
    h, w = c.shape[:2]
    g = cv2.GaussianBlur(L.mean(2), (0, 0), 1.5) - cv2.GaussianBlur(L.mean(2), (0, 0), 25)
    F = make(h, w, 3.0, 'edge', rough=(.22, .03), seed=6, delay=-g / g.std() * .035)
    row = []
    for p in (0, .2, .4, .6, .8, 1):
        W = 1 - F.soft(p, .45)
        q = np.ascontiguousarray((np.clip(wet(L, W), 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)[..., ::-1])
        cv2.putText(q, '%d %% of the time' % (100 * p), (24, 56), 0, 1.4, (0, 0, 0), 6, 16)
        cv2.putText(q, '%d %% of the time' % (100 * p), (24, 56), 0, 1.4, (255, 255, 255), 2, 16)
        row.append(q)
    cv2.imwrite(out, np.vstack([np.hstack(row[:3]), np.hstack(row[3:])]), [1, 90])
    print(out)


if __name__ == '__main__':
    if '--show' in sys.argv:
        i = sys.argv.index('--show')
        show(sys.argv[i + 1], sys.argv[i + 2])
    else:
        sys.exit(0 if test() else 1)
