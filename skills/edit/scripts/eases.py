"""Says how a movement starts, travels and stops, with shapes for hands, titles, slow cameras and shoved things, for
Blender keys and ffmpeg.

Plain numpy, every shape a pure function of time, so a picture always comes out the same.

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, eases as e             # KIT = folder of this kit

    x = a + (b - a) * e.bell((t - t0) / seconds, 2, 2)        any shape: 0..1 of the time -> 0..1 of the way, held
                                                              before and after
    e.keys(obj, "location", 2, 1, 49, 0, 1.2, e.slide, .3)    inside Blender: picture 1 to 49, from 0 to 1.2
    e.ff(1.0, .7, 200, 640, "bell", 1, 3)                     the same as an ffmpeg expression in t: drawtext=x='...',
                                                              overlay=y='...'
    e.needs(1.2, e.cruise, .2, .2)                            seconds a camera needs for 1.2 picture widths, so that
                                                              it is never faster than .14 widths a second
    e.top(e.cruise, .2, .2)                                   (1.25, .5): top speed = 1.25 times the average, reached
                                                              at half time
    e.stagger(7, total=1.2, uneven=.3, seed=4)                seven starting times, no two gaps alike
    e.wave(places, origin, speed=1.5)                         starting times by distance: a gust, a signal from cell
                                                              to cell, dominoes

    python kit.py run eases --sheet OUT.png    all shapes on one page, as in a photo with a flashing lamp, and three
                                               that look machine-made
    python kit.py run eases --test             formulas and ffmpeg, 3 s; `kit.py test test_eases` also looks at what
                                               Blender makes of the keys

  SHAPES (the number: top speed / average)
    bell(u, 1, 1)  1.5           = smoothstep = Blender's own curve = "Easy Ease": hand, head, body, camera look.
                                 First choice for everything alive
    bell(u, 2, 2)  1.88          least jerk, softer at both ends: a cup that must not spill, a camera on rails
    bell(u, 2, 3)  2.07          a hand that puts something down with care: fastest at .4 of the time, long approach
    bell(u, 1, 3)  2.11          title, label, card: quick, long soft landing, and still seen as a movement at 24
                                 pictures a second
    bell(u, 3, 1)  2.11          something gathers speed and is stopped by what it meets (drawer pushed shut, lid)
    cruise(u, up, down)  1.25    with .2, .2: slow camera, train, belt, lift: soft ends, even speed between
    slide(u, push)  2            a thing that is shoved and slides on, a door pushed and let go: friction stops it, no
                                 creeping at the end (1 to 3 % off the doors that `swing` computes, smoothstep 20 to
                                 27 %)
    land(t, first, over)         a sign, card, needle that swings past its place a little and settles; over = share it
                                 goes too far
    curve(u, x1, y1, x2, y2)     a curve given by somebody else: CSS cubic-bezier, After Effects (influence()), a
                                 drawn one

Things that fall, hang, turn on a hinge or hit something are computed (`swing`, skill things), never eased.

MEASURED on about 60 strokes in recordings of real people (walk, sit down, stand up; CMU library, 120 pictures a
second): at the fastest moment hands have 1.3 to 2.2 times their average speed, bodies that sit down or stand up 1.6
to 2.5, stepping feet 1.5 to 2.2. Nearest shape: smoothstep, typically 3 to 5 % of the way off for hands and bodies, 7
% for feet. Time of a hand: seconds = 1.45 x metres^.57 (20 cm .6 s, 50 cm 1.0 s, 1 m 1.45 s): twice the way = 1.5
times the time. Sitting down or standing up: 1.9 to 2.5 s.

LOOKS MACHINE-MADE: everything that starts at full speed (all ".out" curves) on a thing with weight, 27 to 50 % of the
way off real people; expo.out over .4 s on a title at 24 pictures a second: 51 % of the way in the FIRST picture, a
jump (bell(1, 3): 9 %); cubic and stronger in-out (3 times the average in the middle: a swish); elastic and bounce
curves instead of a computed hit; equal gaps between equal things; everybody on the same curve for the same time; a
number that runs past its value; colour or transparency that swings.
"""

