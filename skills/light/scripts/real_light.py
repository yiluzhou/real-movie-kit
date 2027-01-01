"""Light and camera in the units of the real world (lux, lumen, nits, kelvin, EV, f-stop, ISO) for any Blender scene.

Why: Blender gives lamps in "watts" that nobody can compare with a real lamp, so every scene invents its own brightness,
and lamp, sun and sky do not fit together. Measured in Blender 4.5: the light of its own sky (Sky Texture, Nishita,
strength 1) counts in thousands of lux. So everywhere in this kit:

    1 unit of light on a surface = 1000 lux        sun lamp of strength 100 = 100,000 lux
    1 watt of a lamp             = 1000 lumen      a household bulb (800 lm) = 0.8 W, a candle (12.6 lm) = 0.0126 W
    1 unit of glow (emission)    = 1000 nits       a monitor (250 nits) = 0.25

(The table in Blender's manual, 800 lm = 2.1 W and clear sky = 1000, does not fit its own sky: that sun is ten times
too strong for it.)

In a build script:

    import sys; sys.path.insert(0, KIT + "/lib"); import moviekit, real_light as rl
    rl.daylight(scene, elevation=35, azimuth=215)       # real sun and sky; azimuth like a compass: 0 = +Y, 90 = +X
    rl.overcast(scene, lux=12000)                       # instead of it: a grey sky without sun
    rl.lamp("Desk", "bulb", at=(1, 0, 1.2))             # a name from LAMPS, or lumen=, kelvin=, size=
    rl.panel("Ceiling", 3000, 4000, (1.2, .1), at=(0, 0, 2.4), to=(0, 0, 0))        # lumen, kelvin, size in metres
    rl.spot("Torch", 300, 25, 5000, at=(0, -2, 1), to=(0, 0, 0))                    # lumen, angle, kelvin
    rl.ies("Downlight", "FILE.ies", at=(0, 0, 2.4), to=(0, 0, 0), lumen=900)        # the measured shape of a real lamp
    rl.glow(material, 250, 6500)                        # a screen, a lit sign: nits, kelvin
    print(rl.camera(scene, lens=35, f=5.6, ev="meter", kelvin=5600, focus=3.0)["say"])      # like a real camera

On a finished scene (prints only, changes nothing):

    python kit.py run real_light SCENE.blend -- audit                 every light as a real thing; what is impossible
    python kit.py run real_light SCENE.blend -- meter [--frame 40]    the light meter: EV, "like a living room at night"
    python kit.py run real_light SCENE.blend -- ball --at 0,1,1.2     the grey ball beside the actor: lux, lit side
                                                                      against shaded side in stops
    python kit.py run real_light -P build.py -- audit meter           a scene that is built by a script

Processor only. Numbers and where they come from: references/real-numbers.md.
"""

# kit: runs=blender card=no test=test_real_light from=filament

import math
import os
import sys
import tempfile


import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

Y = np.array([.2126, .7152, .0722])
# what it is: lumen, kelvin, diameter in metres of the part that shines
LAMPS = {
    'candle': (12.6, 1900, .012), 'oil lamp': (60, 1950, .02), 'night light': (15, 2700, .04), 'bulb 40 W': (450, 2700, .06),
    'bulb': (800, 2700, .06), 'bulb 100 W': (1600, 2700, .06), 'desk lamp': (450, 3000, .05), 'fridge': (300, 4000, .05),
    'tube 60 cm': (1300, 4000, .026), 'tube 120 cm': (2900, 4000, .026), 'phone torch': (50, 5500, .005), 'torch': (400, 5700, .03),
    'headlight': (1000, 3300, .12), 'led headlight': (2500, 5700, .10), 'street lamp old': (9500, 2050, .20), 'street lamp led': (8000, 4000, .30),
    'work light': (5000, 5000, .20), 'film lamp 1.2 kW': (110000, 5600, .25)}
