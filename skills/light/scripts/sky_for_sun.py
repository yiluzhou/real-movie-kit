"""A photographed or drawn sky that obeys our sun, in real numbers (1 unit of light on a surface = 1000 lux).

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, sky_for_sun
    K = sky_for_sun.light(scene, elevation=28, azimuth=235)        # compass from above: 0 = the sun stands at +Y, 90 at +X
    print(K["say"]); K["to_sun"]                                   # vector towards the sun, e.g. for leaves.branch(sun=...)
    sky_for_sun.light(scene, 12, 235, name="OUT/evening.hdr")      # a sky drawn by sky.mjs

What it does with a 360 degree panorama: finds its sun and takes it out (the glow round it stays), turns the sky and
stretches its heights until the place of that sun is ours, so that clouds are lit from the right side; white balance
until the photo's sun has the colour of our lamp; strength until the open sky throws the wanted lux on the ground; below
the horizon the colour of sunlit ground. The sunlight itself comes from a sun lamp of .53 degrees.

    name       a sky of the object library (skill things), or the path of an .hdr or .exr (360 degrees wide, linear).
               A .json of the same name beside it, {"sun": {"height": 27, "compass": 90}}, says where the sun of a drawn
               sky stands; then it is not searched and the colours stay as they are
    sun_lux=   for a sun behind clouds: thin cloud 30,000 to 60,000, thick 0 to 5,000; otherwise the lamp shines as from
               a clear sky.  sky_lux= the same for the sky

Sun and sky by height follow the measured table in references/real-numbers.md (35 degrees: 100,000 lux across the rays
and 20,000 from the sky). Limit: a 4K panorama has 11 picture points a degree, a 4K film with a 35 mm lens 71, so clouds
are soft. Behind trees and roofs that is right; a shot OF the sky needs a 16K panorama.
"""

# kit: runs=module needs=nanolize card=no test=test_garden

import json
import math
import os
import zlib
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import garden_base as gb
import numpy as np
from garden_base import smooth

HEIGHT = (3, 5, 10, 19, 27, 35, 50, 65, 90)
SUN = (9, 17, 45, 81, 93, 100, 105, 110, 113)  # thousand lux across the rays
SKY = (3, 4, 6.5, 11, 16, 20, 25, 27, 28)  # thousand lux from the sky alone on level ground
KELVIN = (2400, 2770, 3630, 4380, 4650, 4800, 5020, 5150, 5250)
VERSION = 6


def kelvin_rgb(k):
    """Linear colour of a black body, brightness 1 (Krystek)."""
    u = (.860117757 + 1.54118254e-4 * k + 1.28641212e-7 * k * k) / (1 + 8.42420235e-4 * k + 7.08145163e-7 * k * k)
    v = (.317398726 + 4.22806245e-5 * k + 4.20481691e-8 * k * k) / (1 - 2.89741816e-5 * k + 1.61456053e-7 * k * k)
    x, y = 3 * u / (2 * u - 8 * v + 4), 2 * v / (2 * u - 8 * v + 4)
    c = np.array([[3.2404542, -1.5371385, -.4985314], [-.969266, 1.8760108, .041556],
            [.0556434, -.2040259, 1.0572252]]) @ np.array([x / y, 1, (1 - x - y) / y])
    c = np.maximum(c, 0)
    return c / float(c @ gb.Y)


def numbers(elevation):
    """(sun, sky) in lux and the colour of the sun in kelvin for a clear day with usual haze."""
    return tuple(float(np.interp(elevation, HEIGHT, t)) * f for t, f in ((SUN, 1000), (SKY, 1000), (KELVIN, 1)))


def _angles(h, w):
    """Height and compass angle of every row and column as Cycles reads a panorama (row 0 on top)."""
    el = (.5 - (np.arange(h) + .5) / h) * math.pi
    a = -((np.arange(w) + .5) / w - .5) * 2 * math.pi  # atan2(y, x)
    return el, np.pi / 2 - a  # compass: 0 = +Y, 90 = +X


def _away(el, az, e0, a0):
    c = np.sin(el)[:, None] * math.sin(e0) + np.cos(el)[:, None] * math.cos(e0) * np.cos(az - a0)[None]
    return np.arccos(np.clip(c, -1, 1))


