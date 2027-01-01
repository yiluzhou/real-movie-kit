"""Measures how much a film crawls and flickers from picture to picture, in places that hardly move.

For comparing two renders of the same stretch (more samples, other noise filter, developed with --calm) by a number
instead of by eye.

    python kit.py run flicker FOLDER|FILM.mp4 FIRST LAST [ANOTHER_FOLDER|FILM ...]

Each picture is compared with both neighbours after these have been laid over it along the movement (optical flow).
Places that move by more than .6 pixels against the rest and places full of edges are left out. In steps of 255:

    fine      single pixels: passes as film grain below about 1.5
    blotch    crawling patches, 8 pixels and coarser: below .35 nobody sees it, above .8 walls boil
    area      how much of the picture was calm enough to be judged

Ten to twenty pictures are enough. Measured on calm walls (blotch): 48 samples .8, 160 samples .5. 4K shrunk to 1080p
has as little noise as four times the samples. Judge both versions in the size in which they will be seen.
"""

# kit: runs=python card=no test=test_pictures

import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import pictures


def measure(source, a, b):
    """dict(fine, fine95, blotch, blotch95, blotch99, area)"""
    F = [im.astype(np.float32) for _, im in pictures.Pictures(source).run(a, b)]
    if len(F) < 3:
        sys.exit('at least three pictures in a row are needed')
    G = [cv2.cvtColor(x.astype(np.uint8), cv2.COLOR_BGR2GRAY) for x in F]
    flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    h, w = G[0].shape
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    R, B, area = [], [], []
    for i in range(1, len(F) - 1):
        laid, calm = [], np.ones((h, w), bool)
        for j in (i - 1, i + 1):
            v = cv2.GaussianBlur(flow.calc(G[i], G[j], None), (0, 0), 6)
            laid.append(cv2.remap(F[j], X + v[..., 0], Y + v[..., 1], cv2.INTER_CUBIC))
            speed = np.hypot(v[..., 0], v[..., 1])
            calm &= np.abs(speed - np.median(speed)) < .6
        e = (F[i] - (laid[0] + laid[1]) / 2).mean(2)
        edge = cv2.GaussianBlur(np.abs(cv2.Laplacian(G[i].astype(np.float32), cv2.CV_32F)), (0, 0), 3)
        calm &= edge < max(4, 1.5 * np.percentile(edge[::4, ::4], 20))  # in a grainy film the grain is no edge
        R.append(np.abs(e)[calm])
        B.append(np.abs(cv2.GaussianBlur(e, (0, 0), 8))[calm])
        area.append(calm.mean())
    r, s = np.concatenate(R), np.concatenate(B)
    if not len(r):
        return dict(fine=0, fine95=0, blotch=0, blotch95=0, blotch99=0, area=0)
    return dict(fine=float(np.median(r)), fine95=float(np.percentile(r, 95)), blotch=float(np.median(s)),
        blotch95=float(np.percentile(s, 95)), blotch99=float(np.percentile(s, 99)), area=float(np.mean(area)))


def main():
    a = sys.argv[1:]
    if len(a) < 3:
        sys.exit(__doc__)
    for source in [a[0]] + a[3:]:
        q = measure(source, int(a[1]), int(a[2]))
        print('fine %.2f (95 %% below %.2f)   blotch %.2f (95 %% below %.2f, 99 %% %.2f)   area %.0f %%   %s' % (
                q['fine'], q['fine95'], q['blotch'], q['blotch95'], q['blotch99'], 100 * q['area'], source))


if __name__ == '__main__':
    main()