# what light falls on things (lux) and how a camera is set for it (EV at ISO 100, table of the article "Exposure
# value" of Wikipedia)
PLACES = [(-3, 'full moon'), (2, 'distant lights at night'), (4, 'floodlit building, a room with candles'), (5, 'night traffic, a dim room'),
          (6, 'a living room in the evening'), (7.5, 'an office, a lit shop window at night'), (9, 'neon signs, a sports hall'),
          (10.5, 'just after sunset, a bright gallery'), (12, 'open shade, a dark cloudy day, sunset'), (13, 'cloudy and bright'),
          (14, 'hazy sun'), (15, 'full sun'), (16, 'full sun on sand or snow')]
# exposure setting of Blender = GREY - EV100: what a meter reads becomes middle grey (0.18)
GREY = math.log2(.18 * 1000 / .125)


def place(ev):
    return min(PLACES, key=lambda p: abs(p[0] - ev))[1]


def kelvin_rgb(k):
    """Linear RGB of a black body with luminance 1 (Krystek; so watts stay lumens whatever the colour)."""
    u = (.860117757 + 1.54118254e-4 * k + 1.28641212e-7 * k * k) / (1 + 8.42420235e-4 * k + 7.08145163e-7 * k * k)
    v = (.317398726 + 4.22806245e-5 * k + 4.20481691e-8 * k * k) / (1 - 2.89741816e-5 * k + 1.61456053e-7 * k * k)
    x, y = 3 * u / (2 * u - 8 * v + 4), 2 * v / (2 * u - 8 * v + 4)
    X = np.array([x / y, 1, (1 - x - y) / y])
    c = np.array([[3.2404542, -1.5371385, -.4985314], [-.969266, 1.8760108, .041556],
            [.0556434, -.2040259, 1.0572252]]) @ X
    c = np.maximum(c, 0)
    return c / float(c @ Y)


def rgb_kelvin(c):
    """Nearest colour temperature of a linear RGB, 1500 to 20000 K."""
    ks = np.geomspace(1500, 20000, 200)
    c = np.maximum(np.asarray(c, float), 1e-9)
    t = np.array([kelvin_rgb(k) for k in ks])
    rb = np.log(np.maximum(t[:, 0], 1e-6) / np.maximum(t[:, 2], 1e-6))
    return float(ks[np.argmin(abs(rb - math.log(c[0] / c[2])))])


def _aim(ob, to):
    ob.rotation_mode = 'XYZ'
    ob.rotation_euler = (Vector(to) - ob.location).to_track_quat('-Z', 'Y').to_euler()


def _light(name, kind, watt, kelvin, at, to=None, scene=None):
    old = bpy.data.objects.get(name)
    if old and old.type == 'LIGHT':
        bpy.data.objects.remove(old)
    l = bpy.data.lights.new(name, kind)
    c = kelvin_rgb(kelvin)
    m = float(c.max())  # colour up to 1, the rest into the watts
    l.color, l.energy = tuple(c / m), watt * m
    ob = bpy.data.objects.new(name, l)
    (scene or bpy.context.scene).collection.objects.link(ob)
    ob.location = at
    if to is not None:
        _aim(ob, to)
    ob['real_kelvin'] = kelvin
    return ob


# ------------------------------------------------------------------ lights
def lamp(name, what='bulb', at=(0, 0, 2), lumen=None, kelvin=None, size=None, scene=None):
    """A lamp that shines to all sides. `what` = a name from LAMPS; lumen, kelvin and size (metres) win over it."""
    lm, k, d = LAMPS[what]
    ob = _light(name, 'POINT', (lumen or lm) / 1000, kelvin or k, at, scene=scene)
    ob.data.shadow_soft_size = (size or d) / 2
    return ob


def panel(name, lumen, kelvin, size, at, to, scene=None):
    """A surface that shines to one side: ceiling light, tube, softbox. size = (width, height) or a diameter."""
    ob = _light(name, 'AREA', lumen / 1000, kelvin, at, to, scene)
    if isinstance(size, (int, float)):
        ob.data.shape, ob.data.size = 'DISK', size
    else:
        ob.data.shape, ob.data.size, ob.data.size_y = 'RECTANGLE', size[0], size[1]
    return ob


def spot(name, lumen, beam_deg, kelvin, at, to, size=.05, blend=.3, scene=None):
    """All lumens go into the beam (Blender by itself throws away what lies outside the cone)."""
    omega = 2 * math.pi * (1 - math.cos(math.radians(beam_deg / 2)))
    ob = _light(name, 'SPOT', lumen / 1000 * 4 * math.pi / omega, kelvin, at, to, scene)
    ob.data.spot_size, ob.data.spot_blend, ob.data.shadow_soft_size = math.radians(beam_deg), blend, size / 2
    return ob


