"""Does real_light.py tell the truth? Known lamps and skies, measured with its own light meter.

    python kit.py test test_real_light          40 s, processor only; must end with ALL RIGHT
"""

# kit: runs=blender

import math, os, sys
import bpy, numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import real_light as rl
bad = []


def check(name, got, want, tol):
    ok = abs(got - want) <= tol
    print('%s %-62s %10.2f  should be %10.2f' % ('ok ' if ok else 'BAD', name, got, want))
    ok or bad.append(name)


def empty():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.world = bpy.data.worlds.new('w')
    s.world.use_nodes = True
    s.world.node_tree.nodes['Background'].inputs[1].default_value = 0
    s.render.engine = 'CYCLES'
    return s


def floor(s, z=0, grey=.18, size=20):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    o = bpy.context.object
    m = bpy.data.materials.new('f')
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (grey, grey, grey, 1)
    b.inputs['Roughness'].default_value = 1
    b.inputs['Specular IOR Level'].default_value = 0
    o.data.materials.append(m)
    return o


s = empty()
for what in ('bulb', 'candle'):
    o = rl.lamp('L', what, at=(0, 0, 1))
    check('%s at 1 m, lux' % what, rl.lux(s, (0, 0, 0))[0], rl.LAMPS[what][0] / 4 / math.pi,
        rl.LAMPS[what][0] / 4 / math.pi * .02)
    bpy.data.objects.remove(o)
o = rl.panel('P', 3000, 4000, .1, (0, 0, 2), (0, 0, 0))
check('panel of 3000 lm at 2 m, lux', rl.lux(s, (0, 0, 0))[0], 3000 / math.pi / 4, 6)
bpy.data.objects.remove(o)
f = moviekit.temp('test_real_light') + '/made_up.ies'          # a made-up lamp: 1000 cd on the axis, falls with the cosine, nothing beyond 90 degrees
V = list(range(0, 181, 5))
with open(f, 'w') as q:
    q.write('IESNA:LM-63-2002\n[TEST] made up\nTILT=NONE\n1 1000 1 %d 1 1 2 -.1 0 0\n1 1 20\n%s\n0\n%s\n' % (len(V), ' '.join(map(str, V)),
            ' '.join('%.2f' % (1000 * max(0, math.cos(math.radians(a)))) for a in V)))
o = rl.ies('I', f, (0, 0, 2), (0, 0, 0), kelvin=6500)
check('lamp with a measured shape: lumen in the file', rl.read_ies(f)['lumen'], 1000 * math.pi, 12)
check('   1000 candela straight down at 2 m, lux', rl.lux(s, (0, 0, 0))[0], 250, 8)
check('   45 degrees to the side: a quarter of it', rl.lux(s, (2, 0, 0))[0], 250 / 4, 4)
bpy.data.objects.remove(o)
o = rl.spot('S', 300, 30, 5000, (0, 0, 2), (0, 0, 0), blend=0)
w = 2 * math.pi * (1 - math.cos(math.radians(15)))
check('torch of 300 lm, 30 degrees, at 2 m, lux', rl.lux(s, (0, 0, 0))[0], 300 / w / 4, 8)
check('   and its audit, lumen',
    float(next(l for l in rl.audit(s) if 'S:' in l).split(':')[1].split()[0].replace(',', '')), 300, 6)
bpy.data.objects.remove(o)
rl.overcast(s, 12000)
check('grey sky of 12,000 lux', rl.lux(s, (0, 0, 0))[0], 12000, 250)
sun = rl.daylight(s, 35, 90)
check('sun and sky across the sun at 35 degrees, thousand lux', rl.lux(s, (0, 0, 0), sun)[0] / 1000, 120, 8)
check('   the sun stands in the east (+X)',
    rl.lux(s, (0, 0, 0), (1, 0, 0))[0] / rl.lux(s, (0, 0, 0), (-1, 0, 0))[0] > 4, 1, 0)
check('colour of a 2700 K lamp read back', rl.rgb_kelvin(rl.kelvin_rgb(2700)), 2700, 60)
# grey card in full sun, exposed as a light meter says (EV from the light that falls on it): must become middle grey
floor(s)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
s.collection.objects.link(cam)
s.camera = cam
cam.location = (0, 0, 3)
s.render.fps = 24
ev, nits = rl.meter(s)
E = rl.lux(s, (0, 0, .01))[0]
check('meter against lux: grey card, nits', nits, E * .18 / math.pi, E * .18 / math.pi * .05)
r = rl.camera(s, lens=35, f=8, ev='meter', focus=3)
a = rl.shoot(s, cam) @ rl.Y * 2 ** r['exposure']
check('grey card in the exposed picture', float(np.median(a)), .18, .01)
print('   ' + r['say'])
check('full sun is EV 15', ev, 14.9, .6)
near, far = rl.sharp(28, 8, None)
check('28 mm f/8: sharp from (m), blur below 2 pixels of 4K', near, 28 * 28 / (8 * 36 / 3840 * 2) / 2000, .05)
# camera moved a moment ago
cam.location = (0, -3, 1.4)
rl.daylight(s, 40, 260)
b = rl.ball(s, (0, 0, 1))
print('   ' + b['say'])
best = rl.lux(s, (0, 0, 1), (-.75, -.13, .64))[0]
worst = min(rl.lux(s, (0, 0, 1), v)[0] for v in ((.8, -.5, .2), (.8, -.5, -.3), (.6, -.6, -.5)))
check('ball against the light meter, lit side (its cap averages, so a little less), thousand lux', b['lux'] / 1000,
    best / 1000, best / 1000 * .16)
