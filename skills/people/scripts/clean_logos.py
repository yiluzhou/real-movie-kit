"""Takes the MakeHuman signs off the shirts of the wardrobe, so that no foreign name stands in a film.

    python kit.py run clean_logos [FOLDER]        once after fetching (kit.py get makehuman-assets does it by itself)

FOLDER: the folder "clothes" of the assets, if it lies somewhere else. The untouched picture stays beside the new one as
*_with_logo.png, so it can be run again at any time. The sign is found by its colour (an orange figure in a grey ring),
filled from the cloth around it, and gets the grain of the cloth back. About 20 s.
"""

# kit: runs=python needs=makehuman-assets card=no test=test_people from=mpfb

import cv2, numpy as np, os, shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

U = (sys.argv[1] if len(sys.argv) > 1 else moviekit.store("makehuman-assets", "clothes")).rstrip("/") + "/"


def fill(a, box, white):
    x0, y0, x1, y1 = [int(v * a.shape[1] / 480) for v in box]
    p = a[y0:y1, x0:x1].copy()
    f = p.astype(np.float32)
    cloth = np.median(f.reshape(-1, 3), 0)
    d = np.abs(f - cv2.GaussianBlur(np.broadcast_to(cloth, f.shape).astype(np.float32), (0, 0), 3)).max(2)
    m = (d > (14 if white else 30)).astype(np.uint8)
    m = cv2.dilate(m, np.ones((13, 13), np.uint8))
    s = max(1, p.shape[1] // 220)
    q = cv2.inpaint(cv2.resize(p, None, fx=1 / s, fy=1 / s, interpolation=cv2.INTER_AREA),
        cv2.resize(m,
            (cv2.resize(p, None, fx=1 / s, fy=1 / s).shape[1], cv2.resize(p, None, fx=1 / s, fy=1 / s).shape[0]),
            interpolation=cv2.INTER_NEAREST), 5, cv2.INPAINT_TELEA)
    q = cv2.GaussianBlur(cv2.resize(q, (p.shape[1], p.shape[0]), interpolation=cv2.INTER_CUBIC), (0, 0),
        6).astype(np.float32)
    fine = f - cv2.GaussianBlur(f, (0, 0), 4)
    ok = m == 0
    g = np.random.default_rng(1)
    w = cv2.GaussianBlur(g.standard_normal(m.shape).astype(np.float32), (0, 0), 1.1)
    w *= float(fine[ok].std() if ok.any() else 1) / w.std()
    k = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 3)[..., None]
    a[y0:y1, x0:x1] = np.clip(f * (1 - k) + (q + w[..., None]) * k, 0, 255).astype(np.uint8)
    return 100 * m.mean()


BLUE = [(338, 72, 420, 148)]
J = {'male_casualsuit06': ([(94, 52, 142, 82), (212, 54, 302, 106)], True)}
for n in sorted(os.listdir(U)):
    f = U + n + '/' + n + '_diffuse.png'
    if not os.path.exists(f):
        continue
    b = f.replace('_diffuse.png', '_with_logo.png')
    src = b if os.path.exists(b) else f
    a = cv2.imread(src)
    s = a.shape[1] / 480
    if n in J:
        R, white = J[n]
    else:  # the orange figure in its grey ring on a blue shirt: found by its colour, away from the orange seams
        h = cv2.resize(a, (480, 480), interpolation=cv2.INTER_AREA).astype(int)
        o = ((h[..., 2] > 190) & (h[..., 1] > 90) & (h[..., 1] < 165) & (h[..., 0] < 80)).astype(np.uint8)
        c, _, st, ce = cv2.connectedComponentsWithStats(cv2.dilate(o, np.ones((5, 5), np.uint8)))
        R = [(int(ce[i][0]) - 42, int(ce[i][1]) - 42, int(ce[i][0]) + 42, int(ce[i][1]) + 42) for i in range(1,
                c) if 25 < st[i, 2] < 62 and 25 < st[i, 3] < 62]
        white = False
    if not R:
        continue
    if not os.path.exists(b):
        shutil.copyfile(f, b)
    print(n, R, ['%.0f %%' % fill(a, r, white) for r in R])
    cv2.imwrite(f, a)