def read_ies(path):
    """a lamp maker's measurement (IES LM-63, type C): angles down from the axis, angles round it, candela, lumen of it all"""
    with open(path, encoding='latin-1') as f:
        text = f.read()
    i = text.index('TILT=')
    head, rest = text[i:].split('\n', 1)
    v = rest.replace(',', ' ').split()
    if 'NONE' not in head.upper():
        raise ValueError('lamps with their own TILT table are not read: ' + path)
    factor, nv, nh, kind = float(v[2]), int(v[3]), int(v[4]), int(v[5])
    if kind != 1:
        raise ValueError('only type C files (the usual ones) are read: ' + path)
    factor *= float(v[10])
    n = [float(q) for q in v[13:]]
    V, H = np.array(n[:nv]), np.array(n[nv:nv + nh])
    I = np.array(n[nv + nh:nv + nh + nv * nh]).reshape(nh, nv) * factor
    area = lambda y, x: ((y[..., 1:] + y[..., :-1]) / 2 * np.diff(x)).sum(-1)
    ring = I[0] if nh == 1 else area(I.T, H) / (H[-1] - H[0])                 # the mean round the axis; a file may hold a quarter or a half
    a = np.radians(np.linspace(V[0], V[-1], 2000))
    lumen = float(area(np.interp(np.degrees(a), V, ring) * 2 * math.pi * np.sin(a), a))
    return dict(down=V, round=H, candela=I, lumen=lumen)


def ies(name, path, at, to, lumen=None, kelvin=3000, size=.05, scene=None):
    """A lamp with the measured light shape of a real one: the arcs on the wall, the bright core, the soft edge. Files: the
    makers of lamps give them away for planning; 19 free ones: python kit.py get ies-lamps. lumen: dimmed or stronger than the file says"""
    m = read_ies(path)
    # Cycles turns the candela of a file into its own watts; .1641 W gives them back in our units (1 W = 1000 lumen; measured in 4.5)
    ob = _light(name, 'POINT', .1641 * (lumen / m['lumen'] if lumen else 1), kelvin, at, to, scene)
    ob.data.shadow_soft_size = size / 2
    nt = ob.data.node_tree if ob.data.use_nodes else None
    if nt is None:
        ob.data.use_nodes = True
        nt = ob.data.node_tree
    em = next(n for n in nt.nodes if n.type == 'EMISSION')
    tex = nt.nodes.new('ShaderNodeTexIES')
    tex.mode, tex.filepath = 'EXTERNAL', os.path.abspath(path)
    nt.links.new(tex.outputs['Fac'], em.inputs['Strength'])
    ob['lumen'], ob['ies'] = lumen or m['lumen'], os.path.basename(path)
    return ob


def glow(mat, nits, kelvin=6500, rgb=None):
    """A thing one sees shining: phone 500, monitor 250, television 300, neon tube 3000, fluorescent tube 8000, candle flame 10000,
    frosted bulb 20000 to 130000 nits. Light for its surroundings comes along by itself; for small bright things add a lamp()."""
    mat.use_nodes = True
    b = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    c = np.array(rgb, float) if rgb is not None else kelvin_rgb(kelvin)
    c = c / float(c @ Y)
    b.inputs['Emission Color'].default_value = (*(c / c.max()), 1)
    b.inputs['Emission Strength'].default_value = nits / 1000 * float(c.max())
    return mat


def _world(scene):
    w = scene.world or bpy.data.worlds.new('World')
    scene.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    return w, w.node_tree


