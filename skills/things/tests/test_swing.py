"""Swinging and hitting against the formulas of physics, and the keys in Blender.

    python kit.py test test_swing        3 s, processor only; must end with ALL RIGHT

Checks: time of one swing and its height against the formulas; energy at the hit; every bounce keeps the share it was
told; never through the stop; equal hits at 24, 30 and 60 pictures a second; a hit that falls exactly on a picture;
the cord keeps its length; the bell's first two hits on the same side; a bell nobody pulls stays silent.
"""

# kit: runs=blender

import sys, os, math
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import swing
bad = 0


def ok(c, t):
    global bad
    print('TEST ok ' if c else 'TEST BAD', t)
    bad += not c


k = swing.hinge(None, start=5, length=.25, wide=0, air=0, frames=960, fps=24)
a = k['angle']
t = (k['frames'] - 1) / 24
z = [t[i] - a[i] * (t[i + 1] - t[i]) / (a[i + 1] - a[i]) for i in range(len(a) - 1) if a[i] > 0 >= a[i + 1]]
T = np.diff(z).mean()
ok(abs(T / (2 * math.pi * math.sqrt(.25 / 9.81)) - 1) < .001,
    'small swing takes %.4f s, formula %.4f' % (T, 2 * math.pi * math.sqrt(.25 / 9.81)))
ok(abs(a[-400:].max() - 5) < .02, 'without friction still %.3f of 5 degrees after 40 s' % a[-400:].max())
k = swing.hinge(None, start=90, length=.25, wide=0, air=0, stops=[(0, .5)], frames=200, fps=24)
v = math.sqrt(2 * 9.81 * .25) / .25 * .4
ok(abs(k['hits'][0]['speed'] / v - 1) < .002,
    'falls from 90 degrees: hits with %.3f m/s, energy says %.3f' % (k['hits'][0]['speed'], v))
ok(abs(k['hits'][1]['speed'] / k['hits'][0]['speed'] - .5) < .003
    and abs(k['hits'][2]['speed'] / k['hits'][1]['speed'] - .5) < .003,
    'every bounce keeps half the speed: %s' % [h['speed'] for h in k['hits'][:4]])
ok(k['angle'].min() > -1e-6, 'never through the stop (lowest %.6f degrees)' % k['angle'].min())
H = [[h['t'] for h in swing.hinge(None, start=70, length=.21, stops=[(0, .25)], frames=int(4 * f), fps=f)['hits'][:3]]
    for f in (24, 30, 60)]
ok(np.ptp(np.array(H), 0).max() < .0002, 'the same hits at 24, 30, 60 pictures a second: %s' % H[0])
k = swing.hinge(None, start=70, length=.21, stops=[(0, .25)], frames=100, fps=24, on_picture=0)
ok(abs(k['hits'][0]['frame'] - round(k['hits'][0]['frame'])) < .01,
    'first hit falls on picture %.2f' % k['hits'][0]['frame'])
k = swing.hinge(None, 'Z', start=0, push=65, weight=False, friction=9, stops=[(-2, .1), (88, .3)], frames=240, fps=24)
ok(k['hits'] and k['angle'].max() <= 88.0001 and np.ptp(k['angle'][-20:]) < .01,
    'pushed gate: %s; comes to rest at %.1f degrees' % (k['say'], k['angle'][-1]))
k = swing.hinge(None, start=70, down=-90, length=.21, stops=[(0, .25)], first=30, frames=120, fps=24)
q = k['hits'][0]
ok(k['angle'][-100:].max() < .05 and abs(q['film'] - q['t'] - 29 / 24) < 1e-3,
    'the lid of the example falls shut and stays shut (%.2f degrees); hit at second %.3f of the film = picture %.1f' % (
        k['angle'][-1], q['film'], q['frame']))
k = swing.hang(None, length=.9, push=(.35, .1), air=0, frames=480, fps=24)
P = k['path']
ok(abs(np.linalg.norm(P, axis=1) - .9).max() < 1e-4, 'the cord keeps its length')
h = P[:, 2].max() + .9
ok(abs(h / ((.35 ** 2 + .1 ** 2) / 2 / 9.81) - 1) < .02,
    'lamp rises %.2f mm, energy says %.2f' % (1000 * h, 1000 * (.35 ** 2 + .1 ** 2) / 2 / 9.81))
k = swing.bell(None, None, frames=140, fps=24)
s = [h['side'] for h in k['hits'][:4]]
ok(len(s) >= 3 and s[0] == s[1],
    'bell: the first two hits on the same side, nobody would animate that: %s' % k['say'][:190])
k0 = swing.bell(None, None, pull=(), frames=60, fps=24)
ok(not k0['hits'] and abs(k0['angle']).max() < 1e-9, 'a bell nobody pulls stays silent')
ok(swing.loud([dict(speed=1), dict(speed=.5)])[1] == (-5.0, -9.0),
    'half the speed: 5 dB quieter below, 9 dB above 1.2 kHz')
try:
    import bpy
    from mathutils import Vector
    o = bpy.data.objects.new('Lamp', None)
    bpy.context.scene.collection.objects.link(o)
    k = swing.hang(o, length=.9, push=(.35, .1), frames=60, fps=24)
    e = 0
    for f in (1, 13, 37, 60):
        bpy.context.scene.frame_set(f)
        i = int((f - 1) * swing.SUB)
        e = max(e, (o.matrix_world @ Vector((0, 0, -.9)) - Vector(k['path'][i])).length)
    ok(e < 1e-4, 'in Blender the lamp is where it was computed (%.5f mm off)' % (1000 * e))
    o = bpy.data.objects.new('Lid', None)
    bpy.context.scene.collection.objects.link(o)
    k = swing.hinge(o, 'X', start=70, stops=[(0, .3)], frames=60, fps=24)
    bpy.context.scene.frame_set(1)
    ok(abs(math.degrees(o.rotation_euler.x) - 70) < .01, 'and the lid starts at 70 degrees')
except ImportError:
    print('NOT TESTED: the keys in Blender (start this file with blender -b --factory-startup -P)')
print('ALL RIGHT' if not bad else 'WRONG: %d things' % bad)
sys.stdout.flush()
'bpy' in sys.modules and os._exit(bad)
