"""Keeps the shot of workshop.py as pure light, every 8th picture first. Start it again and it goes on where it was.

    python kit.py run workshop_film -P skills/start/examples/workshop.py -- FOLDER SAMPLES MINUTES [1,24,48]

    FOLDER     where the pictures of light go; then develop (skill look) makes the film
    SAMPLES    16 is enough here with --calm 4                 MINUTES    time limit
    1,24,48    only these pictures
"""

# kit: runs=blender card=no

import os
import sys

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import record
a = sys.argv[sys.argv.index('--') + 1:]
s = bpy.context.scene
F = [int(v) for v in a[3].split(',')] if len(a) > 3 else [f for k in (8, 4, 2, 1) for f in range(1, s.frame_end + 1,
        k)]
if not os.path.exists(os.path.join(a[0], 'light.json')):
    record.start(s, a[0], sun=(14, 20), around=((0, .5, 1.2), 9), moving=['Lamp', 'Lid'])
record.film(s, a[0], frames=F, samples=int(a[1]), minutes=float(a[2]))