def daylight(scene, elevation=35, azimuth=180, haze=4, air=1):
    """Sun and blue sky in real strength. azimuth like a compass from above: 0 = the sun stands at +Y, 90 at +X, 180 at -Y, 270 at -X.
    haze 4 = usual air: its sunshine fits the real one from 5 to 65 degrees best (measured). 2 = very clear air, mountains: shade bluer (8500 K
    instead of 6900) and darker. 1 is Blender's default: sun up to twice too strong when it is low. 8 = milky.
    Through a window: the patch of sun ends (top of the window - height of the table) / tan(elevation) inside the room.
    Returns the direction towards the sun."""
    w, nt = _world(scene)
    sky, bg, out = nt.nodes.new('ShaderNodeTexSky'), nt.nodes.new('ShaderNodeBackground'), nt.nodes.new(
        'ShaderNodeOutputWorld')
    sky.sky_type = 'NISHITA' if 'NISHITA' in [i.identifier
        for i in sky.bl_rna.properties['sky_type'].enum_items] else 'MULTIPLE_SCATTERING'
    sky.sun_elevation, sky.sun_rotation = math.radians(elevation), math.radians(azimuth)
    sky.sun_disc, sky.sun_intensity, sky.air_density, sky.ozone_density = True, 1, air, 1
    setattr(sky, 'dust_density' if hasattr(sky, 'dust_density') else 'aerosol_density', haze)
    nt.links.new(sky.outputs[0], bg.inputs[0])
    nt.links.new(bg.outputs[0], out.inputs[0])
    a, e = math.radians(azimuth), math.radians(elevation)
    return Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))


def overcast(scene, lux=12000, kelvin=6800, ground=.2):
    """Grey sky, three times brighter overhead than at the horizon (the standard sky of the CIE). 1000 = dark rainy day, 12000 = usual."""
    w, nt = _world(scene)
    N, L = nt.nodes.new, nt.links.new
    geo, sep, ramp, bg, out = N('ShaderNodeTexCoord'), N('ShaderNodeSeparateXYZ'), N('ShaderNodeMapRange'), N(
        'ShaderNodeBackground'), N('ShaderNodeOutputWorld')
    L(geo.outputs['Generated'], sep.inputs[0])
    ramp.inputs['From Min'].default_value, ramp.inputs['From Max'].default_value = 0, 1
    ramp.inputs['To Min'].default_value, ramp.inputs['To Max'].default_value = 1 / 3, 1
    L(sep.outputs['Z'], ramp.inputs['Value'])
    below, mul = N('ShaderNodeMath'), N('ShaderNodeMix')
    below.operation = 'GREATER_THAN'
    below.inputs[1].default_value = 0
    L(sep.outputs['Z'], below.inputs[0])
    zenith = 9 * lux / 1000 / (7 * math.pi)
    mul.data_type = 'FLOAT'
    mul.inputs[2].default_value = ground * lux / 1000 / math.pi / zenith  # what the ground throws back
    L(below.outputs[0], mul.inputs[0])
    L(ramp.outputs[0], mul.inputs[3])
    st = N('ShaderNodeMath')
    st.operation = 'MULTIPLY'
    st.inputs[1].default_value = zenith
    L(mul.outputs[0], st.inputs[0])
    bg.inputs[0].default_value = (*kelvin_rgb(kelvin), 1)
    L(st.outputs[0], bg.inputs[1])
    L(bg.outputs[0], out.inputs[0])


# ------------------------------------------------------------------ small measuring pictures
class _Keep:
    """Sets things for a measuring picture and puts every one of them back."""
    def __init__(self):
        self.old = []

    def set(self, *what):
        """(owner, name, value), ... All old values are read before the first one is changed: with another file format the number of bits reads differently."""
        what = [x for x in what if hasattr(x[0], x[1])]
        self.old += [(o, n, getattr(o, n)) for o, n, _ in what]
        for o, n, v in what:
            setattr(o, n, v)

    def back(self):
        # the format first: while it is EXR, 8 bits cannot be set
        for o, n, v in sorted(self.old, key=lambda x: x[1] != 'file_format'):
            setattr(o, n, v)