check('   shaded side, stops', b['stops'], math.log2(best / worst), .5)
check('   light comes from the left', b['side'] == 'left', 1, 0)
# settings must be as before
s.cycles.samples = 77
s.render.resolution_x = 1234
rl.meter(s)
check('settings put back', s.cycles.samples + s.render.resolution_x, 77 + 1234, 0)
check('probes removed', len(s.objects), 2, 0)
rl._light('Too', 'POINT', 100, 3000, (0, 0, 2))
s.cycles.diffuse_bounces = 1
rows = rl.audit(s)
print('\n'.join('   ' + x for x in rows))
check('audit finds the 100 W lamp and the missing bounces', sum(x.startswith('!') for x in rows), 2, 0)
s = empty()
floor(s)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
s.collection.objects.link(cam)
s.camera = cam
cam.location = (0, 0, 2.5)
s.world.node_tree.nodes['Background'].inputs[1].default_value = 4
s.cycles.diffuse_bounces = 2
import random
R = random.Random(1)
vs = [(x + dx, y + dy,
        3) for x, y in [(R.uniform(-9, 9), R.uniform(-9, 9)) for _ in range(2600)] for dx, dy in ((-.3, -.3),
        (.3, -.3), (.3, .3), (-.3, .3))]
me = bpy.data.meshes.new('roof')
me.from_pydata(vs, [], [tuple(range(4 * i, 4 * i + 4)) for i in range(2600)])
s.collection.objects.link(bpy.data.objects.new('roof', me))
me.materials.append(bpy.data.materials.new('black'))
few, many = rl.meter(s, spp=8)[0], rl.meter(s, spp=600)[0]
check('light through a roof of leaves: hasty meter against patient one, EV', few, many, .35)
other = bpy.data.scenes.new('other')
other.world = bpy.data.worlds.new('dark')
other.world.use_nodes = True
other.world.node_tree.nodes['Background'].inputs[1].default_value = 0
rl.lamp('B', 'bulb', at=(0, 0, 1), scene=other)
check('a second scene is measured, not the open one: lux', rl.lux(other, (0, 0, 0))[0], 800 / 4 / math.pi, 2)
# what a fresh helper found on 2026-12-27: a measuring picture left the scene at 16-bit PNG; a ball inside a banana; a
# portal counted as a lamp; old view transform kept
s = empty()
floor(s)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
s.collection.objects.link(cam)
s.camera = cam
cam.location = (0, -2, 1.5)
cam.rotation_euler = (1.2, 0, 0)
rl.daylight(s, 40, 200)
i = s.render.image_settings
for kind, mode, depth in (('PNG', 'RGB', '8'), ('PNG', 'RGBA', '16'), ('JPEG', 'RGB', '8'), ('TIFF', 'RGB', '8'),
    ('OPEN_EXR', 'RGBA', '16')):
    i.file_format = kind
    i.color_mode = mode
    i.color_depth = depth
    s.render.filepath = '//x'
    rl.meter(s, spp=1)
    check('picture format %s %s %s bit is put back' % (kind, mode, depth),
        (i.file_format, i.color_mode, i.color_depth, s.render.filepath) == (kind, mode, depth, '//x'), 1, 0)
bpy.ops.mesh.primitive_cube_add(size=.3, location=(0, 0, .15))
box = bpy.context.object
box.name = 'Loaf'
bpy.context.view_layer.update()
b = rl.ball(s, (0, 0, .15), spp=20)
print('   ' + b['say'][:150])
check('a ball inside a loaf is lifted out of it, m', b['at'][2], .35, .051)
check('   and it is said', 'Loaf' in b['say'], 1, 0)
check('a free ball stays', rl.ball(s, (.6, 0, .3), spp=5)['at'][2], .3, 0)
p = rl.panel('Portal', 10000, 6500, 1, (0, 1, 1), (0, 0, 1))
n = len([l for l in rl.audit(s) if 'Portal' in l])
p.data.cycles.is_portal = True
check('a portal is no lamp', n - len([l for l in rl.audit(s) if 'Portal' in l]), 1, 0)
s.view_settings.view_transform = 'Filmic'
rl.camera(s, ev=12)
check('camera() sets the view transform',
    (s.view_settings.view_transform, s.view_settings.look) == ('AgX', 'AgX - Medium High Contrast'), 1, 0)
print('ALL RIGHT' if not bad else 'WRONG: ' + ', '.join(bad))
