"""Does sweep find the thing in the way, from the right angle on, and only that?

    python kit.py test test_sweep        2 to 5 s, processor only; must end with ALL RIGHT

A door of 90 cm, a stool that stands in its way at 37 degrees, a floor 10 mm below it; all distances are known.
"""

# kit: runs=blender

import os, sys, math, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy, sweep
T0, bad, sc = time.time(), [], bpy.context.scene


def ok(n, good, what=''):
    print('TEST %s  %s  %s' % ('ok ' if good else 'BAD', n, what))
    good or bad.append(n)


def box(n, lo, hi, parent=None):
    v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    me = bpy.data.meshes.new(n)
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    o = bpy.data.objects.new(n, me)
    sc.collection.objects.link(o)
    o.parent = parent
    return o


for o in list(sc.objects):
    bpy.data.objects.remove(o)
# hinge at the origin, the shut door runs along +X
h = bpy.data.objects.new('Hinge', None)
sc.collection.objects.link(h)
d = box('Door', (0, -.02, .01), (.9, .02, 2.0), h)
box('Frame', (-.1, -.03, 0), (0, .03, 2.1))
box('Floor', (-3, -3, -.1), (3, 3, 0))
stool = box('Stool', (.55, .60, 0), (.75, .80, .45))
bpy.context.view_layer.update()
r = sweep.turn(sc, [d], h, 'Z', 0, 90)
ok('finds what stands in the way', [q['thing'] for q in r['hits']] == ['Stool'],
    [(q['thing'], q['first'], q['last']) for q in r['hits']])
a = float(r['hits'][0]['first'].split()[0]) if r['hits'] else 0
ok('from the right angle on', 34 <= a <= 42, a)
ok('frame and floor do not count', 'Frame' in r['rest'] and all(q['thing'] == 'Stool' for q in r['hits']), r['rest'])
ok('nothing was moved', abs(h.rotation_euler.z) < 1e-9)
stool.location = (.10, .10, 0)
bpy.context.view_layer.update()
r = sweep.turn(sc, [d], h, 'Z', 0, 90)
ok('names the floor when that is nearest', r['thing'] == 'Floor' and abs(r['gap'] - .010) < 1e-4,
    '%.1f mm' % (1000 * r['gap']))
r = sweep.turn(sc, [d], h, 'Z', 0, 90, skip=('Floor',))
want = math.hypot(.65, .70) - math.hypot(.9, .02)
ok('smallest gap in millimetres', not r['hits'] and abs(r['gap'] - want) < .006,
    '%.1f, true %.1f' % (1000 * r['gap'], 1000 * want))
stool.location = (-.77, .10, 0)
bpy.context.view_layer.update()
r = sweep.turn(sc, [d], h, 'Z', 0, 88)
ok('sees what lies just behind the end', bool(r['hits']) or r['gap'] < .03,
    (r['at'], round(1000 * r['gap'], 1), r['hits']))
stool.location = (0, 0, 0)
h.rotation_euler = (0, 0, 0)
h.keyframe_insert('rotation_euler', frame=1)
h.rotation_euler = (0, 0, math.radians(90))
h.keyframe_insert('rotation_euler', frame=25)
r = sweep.frames(sc, [d], 1, 25)
ok('follows the keys', [q['thing'] for q in r['hits']] == ['Stool'], [(q['first'], q['last']) for q in r['hits']])
print('%s  %.1f s' % ('ALL RIGHT' if not bad else 'WRONG: ' + ', '.join(bad), time.time() - T0))
sys.stdout.flush()
os._exit(bool(bad))