def shoot(scene, cam, w=96, h=54, spp=48, bounces=None, threads=6):
    """A small linear picture, processor only, without the compositor, motion blur and focus. Units: thousands of nits."""
    k, r, c = _Keep(), scene.render, scene.cycles
    path = os.path.join(tempfile.gettempdir(), 'real_light_%d.exr' % os.getpid())
    try:
        k.set(*[(scene, 'camera', cam), (scene, 'use_nodes', False), (r, 'engine', 'CYCLES'), (c, 'device', 'CPU'), (r, 'threads_mode', 'FIXED'),
                        (r, 'threads', threads), (r, 'resolution_x', w), (r, 'resolution_y', h), (r, 'resolution_percentage', 100), (r, 'use_border', False),
                        (r, 'use_motion_blur', False), (r, 'use_persistent_data', False), (r, 'use_sequencer', False), (r, 'filepath', path),
                        (r, 'film_transparent', False), (r, 'use_file_extension', True), (r, 'use_overwrite', True), (c, 'samples', spp), (c, 'use_denoising', False),
                        (c, 'use_adaptive_sampling', False), (c, 'time_limit', 0), (c, 'film_exposure', 1), (cam.data.dof, 'use_dof', False),
                        (r.image_settings, 'file_format', 'OPEN_EXR'), (r.image_settings, 'color_mode', 'RGB'), (r.image_settings, 'color_depth', '32')])
        if bounces is not None:
            k.set(*[(c, n, bounces) for n in ('max_bounces', 'diffuse_bounces', 'glossy_bounces',
                        'transmission_bounces')])
        bpy.ops.render.render(write_still=True, scene=scene.name)  # this scene, not the one that is open
        im = bpy.data.images.load(path)
        a = np.array(im.pixels[:], dtype=np.float64).reshape(im.size[1], im.size[0], -1)[::-1, :, :3]
        bpy.data.images.remove(im)
    finally:
        k.back()
        if os.path.exists(path):
            os.remove(path)
    return a


def _probe(scene, mesh_fn, albedo, at, view, dist, scale):
    me = mesh_fn()
    m = bpy.data.materials.new('rl_probe')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    d, o = t.nodes.new('ShaderNodeBsdfDiffuse'), t.nodes.new('ShaderNodeOutputMaterial')
    d.inputs[0].default_value = (albedo, albedo, albedo, 1)
    t.links.new(d.outputs[0], o.inputs[0])
    me.materials.append(m)
    p = bpy.data.objects.new('rl_probe', me)
    scene.collection.objects.link(p)
    p.location = at
    cd = bpy.data.cameras.new('rl_probe')
    cd.type, cd.ortho_scale, cd.clip_start, cd.clip_end = 'ORTHO', scale, dist * .02, dist * 1.6
    cam = bpy.data.objects.new('rl_probe', cd)
    scene.collection.objects.link(cam)
    view = Vector(view).normalized()
    cam.location = Vector(at) + view * dist
    cam.rotation_euler = view.to_track_quat('Z', 'Y').to_euler()
    return p, cam, me, m, cd


def _away(p, cam, me, m, cd):
    bpy.data.objects.remove(p)
    bpy.data.objects.remove(cam)
    bpy.data.meshes.remove(me)
    bpy.data.materials.remove(m)
    bpy.data.cameras.remove(cd)


def lux(scene, at, normal=(0, 0, 1), spp=256, bounces=None):
    """What a light meter shows that lies at this point and looks along `normal`: (lux, linear colour)."""
    n = Vector(normal).normalized()

    def quad():
        q, s = n.to_track_quat('Z', 'Y'), .005
        me = bpy.data.meshes.new('rl_probe')
        me.from_pydata([q @ Vector(v) for v in ((-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0))], [], [(0, 1, 2, 3)])
        return me
    things = _probe(scene, quad, 1, Vector(at) + n * .0005, n, .02, .006)
    try:
        c = shoot(scene, things[1], 12, 12, spp, bounces).mean((0, 1)) * math.pi
    finally:
        _away(*things)
    return float(c @ Y) * 1000, c


def stuck(scene, at, r):
    """Name of the thing that a ball at this place would cut, or that it is inside of; None = free."""
    dg, at = bpy.context.evaluated_depsgraph_get(), Vector(at)
    for i in range(60):
        z = 1 - (2 * i + 1) / 60
        a, q = i * math.pi * (3 - math.sqrt(5)), math.sqrt(1 - z * z)
        ok, p, n, f, ob, m = scene.ray_cast(dg, at, Vector((q * math.cos(a), q * math.sin(a), z)), distance=r)
        if ok and not ob.hide_render:
            return ob.name
    inside = {}
    for d in map(Vector, ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))):
        ok, p, n, f, ob, m = scene.ray_cast(dg, at, d)
        if ok and n.dot(d) > 0:
            inside.setdefault(ob.name, []).append(ob)
    for name, obs in inside.items():
        # a small closed thing all around (a room is larger); five of six: it may stand exactly on the floor
        if len(obs) > 4 and min(obs[0].dimensions) < 1.5:
            return name
    return None