# Formulas from the mathematics of the curves, no code taken from anywhere. Read before: GSAP (names of curves),
# EffectCraft, HyperFrames. Motion measured on data from mocap.cs.cmu.edu, created with funding from NSF EIA-0196217.

# kit: runs=module-python card=no test=test_eases from=effectcraft,gsap,hyperframes,cmu-mocap

import math, sys
import numpy as np
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

SLOW = .14  # picture widths a second: as fast as a calm camera may be while something is to be seen


def _u(u):
    return np.clip(np.asarray(u, float), 0, 1)


# ---------------------------------------------------------------- shapes
def bell(u, a=2, b=2):
    """speed ~ u^a (1-u)^b: slow at both ends, fastest at a / (a + b) of the time. a = 0 starts at full speed, b = 0
    stops dead; whole numbers"""
    u = _u(u)
    n = a + b + 1
    return sum(math.comb(n, k) * u ** k * (1 - u) ** (n - k) for k in range(a + 1, n + 1))


def cruise(u, up=.2, down=.2):
    """gets going during the share `up` of the time, travels evenly, brakes during the share `down`; no jolt anywhere"""
    assert 0 < up and 0 < down and up + down <= 1 + 1e-9, 'up + down: at most 1'
    u = _u(u)
    v = 1 / (1 - (up + down) / 2)
    r = lambda q: q ** 3 - q ** 4 / 2
    x, y = np.clip(u / up, 0, 1), np.clip((1 - u) / down, 0, 1)
    return np.where(u < up, v * up * r(x), np.where(u > 1 - down, 1 - v * down * r(y), v * (u - up / 2)))


def slide(u, push=.25):
    """pushed evenly during the share `push`, then only friction: the speed falls evenly and is gone at once"""
    u = _u(u)
    return np.where(u < push, u * u / max(push, 1e-9), 1 - (1 - u) ** 2 / max(1 - push, 1e-9))


def _spring(first, over):
    # just not swinging: 99 % of the way after `first`
    if over <= 0:
        return 1.0, 6.6384 / first
    q = math.log(over)
    z = -q / math.hypot(math.pi, q)
    return z, (math.pi - math.acos(z)) / first / math.sqrt(1 - z * z)


def land(t, first=.3, over=.04):
    """t in SECONDS after the start. Reaches its place after `first` seconds, goes too far by the share `over` (0 none,
    .03 to .05 paper, a sign, .15 rubber, above .25 it looks broken), swings back and rests"""
    t = np.maximum(np.asarray(t, float), 0)
    z, w = _spring(first, over)
    if z == 1.0:
        return 1 - (1 + w * t) * np.exp(-w * t)
    d = w * math.sqrt(1 - z * z)
    return 1 - np.exp(-z * w * t) * (np.cos(d * t) + z * w / d * np.sin(d * t))


def rest(first=.3, over=.04, left=.005):
    """seconds until `land` stays within the share `left` of its place: from then on a title stands dead still, so end
    the keys there"""
    t = np.arange(0, 60 * first, first / 200)
    return float(t[np.where(np.abs(land(t, first, over) - 1) > left)[0][-1] + 1])


def curve(u, x1, y1, x2, y2):
    """the curve of CSS cubic-bezier(x1, y1, x2, y2); y may leave 0..1, x may not"""
    assert 0 <= x1 <= 1 and 0 <= x2 <= 1
    u = _u(u)
    a, b = np.zeros_like(u), np.ones_like(u)
    for _ in range(48):
        s = (a + b) / 2
        low = 3 * s * (1 - s) ** 2 * x1 + 3 * s * s * (1 - s) * x2 + s ** 3 < u
        a, b = np.where(low, s, a), np.where(low, b, s)
    s = (a + b) / 2
    return np.where(u <= 0, 0.0, np.where(u >= 1, 1.0, 3 * s * (1 - s) ** 2 * y1 + 3 * s * s * (1 - s) * y2 + s ** 3))


def influence(out=33.333, into=33.333):
    """After Effects, both keys at speed 0, influence in percent -> the four numbers of curve(). 33.3 and 33.3 = Easy
    Ease = smoothstep"""
    return out / 100, 0.0, 1 - into / 100, 1.0


