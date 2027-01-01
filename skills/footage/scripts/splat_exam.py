"""How good is a learned place where the phone never was? Twelve control views against a room whose truth is known.

    python kit.py run splats train KIT/skills/footage/data/exam_workshop PLACE.ply \\
                                 --width 320 --most 60000 --steps 3500 --minutes 9
    python kit.py run splat_exam PLACE.ply OUT.jpg            above the truth, below the learned place

The exam to repeat after every change of splats; splat_exam_make draws another one. To beat with these settings: 23.5 dB on
the photos that train keeps aside, 18.0 dB here (processor, 5 threads, 8 minutes, 3,500 steps).
"""

# kit: runs=torch card=no

import sys, json, numpy as np, cv2, os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import splats as P, torch as T, time
T.set_num_threads(3)
ply, out = sys.argv[1:3]
X = moviekit.skill('footage', 'data', 'exam_workshop')
views = X + '/views'
S = P.load(ply)
J = json.load(open(views + '/truth.json'))
walk = np.array(json.load(open(X + '/camera.json'))['matrix'])[:, :3, 3]
R = []
for k, M in zip(J['frames'], np.array(J['matrix'])):
    f = '%s/photos/%04d.jpg' % (views, k)
    im = cv2.imread(f) if os.path.exists(f) and os.path.getsize(f) else None
    if im is None:
        continue
    a, co, de = P.picture(S, M, J['focal_px'], J['width'], J['height'])
    a = np.clip(a, 0, 1)
    b = im[:, :, ::-1] / 255.
    d, l = P.mark(T.as_tensor(np.float32(a)), T.as_tensor(np.float32(b)))
    R.append((k, d, l, float(np.linalg.norm(walk - M[:3, 3], axis=1).min()), float(co.mean()), a, b))
    print('view %2d  %.2f dB  likeness %.3f  %.2f m beside the walk  covered %.3f' % R[-1][:5], flush=True)
print('on average %.2f dB, likeness %.3f' % (np.mean([r[1] for r in R]), np.mean([r[2] for r in R])))
h = lambda q: cv2.resize(np.uint8(q * 255 + .5)[:, :, ::-1], (480, 270), interpolation=cv2.INTER_AREA)
C = [np.vstack([h(r[6]), h(r[5])]) for r in R]
C += [np.zeros_like(C[0])] * (-len(C) % 4)
cv2.imwrite(out, np.vstack([np.hstack(C[i:i + 4]) for i in range(0, len(C), 4)]), [1, 88])