def ball(scene, at, radius=.05, spp=300):
    """The grey ball of the film crews at the place of the subject, seen from the camera. Lit against shaded side in stops, lux, colours.
    In a patch of sun measure several places: in the sun, beside it, in the depth of the room."""
    cam, was, at = scene.camera, stuck(scene, at, radius), tuple(at)
    note = ''
    if was:
        for i in range(1, 13):
            up = (at[0], at[1], at[2] + i * radius)
            if not stuck(scene, up, radius):
                note, at = ' (the place given was inside %s: measured %.0f cm higher)' % (was, i * radius * 100), up
                break
        else:
            note = ' (WRONG, THE BALL IS STUCK IN %s: give another place)' % was
    bpy.context.view_layer.update()  # a camera placed a moment ago still says (0, 0, 0)
    view = (cam.matrix_world.translation - Vector(at)).normalized()

    def sphere():
        import bmesh
        me, b = bpy.data.meshes.new('rl_probe'), bmesh.new()
        bmesh.ops.create_uvsphere(b, u_segments=48, v_segments=24, radius=radius)
        for f in b.faces:
            f.smooth = True
        b.to_mesh(me)
        b.free()
        return me
    things = _probe(scene, sphere, .18, at, view, radius * 3, radius * 2)
    try:
        a = shoot(scene, things[1], 48, 48, spp)
    finally:
        _away(*things)
    v, u = np.mgrid[0:48, 0:48]
    x, y = (u - 23.5) / 24, (23.5 - v) / 24
    r2 = x * x + y * y
    on = r2 < .92 ** 2  # the very edge belongs to the background
    # averaged over 7 x 7 points: single dark points are only noise
    lum, n, k = np.zeros((48, 48)), np.zeros((48, 48)), 3
    p, m = np.pad((a @ Y) * on, k), np.pad(on * 1.0, k)
    for dy in range(2 * k + 1):
        for dx in range(2 * k + 1):
            lum += p[dy:dy + 48, dx:dx + 48]
            n += m[dy:dy + 48, dx:dx + 48]
    lum /= np.maximum(n, 1)
    w = on & (lum >= np.percentile(lum[on], 90))
    lit, shade = a[w].mean(0), a[on & (lum <= np.percentile(lum[on], 10))].mean(0)
    hi, lo = float(lit @ Y), float(shade @ Y)
    stops = math.log2(max(hi, 1e-12) / max(lo, 1e-12))
    kl, ks = rgb_kelvin(lit), rgb_kelvin(shade)
    top = float(hi) * math.pi / .18 * 1000
    side = 'left' if x[w].mean() < -.25 else 'right' if x[w].mean() > .25 else 'front'
    height = 'above' if y[w].mean() > .25 else 'below' if y[w].mean() < -.25 else 'level'
    word = ('FLAT, only an office ceiling looks like this. Keep one main light, halve the rest' if stops < 1 else 'soft, like a grey sky' if stops < 2 else
            'natural, like sunshine or a lit room' if stops < 3.8 else 'strong, like one window or one lamp in a dark room' if stops < 5 else
            'NEARLY BLACK shade. Sun through a window into a room gives 5 to 6 in reality. Lighter walls, more bounces, a second window or a white board beside the camera')
    say = ('ball at (%.2f %.2f %.2f)%s: %s lux on the lit side (like EV %.1f, %s), light from %s %s, shaded side %.1f stops darker: %s; colours %d K lit, %d K shaded%s'
           % (*at, note, format(int(top), ','), math.log2(max(top, 1e-9) / 250 * 100), place(math.log2(max(top, 1e-9) / 250 * 100)), side, height, stops, word, kl, ks,
              ' (outdoors the shade would be bluer; in a room warm walls and wood do this)' if top > 20000 and stops > 1 and ks < kl * .95 else ''))
    return dict(lux=top, stops=stops, side=side, height=height, kelvin=(kl, ks), say=say, at=at, stuck=was)