# ---------------------------------------------------------------- measuring
def top(f, *k):
    """(top speed as a multiple of the average, at which share of the time)"""
    u = np.linspace(0, 1, 20001)
    v = np.gradient(f(u, *k), u)
    i = int(np.abs(v).argmax())
    return round(float(abs(v[i])), 2), round(float(u[i]), 2)


def needs(way, f=cruise, *k, limit=SLOW):
    """seconds for `way` so that the fastest moment stays below `limit` (way in picture widths, limit in widths a
    second)"""
    return abs(way) * top(f, *k)[0] / limit


# ---------------------------------------------------------------- one after the other
def stagger(n, total=None, each=None, order='first', last_gap=1.0, uneven=.25, seed=0):
    """starting times in seconds for n equal things. total: from the first start to the last, or each: the average gap.
    order: 'first' (as they stand), 'last', 'middle' (from the middle outwards), 'edges', 'any'. last_gap: last gap
    / first gap: .3 = it gathers speed (popcorn, applause), 3 = it thins out (the last drops).
    uneven: 0 = a machine, .2 to .35 = people, leaves, drops; .08 for words and labels. Two that stand equally far
    from the middle do not start together either"""
    if n < 2:
        return np.zeros(n)
    g = np.random.default_rng(seed)
    gap = np.geomspace(1, last_gap, n - 1) * np.exp(g.normal(0, uneven, n - 1))
    t = np.r_[0, np.cumsum(gap)]
    t *= (total if total is not None else (each or .1) * (n - 1)) / t[-1]
    i = np.arange(n)
    m = np.abs(i - (n - 1) / 2)
    rank = {'first': i, 'last': -i, 'middle': m + 1e-3 * g.random(n), 'edges': -m + 1e-3 * g.random(n),
        'any': g.random(n)}[order]
    out = np.empty(n)
    out[np.argsort(rank, kind='stable')] = t
    return out


def wave(places, origin, speed, uneven=.15, seed=0):
    """starting times in seconds = distance / speed, as in nature; places (n, 2 or 3), speed in the same unit a second.
    uneven: share of the distance between neighbours"""
    P = np.asarray(places, float)
    d = np.linalg.norm(P - np.asarray(origin, float), axis=1)
    q = np.sort(d)
    step = np.median(np.diff(q)[np.diff(q) > 0]) if len(set(q)) > 1 else 0
    return np.maximum(0, (d + np.random.default_rng(seed).normal(0, 1, len(d)) * uneven * step) / speed)


# ---------------------------------------------------------------- Blender
def keys(o, path, index, f0, f1, v0, v1, f=bell, *k):
    """keys on one curve of an object (or anything that can be animated). A shape that is one Bezier piece (bell 1,1
    and curve) becomes TWO keys that can still be pulled by hand; everything else a key every half picture (motion
    blur sees the way in between).
    f=land: k = (first, over), f1 is ignored, the last key stands where it rests. Returns the curve"""
    import bpy
    if f is land:
        s = bpy.context.scene.render
        fps = s.fps / s.fps_base
        f1 = f0 + math.ceil(rest(*(k or (.3, .04))) * fps)
        g = lambda F: np.where(F >= f1, 1.0, land((F - f0) / fps, *k))
    else:
        g = lambda F: f((F - f0) / (f1 - f0), *k)
    ad = o.animation_data or o.animation_data_create()
    ad.action = ad.action or bpy.data.actions.new(o.name + '_ease')
    if hasattr(ad, 'action_slot') and ad.action_slot is None:
        ad.action_slot = ad.action.slots[0] if len(ad.action.slots) else ad.action.slots.new(o.id_type, o.name)
    c = ad.action.fcurves.find(path, index=index) or ad.action.fcurves.new(path, index=index)
    four = influence() if f is bell and (k or (2, 2)) == (1, 1) else k if f is curve else None
    if four:
        # inserting may move the first one
        x1, y1, x2, y2 = four
        a, b = c.keyframe_points.insert(f0, v0), c.keyframe_points.insert(f1, v1)
        a, b = [next(q for q in c.keyframe_points if abs(q.co.x - x) < 1e-4) for x in (f0, f1)]
        a.interpolation = 'BEZIER'
        a.handle_right_type = b.handle_left_type = 'FREE'
        a.handle_right = (f0 + x1 * (f1 - f0), v0 + y1 * (v1 - v0))
        b.handle_left = (f0 + x2 * (f1 - f0), v0 + y2 * (v1 - v0))
    else:
        F = np.unique(np.r_[np.arange(f0, f1, .5), f1])
        for x, y in zip(F, v0 + (v1 - v0) * g(F)):
            c.keyframe_points.insert(x, y, options={'FAST'}).interpolation = 'LINEAR'
    c.update()
    return c


