"""Does objects.fall() obey physics?

    python kit.py test test_fall        5 s, processor only; must end with ALL RIGHT

Three things fall on a table; checked: the time of the fall against the formula, nothing sinks into the table,
everything rests on it, no simulation is left behind. Then two cartons that lean by 9 and 20 degrees: up to 14 degrees
they right themselves, beyond that they tip over. The three things are made here (an egg shape, a marble, a beaker);
if the library holds NVIDIA's aubergine, marble and beaker, those fall as well, with their true weight.
"""

# kit: runs=blender

import bpy, sys, os, math, time
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import objects as lib
from mathutils import Euler
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.02))
table = bpy.context.object
table.scale = (1.6, 1.0, 0.04)
bad = []


def say(what, ok, more=''):
    print('TEST %s  %s: %s' % ('ok ' if ok else 'BAD', what, more))
    ok or bad.append(what)


def turned(name, outline, kg, bounce, n=40):
    """a round thing out of its outline [(radius, height), ...], origin at the bottom like all things of the library"""
    V = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z) for r, z in outline for k in range(n)]
    F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(outline) - 1)
         for k in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F + [tuple(range(n - 1, -1, -1)), tuple(range(len(V) - n, len(V)))])
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    o['mass_kg'], o['bounce'] = kg, bounce
    return o


ball = lambda r, w=1.0: [(max(1e-4, w * r * math.sin(a)), r - r * math.cos(a)) for a in np.linspace(0, math.pi, 21)]
SETS = {'made here': [turned('egg', ball(.11, .45), .35, .2), turned('marble', ball(.008), .006, .5),
        turned('beaker', [(.043, 0), (.043, .118), (.040, .118), (.040, .004)], .16, .2)]}
NV = ('nv_food_produce_eggplant_a01', 'nv_toy_marble_a03', 'nv_labware_beaker_500ml_a01')
if all(os.path.isdir(moviekit.objects('models', n)) for n in NV) and os.path.isdir(lib.KIT):
    SETS['library'] = [lib.model(n)[0] for n in NV]
low = lambda o: min((o.matrix_world @ v.co).z for v in o.data.vertices)
for kind, (egg, marble, beaker) in SETS.items():
    sc.frame_set(1)
    egg.location = (-0.3, 0, 0.50)
    egg.rotation_mode = 'XYZ'
    egg.rotation_euler = Euler((0.5, 0.3, 0.2))
    marble.location = (0.15, 0.1, 0.30)
    beaker.location = (0.45, -0.1, 0.05)
    A = [egg, marble, beaker]
    bpy.context.view_layer.update()
    h0 = {o: low(o) for o in A}
    at = {o: o.matrix_world.translation.copy() for o in A}
    T = time.time()
    still = lib.fall(A, [table], first=10, seconds=3.0, push={marble: ((-0.25, 0, 0), (0, 0, 0))})
    print('     %s: computed in %.1f s, the last one lies still at picture %d (%.1f s after the start)' % (kind,
            time.time() - T, still, (still - 10) / 24))
    for o in A:
        Z = []
        for f in range(10, 83):
            sc.frame_set(f)
            Z.append(low(o))
        hit = next((i for i, z in enumerate(Z) if z < 0.004), 99)
        want = math.sqrt(2 * h0[o] / 9.81) * 24
        say(o.name, abs(hit - want) <= 1.6 and min(Z) > -0.0010 and -0.0005 < Z[-1] < 0.0005,
            'from %.2f m, touches down after %d pictures (formula %.1f), deepest %.1f mm, rests %.1f mm above the table, '
            'moved %.2f m' % (h0[o], hit, want, 1000 * min(Z), 1000 * Z[-1],
                (o.matrix_world.translation.xy - at[o].xy).length))
        o.animation_data_clear()
        o.location = (9, 9, 9)


# leaning cartons, 10 x 10 x 40 cm, origin at the bottom like all things of the library: up to 14 degrees they right
# themselves, beyond that they tip over (wrong if the solver took the origin for the centre of mass)
def carton(x, lean):
    me = bpy.data.meshes.new('c')
    me.from_pydata([(a, b, c) for c in (0, .4) for b in (-.05, .05) for a in (-.05, .05)], [],
        [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
    o = bpy.data.objects.new('Carton_%d' % lean, me)
    sc.collection.objects.link(o)
    o.rotation_euler = (0, math.radians(lean), 0)
    o.location = (x, .7, .05 * math.sin(math.radians(lean)) + .0005)
    return o


table.scale = (3, 3, .04)
sc.frame_set(1)
C = {9: carton(-.8, 9), 20: carton(.2, 20)}
bpy.context.view_layer.update()
lib.fall(list(C.values()), [table], first=10, seconds=3.0)
sc.frame_set(82)
for lean, o in C.items():
    up = o.matrix_world.to_3x3().normalized().col[2].z
    say('carton leaning %d degrees' % lean, up > .99 if lean < 14 else abs(up) < .1,
        'stands' if up > .99 else 'lies' if abs(up) < .1 else 'in between')
say('no simulation left behind', sc.rigidbody_world is None and not any(o.name.startswith('fall_') for o in bpy.data.objects),
    'no rigid body world, no helper objects')
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.stdout.flush()
os._exit(bool(bad))
