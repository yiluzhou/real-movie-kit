"""Does the fur make room for a hand?

    python kit.py test test_fur                 10 s, processor, nothing is drawn; must end with ALL RIGHT

A piece of flat skin with 6000 hairs of 2 cm and a block of known size as the hand. Before, hairs stand in it and come
out at its back. Afterwards none comes out, none stands in it deeper than the hand itself is pressed into the skin,
every hair keeps its length and grows where it grew, and hairs further away have not moved at all.
"""

# kit: runs=blender

import bpy, sys, os, math

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import numpy as np, fur
from mathutils import Matrix
[bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
sc = bpy.context.scene
good = []


def check(what, ok, say=''):
    good.append(bool(ok))
    print('TEST', 'ok ' if ok else 'BAD', what, say)
    sys.stdout.flush()


bpy.ops.mesh.primitive_grid_add(x_subdivisions=24, y_subdivisions=24, size=.24)
skin = bpy.context.object
S = fur.Skin(skin)
flow = S.flow(np.tile((1., .2, 0), (S.n, 1)))
K = 6
c = fur.coat('Coat', S, n=6000, length=.04, flow=flow, lift=.85, points=K, tuft=0, seed=3)
fur.follow(c, skin)
bpy.ops.mesh.primitive_cube_add(size=1)
hand = bpy.context.object
hand.name = 'Hand'
hand.scale = (.07, .05, .02)
bpy.ops.object.modifier_add(type='TRIANGULATE')


def points(on):
    for m in c.modifiers:
        if m.name.startswith('Press'):
            m.show_viewport = on
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    d = c.evaluated_get(dg).data
    x = np.empty(len(d.points) * 3, np.float32)
    d.attributes['position'].data.foreach_get('vector', x)
    return x.reshape(-1, K, 3).astype(float)


fur.give_way(c, skin, hand)
for name, z, turn in (('hand lies on the coat, 8 mm above the skin', .018, 0),
    ('hand tilted, one edge touches the skin', .016, 12), ('hand pressed 3 mm too deep', .007, 0)):
    hand.location = (.01, 0, z)
    hand.rotation_euler = (0, math.radians(turn), math.radians(20))
    bpy.context.view_layer.update()
    A, B = points(False), points(True)
    M = np.linalg.inv(np.array(hand.matrix_world))
    inside = lambda P, e: (np.abs(np.einsum('ij,nkj->nki', M[:3, :3], P) + M[:3, 3]) < .5 - np.array([e / .07,
                e / .05, e / .02])).all(-1)
    a, b = inside(A, .0004), inside(B, .0004)
    la, lb = (np.linalg.norm(q - q[:, :1], axis=-1) for q in (A, B))
    moved = np.linalg.norm(A - B, axis=-1).max(1)
    far = np.linalg.norm(A[:, 0, :2] - (.01, 0), axis=1) > .10
    L = lambda P: np.einsum('ij,nkj->nki', M[:3, :3], P) + M[:3, 3]
    back = lambda P: (
        lambda q: ((np.abs(q[..., 0]) < .5) & (np.abs(q[..., 1]) < .5) & (q[..., 2] > .5)).any(1).sum())(L(P))
    deep = lambda P: (lambda q: float(np.where((np.abs(q) < .5).all(-1), (q[..., 2] + .5) * 20, 0).max()))(L(P)[:,
            1:])
    most = {0: .1, 1: 2., 2: 4.5}[['lies', 'tilt', 'pres'].index(name[5:9])]
    check(name + ': how deep hairs stand in it', a.any(1).sum() > 100 and deep(B) < most,
        '%.1f mm before, %.1f mm after (%d and %d hairs)' % (deep(A), deep(B), a.any(1).sum(), b[:, 1:].any(1).sum()))
    check('   none comes out at its back', back(B) == 0, '%d before' % back(A))
    check('   about as long as before, root stays, not below the skin',
        (lb - la).max() < 2e-4 and (la - lb).max() < .006 and moved[~far].max() > .008
        and np.abs(A[:, 0] - B[:, 0]).max() < 1e-6 and B[..., 2].min() > -1e-3,
        'at most %.1f mm shorter, lowest point %.1f mm' % ((la - lb).max() * 1000, B[..., 2].min() * 1000))
    check('   hairs further away do not move', moved[far].max() < 1e-7 and far.sum() > 1000, '%d hairs' % far.sum())
hand.location = (.01, 0, .20)
bpy.context.view_layer.update()
check('hand away: the coat is as it was', np.abs(points(True) - points(False)).max() < 1e-7)
print('ALL RIGHT' if all(good) else 'WRONG')
sys.stdout.flush()
os._exit(0)