def ground_lux(A):
    """What a panorama throws on level ground, in the units of the picture times pi steradian (colour)."""
    h, w = A.shape[:2]
    el, _ = _angles(h, w)
    k = np.maximum(np.sin(el), 0) * np.cos(el) * (math.pi / h) * (2 * math.pi / w)
    return (A.reshape(h, w, 3).sum(1) * k[:, None]).sum(0)


def without_sun(A, known=None):
    """Finds the sun of a panorama and takes it out: (picture, height, compass angle, its colour or None if there was no sun to take out).
    known = (height, compass angle) in radians: the sun is there; nothing is changed unless something within 3 degrees of it is 20 times as bright as its surroundings."""
    h, w = A.shape[:2]
    el, az = _angles(h, w)
    L = A @ gb.Y.astype(np.float32)
    if known:
        d = np.degrees(_away(el, az, *known))
        if L[d < 3].max() <= 20 * np.median(L[(d > 5) & (d < 10)]):
            return A, known[0], known[1], None
        L = np.where(d < 3, L, 0)  # the brightest spot is looked for only there
    f = max(w // 1024, 1)
    s = L[:h // f * f, :w // f * f].reshape(h // f, f, w // f, f).mean((1, 3))
    i, j = np.unravel_index(np.argmax(s), s.shape)
    win = (slice(max(i * f - 3 * f, 0), i * f + 4 * f), slice(max(j * f - 3 * f, 0), j * f + 4 * f))
    W = np.maximum(L[win] - np.median(L[win]), 0)
    e0, a0 = float((W.sum(1) * el[win[0]]).sum() / W.sum()), float((W.sum(0) * az[win[1]]).sum() / W.sum())
    colour = (A[win] * W[..., None]).sum((0, 1))
    if known:
        (e0, a0), L = known, A @ gb.Y.astype(np.float32)
    d = np.degrees(_away(el, az, e0, a0))
    R = 5.0
    rings = np.arange(R * .8, R * 3, .4)
    med = np.array([np.median(L[(d >= r) & (d < r + .4)]) for r in rings])
    edge = float(np.median(med[:4]))
    curve = edge * (1 + 1.6 * np.exp(-(d / (R * .42)) ** 1.5))  # the glow that may stay
    out = np.minimum(1, curve / np.maximum(L, 1e-6))
    k = 1 - (1 - out) * (1 - smooth(R * .7, R * 2.4, d))  # the limit fades out, no patch is left
    return (A * k[..., None]).astype(np.float32), e0, a0, colour / max(float(colour @ gb.Y), 1e-9)


def fit(A, e0, a0, elevation, azimuth):
    """Turns the sky and moves its heights so that the place (e0, a0) comes to our sun; horizon and zenith stay."""
    h, w = A.shape[:2]
    el, az = _angles(h, w)
    e1 = math.radians(elevation)
    x = np.clip(el, 0, math.pi / 2) / (math.pi / 2)
    p, q = e1 / (math.pi / 2), e0 / (math.pi / 2)
    # a smooth rising curve through (0, 0), (p, q), (1, 1): Fritsch and Carlson
    s0, s1 = q / p, (1 - q) / (1 - p)
    m = 2 * s0 * s1 / (s0 + s1)
    m0, m1 = min(max(1.5 * s0 - .5 * m, .2 * s0), 3 * s0), min(max(1.5 * s1 - .5 * m, .2 * s1), 3 * s1)
    def cubic(t, y0, y1, d0, d1):
        return (2 * t ** 3 - 3 * t ** 2 + 1) * y0 + (t ** 3 - 2 * t ** 2 + t) * d0 + (-2 * t ** 3
            + 3 * t ** 2) * y1 + (t ** 3 - t ** 2) * d1
    src = np.where(x < p, cubic(x / p, 0, q, m0 * p, m * p),
        cubic((x - p) / (1 - p), q, 1, m * (1 - p), m1 * (1 - p))) * math.pi / 2
    r = np.clip((.5 - src / math.pi) * h - .5, 0, h // 2 - 1.001)
    i = r.astype(int)
    f = (r - i).astype(np.float32)[:, None, None]
    B = A[i] * (1 - f) + A[i + 1] * f
    # compass: our azimuth looks where the photo had its sun
    shift = (azimuth - math.degrees(a0)) / 360 * w  # a column further right = a larger compass angle
    k = int(math.floor(shift))
    t = np.float32(shift - k)
    return np.roll(B, k, 1) * (1 - t) + np.roll(B, k + 1, 1) * t


def picture(name='kloofendal_48d_partly_cloudy_puresky', elevation=30, azimuth=235, sky_lux=None, sun_lux=None,
    ground=(.115, .110, .065), lift=None):
    """Makes the panorama -> (file, numbers). lift = 0 to 1 brightens deep blue far from the sun, where photos are often a stop too dark (photos .8, drawn skies 0)."""
    import bpy
    own = name.lower().endswith(('.hdr', '.exr'))
    if own and not os.path.isfile(name):
        raise FileNotFoundError('no such sky: ' + name)
    drawn = None
    if own and os.path.exists(os.path.splitext(name)[0] + '.json'):
        with open(os.path.splitext(name)[0] + '.json', encoding='utf-8') as f:
            q = json.load(f)['sun']
        drawn = (float(q['height']), float(q['compass']))
    lift = (0.0 if drawn else .8) if lift is None else lift
    file_id = (os.path.getsize(name), os.path.getmtime(name)) if own else ()
    s0, k0, kelvin = numbers(elevation)
    sun_lux, sky_lux = sun_lux or s0, sky_lux or k0
    key = '%08x' % zlib.crc32(repr((VERSION, name, file_id, drawn, round(elevation, 3), round(azimuth, 3),
                round(sky_lux), round(sun_lux), ground, lift)).encode())
    path = os.path.join(gb.CACHE, 'sky', '%s_%s.exr' % (os.path.splitext(os.path.basename(name))[0][:24], key))
    info = path[:-4] + '.npz'
    if not (os.path.exists(path) and os.path.exists(info)):
        if own:
            A = gb.read(name).astype(np.float32)
        else:
            import objects as lib
            A = gb.read(os.path.join(lib.ROOT, lib.info(name)['files']['hdri'])).astype(np.float32)
        A, e0, a0, col = without_sun(A, tuple(math.radians(v) for v in drawn) if drawn else None)
        lamp = kelvin_rgb(kelvin)
        wb = np.ones(3) if drawn or col is None else np.clip((lamp / lamp[1]) / np.maximum(col / col[1], 1e-3), .72,
            1.38)
        A = fit(A, e0, a0, elevation, azimuth) * wb.astype(np.float32)
        h, w = A.shape[:2]
        el, az = _angles(h, w)
        if lift:
            b = smooth(1.15, 2.2, A[..., 2] / np.maximum(A[..., 0], 1e-4)) * smooth(25, 70,
                np.degrees(_away(el, az, math.radians(elevation), math.radians(azimuth))))
            A *= (1 + 1.6 * lift * b)[...,
                None].astype(np.float32) * (1 + lift * b[..., None].astype(np.float32) * np.array((.02, .03, -.06),
                    np.float32))
        E = ground_lux(A)
        A *= np.float32(sky_lux / 1000 / float(E @ gb.Y))
        E = ground_lux(A) + lamp * sun_lux / 1000 * math.sin(math.radians(elevation))
        low = (np.array(ground) * E / math.pi).astype(np.float32)  # sunlit ground beyond the set
        k = smooth(-.012, .004, el)[:, None, None].astype(np.float32)
        rim = A[int(h * .5) - 3].mean(0) * .5 + low * .5
        far = np.exp(-np.clip(-el, 0, 2) / .05)[:, None, None].astype(np.float32)
        A = A * k + (low + (rim - low) * far * .6) * (1 - k)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        im = bpy.data.images.new('sky_for_sun', w, h, alpha=False, float_buffer=True)
        # otherwise Blender bends the numbers while saving (found by the test: a third of the light was left)
        im.colorspace_settings.name = 'Non-Color'
        buf = np.ones((h, w, 4), np.float32)
        buf[..., :3] = A[::-1]
        im.pixels.foreach_set(buf.ravel())
        im.filepath_raw, im.file_format = path, 'OPEN_EXR'
        im.save()
        bpy.data.images.remove(im)
        zen = float((A[:max(h // 60, 1)].mean((0, 1))) @ gb.Y)
        np.savez(info, lux=float(ground_lux(A) @ gb.Y) * 1000, zenith=zen * 1000,
            photo=(math.degrees(e0), math.degrees(a0) % 360), taken=col is not None,
            brightest=float((A @ gb.Y.astype(np.float32)).max()) * 1000, wb=wb)
    z = np.load(info)
    return path, dict(sun_lux=sun_lux, sky_lux=float(z['lux']), wanted=sky_lux, kelvin=kelvin,
        zenith=float(z['zenith']), photo=tuple(z['photo']), taken=bool(z['taken']), drawn=drawn is not None,
        brightest=float(z['brightest']), wb=z['wb'])


def light(scene, elevation=30, azimuth=235, name='kloofendal_48d_partly_cloudy_puresky', sun_lux=None, sky_lux=None,
    ground=(.115, .110, .065), lift=None, disc=True, seen=True, clouds=1.0):
    """World and sun lamp for the scene. seen=False: the camera sees nothing of the photo (put your own sky there). clouds=2.3: the camera, and only it, sees the sky so much brighter.
    Without it clouds came out darker than a sunny sidewalk, violet like in the evening (found by a helper on 2026-12-29); the light on the ground does not change. Returns numbers and `say`."""
    import bpy
    from mathutils import Vector
    clock = gb.Clock()
    path, n = picture(name, elevation, azimuth, sky_lux, sun_lux, ground, lift)
    a, e = math.radians(azimuth), math.radians(elevation)
    to = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    w = bpy.data.worlds.new('SKY_for_sun')
    w.use_nodes = True
    w.node_tree.nodes.clear()
    N = gb.Nodes('', w.node_tree)
    env = N.new('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(path, check_existing=True)
    env.image.colorspace_settings.name = 'Linear Rec.709'
    v = N.new('ShaderNodeTexCoord').outputs['Generated']
    N.put(env.inputs[0], v)
    c, ray = env.outputs[0], N.new('ShaderNodeLightPath').outputs['Is Camera Ray']
    lamp = kelvin_rgb(n['kelvin'])
    if disc:  # only for the eye: the light comes from the lamp
        near = N.math('GREATER_THAN', N.vec('DOT_PRODUCT', v, tuple(to)), math.cos(math.radians(.2665)))
        c = N.mix(N.math('MULTIPLY', near, ray), c, tuple(lamp * n['sun_lux'] / 1000 / math.pi * 2048))
    if clouds != 1:
        c = N.mix(ray, c, N.vec('MULTIPLY', c, (clouds, 1.05 * clouds, .98 * clouds)))
    if not seen:
        c = N.mix(ray, c, (0, 0, 0))
    b, o = N.new('ShaderNodeBackground'), N.new('ShaderNodeOutputWorld')
    N.put(b.inputs[0], c)
    N.put(o.inputs[0], b.outputs[0])
    scene.world = w
    old = bpy.data.objects.get('SKY_sun')
    if old:
        bpy.data.objects.remove(old)
    l = bpy.data.lights.new('SKY_sun', 'SUN')
    m = float(lamp.max())
    l.color, l.energy, l.angle = tuple(lamp / m), n['sun_lux'] / 1000 * m, math.radians(.533)
    ob = bpy.data.objects.new('SKY_sun', l)
    scene.collection.objects.link(ob)
    ob.rotation_euler = (-to).to_track_quat('-Z', 'Y').to_euler()
    ob.location = to * 20
    mb = env.image.size[0] * env.image.size[1] * 16 / 2 ** 20
    n.update(to_sun=to, sun=ob, world=w, path=path, seconds=clock(), say='SKY sun %.0f degrees high, %s lux across its rays, %d K; sky %s lux on the ground (wanted %s), zenith %s nits; its own sun was %.0f degrees high at %.0f and %s; %.0f MB, %.1f s' % (
        elevation, format(int(n['sun_lux']), ','), n['kelvin'], format(int(n['sky_lux']), ','), format(int(n['wanted']), ','), format(int(n['zenith']), ','), *n['photo'], 'was taken out' if n['taken'] else 'is hidden, nothing taken out', mb, clock()))
    print(n['say'], flush=True)
    return n
