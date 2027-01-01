"""Do the movement shapes of eases do what their formulas say, in numpy, in ffmpeg and as keys in Blender?

    python kit.py test test_eases             10 s, no graphics card; must end with ALL RIGHT

The same test runs twice: in plain Python (formulas, and what ffmpeg makes of the expressions) and inside Blender (what Blender itself
reads out of the keys).
"""

# kit: runs=python needs=blender

import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

F = moviekit.skill('edit', 'scripts', 'eases.py')
bad = []
for name, call in (('numpy and ffmpeg', [sys.executable, F, '--test']),
        ('Blender', [moviekit.tool('blender'), '-b', '--factory-startup', '-t', '2', '-P', F, '--', '--test'])):
    r = subprocess.run(call, capture_output=True, text=True, errors='replace', env=moviekit.child_env(cpu=True))
    rows = [q for q in r.stdout.split('\n') if q.startswith(('ok ', 'WRONG', 'ALL RIGHT', 'Blender 4', 'Blender 5'))]
    good = any(q.startswith('ALL RIGHT') for q in rows)
    print('== ' + name)
    print('\n'.join(rows[:-1]) if good else r.stdout[-3000:] + r.stderr[-1500:])
    print('TEST %-4s %s' % ('ok' if good else 'BAD', name))
    good or bad.append(name)
print('ALL RIGHT' if not bad else 'WRONG: ' + ', '.join(bad))
sys.exit(bool(bad))
