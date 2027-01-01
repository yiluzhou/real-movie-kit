"""Is the person in the grey model as tall as it says, in the place it says? With the real body and with the plain figure.

    python kit.py test test_clay          15 s, processor only; must end with ALL RIGHT
"""

# kit: runs=blender

import glob
import io
import math
import os
import re
import sys
import tempfile
from contextlib import redirect_stdout

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import clay

bad = []


def say(good, text):
    print('TEST %s  %s' % ('ok ' if good else 'BAD', text))
    good or bad.append(text)


bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.resolution_x, s.render.resolution_y, s.frame_start, s.frame_end = 1920, 1080, 1, 24
bpy.ops.mesh.primitive_plane_add(size=20)
bpy.ops.mesh.primitive_cube_add(size=.8, location=(1.2, 0, .4))
c = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
s.collection.objects.link(c)
s.camera, c.rotation_euler, c.data.lens = c, (math.radians(90), 0, 0), 35
for f, y in ((1, -6), (24, -5)):
    c.location = (0, y, 1.0)
    c.keyframe_insert('location', frame=f)


def size(o):
    bpy.context.view_layer.update()
    P = [o.matrix_world @ v.co for v in o.data.vertices]
    return min(p.z for p in P), max(p.z for p in P), max(p.x for p in P) - min(p.x for p in P)


real = os.path.isfile(moviekit.store('nanolize', clay.BODY, must=False))
for kind in (['MakeHuman body'] if real else []) + ['plain figure']:
    if kind == 'plain figure':
        clay.BODY = 'not/there'
    o = clay.person(s, (.5, 1, .2), name='p')
    lo, hi, wide = size(o)
    say(abs(lo - .2) < .001 and abs(hi - lo - 1.75) < .001 and .35 < wide < .75,
        '%s: stands at .20 m, %.2f m tall, %.2f m wide' % (kind, hi - lo, wide))
    bpy.data.objects.remove(o)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
    out = io.StringIO()
    run, lines = clay.subprocess.run, []
    clay.subprocess.run = lambda a, **k: (lines.append(a), run(a, **k))[1]         # to read the line under the picture
    with redirect_stdout(out):
        clay.main([d + '/set', '--person', '-1,0', '--frames', '1,24', '--w', '320', '--move'])
    text = ' '.join(lines[0])
    want = [100 * 1.75 / (far * 36 / 35 * 9 / 16) for far in (6, 5)]
    got = [float(v) for v in re.findall(r'(\d+) % of the height', text)]
    say(len(got) == 2 and all(abs(a - b) < 1.1 for a, b in zip(got, want)),
        'share of the picture height %s (calculated %s)' % (got, ', '.join('%.1f' % v for v in want)))
    say(text.count('camera 1.00 m above the ground') == 2 and 'person 6.2 m away' in text, 'height and distance are right')
    left = sorted(os.path.basename(p) for p in glob.glob(d + '/*'))
    say(left == ['set_clay.jpg', 'set_move.mp4'], 'page and film, nothing else')
    im = bpy.data.images.load(d + '/set_clay.jpg')
    say(im.size[0] == 2 * 320 + 8, 'two pictures in a row')
    bpy.data.images.remove(im)
print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
sys.stdout.flush()
os._exit(bool(bad))
