"""Does the camera in a hand do what handheld.py says? A recorded hand, somebody who walks, the hand of a filmed clip.

    python kit.py test test_handheld          5 s, no graphics card; must end with ALL RIGHT
"""

# kit: runs=blender

import json
import math
import os
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector, Matrix, Euler

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import handheld as H
sc = bpy.context.scene
sc.render.fps = 24
sc.frame_end = 240
bad = []


def say(ok, t):
    print(('TEST ok   ' if ok else 'TEST BAD  ') + t)
    bad.append(t) if not ok else None


def cam():
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
    c.data.lens = 30
    sc.collection.objects.link(c)
    sc.camera = c
    return c


def pose(c, f):
    sc.frame_set(f)
    return c.matrix_world.copy()


c = cam()
for f, x in ((1, 0), (240, 1)):
    c.location = (x, -3, 1.4)
    c.rotation_euler = (math.radians(88), 0, .2 * x)
    c.keyframe_insert('location', frame=f)
    c.keyframe_insert('rotation_euler', frame=f)
before = [pose(c, f) for f in range(1, 241)]
r = H.recorded(c, 'closeup', .4, frames=240)
after = [pose(c, f) for f in range(1, 241)]
off = np.array([(b.translation - a.translation).length for a, b in zip(before, after)])
turn = np.degrees([a.to_quaternion().rotation_difference(b.to_quaternion()).angle for a, b in zip(before, after)])
say(.0005 < off.max() < .006 and .1 < turn.max() < .6,
    'recorded hand on a moving camera: at most %.1f mm and %.2f degrees away from the planned move' % (
        1000 * off.max(), turn.max()))
D = np.load(moviekit.skill('camera', 'data', 'shakes.npz'))['THE_CLOSEUP'][:240]
want = D[:, 4] * .4
R = [a.to_3x3().transposed() @ b.to_3x3() for a, b in zip(before, after)]
got = np.array([q.to_euler('XYZ').y for q in R])
k = np.corrcoef(want, got)[0, 1]
say(k > .98, 'it is the recorded one: alike %.3f' % k)
again = H.recorded(c, 'closeup', .4, frames=240)
say(abs(again['widths'].mean() - r['widths'].mean()) < 1e-6, 'a second call replaces the first')
c = cam()
L = [(0, (0, 4, 1.4)), (3.0, (2.0, 3, .8))]
w = H.walk(c, [(0, -3), (.4, -1.5), (.2, .5)], L, speed=.8)
print('     ', w['say'])
n = w['frames']
M = [pose(c, f) for f in range(1, n)]
z = np.array([m.translation.z for m in M])
v = np.diff([m.translation for m in M], axis=0) * 24


def seen(m, p):
    q = m.inverted() @ Vector(p)
    return (q.x / -q.z * 30 / 36, q.y / -q.z * 30 / 36)


a = np.array([seen(m, L[0][1]) for m in M[:70]])
b = np.array([seen(m, L[1][1]) for m in M[-20:]])
say(np.abs(a).max() < .03 and np.abs(b).max() < .03,
    'what it looks at stays in the middle while the body moves: at most %.1f %% and %.1f %% of the picture beside it' % (
        100 * np.abs(a).max(), 100 * np.abs(b).max()))
say(.004 < np.ptp(z[20:-30]) < .05, 'rises and falls %.1f cm' % (100 * np.ptp(z[20:-30])))
say(np.linalg.norm(np.diff(v, axis=0) * 24, axis=1).max() < 6,
    'no jump: hardest change of speed %.1f m/s2' % np.linalg.norm(np.diff(v, axis=0) * 24, axis=1).max())
say(np.linalg.norm(M[-1].translation.xy - Vector((.2, .5))) < .05 and len(w['steps']) >= 4,
    'arrives where it should, %d steps, the last in second %.1f' % (len(w['steps']), w['steps'][-1][0]))
w2 = H.walk(cam(), [(0, -3), (.4, -1.5), (.2, .5)], L, speed=.8)
say(np.allclose(w['widths'], w2['widths'], atol=1e-5), 'the same seed gives the same walk')
p = os.path.join(tempfile.gettempdir(), 'clip_test.json')
t = np.arange(120) / 30
json.dump(dict(kind='placed', fps=30,
        matrix=[[list(q)
                for q in Matrix.Translation((.3 * x, .002 * math.sin(9 * x),
                1.5)) @ Euler((math.pi / 2 + .004 * math.sin(7 * x), 0,
                .003 * math.sin(11 * x))).to_matrix().to_4x4()] for x in t]), open(p, 'w'))
c = cam()
c.location = (0, 0, 1)
c.rotation_euler = (math.pi / 2, 0, 0)
q = H.like_clip(c, p, frames=90)
M = [pose(c, f) for f in range(1, 91)]
s = np.array([m.translation.x for m in M])
os.remove(p)
say(np.ptp(s) < .05 and .0002 < q['widths'].mean() < .1,
    'hand of a clip: its slow way of 90 cm is gone (%.1f cm left), its trembling is here (%.3f widths a second)' % (
        100 * np.ptp(s), q['widths'].mean()))
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.stdout.flush()
os._exit(len(bad))
