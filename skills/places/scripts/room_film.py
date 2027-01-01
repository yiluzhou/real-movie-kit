"""Films a finished scene as pure light for some minutes, then gives the graphics card back; go on by starting it again.

    python kit.py run room_film SCENE.blend -- FOLDER [MINUTES=7] [--cpu]

The first call makes one picture only: look at it. Every further call goes on where the last one stopped, every 8th
picture first, then the ones between; it says how many are there. An empty file FOLDER/stop ends it after the present
picture. So two jobs can share one card in turns. Afterwards: develop FOLDER OUT.mp4 --camera --calm 4 (skill look).

Lounge with five people, 1280 x 720, 64 samples: 6 s a picture alone on an RTX 3090, 25 s beside two other jobs.
Needs `record` (skill look).
"""

# kit: runs=blender card=yes

import bpy, sys, os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import record
a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if not a:
    sys.exit(__doc__)
folder, minutes = os.path.abspath(a[0]), float(a[1]) if len(a) > 1 and a[1] != '--cpu' else 7
sc = bpy.context.scene
F = list(dict.fromkeys(f for k in (8, 4, 2, 1) for f in range(sc.frame_start, sc.frame_end + 1, k)))
if not os.path.exists(folder + '/light.json'):
    record.start(sc, folder, sun=None)
# a first picture alone, to see that everything is right
if not os.path.exists(folder + '/first'):
    F = F[:1]
record.film(sc, folder, F, samples=sc.cycles.samples, gpu='--cpu' not in a, minutes=minutes)
open(folder + '/first', 'w').close()
n = sum(os.path.exists('%s/f%04d.exr' % (folder, f)) for f in range(sc.frame_start, sc.frame_end + 1))
print('FILM %d of %d pictures are there%s' % (n, sc.frame_end - sc.frame_start + 1, '' if n > sc.frame_end - sc.frame_start else ': start it again'))