# ---------------------------------------------------------------- ffmpeg
def ff(t0, seconds, a, b, shape='bell', *k):
    """expression in t for ffmpeg (drawtext x, y, alpha; overlay x, y): a before, b afterwards. Put it into '...'.
    land: `seconds` is not used. alpha never with land.
    ffmpeg moves in whole pixels, overlay even in steps of 2 (T): fine for a quick title, a slow one trembles: draw
    that with PIL (sizes times 4, then shrink) or Blender"""
    n = lambda v: ('%.12g' % v)
    q = 'ld(0)'
    if shape == 'land':
        z, w = _spring(*(k or (.3, .04)))
        d = w * math.sqrt(max(0, 1 - z * z))
        s = '(1+%s*%s)' % (n(w), q) if z == 1 else '(cos(%s*%s)+%s*sin(%s*%s))' % (n(d), q, n(z * w / d), n(d), q)
        p = '1-exp(-%s*%s)*%s' % (n(z * w), q, s)
        start = 'max(t-%s,0)' % n(t0)
    else:
        start = 'clip((t-%s)/%s,0,1)' % (n(t0), n(seconds))
        if shape == 'bell':
            c = np.zeros(sum(k or (2, 2)) + 2)
            A, B = k or (2, 2)
            m = A + B + 1
            for j in range(A + 1, m + 1):
                for i in range(m - j + 1):
                    c[j + i] += math.comb(m, j) * math.comb(m - j, i) * (-1) ** i
            p = n(c[-1])
            for v in c[-2::-1]:
                p = '(%s*%s+%s)' % (p, q, n(v))
        elif shape == 'cruise':
            up, dn = k or (.2, .2)
            v = 1 / (1 - (up + dn) / 2)
            r = lambda x: '(pow(%s,3)-pow(%s,4)/2)' % (x, x)
            p = 'if(lt(%s,%s),%s*%s,if(gt(%s,%s),1-%s*%s,%s*(%s-%s)))' % (q, n(up), n(v * up),
                r('(%s/%s)' % (q, n(up))), q, n(1 - dn), n(v * dn), r('((1-%s)/%s)' % (q, n(dn))), n(v), q, n(up / 2))
        elif shape == 'slide':
            h = (k or (.25,))[0]
            p = 'if(lt(%s,%s),%s*%s/%s,1-pow(1-%s,2)/%s)' % (q, n(h), q, q, n(h), q, n(1 - h))
        else:
            raise SystemExit('ffmpeg cannot do %s: draw it with PIL' % shape)
    return '%s+(%s)*(st(0,%s)*0+%s)' % (n(a), n(b - a), start, p)


