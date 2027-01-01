"""Cuts a photo where near things stand before far ones and paints what a small camera move uncovers, for photo3d.

    python kit.py run photo3d layers FOLDER/<name> --move .06 [--width 3840]          calls make() of this module

Result in the photo's folder: near.png (the photo, its edges cleaned), near.npy (metres), behind.png and behind.npy
(what lies behind the edges, nan elsewhere), cut_x.npy and cut_y.npy (between which neighbours the skin is cut),
layers.json, layers.jpg (look at it: painted places, cuts in red, distances as colours). Processor only.
"""

# kit: runs=module-python card=no test=test_photo3d

import os, json, math
import numpy as np, cv2
from numba import njit, prange
from scipy.ndimage import distance_transform_edt as edt, percentile_filter
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit


@njit(parallel=True, cache=True, fastmath=True)
def _sharpen(v, im, wide, r):
    """a depth picture is softer than the photo: every spot in the soft zone gets the distance of the near or the far
    side, whichever has its colour"""
    h, w = v.shape
    o = v.copy()
    st = max(1, r // 5)
    for y in prange(h):
        for x in range(w):
            if not wide[y, x]:
                continue
            lo = 1e9
            hi = -1e9
            for j in range(-r, r + 1, st):
                for i in range(-r, r + 1, st):
                    a, b = y + j, x + i
                    if 0 <= a < h and 0 <= b < w and not wide[a, b]:
                        q = v[a, b]
                        lo = min(lo, q)
                        hi = max(hi, q)
            if hi < lo:
                continue
            mid = .5 * (lo + hi)
            wn = wf = 1e-9
            sn = sf = 0.0
            for j in range(-r, r + 1, st):
                for i in range(-r, r + 1, st):
                    a, b = y + j, x + i
                    if 0 <= a < h and 0 <= b < w and not wide[a, b]:
                        d = (im[a, b, 0] - im[y, x, 0]) ** 2 + (im[a, b, 1] - im[y, x, 1]) ** 2 + (im[a, b, 2] - im[y,
                                x, 2]) ** 2
                        g = math.exp(-d / 450.0 - (i * i + j * j) / (.5 * r * r))
                        q = v[a, b]
                        if q > mid:
                            wn += g
                            sn += g * q
                        else:
                            wf += g
                            sf += g * q
            o[y, x] = sn / wn if wn > wf else sf / wf
    return o


def slope(v, r):
    """how much 1 / distance changes from pixel to pixel on the surfaces themselves (on a flat thing it changes
    evenly): the calm third of the neighbourhood, so that an outline does not count as a slope"""
    h, w = v.shape
    k = max(2, r // 2)
    q = cv2.resize(v, (w // k, h // k), interpolation=cv2.INTER_AREA)
    g = np.hypot(np.gradient(q, axis=1), np.gradient(q, axis=0)) / k
    n = int(math.ceil(10 * r / k)) | 1
    return cv2.resize(percentile_filter(g.astype(np.float32), 30, size=n, mode='nearest'), (w, h),
        interpolation=cv2.INTER_LINEAR)


def make(folder, move, width=None):
    J = json.load(open(folder + '/camera.json'))
    im = cv2.imread(folder + '/photo.png')
    d = np.load(folder + '/depth.npy')
    W = width or im.shape[1]
    k = W / im.shape[1]
    H = int(round(im.shape[0] * k / 2)) * 2
    if W != im.shape[1]:
        im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_LANCZOS4)
    # one unit of v moves the picture by px pixels when the camera has travelled the whole way
    f = J['lens'] / 36 * W
    far = 4 * J['far'] if J['sky'] < .002 else max(300.0, 6 * J['far'])
    d = np.where(np.isfinite(d), d, far)
    v = cv2.resize((1 / d).astype(np.float32), (W, H),
        interpolation=cv2.INTER_LINEAR if W > d.shape[1] else cv2.INTER_NEAREST)
    px = f * move
    r = max(5, int(round(2.2 * W / 930)))  # the net sees the photo about 930 wide: that is how soft its edges are
    soft = cv2.morphologyEx(v, cv2.MORPH_GRADIENT, np.ones((2 * r + 1,) * 2, np.uint8))
    even = slope(v, r) * 2.9 * r
    wide = (soft - 1.35 * even) * px > max(2.5, .0012 * W)
    wide = cv2.dilate(wide.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    s = _sharpen(v.astype(np.float32), cv2.GaussianBlur(im, (0, 0), .8).astype(np.float32), wide, int(3.2 * r) + 2)
    z = cv2.dilate(wide.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    # smooth outlines instead of frayed ones
    for _ in range(4):
        s = np.where(z, cv2.medianBlur(s.astype(np.float32), 5), s)
    limit = max(1.3, .0006 * W) / px
    cx = np.abs(np.diff(s, axis=1)) > limit
    cy = np.abs(np.diff(s, axis=0)) > limit
    edge = np.zeros(s.shape, bool)
    near = np.zeros(s.shape, bool)
    a = s[:, :-1] > s[:, 1:]
    near[:, :-1] |= cx & a
    near[:, 1:] |= cx & ~a
    edge[:, :-1] |= cx
    edge[:, 1:] |= cx
    a = s[:-1] > s[1:]
    near[:-1] |= cy & a
    near[1:] |= cy & ~a
    edge[:-1] |= cy
    edge[1:] |= cy
    back = edge & ~near
    gap = np.concatenate([np.abs(np.diff(s, axis=1))[cx], np.abs(np.diff(s, axis=0))[cy]]) * px
    gap = gap if gap.size else np.zeros(1)
    worst, most = float(np.percentile(gap, 99.5)), float(np.percentile(gap, 90))
    reach = int(min(worst * 1.15 + 6, .06 * W))
    # what lies behind: from the edge into the near thing, mirrored from the far side; the first two pixels of the far
    # side carry some colour of the near thing and are left out
    clean = max(2, round(W / 1300))
    dist_near, (iy, ix) = edt(~back, return_indices=True)
    far_v = s[iy, ix]
    hole = (dist_near <= reach) & (s > far_v + .5 * limit)
    yy, xx = np.mgrid[0:H, 0:W]
    ey, ex = (iy - yy).astype(np.float32), (ix - xx).astype(np.float32)
    n = np.maximum(np.hypot(ey, ex), 1)
    q = 1 + (clean + 1) / n
    # the mirror image must lie on the same thing
    my, mx = (yy + ey * (1 + q)).astype(np.float32), (xx + ex * (1 + q)).astype(np.float32)
    my, mx = np.abs(my), np.abs(mx)
    my, mx = np.where(my > H - 1, 2 * (H - 1) - my, my), np.where(mx > W - 1, 2 * (W - 1) - mx, mx)
    mir = cv2.remap(im, mx, my, cv2.INTER_LINEAR)
    mv = cv2.remap(s, mx, my, cv2.INTER_NEAREST)
    wrong = np.abs(mv - far_v) > 6 * limit
    hold = cv2.remap(im, (ix + ex / n * (clean + 1)).astype(np.float32),
        (iy + ey / n * (clean + 1)).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    fill = np.where(wrong[..., None], cv2.GaussianBlur(hold, (0, 0), 1.2), mir)
    g = np.clip(dist_near / max(reach, 1), 0, 1)[..., None]
    soft_fill = cv2.blur(fill, (5, 5))
    fill = (fill * (1 - .5 * g) + soft_fill * .5 * g)
    show = hole | (cv2.dilate(hole.astype(np.uint8),
            np.ones((2 * clean + 5,) * 2, np.uint8)) > 0) & ~hole & (np.abs(s - far_v) < 6 * limit)
    beh = im.astype(np.float32).copy()
    beh[hole] = fill[hole]
    bv = np.where(hole, far_v, s) * .9985
    # colours at the edges: far pixels beside a cut take the colour a little further out, near ones a little further
    # in
    out = im.copy()
    fr = (dist_near < clean) & ~near & (s <= far_v + limit)
    if fr.any():
        dd, (jy, jx) = edt(fr | near | (s > cv2.erode(s, np.ones((5, 5))) + limit), return_indices=True)
        ok = fr & (np.abs(s[jy, jx] - s) < 4 * limit) & (dd < 4 * clean)
        out[ok] = im[jy[ok], jx[ok]]
    np.save(folder + '/near.npy', (1 / s).astype(np.float32))
    np.save(folder + '/behind.npy', np.where(show, 1 / bv, np.nan).astype(np.float32))
    np.save(folder + '/cut_x.npy', cx)
    np.save(folder + '/cut_y.npy', cy)
    cv2.imwrite(folder + '/near.png', out)
    cv2.imwrite(folder + '/behind.png', np.clip(beh, 0, 255).astype(np.uint8))
    J2 = dict(W=W, H=H, move=move, strip=round(worst, 1), usual=round(most, 1))
    json.dump(J2, open(folder + '/layers.json', 'w'))
    say = ('clean' if worst < W / 96 else 'look closely, the paint may show' if worst < W / 48
        else 'TOO FAR: move the camera less')
    t = im.copy()
    t[show] = beh[show]
    t[edge] = (60, 60, 255)
    cv2.imwrite(folder + '/layers.jpg',
        np.hstack([cv2.resize(t, (1280, round(1280 * H / W)), interpolation=cv2.INTER_AREA),
                cv2.resize(
                    cv2.applyColorMap((np.clip((s - s.min()) / (np.percentile(s, 99.5) - s.min()), 0,
                    1) * 255).astype(np.uint8), cv2.COLORMAP_TURBO), (1280, round(1280 * H / W)),
                    interpolation=cv2.INTER_AREA)]))
    print(
        '%d x %d, a move of %.0f cm uncovers strips up to %.0f pixels wide (usually below %.0f): %s; %.1f %% of the '
        'picture painted behind' % (
            W, H, 100 * move, worst, most, say, 100 * hole.mean()))
    return J2
