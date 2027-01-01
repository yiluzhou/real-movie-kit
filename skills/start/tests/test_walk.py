"""The whole way of a view: Blender set, HTML file, browser, copied text, Blender camera. Does it arrive where it was?

    python kit.py test test_walk             25 s, drawn by the processor; must end with ALL RIGHT
    python kit.py run test_walk -- FOLDER    keeps page and picture there, to look at them
"""

# kit: runs=blender needs=node-modules

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import bpy
from mathutils import Vector

# the correct room of test_tells is the set
ROOM = moviekit.skill('check', 'tests', 'test_tells.py')
exec(compile(open(ROOM, encoding='utf8').read().split('WANT = [')[0], ROOM, 'exec'))
MORE = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = MORE[0] if MORE else tempfile.mkdtemp()
s = scene(False)
rl.daylight(s, 30, 240)
import walk
n0 = len([m for m in bpy.data.materials if m.name.startswith('Tiles')])
page = os.path.join(OUT, 'room.html')
walk.main([page, '--name', 'Test room', '--tex', '512'])
js = "WALK.setLens(50); WALK.aim([0.4,-1.9,1.7],[-0.2,0.5,0.8]); WALK.save(); WALK.setLens(24); WALK.aim([2,-2,1.1],[0,1,0.7]); WALK.save(); WALK.text()"
r = subprocess.run([moviekit.tool('node'), moviekit.skill('browser', 'scripts', 'page_look.mjs'), page, os.path.join(OUT, 'room.png'), '--size',
        '1280x720', '--js', js], capture_output=True, text=True, encoding='utf8', errors='replace', timeout=90)
got = re.search(r'answer (".*")', r.stdout)
ok = bool(got) and 'ERROR' not in r.stdout
print(r.stdout[-600:] if not ok else json.loads(got.group(1)))
if ok:
    lines = json.loads(got.group(1)).split('\n')[1:]
    for line, at, to, lens in zip(lines, ((.4, -1.9, 1.7), (2, -2, 1.1)), ((-.2, .5, .8), (0, 1, .7)), (50, 24)):
        c = walk.use_view(s, line)
        d = (Vector(to) - Vector(at)).normalized()
        q = c.matrix_world.to_quaternion() @ Vector((0, 0, -1))
        wrong = math.degrees(q.angle(d))
        off = (c.matrix_world.translation - Vector(at)).length
        good = wrong < .6 and off < .01 and c.data.lens == lens
        ok &= good
        print('%s place off by %.3f m, direction by %.2f degrees, lens %g' % ('TEST ok  ' if good else 'TEST BAD ', off, wrong,
                c.data.lens))
brass = mat('Brass', (.91, .78, .42), .3, 1)
c = walk._colour(brass)
good = max(abs(a - b) for a, b in zip(c,
        (.91, .78, .42))) < .05 and brass.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value == 1
ok &= bool(good)
print('%s colour of brass %.2f %.2f %.2f' % ('TEST ok  ' if good else 'TEST BAD ', *c))
print('ALL RIGHT' if ok else 'WRONG: see above', OUT)
if ok and not MORE:
    shutil.rmtree(OUT, ignore_errors=True)