# ---------------------------------------------------------------- test
def _test():
    bad = []
    u = np.linspace(0, 1, 2001)
    def ok(what, a, b, by):
        d = float(np.max(np.abs(np.asarray(a, float) - np.asarray(b, float))))
        print('%-5s %s (off by %.2g, allowed %.2g)' % ('ok' if d <= by else 'WRONG', what, d, by))
        bad.extend([what] if d > by else [])
    S = {'bell 1,1': (bell, 1, 1), 'bell 2,2': (bell, 2, 2), 'bell 2,3': (bell, 2, 3), 'bell 1,3': (bell, 1, 3),
        'bell 3,1': (bell, 3, 1), 'cruise .2,.2': (cruise, .2, .2), 'cruise .1,.6': (cruise, .1, .6),
        'slide .25': (slide, .25), 'curve': (curve, .3, .1, .2, 1)}
    for n, (f, *k) in S.items():
        x = f(u, *k)
        ok(n + ': from 0 to 1, never back', [x[0], x[-1], max(0, -np.diff(x).min())], [0, 1, 0], 1e-9)
    ok('bell 1,1 is smoothstep', bell(u, 1, 1), u * u * (3 - 2 * u), 1e-12)
    ok('bell 2,2 is the path of least jerk', bell(u), u ** 3 * (10 - 15 * u + 6 * u * u), 1e-12)
    ok('bell 0,3 is the fourth power out', bell(u, 0, 3), 1 - (1 - u) ** 4, 1e-12)
    ok('Easy Ease (33.3, 33.3) is smoothstep', curve(u, *influence(100 / 3, 100 / 3)), u * u * (3 - 2 * u), 1e-9)
    ok('top speeds',
        [top(bell, 1, 1)[0], top(bell, 2, 2)[0], top(bell, 1, 3)[0], top(cruise, .2, .2)[0], top(slide, .25)[0]],
        [1.5, 1.875, 135 / 64, 1.25, 2], .006)
    ok('fastest at', [top(bell, 2, 3)[1], top(bell, 3, 1)[1], top(slide, .25)[1]], [.4, .75, .25], .011)
    v = np.gradient(cruise(u, .15, .3), u)
    ok('cruise: even speed in the middle', np.ptp(v[(u > .16) & (u < .69)]), 0, 1e-6)
    ok('needs: the camera is never faster than the limit',
        np.abs(np.gradient(1.2 * cruise(u, .2, .2), u * needs(1.2, cruise, .2, .2))).max(), SLOW, .001)
    for o in (.04, .15):
        t = np.linspace(0, 3, 300001)
        x = land(t, .3, o)
        ok('land: goes too far by %g' % o, x.max() - 1, o, 1e-6)
        ok('land: first there after .3 s', t[np.argmax(x >= 1)], .3, 2e-5)
        a = np.gradient(x, t)
        ok('land: starts from rest', a[0], 0, .01)
    ok('land without swinging', [land(np.linspace(0, 9, 9000), .3, 0).max() <= 1, land(.3, .3, 0)], [1, .99], 1e-4)
    ok('rest: stands still from then on', np.abs(land(np.linspace(rest(), 9, 9000)) - 1).max() <= .005, 1, 0)
    for q in ('first', 'last', 'middle', 'edges', 'any'):
        t = stagger(9, total=1.6, order=q, uneven=.3, seed=2)
        s = np.sort(t)
        ok('stagger %s: all in 1.6 s, no two together' % q,
            [s[0], s[-1], len(np.unique(np.round(np.diff(s), 4))) == 8, np.diff(s).min() > .02], [0, 1.6, 1, 1], 1e-9)
    ok('stagger: middle first', stagger(9, total=1, order='middle')[4], 0, 0)
    t = stagger(12, each=.1, last_gap=.3, uneven=0)
    ok('stagger: gathers speed', np.diff(t)[-1] / np.diff(t)[0], .3, 1e-9)
    P = np.c_[np.arange(20.), np.zeros(20)]
    ok('wave: distance / speed', wave(P, (0, 0), 4, uneven=0), np.arange(20) / 4, 1e-12)
    try:
        import bpy
    except ImportError:
        bpy = None
    if bpy:  # what Blender itself makes of the keys
        for n, (f, *k) in {**S, 'steep curve, both handles 80 %': (curve, *influence(80, 80)),
            'curve that goes too far': (curve, .3, 1.5, .6, 1.0)}.items():
            o = bpy.data.objects.new(n, None)
            c = keys(o, 'location', 2, 10, 58, .5, 2, f, *k)
            F = np.arange(10, 58.01, .25)
            ok('Blender, %s, %d keys' % (n, len(c.keyframe_points)), [c.evaluate(x) for x in F],
                .5 + 1.5 * f((F - 10) / 48, *k), 2e-3)
        o = bpy.data.objects.new('land', None)
        c = keys(o, 'location', 0, 1, 0, 0, 1, land, .3, .04)
        s = bpy.context.scene.render
        F = np.arange(1, 80, .5)
        ok('Blender, land, %d keys' % len(c.keyframe_points), [c.evaluate(x) for x in F],
            land((F - 1) / (s.fps / s.fps_base), .3, .04), .006)
        print('Blender', bpy.app.version_string)
    else:
        import subprocess
        FF = moviekit.tool("ffmpeg")
        for q, k in (('bell', (1, 1)), ('bell', (2, 2)), ('bell', (1, 3)), ('bell', (2, 3)), ('cruise', (.2, .3)),
            ('slide', (.25,)), ('land', (.3, .04)), ('land', (.3, 0))):
            r = subprocess.run([FF, '-v', 'error', '-f', 'lavfi', '-i',
                    "aevalsrc='%s':s=1000:d=3" % ff(.5, .8, 200, 640, q, *k), '-f', 'f64le', '-'],
                capture_output=True)
            x = np.frombuffer(r.stdout, np.float64)
            t = np.arange(len(x)) / 1000
            want = land(t - .5, *k) if q == 'land' else globals()[q]((t - .5) / .8, *k)
            ok('ffmpeg, %s %s' % (q, k), x, 200 + 440 * want, 1e-3) if len(x) else (bad.append(q),
                print('WRONG ffmpeg', q, r.stderr[-300:]))
    print('ALL RIGHT' if not bad else 'WRONG: ' + ', '.join(bad))
    return not bad