def meter(scene, cam=None, spp=32):
    """The light meter in the camera, centre-weighted, blind to the brightest and darkest twentieth: (EV100, nits)."""
    r = scene.render
    h = max(24, int(round(96 * r.resolution_y / r.resolution_x)) // 4 * 4)
    a = shoot(scene, cam or scene.camera, 96, h, spp) @ Y
    # fields, not points: in dappled light many a point stays black by chance
    a = a.reshape(h // 4, 4, 24, 4).mean((1, 3))
    v, u = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    w = np.exp(-(((u / a.shape[1] - .5) / .33) ** 2 + ((v / a.shape[0] - .5) / .33) ** 2)) + .15
    lo, hi = np.percentile(a, 5), np.percentile(a, 95)
    ok = (a >= lo) & (a <= hi)
    nits = 1000 * math.exp(float((np.log(np.maximum(a[ok], 1e-9)) * w[ok]).sum() / w[ok].sum()))
    return math.log2(nits / .125), nits


# ------------------------------------------------------------------ camera
def sharp(lens, f, focus, sensor=36, width=3840, pixels=2.0):
    """(near, far) in metres: what is sharp, that is, smeared over no more than `pixels` of a picture `width` pixels wide."""
    c = sensor / width * pixels
    H = lens * lens / (f * c) / 1000 + lens / 1000
    if focus is None or focus >= H:
        return H / 2, math.inf
    d = focus
    return d * (H - lens / 1000) / (H + d - 2 * lens / 1000), (d * (H - lens / 1000) / (H - d) if d < H else math.inf)


def camera(scene, cam=None, lens=35, f=5.6, ev='meter', kelvin=5600, tint=0, focus=None, angle=180, sensor=None,
    over=0.0, look='AgX - Medium High Contrast'):
    """Sets the camera like a camera person: lens (mm; the sensor stays as the camera has it, 36 mm in a new one,
    or sensor=), stop, focus (metres, or None = everything sharp up to the horizon),
    shutter angle (180 = the usual film look, half the picture time; 45 = crisp sport), white balance in kelvin. ev = the light of the
    place as EV at ISO 100, or 'meter' (then call it last, when light and things stand; start with over=0). over = +1 makes the picture one
    stop brighter. Sets the view transform to AgX with this look (look=None leaves it). Says which ISO or grey filter a real camera needs."""
    cam = cam or scene.camera
    d, r, vs = cam.data, scene.render, scene.view_settings
    sensor = sensor or d.sensor_width
    d.sensor_width, d.lens = sensor, lens
    if ev == 'meter':
        ev = meter(scene, cam)[0]
    fps = r.fps / r.fps_base
    t = angle / 360 / fps
    near_inf = sharp(lens, f, None, sensor)[0] * 2
    d.dof.use_dof, d.dof.aperture_fstop, d.dof.focus_distance = True, f, focus if focus else near_inf
    r.use_motion_blur, r.motion_blur_shutter = angle > 0, angle / 360
    if look:
        vs.view_transform = look.split(' - ')[0]
        vs.look = look
    vs.exposure = GREY - ev + over
    vs.gamma = 1
    if hasattr(vs, 'use_white_balance'):
        vs.use_white_balance, vs.white_balance_temperature, vs.white_balance_tint = True, kelvin, tint
    iso = 100 * 2 ** (math.log2(f * f / t) - ev + over) if t else 100
    near, far = sharp(lens, f, focus, sensor)
    gear = ('a grey filter of %.1f stops at ISO 100' % math.log2(100 / iso) if iso < 80
        else 'ISO %d' % (round(iso / 50) * 50))
    noise = '' if iso < 1700 else ': a little grain is natural' if iso < 7000 else ': a real camera would show clear noise; open the stop or light the place'
    say = ('EV %.1f (%s); %.3g mm, f/%g, 1/%d s, %d K: a real camera needs %s%s. Sharp from %.2f m to %s. Blender exposure %.2f'
           % (ev, place(ev), lens, f, round(1 / t) if t else 0, kelvin, gear, noise, near, 'the horizon' if far > 1e4 else '%.2f m' % far, vs.exposure))
    return dict(ev=ev, iso=iso, near=near, far=far, exposure=vs.exposure, say=say)


# ------------------------------------------------------------------ what is there
def audit(scene):
    """Every light as a real thing. Returns the lines; those that begin with '!' cannot be real beside the others."""
    rows, bulbs, sun = [], [], 0
    for o in scene.objects:
        # a portal gives no light of its own
        if o.type != 'LIGHT' or o.hide_render or getattr(getattr(o.data, 'cycles', None), 'is_portal', False):
            continue
        l, col = o.data, np.array(o.data.color)
        if getattr(l, 'use_temperature', False):
            col = col * np.array(kelvin_rgb(l.temperature)) / float(np.array(kelvin_rgb(l.temperature)).max())
        y = float(col @ Y) * l.energy * 2 ** getattr(l, 'exposure', 0)
        if l.type == 'SUN':
            sun = max(sun, y * 1000)
            rows.append((y * 1000, 'SUN',
                    '%s: %s lux (real: 100,000 at noon, 80,000 two hours before sunset), %d K' % (o.name,
                        format(int(y * 1000), ','), rgb_kelvin(col))))
            continue
        lm = y * 1000
        if l.type == 'SPOT':
            lm *= (1 - math.cos(l.spot_size / 2)) / 2
        n = min(LAMPS, key=lambda k: abs(math.log(max(lm, 1e-6) / LAMPS[k][0])))
        like = 'like: ' + n if .4 < lm / LAMPS[n][0] < 2.5 else 'like %s bulbs of 800 lm' % format(round(lm / 800),
            ',') if lm > 800 else 'weaker than a candle' if lm < 8 else ''
        bulbs.append((lm, o.name))
        rows.append((lm, l.type,
                '%s: %s lumen, %d K, %s' % (o.name, format(int(round(lm)), ','), rgb_kelvin(col), like)))
    out = ['%s %s' % (k.ljust(5), s) for _, k, s in sorted(rows, key=lambda r: -r[0])]
    if scene.camera:
        ev = GREY - scene.view_settings.exposure
        out.append('CAMERA is set for EV %.1f: %s' % (ev, place(ev)))
        m = meter(scene)[0]
        out.append('%s METER reads EV %.1f (%s): the picture comes out %s' % ('!' if abs(m - ev) > 1.5 else ' ', m, place(m), 'as metered' if abs(m - ev) < .5 else
                                                                             '%.1f stops too %s' % (abs(m - ev), 'bright' if m > ev else 'dark')))
    big = [b for b in bulbs if b[0] > 20000]
    if big and (sun or scene.world):
        out.append('! %d lamp(s) above 20,000 lumen (%s): only film lamps and stadiums are so strong. Beside real daylight nothing indoors reaches 3,000'
                   % (len(big), ', '.join(n for _, n in big[:4])))
    if sun > 200000:
        out.append(
            '! the sun is %.0f times as strong as the real one; with Blender\'s sky at strength 1 its shadows get black. Use daylight()' % (
                sun / 100000))
    b = scene.cycles.diffuse_bounces if scene.render.engine == 'CYCLES' else 9
    if min(b, scene.cycles.max_bounces) < 4:
        out.append(
            '! light may bounce only %d times: rooms and shaded walls come out too dark. Take 4 outdoors, 6 to 8 in rooms' % min(
                b, scene.cycles.max_bounces))
    return out


if __name__ == '__main__' and '--' in sys.argv:
    a = sys.argv[sys.argv.index('--') + 1:]
    sc = bpy.context.scene
    opt = lambda n, d=None: a[a.index(n) + 1] if n in a else d
    if opt('--frame'):
        sc.frame_set(int(opt('--frame')))
    if 'audit' in a:
        print('\n'.join(['LIGHT ' + s for s in audit(sc)]))
    if 'meter' in a:
        e, n = meter(sc)
        print('LIGHT meter: EV %.1f, %s nits on average: %s. rl.camera(scene, ev=%.1f) exposes for it' % (e,
                format(int(n), ','), place(e), e))
    if 'ball' in a:
        if not opt('--at'):
            sys.exit('ball needs --at x,y,z (metres): the place of the subject, a little above it')
        print('LIGHT ' + ball(sc, tuple(float(v) for v in opt('--at').split(',')))['say'])