def _sheet(out):
    """one line for every shape: where the thing is in 25 pictures of one second, as in a photo with a flashing lamp,
    and its speed"""
    from PIL import Image, ImageDraw
    L = [('bell 1,1   hand, head, body', bell, 1, 1), ('bell 2,2   softer at both ends', bell, 2, 2),
        ('bell 2,3   puts something down', bell, 2, 3), ('bell 1,3   title, label', bell, 1, 3),
        ('bell 3,1   gathers speed, is stopped', bell, 3, 1), ('cruise .2,.2   slow camera', cruise, .2, .2),
        ('slide .2   shoved, pushed door', slide, .2), ('land .3 s, 4 %   sign, card', lambda u: land(u)),
        ('NOT: cubic in-out', lambda u: np.where(u < .5, 4 * u ** 3, 1 - 4 * (1 - u) ** 3)),
        ('NOT: expo out', lambda u: 1 - 2.0 ** (-10 * u)),
        ('NOT: back out', lambda u: 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2)]
    im = Image.new('RGB', (1500, 40 + 62 * len(L)), (250, 249, 246))
    d = ImageDraw.Draw(im)
    fine = np.linspace(0, 1, 300)
    for i, (n, f, *k) in enumerate(L):
        y = 44 + 62 * i
        x = f(np.arange(25) / 24, *k)
        d.text((14, y - 6), n, fill=(30, 30, 30) if not n.startswith('NOT') else (170, 40, 30))
        [d.ellipse((300 + 800 * q - 9, y - 9, 300 + 800 * q + 9, y + 9), outline=(40, 70, 120), width=2) for q in x]
        v = np.gradient(f(fine, *k), fine)
        d.line([(1180 + 290 * a, y + 18 - 7 * b) for a, b in zip(fine, np.clip(v, -1, 7))], fill=(200, 90, 30),
            width=2)
        d.line((1180, y + 18, 1470, y + 18), fill=(190, 190, 190))
    d.text((300, 12), '25 pictures of one second', fill=(90, 90, 90))
    d.text((1180, 12), 'speed', fill=(90, 90, 90))
    im.save(out)
    print(out)


if __name__ == '__main__':
    A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]          # in Blender only what stands behind --
    if '--sheet' in A:
        _sheet(A[A.index('--sheet') + 1])
    elif '--test' in A:
        code = 0 if _test() else 1
        sys.stdout.flush()
        os._exit(code) if 'bpy' in sys.modules else sys.exit(code)
    else:
        sys.exit(__doc__)
